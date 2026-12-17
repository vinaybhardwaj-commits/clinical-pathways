"""Phase 2B: full concept binding over kg units (public guideline text only).

Pipeline per shard (500 work items): Haiku mention extraction -> local terminology index candidates -> Haiku pick.
Guardrails:
  * Only clinical flow nodes (kg.units.node_class = 'clinical'); a unit that Haiku marks administrative or
    generic_structural gets no binding.
  * Each mention carries origin: label | details (flow nodes), scenario (ACR), procedure (ACR), text (Even).
  * Status: accepted only for exact, abbreviation-exact and equivalent curated-alias picks; all fuzzy picks
    (fts, fts_or, sub_exact, alias_approx) get needs_review.
Resumable: each finished shard is written to full_binding/shard_NNNN.json; finished shards are skipped.
Budget: the run stops when projected spend exceeds BUDGET_STOP_USD.

Usage:
  python ontology/full_binding.py export              # write full_binding/work.jsonl from Neon
  python ontology/full_binding.py run [--worker k --nworkers n] [--limit-shards m]
  python ontology/full_binding.py ledger
"""
import hashlib, json, os, re, sys, time, threading, multiprocessing as mp, concurrent.futures as cf
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
WORK = os.path.join(HERE, 'full_binding')
os.makedirs(WORK, exist_ok=True)
MODEL = 'global.anthropic.claude-haiku-4-5-20251001-v1:0'
PRICE_IN, PRICE_OUT = 1.0 / 1e6, 5.0 / 1e6        # USD per token, Claude Haiku 4.5
BUDGET_STOP_USD = 130.0
SHARD = 500
THREADS = int(os.environ.get('FB_THREADS', '16'))
ACCEPT_HOW = {'exact', 'abbr_exact', 'alias_exact'}
TYPE_MAP = {'symptom': 'finding', 'drug_class': 'drug', 'regimen': 'drug', 'action': 'procedure'}

PROMPT = """You extract clinical concepts from units of clinical guidelines (NCCN, ICMR, WHO, ESC, SIGN, NICE, ACR, Even).
Each item has unit_type:
- flow_node: a flowchart box. Extract mentions from the label. Extract mentions from details too, and mark them origin "details". Mentions from the label get origin "label".
- acr_scenario: an ACR imaging clinical scenario. Extract the conditions, findings, populations and prior tests. origin "scenario".
- acr_procedure: one imaging procedure name. Return exactly one mention: the whole procedure, query in plain terminology words (e.g. 'MRI head without and with IV contrast' -> 'magnetic resonance imaging of head with contrast'). origin "procedure".
- even_criterion: an Even hospital standard (indication, outcome tool, quality metric, admission or discharge criterion). Extract clinical mentions only. origin "text".
Rules:
- A mention is a condition/diagnosis, symptom/sign, test, lab, imaging study, procedure, drug, drug class, regimen, or clinical action (surgery, surveillance, referral).
- Split coordinated mentions into separate mentions: 'CT/MRI' -> CT, MRI; 'diarrhoea/dysentery' -> two.
- mention: the text as it appears. query: a normalized search term. Expand abbreviations with the hints. Use the plain clinical name a terminology would use, singular, no doses, routes, frequencies, durations, thresholds, stages, or qualifiers such as 'consider' or 'preferred' unless the qualifier changes the disease.
- Never invent a concept that is not in the text. Leave page codes (e.g. EMZLG-6, BINV-1) and references out.
- type: condition | symptom | lab | imaging | test | procedure | drug | drug_class | regimen | action | anatomy | other.
- role: subject | target | qualifier | contraindication | negated.  assertion: present | negated | conditional | historical | suspected | risk_of | planned.
- node_class (flow_node only): clinical | generic_structural (e.g. 'Yes', 'Progression', 'Treat', 'High-risk') | administrative (references, footnotes, navigation, headers, staging-only strings).
- At most 12 mentions per item; prefer the label mentions.
Return JSON only: {"items":[{"key":str,"node_class":str,"mentions":[{"mention":str,"query":str,"type":str,"role":str,"assertion":str,"origin":str}]}]}

Items:
"""

PICK = """You link clinical mentions from guideline units to standard terminology concepts.
Each mention has the unit text, the mention, its query, its type, and a numbered candidate list (SNOMED CT, RxNorm, LOINC, ICD-10-CM).
Pick the ONE candidate that means the same thing as the mention: a synonym or the same concept at the same specificity.
Do not pick a narrower concept (e.g. 'amoebic dysentery' for 'dysentery'), a broader or different concept
(e.g. 'non-small cell lung cancer' for 'small cell lung cancer'), a laterality variant, an organism, a product or a qualifier.
Drug: prefer RxNorm ingredient; drug class: prefer the SNOMED substance class. Lab: LOINC or SNOMED procedure.
Disease or symptom: prefer SNOMED CT disorder or finding, else ICD-10-CM. Procedure or imaging: SNOMED CT procedure.
If no candidate is correct, answer 0.
Return JSON only: {"answers":[{"id":int,"pick":int,"confidence":number}]}"""

# ----------------------------------------------------------------------------- export
def export():
    from db import rows
    out = []
    for r in rows("""select u.unit_id, u.uid, sp.source_code src, u.text, left(coalesce(u.details, ''), 400) details, u.kind, left(pw.title, 120) title
                     from kg.units u join kg.source_precedence sp using (source_id) join pathways pw on pw.id = u.pathway_id
                     where u.unit_type = 'flow_node' and u.node_class = 'clinical' order by u.unit_id"""):
        out.append({'key': 'U%s' % r['unit_id'], 'unit_type': 'flow_node', 'unit_ids': [int(r['unit_id'])], 'uids': [r['uid']], 'src': r['src'],
                    'label': r['text'][:600], 'details': r['details'], 'kind': r['kind'], 'title': r['title']})
    for r in rows("""select unit_id, uid, text, attrs->>'topic' title from kg.units where unit_type = 'acr_scenario' order by unit_id"""):
        out.append({'key': 'U%s' % r['unit_id'], 'unit_type': 'acr_scenario', 'unit_ids': [int(r['unit_id'])], 'uids': [r['uid']], 'src': 'ACR',
                    'label': r['text'][:800], 'details': '', 'kind': 'scenario', 'title': (r['title'] or '')[:120]})
    procs = {}
    for r in rows("""select unit_id, uid, text from kg.units where unit_type = 'acr_procedure_rating' order by unit_id"""):
        t = r['text'].strip()
        procs.setdefault(t, {'ids': [], 'uids': []}); procs[t]['ids'].append(int(r['unit_id'])); procs[t]['uids'].append(r['uid'])
    for t in sorted(procs):
        out.append({'key': 'P' + hashlib.md5(t.encode()).hexdigest()[:12], 'unit_type': 'acr_procedure', 'unit_ids': procs[t]['ids'],
                    'uids': procs[t]['uids'], 'src': 'ACR', 'label': t, 'details': '', 'kind': 'imaging_procedure', 'title': ''})
    for r in rows("""select u.unit_id, u.uid, u.text, u.kind, left(pw.title, 120) title from kg.units u join pathways pw on pw.id = u.pathway_id
                     where u.unit_type = 'even_criterion' order by u.unit_id"""):
        out.append({'key': 'U%s' % r['unit_id'], 'unit_type': 'even_criterion', 'unit_ids': [int(r['unit_id'])], 'uids': [r['uid']], 'src': 'EVEN',
                    'label': r['text'][:1500], 'details': '', 'kind': r['kind'], 'title': r['title']})
    with open(os.path.join(WORK, 'work.jsonl'), 'w') as f:
        for o in out:
            f.write(json.dumps(o, ensure_ascii=False) + '\n')
    import collections
    print('work items', len(out), collections.Counter(o['unit_type'] for o in out))

def load_work():
    return [json.loads(l) for l in open(os.path.join(WORK, 'work.jsonl'))]

# ----------------------------------------------------------------------------- bedrock
_auth = None; _lock = threading.Lock()
def auth():
    global _auth
    with _lock:
        if _auth is None:
            sys.path.insert(0, '/home/box/shared/cdmss-cohort-runner')
            from bedrock_auth import BedrockAuth
            _auth = BedrockAuth('/home/box/shared/bedrock/sa-key.json', '588427270277', 'arn:aws:iam::782595373278:role/GCPBedrockRole')
        return _auth

def converse(text, max_tokens):
    usage = {'in': 0, 'out': 0, 'calls': 0, 'errors': 0}
    last = ''
    for a in range(7):
        try:
            r = auth().client().converse(modelId=MODEL, messages=[{'role': 'user', 'content': [{'text': text}]}],
                                         inferenceConfig={'maxTokens': max_tokens, 'temperature': 0})
            u = r.get('usage', {}); usage['in'] += u.get('inputTokens', 0); usage['out'] += u.get('outputTokens', 0); usage['calls'] += 1
            txt = ''.join(c.get('text', '') for c in r['output']['message']['content']).strip()
            i, j = txt.find('{'), txt.rfind('}')
            return json.loads(txt[i:j + 1]), usage
        except Exception as e:
            last = str(e)[:200]; usage['errors'] += 1
            time.sleep(min(60, 4 * (a + 1)) if 'Throttl' in last or 'Too many' in last else 2 * (a + 1))
    return {'_error': last}, usage

# ----------------------------------------------------------------------------- candidates (process pool)
_IX = None
def _init():
    global _IX
    from terminology import Index
    _IX = Index()

def _pool(args):
    q, mention, typ = args
    a, exp = _IX.candidates(q, typ, 12)
    b, _ = _IX.candidates(mention, typ, 4) if mention and mention.lower() != q.lower() else ([], None)
    seen, out = set(), []
    for c in a + b:
        k = (c['system'], c['code'])
        if k not in seen:
            seen.add(k); out.append({x: c[x] for x in ('system', 'code', 'pt', 'tag', 'matched', 'how')})
    return out[:14], exp

def hints(ix_abbr, text):
    out = {}
    for tok in set(re.findall(r'[A-Za-z][A-Za-z0-9\-+]{1,9}', text)):
        k = tok.lower()
        if k in ix_abbr and (tok.isupper() or any(c.isupper() for c in tok[1:])) and not re.fullmatch(r'[A-Z]+-\d+', tok):
            out[tok] = ix_abbr[k]
    return dict(list(out.items())[:15])

def norm_s(t):
    return re.sub(r'[^a-z0-9]+', ' ', (t or '').lower()).strip()

def fix_origin(item, m):
    ut = item['unit_type']
    if ut != 'flow_node':
        return {'acr_scenario': 'scenario', 'acr_procedure': 'procedure', 'even_criterion': 'text'}[ut]
    mt = norm_s(m.get('mention'))[:24]
    in_label = bool(mt) and mt in norm_s(item['label'])
    in_details = bool(mt) and mt in norm_s(item['details'])
    o = m.get('origin')
    if in_label:
        return 'label'
    if in_details:
        return 'details'
    return 'details' if o == 'details' else 'label'

# ----------------------------------------------------------------------------- shard
def process_shard(si, items, ppool, abbr):
    t0 = time.time()
    usage = {'in': 0, 'out': 0, 'calls': 0, 'errors': 0}
    def add(u):
        for k in usage: usage[k] += u.get(k, 0)
    size = {'flow_node': 10, 'acr_scenario': 10, 'acr_procedure': 25, 'even_criterion': 4}
    batches, cur = [], []
    for it in items:
        if cur and (cur[0]['unit_type'] != it['unit_type'] or len(cur) >= size[it['unit_type']]):
            batches.append(cur); cur = []
        cur.append(it)
    if cur: batches.append(cur)
    def ext(b):
        payload = [{'key': it['key'], 'unit_type': it['unit_type'], 'label': it['label'], 'details': it['details'],
                    'guideline': it['title'], 'abbreviation_hints': hints(abbr, it['label'] + ' ' + it['details'])} for it in b]
        r, u = converse(PROMPT + json.dumps(payload, ensure_ascii=False), 8000)
        if '_error' in r and len(b) > 1:          # split a failed batch once
            h = len(b) // 2
            r1, u1 = ext(b[:h]); r2, u2 = ext(b[h:])
            for k in u: u[k] += u1[k] + u2[k]
            return {'items': r1.get('items', []) + r2.get('items', [])}, u
        return r, u
    by = {it['key']: it for it in items}
    res_items = {}
    with cf.ThreadPoolExecutor(THREADS) as ex:
        for r, u in ex.map(ext, batches):
            add(u)
            for x in r.get('items', []) or []:
                if isinstance(x, dict) and x.get('key') in by:
                    res_items[x['key']] = x
    t1 = time.time()
    jobs = []
    gated = 0
    for it in items:
        x = res_items.get(it['key'])
        it['extracted'] = x is not None
        it['node_class_llm'] = (x or {}).get('node_class')
        it['mentions'] = []
        if x is None:
            continue
        if it['unit_type'] == 'flow_node' and it['node_class_llm'] in ('administrative', 'generic_structural'):
            gated += 1; it['gated'] = True
            continue
        for m in (x.get('mentions') or [])[:12]:
            if not isinstance(m, dict) or not (m.get('query') or m.get('mention')):
                continue
            mm = {'mention': (m.get('mention') or m.get('query'))[:300], 'query': (m.get('query') or m.get('mention'))[:300],
                  'type': m.get('type'), 'role': m.get('role'), 'assertion': m.get('assertion'), 'origin': fix_origin(it, m)}
            mm['job'] = len(jobs); it['mentions'].append(mm)
            jobs.append((it, mm))
    args = [(mm['query'], mm['mention'], TYPE_MAP.get(mm['type'] or '', mm['type'])) for _, mm in jobs]
    pools = ppool.map(_pool, args, chunksize=16)
    for (it, mm), (cands, exp) in zip(jobs, pools):
        mm['cands'] = cands; mm['expanded'] = exp
    t2 = time.time()
    pj = [(it, mm) for it, mm in jobs if mm['cands']]
    def ask(batch):
        lines = []
        for jid, (it, mm) in batch:
            c = '\n'.join(f"  {i + 1}. [{x['system']} {x['code']}] {x['pt']}" + (f" ({x['tag']})" if x['tag'] else '') +
                          (f" | matched: {x['matched']}" if x['matched'] and x['matched'].lower() != x['pt'].lower() else '')
                          for i, x in enumerate(mm['cands']))
            lines.append(f"Mention id {jid}:\nUnit: {it['label'][:300]}\nMention: {mm['mention']} | query: {mm['query']} | type: {mm['type']}\nCandidates:\n{c}")
        r, u = converse(PICK + '\n\n' + '\n\n'.join(lines), 2500)
        return r.get('answers', []) if isinstance(r, dict) else [], u
    numbered = list(enumerate(pj))
    with cf.ThreadPoolExecutor(THREADS) as ex:
        for ans, u in ex.map(ask, [numbered[i:i + 10] for i in range(0, len(numbered), 10)]):
            add(u)
            for a in ans or []:
                try:
                    jid = int(a['id']); p = int(a.get('pick') or 0)
                except Exception:
                    continue
                if 0 <= jid < len(pj):
                    it, mm = pj[jid]
                    mm['pick'] = p; mm['confidence'] = a.get('confidence')
                    if 1 <= p <= len(mm['cands']):
                        ch = mm['cands'][p - 1]
                        mm['chosen'] = ch
                        mm['status'] = 'accepted' if ch['how'] in ACCEPT_HOW else 'needs_review'
    for it, mm in jobs:                         # keep only the top 5 candidates on disk
        mm['cands'] = mm['cands'][:5]
    out = {'shard': si, 'n_items': len(items), 'extracted': sum(1 for it in items if it['extracted']), 'gated': gated,
           'mentions': len(jobs), 'picked': sum(1 for _, mm in jobs if mm.get('chosen')),
           'usage': usage, 'usd': round(usage['in'] * PRICE_IN + usage['out'] * PRICE_OUT, 4),
           'secs': {'extract': round(t1 - t0, 1), 'pool': round(t2 - t1, 1), 'pick': round(time.time() - t2, 1)},
           'finished_at': time.strftime('%Y-%m-%d %H:%M:%S %Z'), 'items': items}
    tmp = os.path.join(WORK, 'shard_%04d.json.tmp' % si)
    json.dump(out, open(tmp, 'w'), ensure_ascii=False)
    os.replace(tmp, os.path.join(WORK, 'shard_%04d.json' % si))
    return out

def ledger(n_shards=None):
    import glob
    tot = {'in': 0, 'out': 0, 'calls': 0, 'errors': 0}; items = 0; ment = 0; picked = 0; gated = 0; extracted = 0; shards = 0
    for fn in sorted(glob.glob(os.path.join(WORK, 'shard_*.json'))):
        d = json.load(open(fn))
        shards += 1; items += d['n_items']; ment += d['mentions']; picked += d['picked']; gated += d['gated']; extracted += d['extracted']
        for k in tot: tot[k] += d['usage'][k]
    usd = tot['in'] * PRICE_IN + tot['out'] * PRICE_OUT
    total_items = sum(1 for _ in open(os.path.join(WORK, 'work.jsonl')))
    proj = usd / items * total_items if items else 0
    L = {'shards_done': shards, 'items_done': items, 'items_total': total_items, 'extracted': extracted, 'gated': gated, 'mentions': ment,
         'picked': picked, 'tokens_in': tot['in'], 'tokens_out': tot['out'], 'calls': tot['calls'], 'errors': tot['errors'],
         'usd_spent': round(usd, 3), 'usd_projected': round(proj, 2), 'updated': time.strftime('%Y-%m-%d %H:%M:%S %Z')}
    json.dump(L, open(os.path.join(WORK, 'ledger.json'), 'w'), indent=1)
    return L

def run(worker=0, nworkers=1, limit=None):
    work = load_work()
    shards = [work[i:i + SHARD] for i in range(0, len(work), SHARD)]
    from terminology import Index
    ix = Index(); abbr = {k: v['expansion'] for k, v in ix.abbr.items()}
    ppool = mp.Pool(int(os.environ.get('FB_PROCS', '3')), initializer=_init)
    done = 0
    for si, items in enumerate(shards):
        if si % nworkers != worker:
            continue
        if os.path.exists(os.path.join(WORK, 'shard_%04d.json' % si)):
            continue
        if os.path.exists(os.path.join(WORK, 'STOP')):
            print('STOP file found'); break
        L = ledger()
        if L['usd_projected'] > BUDGET_STOP_USD:
            open(os.path.join(WORK, 'STOP'), 'w').write('projected spend %.2f > %.2f\n' % (L['usd_projected'], BUDGET_STOP_USD))
            print('BUDGET STOP', L); break
        d = process_shard(si, items, ppool, abbr)
        L = ledger()
        print(f"[w{worker}] shard {si}/{len(shards) - 1} items {d['n_items']} extracted {d['extracted']} gated {d['gated']} mentions {d['mentions']} "
              f"picked {d['picked']} usd {d['usd']} secs {d['secs']} | total usd {L['usd_spent']} projected {L['usd_projected']} errors {L['errors']}", flush=True)
        done += 1
        if limit and done >= limit:
            break
    ppool.close()
    print('worker', worker, 'finished', ledger(), flush=True)

def repair():
    """Re-run items whose extraction failed in any main shard. Output: shard_9NNN.json (loaded like any shard)."""
    import glob
    todo = []
    done_keys = set()
    for fn in sorted(glob.glob(os.path.join(WORK, 'shard_9*.json'))):
        for it in json.load(open(fn))['items']:
            if it.get('extracted'):
                done_keys.add(it['key'])
    for fn in sorted(glob.glob(os.path.join(WORK, 'shard_0*.json'))):
        for it in json.load(open(fn))['items']:
            if not it.get('extracted') and it['key'] not in done_keys:
                todo.append({k: it[k] for k in ('key', 'unit_type', 'unit_ids', 'uids', 'src', 'label', 'details', 'kind', 'title')})
    print('repair items', len(todo), flush=True)
    if not todo:
        return
    from terminology import Index
    ix = Index(); abbr = {k: v['expansion'] for k, v in ix.abbr.items()}
    ppool = mp.Pool(3, initializer=_init)
    n0 = len(glob.glob(os.path.join(WORK, 'shard_9*.json')))
    d = process_shard(9000 + n0, todo, ppool, abbr)
    ppool.close()
    print('repair shard', 9000 + n0, 'extracted', d['extracted'], 'of', d['n_items'], 'mentions', d['mentions'], 'usd', d['usd'], ledger(), flush=True)

if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'export':
        export()
    elif cmd == 'repair':
        repair()
    elif cmd == 'ledger':
        print(json.dumps(ledger(), indent=1))
    elif cmd == 'run':
        a = sys.argv
        w = int(a[a.index('--worker') + 1]) if '--worker' in a else 0
        n = int(a[a.index('--nworkers') + 1]) if '--nworkers' in a else 1
        lim = int(a[a.index('--limit-shards') + 1]) if '--limit-shards' in a else None
        run(w, n, lim)
