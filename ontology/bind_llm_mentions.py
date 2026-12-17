"""Bind LLM-extracted mentions to SNOMED / RxNorm / LOINC / ICD-10-CM using open endpoints."""
import json, re, sys, time, difflib, concurrent.futures as cf
import term_clients as T
from label_class import norm
TAG = sys.argv[1] if len(sys.argv) > 1 else 'haiku'

US = [(r'ae', 'e'), (r'oe', 'e')]
def us_spell(s):
    s = re.sub(r'(?i)haem', 'hem', s); s = re.sub(r'(?i)oed', 'ed', s); s = re.sub(r'(?i)paed', 'ped', s)
    s = re.sub(r'(?i)anaem', 'anem', s); s = re.sub(r'(?i)ischaem', 'ischem', s); s = re.sub(r'(?i)tumour', 'tumor', s)
    s = re.sub(r'(?i)oesophag', 'esophag', s); s = re.sub(r'(?i)diarrhoea', 'diarrhea', s)
    return s

def strip_tag(t):
    return re.sub(r'\s*\([a-z\- /]+\)\s*$', '', t or '')

def sim(a, b):
    a, b = norm(us_spell(a)), norm(us_spell(b))
    if not a or not b: return 0.0
    if a == b: return 1.0
    r = difflib.SequenceMatcher(None, a, b).ratio()
    ta, tb = set(a.split()), set(b.split())
    j = len(ta & tb) / len(ta | tb)
    return max(r, j)

def variants(q):
    qs = [q]
    u = us_spell(q)
    if u != q: qs.append(u)
    # de-hyphenate snakebite -> snake bite
    if '-' in q: qs.append(q.replace('-', ' '))
    return list(dict.fromkeys(qs))

TYPE_SYS = {
 'drug': ['RxNorm', 'SNOMED'], 'drug_class': ['RxNorm', 'SNOMED'], 'regimen': ['RxNorm', 'SNOMED'],
 'test': ['LOINC', 'SNOMED'], 'condition': ['SNOMED', 'ICD10'], 'symptom': ['SNOMED', 'ICD10'],
 'procedure': ['SNOMED'], 'action': ['SNOMED'], 'anatomy': ['SNOMED'], 'other': ['SNOMED', 'LOINC', 'RxNorm', 'ICD10']}

def bind(m):
    typ = m.get('type') or 'other'
    q0 = (m.get('query') or m.get('mention') or '').strip()
    cands = []
    for q in variants(q0):
        for c in T.ols_snomed(q, 25): cands.append(dict(c, q=q))
        if typ in ('drug', 'drug_class', 'regimen', 'other'):
            for c in T.rxnorm_exact(q): cands.append(dict(c, q=q))
            if len(q.split()) <= 5:
                for c in T.rxnorm_approx(q, 3): cands.append(dict(c, q=q))
        if typ in ('test', 'procedure', 'other', 'action'):
            for c in T.loinc(q, 10): cands.append(dict(c, q=q))
        if typ in ('condition', 'symptom', 'other'):
            for c in T.nlm_conditions(q, 6): cands.append(dict(c, q=q))
            for c in T.icd10cm(q, 6): cands.append(dict(c, q=q))
    scored = []
    detail_budget = 6
    for c in cands:
        s = sim(c['q'], strip_tag(c['term']))
        for syn in c.get('synonyms') or []:
            s = max(s, 0.98 * sim(c['q'], strip_tag(syn)))
        c = dict(c, sim=s)
        scored.append(c)
    scored.sort(key=lambda c: -c['sim'])
    # check SNOMED synonyms for top candidates that are not exact
    for c in scored[:10]:
        if c['system'] == 'SNOMED' and c['sim'] < 0.999 and detail_budget > 0:
            det = T.ols_snomed_detail(c['code']); detail_budget -= 1
            for syn in det.get('synonyms', []):
                c['sim'] = max(c['sim'], 0.98 * sim(c['q'], strip_tag(syn)))
            lab = det.get('label') or ''
            tg = re.search(r'\(([a-z\- /]+)\)\s*$', lab)
            if tg: c['semantic_tag'] = tg.group(1)
    pref = TYPE_SYS.get(typ, TYPE_SYS['other'])
    for c in scored:
        c['sim'] = round(c['sim'], 3)
        c['pref_rank'] = pref.index(c['system']) if c['system'] in pref else 9
    scored.sort(key=lambda c: (-(c['sim'] >= 0.97), c['pref_rank'] if c['sim'] >= 0.97 else 0, -c['sim'], c['pref_rank']))
    seen, ded = set(), []
    for c in scored:
        k = (c['system'], c['code'])
        if k in seen: continue
        seen.add(k); ded.append(c)
    best = ded[0] if ded else None
    status = 'none'
    if best:
        if best['sim'] >= 0.97: status = 'exact'
        elif best['sim'] >= 0.80: status = 'close'
    # collect exact/close hits per system for multi-system binding
    per_sys = {}
    for c in ded:
        if c['sim'] >= 0.80 and c['system'] not in per_sys:
            per_sys[c['system']] = c
    return dict(m, query_used=q0, status=status, best=best if status != 'none' else None, per_system=per_sys, top=ded[:5])

if __name__ == '__main__':
    L = json.load(open(f'pilot_llm_mentions_{TAG}.json'))
    S = {n['pilot_idx']: n for n in json.load(open('pilot_sample_100.json'))}
    jobs = []
    for it in L['items']:
        for m in it.get('mentions', []):
            jobs.append((it['idx'], m))
    t0 = time.time()
    with cf.ThreadPoolExecutor(8) as ex:
        res = list(ex.map(lambda j: (j[0], bind(j[1])), jobs))
    by = {}
    for idx, r in res: by.setdefault(idx, []).append(r)
    out = []
    for it in L['items']:
        n = S[it['idx']]
        out.append({'pilot_idx': it['idx'], 'node_id': n['id'], 'source': n['source'], 'kind': n['kind'], 'label': n['label'],
                    'details': n['details'], 'llm_node_class': it.get('node_class'), 'thresholds': it.get('thresholds'),
                    'mentions': by.get(it['idx'], [])})
    json.dump(out, open(f'pilot_bindings_llm_{TAG}.json', 'w'), indent=1)
    print('mentions', len(jobs), 'secs', round(time.time()-t0, 1))
    import collections
    print(collections.Counter(r['status'] for _, r in res))
    for h, v in T.STATS.items():
        v = sorted(v); print(h, 'uncached calls', len(v), 'median s', round(v[len(v)//2], 3))
