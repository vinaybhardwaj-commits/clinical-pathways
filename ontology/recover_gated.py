"""Phase 2B cleanup B: audit and recover flow nodes gated by the Phase 2B non-clinical gate.

1. Deterministic pre-triage drops boxes with no possible clinical content (empty/yes-no/page codes/navigation).
2. Haiku triage (recall oriented, 40 boxes per call): clinical vs administrative vs generic_structural, with a reason.
3. Recovered clinical boxes run through the Phase 2B binding pipeline (full_binding.process_shard) with the gate off.
4. 'load' writes them to Neon kg under a new binding run (tag phase2b-recovery-v1), idempotently.
Usage: python ontology/recover_gated.py triage | bind | load | verify
"""
import collections, glob, json, os, re, sys, time, concurrent.futures as cf, multiprocessing as mp
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
WORK = os.path.join(HERE, 'gated_recovery'); os.makedirs(WORK, exist_ok=True)
TAG = 'phase2b-recovery-v1'
BUDGET_STOP_USD = 22.0   # cleanup A+B stop-guard is $25; A spent ~$0.5

NAV = re.compile(r'^(see|refer to|go to|continue|return to|back to|page|table|figure|fig\.?|footnote|end|start|stop|next|yes|no|or|and|none|other|n/?a|total|score|note|notes|key|legend)\b', re.I)
CODE = re.compile(r'^[A-Z]{2,8}-?[A-Z]?-?\d+[A-Z]?$')

def gated_items():
    out = []; seen = set()
    for fn in sorted(glob.glob(os.path.join(HERE, 'full_binding', 'shard_*.json'))):
        for it in json.load(open(fn))['items']:
            if it.get('gated') and it['key'] not in seen:
                seen.add(it['key'])
                out.append({k: it[k] for k in ('key', 'unit_type', 'unit_ids', 'uids', 'src', 'label', 'details', 'kind', 'title')} | {'node_class_llm': it['node_class_llm']})
    return out

def pre(it):
    lab = (it['label'] or '').strip(); det = (it['details'] or '').strip()
    both = (lab + ' ' + (det if det != lab else '')).strip()
    if not re.search(r'[A-Za-z]{3,}', both): return 'no_text'
    if CODE.match(lab) and len(det) < 4: return 'page_code'
    if len(both) <= 20 and NAV.match(lab) and len(det) < 4: return 'navigation_short'
    if re.fullmatch(r'(yes|no|y|n|positive|negative|present|absent|normal|abnormal)\??', lab.lower()) and len(det) < 4: return 'yes_no'
    return None

TRIAGE = """You audit flowchart boxes from clinical guidelines (NCCN, ICMR, WHO, ESC, SIGN, NICE) that an earlier pass marked non-clinical.
Decide each box again, reading BOTH the label and the details.
- clinical: the label or details name at least one specific clinical concept that a terminology could code: a disease, symptom/sign, finding, test, lab, imaging, procedure, drug or drug class, regimen, device, or a specific clinical population (e.g. pregnancy, neonate). Decision boxes count if they name such a concept ("Fever > 38 C?", "Creatinine elevated?", "Prior thrombosis?"). Staging/risk boxes count when the details define them with clinical findings.
- generic_structural: only generic flow words with no codable concept ("Yes", "Progression", "Treat", "High risk", "Response", "Follow-up", "Re-evaluate", "Positive", "T1-2, N0" with nothing else).
- administrative: titles, authors, organisations, page references, navigation, footnotes, document headers, version notes.
Return JSON only: {"items":[{"key":str,"class":"clinical"|"generic_structural"|"administrative","concepts":[str]}]}  (concepts: up to 3 example concepts you found, empty if none)"""

def triage():
    from full_binding import converse, PRICE_IN, PRICE_OUT
    items = gated_items(); print('gated items', len(items), flush=True)
    res = {}
    prev = os.path.join(WORK, 'triage.json')
    if os.path.exists(prev):     # resume: keep earlier verdicts
        for it in json.load(open(prev))['items']:
            if it['triage']['how'] != 'llm_missing': res[it['key']] = it['triage']
    todo = []
    for it in items:
        if it['key'] in res: continue
        p = pre(it)
        if p: res[it['key']] = {'class': 'administrative' if p in ('page_code', 'navigation_short') else 'generic_structural', 'how': 'rule:' + p, 'concepts': []}
        else: todo.append(it)
    print('rule-dropped', len(res), 'to llm', len(todo), flush=True)
    usage = {'in': 0, 'out': 0, 'calls': 0, 'errors': 0}
    def ask(b):
        payload = [{'key': it['key'], 'label': it['label'][:300], 'details': (it['details'] if it['details'] != it['label'] else '')[:400], 'guideline': (it['title'] or '')[:80]} for it in b]
        return b, converse(TRIAGE + '\n\nBoxes:\n' + json.dumps(payload, ensure_ascii=False), 4000)
    with cf.ThreadPoolExecutor(16) as ex:
        for b, (r, u) in ex.map(ask, [todo[i:i + 40] for i in range(0, len(todo), 40)]):
            for k in usage: usage[k] += u[k]
            for x in (r.get('items') or []) if isinstance(r, dict) else []:
                if isinstance(x, dict) and x.get('key'):
                    res[x['key']] = {'class': x.get('class'), 'how': 'llm', 'concepts': (x.get('concepts') or [])[:3]}
    miss = [it['key'] for it in items if it['key'] not in res]
    for k in miss: res[k] = {'class': 'unknown', 'how': 'llm_missing', 'concepts': []}
    if os.path.exists(prev):
        P = json.load(open(prev))
        for k in usage: usage[k] += P['usage'][k]
    usd = usage['in'] * PRICE_IN + usage['out'] * PRICE_OUT
    out = {'usage': usage, 'usd': round(usd, 4), 'n': len(items), 'class': dict(collections.Counter(v['class'] for v in res.values())),
           'how': dict(collections.Counter(v['how'].split(':')[0] for v in res.values())), 'by_src_clinical': dict(collections.Counter(it['src'] for it in items if res[it['key']]['class'] == 'clinical')),
           'items': [it | {'triage': res[it['key']]} for it in items]}
    json.dump(out, open(os.path.join(WORK, 'triage.json'), 'w'), ensure_ascii=False)
    print(json.dumps({k: v for k, v in out.items() if k != 'items'}, indent=1))

def bind():
    import full_binding as fb
    from terminology import Index
    T = json.load(open(os.path.join(WORK, 'triage.json')))
    rec = [{k: it[k] for k in ('key', 'unit_type', 'unit_ids', 'uids', 'src', 'label', 'details', 'kind', 'title')} for it in T['items'] if it['triage']['class'] == 'clinical']
    print('recovered clinical boxes', len(rec), flush=True)
    fb.WORK = WORK
    fb.PROMPT = fb.PROMPT.replace('- node_class (flow_node only):', '- These boxes were audited and confirmed clinical: always set node_class "clinical" and extract every codable concept from label and details.\n- node_class (flow_node only):')
    ix = Index(); abbr = {k: v['expansion'] for k, v in ix.abbr.items()}
    ppool = mp.Pool(3, initializer=fb._init)
    spent = T['usd'] + json.load(open(os.path.join(HERE, 'acr_procedure_map_v1.json')))['meta']['usd']
    for si, i in enumerate(range(0, len(rec), 500)):
        fn = os.path.join(WORK, 'shard_%04d.json' % si)
        if os.path.exists(fn):
            spent += json.load(open(fn))['usd']; continue
        if spent > BUDGET_STOP_USD:
            print('budget stop', spent); break
        d = fb.process_shard(si, rec[i:i + 500], ppool, abbr)
        spent += d['usd']
        print('shard', si, 'items', d['n_items'], 'extracted', d['extracted'], 'gated', d['gated'], 'mentions', d['mentions'], 'picked', d['picked'], 'usd', d['usd'], 'cum', round(spent, 3), flush=True)
    ppool.close()

def load():
    from db import q, rows
    from load_bindings import chunked, ASSERT
    import sqlite3
    T = json.load(open(os.path.join(WORK, 'triage.json')))
    shards = [json.load(open(fn)) for fn in sorted(glob.glob(os.path.join(WORK, 'shard_*.json')))]
    usd = T['usd'] + sum(d['usd'] for d in shards)
    rid = rows("select run_id from kg.binding_runs where params->>'tag' = $1", [TAG])
    rid = rid[0]['run_id'] if rid else rows("""insert into kg.binding_runs (source_run_id, mention_model, linker, terminology, params, notes)
        values (7, 'bedrock:global.anthropic.claude-haiku-4-5-20251001-v1:0', 'local terminology.db candidates + Haiku pick', $1::jsonb, $2::jsonb,
                'Phase 2B cleanup B: recovered flow nodes that the non-clinical gate over-filtered') returning run_id""",
        [json.dumps(json.load(open(os.path.join(HERE, 'terminology_index_stats.json')))),
         json.dumps({'tag': TAG, 'script': 'ontology/recover_gated.py', 'triage': {k: T[k] for k in ('n', 'class', 'how')}})])[0]['run_id']
    ment, mc, concepts = [], [], set()
    units = 0
    for d in shards:
        for it in d['items']:
            if not it.get('mentions'): continue
            units += 1
            for unit_id, uid in zip(it['unit_ids'], it['uids']):
                for mi, m in enumerate(it['mentions']):
                    key = f"r{rid}:{uid}:{m['origin']}:{mi}"
                    a = (m.get('assertion') or 'present').lower()
                    ment.append({'k': key, 'u': unit_id, 'o': m['origin'], 't': m['mention'], 'qt': m['query'], 'ty': m.get('type'), 'ro': m.get('role'), 'a': a if a in ASSERT else 'present'})
                    ch = m.get('chosen')
                    if ch:
                        concepts.add((ch['system'], ch['code']))
                        try: conf = float(m.get('confidence')) if m.get('confidence') is not None else None
                        except Exception: conf = None
                        mc.append({'k': key, 's': ch['system'], 'c': ch['code'], 'h': ch['how'], 'lc': conf, 'st': m['status']})
    con = sqlite3.connect(os.path.join(HERE, 'terminology.db'))
    crow = []
    for (s, c) in concepts:
        x = con.execute('select pt, fsn, tag, tty, active from concepts where system = ? and code = ?', (s, c)).fetchone()
        crow.append({'s': s, 'c': c, 'pt': x[0], 'f': x[1], 'tag': x[2], 'tty': x[3], 'a': bool(x[4])})
    for ch in chunked(crow):
        q("""insert into kg.concepts (system, code, preferred_term, fsn, semantic_tag, tty, active)
             select s, c, pt, f, tag, tty, a from jsonb_to_recordset($1::jsonb) r(s text, c text, pt text, f text, tag text, tty text, a boolean)
             on conflict (system, code) do nothing""", [json.dumps(ch)])
    syn = []
    for (s, c) in concepts:
        for term, nrm, kind in con.execute('select t.term, t.norm, t.kind from terms t join concepts k on k.cid = t.cid where k.system = ? and k.code = ?', (s, c)):
            syn.append({'s': s, 'c': c, 't': term, 'n': nrm, 'k': kind})
    for ch in chunked(syn, 3000):
        q("""insert into kg.concept_synonyms (concept_id, synonym, synonym_norm, kind)
             select k.concept_id, r.t, r.n, r.k from jsonb_to_recordset($1::jsonb) r(s text, c text, t text, n text, k text)
             join kg.concepts k on k.system = r.s and k.code = r.c on conflict do nothing""", [json.dumps(ch)])
    for ch in chunked(ment):
        q("""insert into kg.mentions (run_id, unit_id, origin, mention_text, query_text, mention_type, role, assertion, extractor, mention_key)
             select $2, u, o, t, qt, ty, ro, a, 'haiku-4.5 recover_gated.py', k from jsonb_to_recordset($1::jsonb) r(k text, u bigint, o text, t text, qt text, ty text, ro text, a text)
             on conflict (mention_key) do nothing""", [json.dumps(ch), rid])
    for ch in chunked(mc):
        q("""insert into kg.mention_concepts (mention_id, concept_id, rank, match_method, llm_confidence, status, is_primary)
             select m.mention_id, k.concept_id, 1, r.h, r.lc, r.st, true from jsonb_to_recordset($1::jsonb) r(k text, s text, c text, h text, lc numeric, st text)
             join kg.mentions m on m.mention_key = r.k join kg.concepts k on k.system = r.s and k.code = r.c
             on conflict (mention_id, concept_id) do nothing""", [json.dumps(ch)])
    q("""update kg.binding_runs set ended_at = now(), cost_usd = $2, params = params || jsonb_build_object('units_with_mentions', $3::int, 'mentions', $4::int, 'bindings', $5::int) where run_id = $1""",
      [rid, round(usd, 4), units, len(ment), len(mc)])
    exp = {'run_id': rid, 'mentions': len(ment), 'bindings': len(mc), 'accepted': sum(1 for x in mc if x['st'] == 'accepted'), 'concepts_new_or_existing': len(concepts), 'units_with_mentions': units, 'usd': round(usd, 4)}
    got = rows("""select count(distinct m.mention_id) mentions, count(mc.mention_id) bindings, count(*) filter (where mc.status = 'accepted') accepted, count(distinct m.unit_id) units
                  from kg.mentions m left join kg.mention_concepts mc using (mention_id) where m.run_id = $1""", [rid])[0]
    exp['neon'] = {k: int(v) for k, v in got.items()}
    json.dump(exp, open(os.path.join(WORK, 'load_result.json'), 'w'), indent=1)
    print(json.dumps(exp, indent=1))

if __name__ == '__main__':
    {'triage': triage, 'bind': bind, 'load': load}[sys.argv[1]]()
