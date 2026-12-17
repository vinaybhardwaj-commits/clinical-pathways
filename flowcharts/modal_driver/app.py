# grokbot-pathways-extract: CPU driver for the clinical-pathways full extraction.
# Calls mrd-medgemma ReaderA100 via Cls.from_name (read/call only; never deploys or changes it).
import os, io, json, time, datetime, threading, collections
import modal

APP = 'grokbot-pathways-extract'
HERE = os.path.dirname(os.path.abspath(__file__))
image = (modal.Image.debian_slim(python_version='3.11').pip_install('pymupdf', 'pillow', 'boto3')
         .add_local_file(os.path.join(HERE, 'common.py'), '/root/cp/common.py')
         .add_local_file(os.path.join(HERE, 'merge_lib.py'), '/root/cp/merge_lib.py')
         .add_local_file(os.path.join(HERE, 'selected_full.json'), '/root/cp/selected_full.json'))
app = modal.App(APP, image=image)
SEC = modal.Secret.from_name('grokbot-pathways-extract-creds')
STATE = modal.Dict.from_name('grokbot-pathways-extract-state', create_if_missing=True)
RUNS = {'e4b': 6, 'ft/26b-r7': 5}
RM = 7
BUCKET = 'tailnet-box'
PREFIX = 'projects/clinical-pathways/'
OUTP = PREFIX + 'extracted/full-2026-12-16/'
PROGP = OUTP + 'progress/'
BATCH = 48
USD_PER_A100_H = 2.50
BUDGET_H, BUDGET_USD = 40.0, 110.0
CHUNK_S = 3 * 3600

def ist(): return datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=5, minutes=30))).strftime('%Y-%m-%d %H:%M:%S IST')
def mdir(key): return key.replace('/', '-')

class Ctx:
    def __init__(self):
        import sys, boto3
        sys.path.insert(0, '/root/cp')
        import common
        self.c = common
        self.s3 = boto3.client('s3', endpoint_url=os.environ['R2_ENDPOINT'], aws_access_key_id=os.environ['R2_ACCESS_KEY_ID'],
                               aws_secret_access_key=os.environ['R2_SECRET_ACCESS_KEY'], region_name='auto')
        self.DB = os.environ['DATABASE_URL']; self.HOST = self.DB.split('@')[1].split('/')[0]
        self.sel = json.load(open('/root/cp/selected_full.json'))
        self.cid = os.environ.get('MODAL_TASK_ID', 'x') + '-' + str(int(time.time()))
    def q(self, sql, params=None):
        import urllib.request, urllib.error
        body = json.dumps({"query": sql, "params": params or []}).encode()
        req = urllib.request.Request("https://%s/sql" % self.HOST, data=body, method="POST",
                                     headers={"Neon-Connection-String": self.DB, "Content-Type": "application/json"})
        for a in range(6):
            try:
                with urllib.request.urlopen(req, timeout=120) as r: return json.loads(r.read())
            except urllib.error.HTTPError as e:
                raise RuntimeError(e.read().decode()[:500])
            except Exception:
                if a == 5: raise
                time.sleep(3 * (a + 1))
    def rows(self, sql, params=None): return self.q(sql, params).get("rows", [])
    def put(self, key, data, ctype='application/json'):
        for a in range(5):
            try: self.s3.put_object(Bucket=BUCKET, Key=key, Body=data, ContentType=ctype); return
            except Exception:
                if a == 4: raise
                time.sleep(3 * (a + 1))
    def get(self, key):
        try: return self.s3.get_object(Bucket=BUCKET, Key=key)['Body'].read()
        except Exception as e:
            if 'NoSuchKey' in str(e) or 'Not Found' in str(e) or '404' in str(e): return None
            raise
    def log(self, name, *a):
        line = ist() + ' ' + ' '.join(str(x) for x in a)
        print(name, line, flush=True)
        k = PROGP + 'log_%s.txt' % name
        old = self.get(k) or b''
        self.put(k, old + (line + '\n').encode(), 'text/plain')
    def stopped(self):
        try: return bool(STATE.get('stop', False))
        except Exception: return False
    def done_counts(self):
        return {int(r['run_id']): int(r['n']) for r in self.rows("select run_id, count(*) n from pages where run_id in (5,6,7) group by 1")}

def claim(name, cid):
    cur = STATE.get('owner_' + name)
    if cur and cur.get('cid') != cid and time.time() - cur.get('t', 0) < 600: return False
    STATE['owner_' + name] = dict(cid=cid, t=time.time()); return True

def load_prog(x, name, default):
    b = x.get(PROGP + 'progress_%s.json' % name)
    return json.loads(b) if b else default

def budget(x, progs):
    tot = 0.0
    for m in ('e4b', 'ft-26b-r7'):
        p = progs.get(m) or {}
        n = p.get('pages_called') or 0
        tot += (p.get('gpu_s', 0) / n * len(x.sel) / 3600) if n >= 200 else 9.0
    return tot

def check_budget(x, name, prog):
    progs = {m: load_prog(x, m, {}) for m in ('e4b', 'ft-26b-r7')}
    progs[name] = prog
    h = budget(x, progs)
    prog['projected_total_gpu_h_both'] = round(h, 1); prog['projected_total_usd_both'] = round(h * USD_PER_A100_H)
    if h > BUDGET_H or h * USD_PER_A100_H > BUDGET_USD:
        STATE['stop'] = True; STATE['stop_reason'] = 'budget projection %.1f A100-h' % h
        x.log(name, 'BUDGET STOP projected %.1f h' % h); return True
    return False

# ------------------------------------------------------------------ model worker
@app.function(secrets=[SEC], timeout=4 * 3600, cpu=2, memory=8192, retries=modal.Retries(max_retries=5, initial_delay=30.0))
def worker(key: str, gen: int = 0):
    import pymupdf
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None
    x = Ctx(); c = x.c; M = mdir(key); RUN = RUNS[key]
    waited = 0
    while not claim(M, x.cid):
        if waited >= 900: print('another', M, 'worker holds the lease; exiting', flush=True); return 'lease'
        time.sleep(60); waited += 60
    t0 = time.time()
    prog = load_prog(x, M, dict(model=key, run_id=RUN, total=len(x.sel), valid_first=0, retried=0, valid_after_retry=0, invalid_final=0,
                                not_flowchart=0, errors=0, gpu_s=0.0, calls=0, pages_called=0, restarts=0))
    prog['driver'] = 'modal'; prog['modal_starts'] = prog.get('modal_starts', 0) + 1
    done = {'%s#%s' % (r['pathway_id'], r['page_no']) for r in x.rows("select pathway_id, page_no from pages where run_id=$1", [RUN])}
    todo = [s for s in x.sel if '%s#%s' % (s['pathway_id'], s['page']) not in done]
    x.log(M, 'modal start run', RUN, 'done', len(done), 'todo', len(todo), 'gen', gen)
    def save(status):
        prog.update(done=len(done), updated=ist(), status=status, heartbeat=time.time())
        n = prog['pages_called'] or 1; left = len(x.sel) - len(done)
        prog['gpu_s_per_page'] = round(prog['gpu_s'] / n, 2)
        el = time.time() - t0
        if prog.get('_sess_done0') is None: prog['_sess_done0'] = len(done); prog['_sess_t0'] = time.time()
        dn = len(done) - prog['_sess_done0']; dt = time.time() - prog['_sess_t0']
        if dn > 0 and dt > 60:
            rate = dn / dt; prog['rate_pages_per_h'] = round(rate * 3600)
            prog['eta'] = datetime.datetime.fromtimestamp(time.time() + left / rate, datetime.timezone(datetime.timedelta(hours=5, minutes=30))).strftime('%Y-%m-%d %H:%M IST')
        x.put(PROGP + 'progress_%s.json' % M, json.dumps(prog, indent=1).encode())
    R = modal.Cls.from_name('mrd-medgemma', 'ReaderA100')(key=key)
    def call(items, retry):
        payload = []
        for i, it in enumerate(items):
            imgs = [it['retry_img']] if retry else it['imgs']
            up = c.user_prompt(len(imgs) - 1)
            payload.append(dict(id=str(i), system=c.SYSTEM, user=up, prompt=up, jpegs=imgs))
        t = time.time()
        res = R.run_batch.remote(items=payload, max_tokens=2500 if retry else 4000, temperature=0.0, loop_guard=True, guided_json=c.SCHEMA)
        wall = time.time() - t
        by = {o['id']: o for o in res['results']}
        out = [by.get(str(i), {'text': '', 'out_tok': 0}) for i in range(len(items))]
        prog['gpu_s'] += wall; prog['calls'] += 1; prog['pages_called'] += len(items)
        return out, wall
    def run_batch(items, retry=False):
        try: out, wall = call(items, retry)
        except Exception as e:
            x.log(M, 'CALL ERR n=%d retry=%s' % (len(items), retry), type(e).__name__, str(e)[:300]); prog['errors'] += 1
            if len(items) > 8:
                h = len(items) // 2
                return run_batch(items[:h], retry) + run_batch(items[h:], retry)
            time.sleep(30)
            try: out, wall = call(items, retry)
            except Exception as e2:
                x.log(M, 'CALL ERR again, skipping %d pages (retried on next pass)' % len(items), str(e2)[:200]); return None
        tot = sum((o.get('out_tok') or 1) for o in out) or 1
        x.log(M, 'batch n=%d retry=%s wall=%.1fs max_out=%s' % (len(items), retry, wall, max((o.get('out_tok') or 0) for o in out)))
        prog['modal_batches'] = prog.get('modal_batches', 0) + 1
        return [(it, o, wall * (o.get('out_tok') or 1) / tot) for it, o in zip(items, out)]
    part_n = [0]
    def store(batch_recs):
        # batch_recs: list of (item, res, secs, attempt, first_text)
        lines = collections.defaultdict(list)
        for item, res, secs, attempt, first_text in batch_recs:
            s = item['s']; text = res.get('text') or ''
            js = c.parse(text); ok = js is not None
            rec = dict(run_id=RUN, model=key, prompt_version=c.PROMPT_V, source=s['source'], pathway_id=s['pathway_id'], r2_key=s['key'], page_no=s['page'],
                       attempt=attempt, n_images=(1 if attempt == 2 else item['nimg']), crop_spec=(None if attempt == 2 else item['spec']), seconds=round(secs, 2),
                       in_tok=res.get('in_tok'), out_tok=res.get('out_tok'), finish=res.get('finish'), parse_ok=ok, output=text, first_attempt_output=first_text)
            ptype = (js or {}).get('page_type')
            pid = x.rows("""insert into pages(pathway_id,page_no,page_type,run_id,extracted,raw_text,parse_ok,n_images,crop_spec,seconds,in_tok,out_tok,finish)
                values($1,$2,$3,$4,$5::jsonb,$6,$7,$8,$9::jsonb,$10,$11,$12,$13) on conflict (run_id,pathway_id,page_no) do nothing returning id""",
                [s['pathway_id'], s['page'], ptype, RUN, json.dumps(js) if ok else None, None if ok else text[:200000], ok, rec['n_images'],
                 json.dumps(rec['crop_spec']), round(secs, 2), res.get('in_tok'), res.get('out_tok'), res.get('finish')])
            lines[s['source']].append(json.dumps(rec))
            if pid and ok:
                pid = pid[0]['id']; seen = set(); N = []
                for n in (js.get('nodes') or [])[:200]:
                    if not isinstance(n, dict): continue
                    k = str(n.get('id', '')).strip()[:16]
                    if not k or k in seen: continue
                    seen.add(k); N.append(dict(id=k, kind=c.norm_kind(n.get('kind')), label=str(n.get('label') or '')[:2000] or '(blank)', details=str(n.get('details') or '')[:4000]))
                if N:
                    x.q("""insert into flow_nodes(page_id,node_key,kind,label,details,provenance) select $1, x.id, x.kind, x.label, x.details, $3
                         from jsonb_to_recordset($2::jsonb) as x(id text, kind text, label text, details text) on conflict do nothing""", [pid, json.dumps(N), 'e4b' if key == 'e4b' else 'ft'])
                E = [dict(f=str(e.get('from'))[:16], t=str(e.get('to'))[:16], c=str(e.get('condition') or '')[:500]) for e in (js.get('edges') or [])[:300] if isinstance(e, dict)]
                if E:
                    x.q("""insert into flow_edges(page_id,from_node,to_node,condition_label,provenance)
                         select $1, a.id, b.id, x.c, $3 from jsonb_to_recordset($2::jsonb) as x(f text, t text, c text)
                         join flow_nodes a on a.page_id=$1 and a.node_key=x.f join flow_nodes b on b.page_id=$1 and b.node_key=x.t""", [pid, json.dumps(E), 'e4b' if key == 'e4b' else 'ft'])
            done.add('%s#%s' % (s['pathway_id'], s['page']))
            if attempt == 1 and ok: prog['valid_first'] += 1
            if attempt == 2:
                if ok: prog['valid_after_retry'] += 1
                else: prog['invalid_final'] += 1
            if ok and ptype == 'not_flowchart': prog['not_flowchart'] += 1
        part_n[0] += 1
        for src, L in lines.items():
            x.put(OUTP + '%s/modal/%s-%05d.jsonl' % (M, x.cid, part_n[0]), ('\n'.join(L) + '\n').encode(), 'application/x-ndjson')
    def render_stream(pages_todo):
        bykey = collections.OrderedDict()
        for s in pages_todo: bykey.setdefault(s['key'], []).append(s)
        for k, pages in bykey.items():
            try:
                pdf = x.s3.get_object(Bucket=BUCKET, Key=PREFIX + k)['Body'].read()
                doc = pymupdf.open(stream=pdf, filetype='pdf')
                for s in pages:
                    pg = doc[s['page'] - 1]; z = 2400 / max(pg.rect.width, pg.rect.height)
                    pix = pg.get_pixmap(matrix=pymupdf.Matrix(z, z), alpha=False)
                    im = Image.frombytes('RGB', (pix.width, pix.height), pix.samples)
                    imgs, spec = make_images_safe(c, im, s['dense'])
                    yield dict(s=s, imgs=imgs, spec=spec, retry_img=imgs[0], nimg=len(imgs))
                doc.close()
            except Exception as e:
                x.log(M, 'RENDER ERR', k, str(e)[:200]); prog['errors'] += 1
    status = 'running'; skipped_calls = 0
    for p in (1, 2):
        if status != 'running': break
        retryq = []; buf = []
        stream = render_stream(todo) if p == 1 else iter(())
        exhausted = False
        while not exhausted or buf or retryq:
            if x.stopped(): status = 'stopped'; break
            if time.time() - t0 > CHUNK_S: status = 'chunk_end'; break
            STATE['owner_' + M] = dict(cid=x.cid, t=time.time())
            while len(buf) < BATCH and not exhausted:
                try: buf.append(next(stream))
                except StopIteration: exhausted = True
            items, buf = buf[:BATCH], buf[BATCH:]
            if items:
                res = run_batch(items)
                if res is None: skipped_calls += 1
                else:
                    recs = []
                    for it, o, secs in res:
                        if c.parse(o.get('text') or '') is None:
                            it['first_text'] = (o.get('text') or '')[:20000]; retryq.append(it); prog['retried'] += 1
                        else: recs.append((it, o, secs, 1, None))
                    if recs: store(recs)
            if retryq and (len(retryq) >= BATCH or (exhausted and not buf)):
                rb, retryq = retryq[:BATCH], retryq[BATCH:]
                res = run_batch(rb, retry=True)
                if res is None: skipped_calls += 1
                else: store([(it, o, secs, 2, it.get('first_text')) for it, o, secs in res])
            save(status)
            if check_budget(x, M, prog): status = 'budget_stop'; save(status); break
        if p == 1 and status == 'running':
            # second pass only for pages whose calls failed
            done2 = done
            todo = [s for s in x.sel if '%s#%s' % (s['pathway_id'], s['page']) not in done2]
            if not todo or skipped_calls == 0: break
    left = [s for s in x.sel if '%s#%s' % (s['pathway_id'], s['page']) not in done]
    if status == 'running':
        status = 'finished' if not left else 'incomplete'
        if status == 'incomplete':
            prog['incomplete_passes'] = prog.get('incomplete_passes', 0) + 1
            if prog['incomplete_passes'] <= 3: status = 'chunk_end'
    if status == 'finished': prog['finished'] = ist()
    save(status)
    x.log(M, 'exit status', status, 'done', len(done), 'of', len(x.sel))
    if status == 'chunk_end':
        STATE['owner_' + M] = dict(cid='', t=0)
        worker.spawn(key, gen + 1)
    return status

def make_images_safe(c, im, dense): return c.make_images(im, dense)

# ------------------------------------------------------------------ merger
@app.function(secrets=[SEC], timeout=4 * 3600, cpu=1, memory=4096, retries=modal.Retries(max_retries=5, initial_delay=30.0))
def merger(gen: int = 0):
    import sys
    x = Ctx(); c = x.c
    sys.path.insert(0, '/root/cp')
    from merge_lib import clean, merge
    waited = 0
    while not claim('merge', x.cid):
        if waited >= 900: print('another merger holds the lease; exiting', flush=True); return 'lease'
        time.sleep(60); waited += 60
    t0 = time.time(); RA, RB = 6, 5
    SRC = {(s['pathway_id'], s['page']): s for s in x.sel}
    st = load_prog(x, 'merge', {})
    part_n = [int(time.time())]
    def keys(run): return {(r['pathway_id'], r['page_no']): r['id'] for r in x.rows("select id, pathway_id, page_no from pages where run_id=$1", [run])}
    def ext(ids):
        out = {}
        for i in range(0, len(ids), 40):
            for r in x.rows("select id, extracted from pages where id = any($1)", [ids[i:i + 40]]):
                j = r['extracted']; out[r['id']] = json.loads(j) if isinstance(j, str) else j
        return out
    def merge_page(k, ida, idb, jA, jB, lines):
        okA = bool(jA and clean(jA)[0]); okB = bool(jB and clean(jB)[0])
        nodes, edges = merge(jA if okA else None, jB if okB else None, pref='B', rule='union')
        ft_nf = (not okB) and bool(jB) and jB.get('page_type') == 'not_flowchart'
        base = 'ft' if okB else (None if ft_nf else ('e4b' if okA else None))
        for n in nodes:
            n['in_default'] = base is not None and n['provenance'] in ('both', base); n['kind'] = c.norm_kind(n['kind'])
            if ft_nf: n['agreement'] = 'ft_not_flowchart'
        for e in edges:
            e['in_default'] = base is not None and e['provenance'] in ('both', base)
            if ft_nf: e['agreement'] = 'ft_not_flowchart'
        ptype = ((jB if okB else jA) or {}).get('page_type') or (jB or {}).get('page_type') or (jA or {}).get('page_type')
        if ft_nf: ptype = 'not_flowchart'
        doc = dict(page_type=ptype, base=base, ft_not_flowchart=ft_nf, e4b_only_graph_kept=bool(ft_nf and nodes), nodes=nodes, edges=edges, src_pages={'e4b': ida, 'ft': idb})
        r = x.rows("insert into pages(pathway_id,page_no,page_type,run_id,extracted,parse_ok) values($1,$2,$3,$4,$5::jsonb,$6) on conflict (run_id,pathway_id,page_no) do nothing returning id",
                   [k[0], k[1], ptype, RM, json.dumps(doc), base is not None])
        if not r: return
        pid = r[0]['id']; s = SRC.get(k)
        if s is None: return
        lines[s['source']].append(json.dumps(dict(run_id=RM, source=s['source'], pathway_id=k[0], r2_key=s['key'], page_no=k[1], **doc)))
        if nodes:
            NN = [dict(id=n['id'], kind=n['kind'], label=(n['label'] or '(blank)')[:2000], details=(n['details'] or '')[:4000], prov=n['provenance'], agr=n['agreement'], d=n['in_default'], src=n['src']) for n in nodes]
            x.q("""insert into flow_nodes(page_id,node_key,kind,label,details,provenance,agreement,in_default,src)
                 select $1, x.id, x.kind, x.label, x.details, x.prov, x.agr, x.d, x.src from jsonb_to_recordset($2::jsonb)
                 as x(id text, kind text, label text, details text, prov text, agr text, d boolean, src jsonb) on conflict do nothing""", [pid, json.dumps(NN)])
        if edges:
            EE = [dict(f=e['from'], t=e['to'], c=e['condition'] or '', prov=e['provenance'], agr=e['agreement'], d=e['in_default'], alt=e['alt_conditions']) for e in edges]
            x.q("""insert into flow_edges(page_id,from_node,to_node,condition_label,provenance,agreement,in_default,alt_conditions)
                 select $1, a.id, b.id, x.c, x.prov, x.agr, x.d, x.alt from jsonb_to_recordset($2::jsonb) as x(f text, t text, c text, prov text, agr text, d boolean, alt jsonb)
                 join flow_nodes a on a.page_id=$1 and a.node_key=x.f join flow_nodes b on b.page_id=$1 and b.node_key=x.t""", [pid, json.dumps(EE)])
    x.log('merge', 'modal merger start gen', gen)
    status = 'running'
    while True:
        STATE['owner_merge'] = dict(cid=x.cid, t=time.time())
        try:
            A = keys(RA); B = keys(RB); M = keys(RM)
            ready = [k for k in A if k in B and k not in M and k in SRC]
            n_new = 0
            if ready:
                E = ext([A[k] for k in ready] + [B[k] for k in ready])
                lines = collections.defaultdict(list)
                for k in ready:
                    try: merge_page(k, A[k], B[k], E.get(A[k]), E.get(B[k]), lines); n_new += 1
                    except Exception as e: x.log('merge', 'MERGE ERR', k, str(e)[:300])
                part_n[0] += 1
                for src, L in lines.items():
                    x.put(OUTP + 'merged/modal/%s-%06d.jsonl' % (src, part_n[0]), ('\n'.join(L) + '\n').encode(), 'application/x-ndjson')
                x.log('merge', 'merged', n_new, 'ready was', len(ready))
            # stats + combined progress
            ms = {r['b'] or 'null': int(r['n']) for r in x.rows("select coalesce(extracted->>'base','null') b, count(*) n from pages where run_id=7 group by 1")}
            ftnf = int(x.rows("select count(*) n from pages where run_id=7 and extracted->>'ft_not_flowchart'='true'")[0]['n'])
            dc = x.done_counts()
            P = {m: load_prog(x, m, {}) for m in ('e4b', 'ft-26b-r7')}
            h = budget(x, P)
            etas = [p.get('eta') for p in P.values() if p.get('eta') and p.get('status') != 'finished']
            out = dict(updated=ist(), driver='modal', total_pages=len(x.sel), neon_counts=dc,
                       merged=dict(merged=dc.get(7, 0), by_base=ms, ft_not_flowchart=ftnf),
                       models={m: {k: p.get(k) for k in ('done', 'valid_first', 'retried', 'valid_after_retry', 'invalid_final', 'not_flowchart', 'errors', 'rate_pages_per_h',
                                   'eta', 'gpu_s', 'gpu_s_per_page', 'status', 'updated', 'modal_batches', 'modal_starts')} for m, p in P.items()},
                       projected_gpu_h_both=round(h, 1), projected_usd_both=round(h * USD_PER_A100_H),
                       used_gpu_h=round(sum(p.get('gpu_s', 0) for p in P.values()) / 3600, 2),
                       stop=x.stopped(), stop_reason=STATE.get('stop_reason'))
            workers_done = all(dc.get(r, 0) >= len(x.sel) or P[m].get('status') in ('finished', 'incomplete') for m, r in (('e4b', 6), ('ft-26b-r7', 5)))
            if workers_done and not ready: status = 'finished'; out['merge_status'] = 'finished'
            x.put(PROGP + 'progress.json', json.dumps(out, indent=1).encode())
            if status == 'finished': x.log('merge', 'both models finished; merge complete', dc); break
        except Exception as e:
            x.log('merge', 'LOOP ERR', str(e)[:300])
        if x.stopped(): status = 'stopped'; x.log('merge', 'STOP flag set; merger exiting'); break
        if time.time() - t0 > CHUNK_S: status = 'chunk_end'; break
        time.sleep(120 if ready else 240)
    if status == 'chunk_end':
        STATE['owner_merge'] = dict(cid='', t=0)
        merger.spawn(gen + 1)
    return status

@app.function(secrets=[SEC], timeout=600)
def launch(force: bool = False):
    if STATE.get('stop') and not force: return 'STOP flag is set; clear it first'
    ids = {}
    for key in ('e4b', 'ft/26b-r7'):
        ids[key] = worker.spawn(key).object_id
    ids['merge'] = merger.spawn().object_id
    STATE['launch'] = dict(t=time.time(), at=ist(), ids=ids)
    return ids

@app.function(secrets=[SEC], timeout=600)
def status():
    x = Ctx()
    out = dict(neon=x.done_counts(), stop=STATE.get('stop', False), stop_reason=STATE.get('stop_reason'), launch=STATE.get('launch'),
               owners={n: STATE.get('owner_' + n) for n in ('e4b', 'ft-26b-r7', 'merge')})
    b = x.get(PROGP + 'progress.json'); out['progress'] = json.loads(b) if b else None
    return out

@app.function(timeout=120)
def set_stop(value: bool = True, reason: str = 'manual'):
    STATE['stop'] = value; STATE['stop_reason'] = reason if value else None
    return dict(stop=value)

@app.local_entrypoint()
def main(action: str = 'status'):
    if action == 'launch': print(launch.remote())
    elif action == 'stop': print(set_stop.remote(True))
    elif action == 'resume': print(set_stop.remote(False)); print(launch.remote(True))
    else: print(json.dumps(status.remote(), indent=1, default=str))
