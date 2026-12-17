"""Phase 2B cleanup A: curated ACR procedure map (ontology/acr_procedure_map_v1.json).

Steps:
  1. Parse each of the 1,071 distinct ACR procedure strings into a LOINC/RSNA Radiology Playbook style name
     (modality, body region, contrast phase) and look it up among LOINC radiology concepts in terminology.db.
     A candidate whose token set equals the generated name with the same contrast phase is a deterministic exact map.
  2. Everything else goes to a small Haiku pick over LOINC radiology + SNOMED CT candidates. The model labels each pick
     exact or close. A pick is accepted only if the model says exact AND the contrast phase agrees; close picks stay needs_review.
  3. 'apply' updates Neon kg idempotently: the map concept becomes the primary binding of each ACR rating mention.

Usage: python ontology/acr_map.py build | apply | verify
"""
import collections, json, os, re, sqlite3, sys, time, concurrent.futures as cf
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
from termnorm import norm
OUT = os.path.join(HERE, 'acr_procedure_map_v1.json')
WORK = os.path.join(HERE, 'acr_map'); os.makedirs(WORK, exist_ok=True)
BUDGET_STOP_USD = 25.0
TAG = 'acr-procedure-map-v1'

RAD_PREFIX = ('ct ', 'cta ', 'mr ', 'mra ', 'us ', 'us doppler', 'xr ', 'rf ', 'mg ', 'nm ', 'pt ', 'pet ', 'dxa ', 'spect', 'ir ', 'xa ', 'rfl ')
MOD = [  # (regex on ACR text start, playbook tokens)
    (r'^fdg[- ]pet/ct', 'pet ct fdg'), (r'^fdg[- ]pet/mri', 'pet mr fdg'), (r'^pet/ct', 'pet ct'), (r'^pet/mri', 'pet mr'),
    (r'^cta\b', 'cta'), (r'^ctv\b', 'cta veins'), (r'^ct\b', 'ct'), (r'^mra\b', 'mra'), (r'^mrv\b', 'mra veins'),
    (r'^mr spectroscopy\b', 'mr spectroscopy'), (r'^ctu\b', 'ct kidney and ureter and urinary bladder'), (r'^mri\b', 'mr'), (r'^mr\b', 'mr'), (r'^us duplex doppler\b', 'us doppler'), (r'^us echocardiography\b', 'us heart'),
    (r'^us\b', 'us'), (r'^radiography\b', 'xr'), (r'^fluoroscopy\b', 'rf'), (r'^mammography\b', 'mg breast'),
    (r'^digital breast tomosynthesis\b', 'mg breast tomosynthesis'), (r'^bone scan\b', 'nm bone'), (r'^dxa\b', 'dxa'),
    (r'^arteriography\b', 'xa arteriography')]
CONTRAST = [(r'without and with iv contrast', 'wo and w contrast iv', 'wow'), (r'with iv contrast', 'w contrast iv', 'w'),
            (r'without iv contrast', 'wo contrast', 'wo')]
REGION = {'head': ['head', 'brain'], 'chest abdomen pelvis': ['chest and abdomen and pelvis'], 'chest abdomen and pelvis': ['chest and abdomen and pelvis'],
          'lumbar spine': ['lumbar spine', 'spine lumbar'], 'cervical spine': ['cervical spine', 'spine cervical'],
          'thoracic spine': ['thoracic spine', 'spine thoracic'], 'thyroid': ['thyroid gland'], 'heart function and morphology': ['heart'],
          'coronary arteries': ['coronary arteries'], 'pulmonary arteries': ['pulmonary arteries'],
          'area of interest': ['unspecified body region'], 'lower extremity area of interest': ['lower extremity'],
          'lower extremity area of interest (not pelvis or hip)': ['lower extremity'], 'upper extremity area of interest': ['upper extremity'],
          'spine area of interest': ['spine'], 'orbits': ['orbit'], '': ['']}

def acr_contrast(t):
    t = t.lower()
    for pat, _, k in CONTRAST:
        if pat in t:
            return k
    if 'without and with' in t: return 'wow'
    if 'with contrast' in t or 'w contrast' in t: return 'w'
    if 'without contrast' in t: return 'wo'
    return None

def cand_contrast(pt):
    p = ' ' + pt.lower() + ' '
    if 'wo and w ' in p or 'without and with' in p: return 'wow'
    if ' w contrast' in p or 'with contrast' in p or 'with intravenous contrast' in p: return 'w'
    if ' wo contrast' in p or 'without contrast' in p: return 'wo'
    return None

def playbook_names(label):
    t = label.strip().lower()
    mod = None
    for pat, tok in MOD:
        m = re.match(pat, t)
        if m:
            mod = tok; rest = t[m.end():].strip(); break
    if not mod:
        return []
    con = ''
    for pat, tok, _ in CONTRAST:
        if pat in rest:
            con = tok; rest = rest.replace(pat, ' ').strip(); break
    rest = re.sub(r'\s+', ' ', rest)
    regs = REGION.get(rest, [rest])
    names = []
    for rg in regs:
        if mod.startswith('mra') or mod.startswith('cta'):
            extra = ' veins' if mod.endswith('veins') else ''
            base = mod.split()[0]
            names.append(f"{base} {rg}{extra or ' vessels'} {con}".strip())
        else:
            names.append(f"{mod} {rg} {con}".strip())
            if mod in ('xr', 'nm bone', 'rf') and not con:
                names.append(f"{mod} {rg} views".strip())
    return names

def toks(s):
    return set(norm(s).replace('+', ' ').split())

class Rad:
    def __init__(self):
        self.con = sqlite3.connect(os.path.join(HERE, 'terminology.db'))
        self.loinc = []
        for code, pt in self.con.execute("select code, pt from concepts where system = 'LOINC' and active = 1"):
            n = norm(pt).replace('+', ' ').replace('.', ' ')
            if n.startswith(RAD_PREFIX) or ' views' in n:
                self.loinc.append((code, pt, set(n.split())))
        self.inv = collections.defaultdict(list)
        for i, (_, _, ts) in enumerate(self.loinc):
            for w in ts: self.inv[w].append(i)
    def search(self, names, k=12):
        sc = collections.Counter()
        qs = [set(norm(n).split()) for n in names]
        allq = set().union(*qs) if qs else set()
        for w in allq:
            for i in self.inv.get(w, ()):
                sc[i] += 1
        res = []
        for i, _ in sc.most_common(400):
            code, pt, ts = self.loinc[i]
            best = max(len(ts & q) / len(ts | q) for q in qs)
            res.append((best, code, pt, ts))
        res.sort(key=lambda x: (-x[0], len(x[2])))
        return res[:k]

PICK = """You map ACR Appropriateness Criteria procedure names to standard terminology codes (LOINC/RSNA Radiology Playbook and SNOMED CT).
For each procedure you get a numbered candidate list. Pick the ONE candidate that names the same procedure.
equivalence:
- "exact": same modality, same body region or vessels, same contrast phase (with / without / without and with IV contrast), same technique. Playbook abbreviations: WO = without, W = with, US.doppler = duplex Doppler, CTA/MRA vessels = angiography, MRA veins = MR venography, XR = radiography, RF = fluoroscopy, MG = mammography, NM = nuclear medicine, PT = PET.
  For a procedure that names no contrast, a candidate without a contrast phase is exact. ACR qualifiers such as "area of interest" may be ignored when the region is otherwise the same.
- "close": the right procedure family but the candidate is broader or narrower in one attribute (contrast unspecified, region broader, laterality, missing tracer).
If no candidate is the same procedure or a close one, pick 0. For treatments (surgery, embolization, drug therapy, observation) pick the SNOMED CT procedure/regime only if it means the same thing.
Return JSON only: {"answers":[{"id":int,"pick":int,"equivalence":"exact"|"close"|"none"}]}"""

def build():
    from terminology import Index
    from full_binding import converse, PRICE_IN, PRICE_OUT
    acr = json.load(open('/tmp/acr.json')) if os.path.exists('/tmp/acr.json') else None
    if acr is None:
        import glob
        acr = [it for fn in sorted(glob.glob(os.path.join(HERE, 'full_binding', 'shard_*.json'))) for it in json.load(open(fn))['items'] if it['unit_type'] == 'acr_procedure']
    rad = Rad(); ix = Index()
    print('loinc radiology concepts', len(rad.loinc), flush=True)
    recs = []
    for it in acr:
        lab = it['label']; names = playbook_names(lab); ac = acr_contrast(lab)
        m0 = it['mentions'][0] if it['mentions'] else {}
        old = m0.get('chosen')
        rec = {'acr_procedure': lab, 'n_ratings': len(it['unit_ids']), 'n_mentions': len(it['mentions']), 'playbook_names': names,
               'contrast': ac, 'phase2b': {'query': m0.get('query'), 'system': (old or {}).get('system'), 'code': (old or {}).get('code'),
                                           'pt': (old or {}).get('pt'), 'how': (old or {}).get('how'), 'status': m0.get('status')}}
        lc = rad.search(names or [lab], 12)
        det = [x for x in lc if names and any(x[3] == set(norm(n).split()) for n in names) and cand_contrast(x[2]) == ac]
        if len(det) == 1:
            rec.update({'system': 'LOINC', 'code': det[0][1], 'pt': det[0][2], 'method': 'acr_map_v1:det', 'equivalence': 'exact', 'status': 'accepted'})
        cands = [{'system': 'LOINC', 'code': c, 'pt': p} for _, c, p, _ in lc]
        seen = {(x['system'], x['code']) for x in cands}
        for qtxt in [m0.get('query'), lab]:
            if not qtxt: continue
            cs, _ = ix.candidates(qtxt, 'procedure', 8)
            for c in cs:
                if (c['system'], c['code']) not in seen and c['system'] in ('SNOMED', 'LOINC'):
                    seen.add((c['system'], c['code'])); cands.append({'system': c['system'], 'code': c['code'], 'pt': c['pt'], 'how': c['how']})
        rec['cands'] = cands[:20]
        recs.append(rec)
    todo = [r for r in recs if 'status' not in r]
    print('deterministic', len(recs) - len(todo), 'llm', len(todo), flush=True)
    usage = {'in': 0, 'out': 0, 'calls': 0, 'errors': 0}
    def ask(batch):
        lines = []
        for jid, r in batch:
            c = '\n'.join(f"  {i + 1}. [{x['system']} {x['code']}] {x['pt']}" for i, x in enumerate(r['cands']))
            lines.append(f"Procedure id {jid}: {r['acr_procedure']}\nCandidates:\n{c}")
        return converse(PICK + '\n\n' + '\n\n'.join(lines), 3000)
    numbered = list(enumerate(todo))
    with cf.ThreadPoolExecutor(12) as ex:
        for (res, u) in ex.map(ask, [numbered[i:i + 20] for i in range(0, len(numbered), 20)]):
            for k in usage: usage[k] += u[k]
            for a in (res.get('answers') or []) if isinstance(res, dict) else []:
                try: jid = int(a['id']); p = int(a.get('pick') or 0)
                except Exception: continue
                if not (0 <= jid < len(todo)): continue
                r = todo[jid]; eq = a.get('equivalence') or 'none'
                if 1 <= p <= len(r['cands']) and eq in ('exact', 'close'):
                    ch = r['cands'][p - 1]
                    cc = cand_contrast(ch['pt'])
                    pl = ch['pt'].lower()
                    if r['contrast'] is None:
                        ok = eq == 'exact' and 'contrast iv' not in pl and 'wo contrast' not in pl and 'with contrast' not in pl
                    else:
                        ok = eq == 'exact' and cc == r['contrast']
                    r.update({'system': ch['system'], 'code': ch['code'], 'pt': ch['pt'], 'method': 'acr_map_v1:llm', 'equivalence': eq,
                              'status': 'accepted' if ok else 'needs_review'})
    for r in todo:
        if 'status' not in r:
            r.update({'system': None, 'code': None, 'pt': None, 'method': 'acr_map_v1:none', 'equivalence': 'none', 'status': 'unmapped'})
    usd = usage['in'] * PRICE_IN + usage['out'] * PRICE_OUT
    for r in recs: r.pop('cands', None)
    st = collections.Counter(r['status'] for r in recs)
    meta = {'version': 'v1', 'built_at': time.strftime('%Y-%m-%d %H:%M %Z'), 'n_procedures': len(recs), 'status': dict(st),
            'methods': dict(collections.Counter(r['method'] for r in recs)), 'usage': usage, 'usd': round(usd, 4),
            'terminology': json.load(open(os.path.join(HERE, 'terminology_index_stats.json')))}
    json.dump({'meta': meta, 'procedures': sorted(recs, key=lambda r: -r['n_ratings'])}, open(OUT, 'w'), indent=1, ensure_ascii=False)
    print(json.dumps(meta, indent=1))

MODWORDS = re.compile(r'\b(ct|cta|ctv|ctu|mri|mr|mra|mrv|mru|us|radiography|radiographic|fluoroscopy|mammography|scan|pet|spect|arteriography|venography|angiography|aortography|scintigraphy|lymphoscintigraphy|renography|imaging|dxa|tomosynthesis|echocardiography|doppler|ultrasound|x-ray|arthrography|ductography|discography|enteroclysis|cystography|urography|trus)\b')

def guard():
    """Deterministic guardrails over LLM-accepted picks (idempotent)."""
    D = json.load(open(OUT)); con = sqlite3.connect(os.path.join(HERE, 'terminology.db'))
    n = collections.Counter()
    for r in D['procedures']:
        if r.pop('guard', None):
            r['status'] = 'accepted'
        if r['status'] != 'accepted' or r['method'] != 'acr_map_v1:llm':
            continue
        t = r['acr_procedure'].lower(); why = None
        tag = (con.execute('select tag from concepts where system = ? and code = ?', (r['system'], r['code'])).fetchone() or [None])[0]
        if r['system'] == 'SNOMED' and tag not in ('procedure', 'regime/therapy'):
            why = 'snomed_not_procedure:%s' % tag
        elif r['system'] == 'LOINC' and not MODWORDS.search(t):
            why = 'no_modality_in_acr_text'
        elif sum(1 for p in re.split(r'\band\b', t.replace('without and with', 'wow')) if MODWORDS.search(p)) > 1:
            why = 'compound_procedure'
        if not why:
            pl = norm(r['pt'] or '')
            for w in ('fdg', 'fluoride', 'dotatate', 'choline', 'psma', 'amyloid', 'tau', 'fluciclovine', 'sestamibi', 'mibg', 'octreotide',
                      'multiphase', 'modified', 'cone beam', 'dual energy', 'high resolution', 'abbreviated', 'stress', 'dynamic', 'perfusion', 'spect'):
                if re.search(r'\b%s\b' % w, norm(t)) and not re.search(r'\b%s' % w.split()[0][:4], pl) and not (w == 'fdg' and '18f' in pl):
                    why = 'acr_qualifier_not_in_concept:%s' % w; break
        if why:
            r['status'] = 'needs_review'; r['guard'] = why; n[why.split(':')[0]] += 1
    W = collections.Counter()
    for r in D['procedures']:
        W[r['status']] += r['n_ratings']
    D['meta']['status'] = dict(collections.Counter(r['status'] for r in D['procedures']))
    D['meta']['status_by_ratings'] = dict(W); D['meta']['guard_demotions'] = dict(n)
    json.dump(D, open(OUT, 'w'), indent=1, ensure_ascii=False)
    print('guard demotions', dict(n), 'status', D['meta']['status'], 'by ratings', dict(W))

def stats():
    from db import rows
    r = rows("""with m as (select m.mention_id from kg.mentions m join kg.units u using (unit_id) where u.unit_type = 'acr_procedure_rating')
        select count(*) mentions,
               count(*) filter (where exists (select 1 from kg.mention_concepts mc where mc.mention_id = m.mention_id and mc.is_primary and mc.status = 'accepted')) acc,
               count(*) filter (where exists (select 1 from kg.mention_concepts mc where mc.mention_id = m.mention_id and mc.is_primary and mc.status = 'needs_review')) nr,
               count(*) filter (where not exists (select 1 from kg.mention_concepts mc where mc.mention_id = m.mention_id and mc.is_primary)) unbound
        from m""")[0]
    r = {k: int(v) for k, v in r.items()}; r['accepted_rate'] = round(r['acc'] / r['mentions'], 4)
    return r

def apply():
    from db import q, rows
    from load_bindings import chunked
    D = json.load(open(OUT))
    before = stats(); print('before', before, flush=True)
    rid = rows("select run_id from kg.binding_runs where params->>'tag' = $1", [TAG])
    rid = rid[0]['run_id'] if rid else rows("""insert into kg.binding_runs (mention_model, linker, terminology, params, cost_usd, notes)
        values ('bedrock:global.anthropic.claude-haiku-4-5-20251001-v1:0', 'acr_map.py: LOINC/RSNA playbook parse + Haiku pick + guardrails', $1::jsonb, $2::jsonb, $3, 'Phase 2B cleanup A: curated ACR procedure map v1')
        returning run_id""", [json.dumps(D['meta']['terminology']), json.dumps({'tag': TAG, 'map': 'ontology/acr_procedure_map_v1.json', 'status': D['meta']['status']}), D['meta']['usd']])[0]['run_id']
    con = sqlite3.connect(os.path.join(HERE, 'terminology.db'))
    acts = []; concepts = set()
    for r in D['procedures']:
        if r['n_mentions'] != 1:
            continue
        old = r['phase2b']; new = r if r.get('code') else None
        o_ok = old.get('code') and old.get('status') == 'accepted' and (cand_contrast(old['pt'] or '') == r['contrast'] or (r['contrast'] and cand_contrast(old['pt'] or '') is None and False))
        o_cons = bool(old.get('code')) and old.get('status') == 'accepted' and cand_contrast(old['pt'] or '') == r['contrast']
        same = new and old.get('code') and (old['system'], old['code']) == (new['system'], new['code'])
        a = []
        if new and new['status'] == 'accepted':
            a.append((new['system'], new['code'], new['method'], 'accepted', True, 1))
            if old.get('code') and not same:
                a.append((old['system'], old['code'], None, 'accepted' if o_cons else 'rejected', False, 2))
        elif new:   # needs_review
            if o_cons and not same:
                a.append((old['system'], old['code'], None, 'accepted', True, 1)); a.append((new['system'], new['code'], new['method'], 'needs_review', False, 2))
            elif same:
                a.append((new['system'], new['code'], new['method'], 'accepted' if o_cons else 'needs_review', True, 1))
            else:
                a.append((new['system'], new['code'], new['method'], 'needs_review', True, 1))
                if old.get('code'):
                    a.append((old['system'], old['code'], None, 'needs_review', False, 2))
        else:       # unmapped: only demote a contrast-inconsistent accepted Phase 2B pick
            if old.get('code') and old.get('status') == 'accepted' and not o_cons:
                a.append((old['system'], old['code'], None, 'needs_review', True, 1))
        for s, c, meth, st, prim, rank in a:
            concepts.add((s, c))
            acts.append({'p': r['acr_procedure'], 's': s, 'c': c, 'm': meth, 'st': st, 'pr': prim, 'rk': rank})
    crow = []
    for (s, c) in concepts:
        x = con.execute('select pt, fsn, tag, tty, active from concepts where system = ? and code = ?', (s, c)).fetchone()
        crow.append({'s': s, 'c': c, 'pt': x[0], 'f': x[1], 'tag': x[2], 'tty': x[3], 'a': bool(x[4])})
    q("""insert into kg.concepts (system, code, preferred_term, fsn, semantic_tag, tty, active)
         select s, c, pt, f, tag, tty, a from jsonb_to_recordset($1::jsonb) r(s text, c text, pt text, f text, tag text, tty text, a boolean)
         on conflict (system, code) do nothing""", [json.dumps(crow)])
    syn = []
    for (s, c) in concepts:
        for term, nrm, kind in con.execute('select t.term, t.norm, t.kind from terms t join concepts k on k.cid = t.cid where k.system = ? and k.code = ?', (s, c)):
            syn.append({'s': s, 'c': c, 't': term, 'n': nrm, 'k': kind})
    for ch in chunked(syn, 3000):
        q("""insert into kg.concept_synonyms (concept_id, synonym, synonym_norm, kind)
             select k.concept_id, r.t, r.n, r.k from jsonb_to_recordset($1::jsonb) r(s text, c text, t text, n text, k text)
             join kg.concepts k on k.system = r.s and k.code = r.c on conflict do nothing""", [json.dumps(ch)])
    print('actions', len(acts), 'concepts', len(concepts), 'synonyms', len(syn), flush=True)
    for ch in chunked(acts, 400):
        # primary flags: clear all primaries on the touched mentions first, then upsert
        q("""with t as (select distinct m.mention_id from jsonb_to_recordset($1::jsonb) r(p text)
                        join kg.units u on u.unit_type = 'acr_procedure_rating' and btrim(u.text) = r.p
                        join kg.mentions m on m.unit_id = u.unit_id and m.origin = 'procedure')
             update kg.mention_concepts mc set is_primary = false from t where mc.mention_id = t.mention_id""", [json.dumps(ch)])
        q("""insert into kg.mention_concepts (mention_id, concept_id, rank, match_method, status, is_primary)
             select m.mention_id, k.concept_id, r.rk, coalesce(r.m, 'phase2b'), r.st, r.pr
             from jsonb_to_recordset($1::jsonb) r(p text, s text, c text, m text, st text, pr boolean, rk int)
             join kg.units u on u.unit_type = 'acr_procedure_rating' and btrim(u.text) = r.p
             join kg.mentions m on m.unit_id = u.unit_id and m.origin = 'procedure'
             join kg.concepts k on k.system = r.s and k.code = r.c
             on conflict (mention_id, concept_id) do update set rank = excluded.rank, status = excluded.status, is_primary = excluded.is_primary,
                match_method = case when kg.mention_concepts.match_method like 'acr_map_v1%' or excluded.match_method <> 'phase2b'
                                    then excluded.match_method else kg.mention_concepts.match_method end""", [json.dumps(ch)])
    after = stats(); print('after', after, flush=True)
    q("update kg.binding_runs set ended_at = now(), params = params || jsonb_build_object('before', $2::jsonb, 'after', $3::jsonb) where run_id = $1",
      [rid, json.dumps(before), json.dumps(after)])
    json.dump({'before': before, 'after': after, 'run_id': rid, 'actions': len(acts)}, open(os.path.join(WORK, 'apply_result.json'), 'w'), indent=1)

if __name__ == '__main__':
    {'build': lambda: (build(), guard()), 'guard': guard, 'apply': apply, 'stats': lambda: print(stats())}[sys.argv[1]]()
