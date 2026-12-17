# usage: worker.py <e4b|ft/26b-r7>   resumable; skips pages already in DB or done file
import sys, os, json, time, threading, queue, subprocess, tempfile, traceback, collections, warnings
warnings.filterwarnings('ignore')
sys.path.insert(0, '/workspace/clinical-pathways/full')
from common import *
from db import q, rows
import pymupdf, modal
KEY = sys.argv[1]; MDIR = KEY.replace('/', '-')
LOG = open('%s/log_%s.txt' % (F, MDIR), 'a', buffering=1)
def log(*a): LOG.write(now() + ' ' + ' '.join(str(x) for x in a) + '\n')
# ---- run row (persisted for resume)
RUNS = F + '/runs.json'
lock = threading.Lock()
import fcntl
def get_run():
    lf = open(F + '/runs.lock', 'w'); fcntl.flock(lf, fcntl.LOCK_EX)
    runs = json.load(open(RUNS)) if os.path.exists(RUNS) else {}
    if KEY not in runs:
        settings = dict(cls='ReaderA100', key=KEY, temperature=0.0, loop_guard=True, guided_json=True, schema_caps='60 nodes, 300-char details',
                        full_max_side=1536, tiles='dense pages: full + 2-3 bands, 6% overlap', retry='invalid -> once, full page only, max_tokens 2500',
                        batch='auto 32/48', selection='selected_full.json')
        runs[KEY] = rows("insert into extraction_runs(model_key,prompt_version,settings,notes) values($1,$2,$3::jsonb,'full run 2026-12-16') returning id",
                         [KEY, PROMPT_V, json.dumps(settings)])[0]['id']
        json.dump(runs, open(RUNS, 'w'))
    fcntl.flock(lf, fcntl.LOCK_UN); lf.close()
    return runs[KEY]
RUN = get_run()
SEL = json.load(open(F + '/selected_full.json'))
DONE_F = '%s/done_%s.txt' % (F, MDIR)
done = set(l.strip() for l in open(DONE_F)) if os.path.exists(DONE_F) else set()
for r in rows("select pathway_id, page_no from pages where run_id=$1", [RUN]): done.add('%s#%s' % (r['pathway_id'], r['page_no']))
todo = [s for s in SEL if '%s#%s' % (s['pathway_id'], s['page']) not in done]
PROG_F = '%s/progress_%s.json' % (F, MDIR)
prog = json.load(open(PROG_F)) if os.path.exists(PROG_F) else dict(model=KEY, run_id=RUN, total=len(SEL), done=0, valid_first=0, retried=0, valid_after_retry=0,
        invalid_final=0, not_flowchart=0, errors=0, gpu_s=0.0, calls=0, pages_called=0, started=now(), batch=None, batch_trials={})
prog['done'] = len(done); prog['total'] = len(SEL); prog['restarts'] = prog.get('restarts', -1) + 1
log('start run', RUN, 'total', len(SEL), 'done', len(done), 'todo', len(todo))
os.makedirs('%s/out/%s' % (F, MDIR), exist_ok=True); os.makedirs('%s/tmp/%s' % (F, MDIR), exist_ok=True)
t_start = time.time(); recent = collections.deque(maxlen=2000)
def save_prog():
    with lock:
        prog['done'] = len(done); prog['updated'] = now()
        n = prog['pages_called'] or 1
        gps = prog['gpu_s'] / n
        left = len(SEL) - len(done)
        prog['gpu_s_per_page'] = round(gps, 2)
        prog['projected_gpu_h_this_model'] = round(gps * len(SEL) / 3600, 1)
        if len(recent) >= 2:
            dt = recent[-1][0] - recent[0][0]; dn = recent[-1][1] - recent[0][1]
            rate = dn / dt if dt > 0 else 0
            prog['rate_pages_per_h'] = round(rate * 3600)
            prog['eta'] = time.strftime('%Y-%m-%d %H:%M IST', time.localtime(time.time() + left / rate)) if rate > 0 else None
        tmp = PROG_F + '.tmp'; json.dump(prog, open(tmp, 'w'), indent=1); os.replace(tmp, PROG_F)
# ---- renderer thread
Q = queue.Queue(maxsize=110)
def renderer():
    bykey = collections.OrderedDict()
    for s in todo: bykey.setdefault(s['key'], []).append(s)
    for key, pages in bykey.items():
        if os.path.exists(F + '/STOP'): break
        td = tempfile.mkdtemp(dir='%s/tmp/%s' % (F, MDIR)); pdf = td + '/a.pdf'
        try:
            subprocess.run(['rclone', '--config', RC, 'copyto', 'box:tailnet-box/projects/clinical-pathways/' + key, pdf], check=True, timeout=900, capture_output=True)
            doc = pymupdf.open(pdf)
            for s in pages:
                pg = doc[s['page'] - 1]; z = 2400 / max(pg.rect.width, pg.rect.height)
                pix = pg.get_pixmap(matrix=pymupdf.Matrix(z, z), alpha=False)
                im = Image.frombytes('RGB', (pix.width, pix.height), pix.samples)
                imgs, spec = make_images(im, s['dense'])
                Q.put(dict(s=s, imgs=imgs, spec=spec, retry_img=imgs[0]))
            doc.close()
        except Exception as e:
            log('RENDER ERR', key, str(e)[:200])
            with lock: prog['errors'] += 1
        finally:
            subprocess.run(['rm', '-rf', td])
    Q.put(None)
# ---- writer thread
WQ = queue.Queue()
flock_ = threading.Lock(); sync_lock = threading.Lock()
def lite(it): return dict(s=it['s'], spec=it['spec'], nimg=len(it['imgs']))
def writer():
    last_sync = time.time()
    while True:
        it = WQ.get()
        if it is None: break
        try:
            store(*it)
        except Exception as e:
            log('WRITE ERR', it[0]['s']['key'], it[0]['s']['page'], str(e)[:300])
            with lock: prog['errors'] += 1
        if time.time() - last_sync > 600 and sync_lock.acquire(blocking=False):
            try: sync(); last_sync = time.time(); save_prog()
            finally: sync_lock.release()
    WQ.put(None)
def sync():
    subprocess.run(['rclone', '--config', RC, 'copy', '%s/out/%s' % (F, MDIR), '%s/%s/' % (R2, MDIR)], capture_output=True, timeout=1800)
def store(item, res, secs, attempt, first_text):
    s = item['s']; text = res.get('text') or ''
    js = parse(text); ok = js is not None
    rec = dict(run_id=RUN, model=KEY, prompt_version=PROMPT_V, source=s['source'], pathway_id=s['pathway_id'], r2_key=s['key'], page_no=s['page'],
               attempt=attempt, n_images=(1 if attempt == 2 else item['nimg']), crop_spec=(None if attempt == 2 else item['spec']), seconds=round(secs, 2),
               in_tok=res.get('in_tok'), out_tok=res.get('out_tok'), finish=res.get('finish'), parse_ok=ok, output=text,
               first_attempt_output=first_text)
    with flock_:
        with open('%s/out/%s/%s.jsonl' % (F, MDIR, s['source']), 'a') as f: f.write(json.dumps(rec) + '\n')
    ptype = (js or {}).get('page_type')
    pid = rows("""insert into pages(pathway_id,page_no,page_type,run_id,extracted,raw_text,parse_ok,n_images,crop_spec,seconds,in_tok,out_tok,finish)
        values($1,$2,$3,$4,$5::jsonb,$6,$7,$8,$9::jsonb,$10,$11,$12,$13) on conflict (run_id,pathway_id,page_no) do nothing returning id""",
        [s['pathway_id'], s['page'], ptype, RUN, json.dumps(js) if ok else None, None if ok else text[:200000], ok, rec['n_images'],
         json.dumps(rec['crop_spec']), round(secs, 2), res.get('in_tok'), res.get('out_tok'), res.get('finish')])
    if pid and ok:
        pid = pid[0]['id']; seen = set(); N = []
        for n in (js.get('nodes') or [])[:200]:
            if not isinstance(n, dict): continue
            k = str(n.get('id', '')).strip()[:16]
            if not k or k in seen: continue
            seen.add(k); N.append(dict(id=k, kind=norm_kind(n.get('kind')), label=str(n.get('label') or '')[:2000] or '(blank)', details=str(n.get('details') or '')[:4000]))
        if N:
            q("""insert into flow_nodes(page_id,node_key,kind,label,details,provenance) select $1, x.id, x.kind, x.label, x.details, $3
                 from jsonb_to_recordset($2::jsonb) as x(id text, kind text, label text, details text) on conflict do nothing""", [pid, json.dumps(N), 'e4b' if KEY == 'e4b' else 'ft'])
        E = [dict(f=str(e.get('from'))[:16], t=str(e.get('to'))[:16], c=str(e.get('condition') or '')[:500]) for e in (js.get('edges') or [])[:300] if isinstance(e, dict)]
        if E:
            q("""insert into flow_edges(page_id,from_node,to_node,condition_label,provenance)
                 select $1, a.id, b.id, x.c, $3 from jsonb_to_recordset($2::jsonb) as x(f text, t text, c text)
                 join flow_nodes a on a.page_id=$1 and a.node_key=x.f join flow_nodes b on b.page_id=$1 and b.node_key=x.t""", [pid, json.dumps(E), 'e4b' if KEY == 'e4b' else 'ft'])
    with lock:
        k = '%s#%s' % (s['pathway_id'], s['page'])
        if k not in done:
            done.add(k); open(DONE_F, 'a').write(k + '\n')
        if attempt == 1 and ok: prog['valid_first'] += 1
        if attempt == 2:
            if ok: prog['valid_after_retry'] += 1
            else: prog['invalid_final'] += 1
        if ok and ptype == 'not_flowchart': prog['not_flowchart'] += 1
        recent.append((time.time(), len(done)))
# ---- inference
R = modal.Cls.from_name('mrd-medgemma', 'ReaderA100')(key=KEY)
def call(items, max_tokens, retry):
    payload = []
    for i, it in enumerate(items):
        imgs = [it['retry_img']] if retry else it['imgs']
        payload.append(dict(id=str(i), system=SYSTEM, user=user_prompt(len(imgs) - 1), prompt=user_prompt(len(imgs) - 1), jpegs=imgs))
    t = time.time()
    res = R.run_batch.remote(items=payload, max_tokens=max_tokens, temperature=0.0, loop_guard=True, guided_json=SCHEMA)
    wall = time.time() - t
    by = {o['id']: o for o in res['results']}
    out = [by.get(str(i), {'text': '', 'out_tok': 0}) for i in range(len(items))]
    with lock:
        prog['gpu_s'] += wall; prog['calls'] += 1; prog['pages_called'] += len(items)
    return out, wall, res.get('wall_s')
def run_batch(items, retry=False):
    mt = 2500 if retry else 4000
    try:
        out, wall, sw = call(items, mt, retry)
    except Exception as e:
        log('CALL ERR n=%d retry=%s' % (len(items), retry), type(e).__name__, str(e)[:300])
        with lock: prog['errors'] += 1
        if len(items) > 8:
            h = len(items) // 2
            return run_batch(items[:h], retry) + run_batch(items[h:], retry)
        time.sleep(30)
        try: out, wall, sw = call(items, mt, retry)
        except Exception as e2:
            log('CALL ERR again, skipping %d pages (will retry on restart)' % len(items), str(e2)[:200]); return []
    tot = sum((o.get('out_tok') or 1) for o in out) or 1
    log('batch n=%d retry=%s wall=%.1fs server=%s max_out=%s' % (len(items), retry, wall, sw, max((o.get('out_tok') or 0) for o in out)))
    return [(it, o, wall * (o.get('out_tok') or 1) / tot) for it, o in zip(items, out)]
threading.Thread(target=renderer, daemon=True).start()
WTS = [threading.Thread(target=writer) for _ in range(5)]
for wt in WTS: wt.start()
B = prog.get('batch') or 32
trial_plan = [] if prog.get('batch') else [32, 32, 48, 48]
retryq = []; ended = False; nb = 0
def budget_check():
    n = prog['pages_called']
    if n >= 600:
        other = F + '/progress_%s.json' % ('ft-26b-r7' if KEY == 'e4b' else 'e4b')
        tot_h = prog['gpu_s'] / n * len(SEL) / 3600
        if os.path.exists(other):
            o = json.load(open(other))
            if o.get('pages_called', 0) >= 300: tot_h += o['gpu_s'] / o['pages_called'] * len(SEL) / 3600
            else: tot_h *= 2.5
        else: tot_h *= 2.5
        prog['projected_total_gpu_h_both'] = round(tot_h, 1); prog['projected_total_usd_both'] = round(tot_h * USD_PER_A100_H)
        if tot_h > 40 or tot_h * USD_PER_A100_H > 110:
            log('BUDGET STOP: projected %.1f A100-h' % tot_h); open(F + '/STOP', 'w').write('budget projection %.1f h\n' % tot_h); return True
    return False
while not ended or retryq:
    if os.path.exists(F + '/STOP'): log('STOP file present, exiting'); break
    bs = trial_plan[nb] if nb < len(trial_plan) else B
    items = []
    while len(items) < bs and not ended:
        it = Q.get()
        if it is None: ended = True; break
        items.append(it)
    if items:
        t0 = time.time(); results = run_batch(items); dt = time.time() - t0
        nb += 1
        if nb <= len(trial_plan):
            prog['batch_trials'].setdefault(str(bs), []).append(round(dt / len(items), 2))
            if nb == len(trial_plan):
                best = min(prog['batch_trials'], key=lambda k: sum(prog['batch_trials'][k]) / len(prog['batch_trials'][k]))
                B = int(best); prog['batch'] = B; log('batch trials', prog['batch_trials'], '-> using', B)
        for it, o, secs in results:
            if parse(o.get('text') or '') is None:
                it['first_text'] = (o.get('text') or '')[:20000]; retryq.append(it)
                with lock: prog['retried'] += 1
            else:
                WQ.put((lite(it), o, secs, 1, None))
    if retryq and (len(retryq) >= (B or 32) or ended):
        batch, retryq = retryq[:B or 32], retryq[B or 32:]
        for it, o, secs in run_batch(batch, retry=True):
            WQ.put((lite(it), o, secs, 2, it.get('first_text')))
    save_prog()
    if budget_check(): break
WQ.put(None)
for wt in WTS: wt.join()
sync(); save_prog()
prog['finished'] = now() if not os.path.exists(F + '/STOP') else None
save_prog(); log('exit; done', len(done), 'of', len(SEL))
