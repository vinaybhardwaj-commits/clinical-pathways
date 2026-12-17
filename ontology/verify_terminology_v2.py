"""TOP-14 verification of terminology.db v2 vs v1 backup. Lookup only, no LLM calls."""
import importlib.util, json, os, sqlite3, sys, time, statistics
HERE = '/workspace/clinical-pathways/ontology'; sys.path.insert(0, HERE)
from terminology import Index
V1 = os.path.join(HERE, 'terminology_v1_backup.db'); V2 = os.path.join(HERE, 'terminology.db')
out = {}

def counts(db):
    c = sqlite3.connect('file:%s?mode=ro' % db, uri=True)
    tabs = {r[0] for r in c.execute("select name from sqlite_master where type='table'")}
    d = {}
    for s in ['SNOMED', 'RXNORM', 'LOINC', 'ICD10CM']:
        d[s + '_concepts'] = c.execute('select count(*) from concepts where system=?', (s,)).fetchone()[0]
        d[s + '_active'] = c.execute('select count(*) from concepts where system=? and active=1', (s,)).fetchone()[0]
        d[s + '_terms'] = c.execute('select count(*) from terms t join concepts k using(cid) where k.system=?', (s,)).fetchone()[0]
    d['terms'] = c.execute('select count(*) from terms').fetchone()[0]
    d['snomed_isa_edges'] = c.execute("select count(*) from relations r join concepts k on k.cid=r.src where k.system='SNOMED' and r.rel='is_a'").fetchone()[0]
    d['rxnorm_has_ingredient'] = c.execute("select count(*) from relations where rel='has_ingredient'").fetchone()[0]
    d['relations'] = c.execute('select count(*) from relations').fetchone()[0]
    d['abbreviations'] = c.execute('select count(*) from abbreviations').fetchone()[0]
    d['aliases'] = c.execute('select count(*) from aliases').fetchone()[0]
    for t in ['snomed_definitions', 'snomed_isa', 'snomed_relationships', 'loinc_details', 'loinc_panels', 'loinc_radiology_playbook', 'loinc_map_to']:
        if t in tabs:
            d[t] = c.execute('select count(*) from %s' % t).fetchone()[0]
    if 'loinc_panels' in tabs:
        d['loinc_panels_distinct'] = c.execute('select count(distinct parent_loinc) from loinc_panels').fetchone()[0]
    if 'loinc_radiology_playbook' in tabs:
        d['loinc_radiology_playbook_codes'] = c.execute('select count(distinct loinc) from loinc_radiology_playbook').fetchone()[0]
    if 'loinc_details' in tabs:
        d['loinc_status'] = dict(c.execute('select status, count(*) from loinc_details group by 1').fetchall())
    d['snomed_terms_by_kind'] = dict(c.execute("select t.kind, count(*) from terms t join concepts k using(cid) where k.system='SNOMED' group by 1").fetchall())
    d['loinc_terms_by_kind'] = dict(c.execute("select t.kind, count(*) from terms t join concepts k using(cid) where k.system='LOINC' group by 1").fetchall())
    d['size_mb'] = round(os.path.getsize(db) / 1e6, 1)
    d['integrity_check'] = c.execute('pragma quick_check').fetchone()[0]
    return d

out['before_v1'] = counts(V1); out['after_v2'] = counts(V2)

# ---------------- 20 clinical queries
Q = [('anaemia', 'condition'), ('anemia', 'condition'), ('oesophageal varices', 'condition'), ('esophageal varices', 'condition'),
     ('dyspnoea', 'finding'), ('haematuria', 'finding'), ('type 2 diabetes mellitus', 'condition'), ('myocardial infarction', 'condition'),
     ('chronic kidney disease', 'condition'), ('haemoglobin', 'lab'), ('HbA1c', 'lab'), ('serum creatinine', 'lab'),
     ('CBC', 'lab'), ('lipid panel', 'lab'), ('chest x-ray', 'imaging'), ('CT abdomen with contrast', 'imaging'),
     ('MRI brain', 'imaging'), ('metformin', 'drug'), ('atorvastatin', 'drug'), ('paracetamol', 'drug')]
ix1, ix2 = Index(V1), Index(V2)
rows = []
for q, t in Q:
    r = {'query': q, 'type': t}
    for name, ix in (('v1', ix1), ('v2', ix2)):
        t0 = time.perf_counter(); ex = ix.exact(q); t1 = time.perf_counter(); cs, _ = ix.candidates(q, t, 5); t2 = time.perf_counter()
        r[name] = {'exact_hits': len(ex), 'exact_ms': round((t1 - t0) * 1000, 2), 'cand_ms': round((t2 - t1) * 1000, 2),
                   'top': ['%s:%s %s [%s/%s]' % (c['system'], c['code'], c['pt'], c['how'], c['tag']) for c in cs[:3]]}
    rows.append(r)
out['queries'] = rows
# timing over all queries repeated
for name, ix in (('v1', ix1), ('v2', ix2)):
    ts = []
    for _ in range(3):
        for q, t in Q:
            t0 = time.perf_counter(); ix.candidates(q, t, 12); ts.append((time.perf_counter() - t0) * 1000)
    out.setdefault('timing_candidates_ms', {})[name] = {'median': round(statistics.median(ts), 2), 'p90': round(sorted(ts)[int(0.9 * len(ts)) - 1], 2), 'max': round(max(ts), 2)}

# ---------------- SNOMED hierarchy
anc = ix2.snomed_ancestors('44054006')
names = [a['pt'] for a in anc]
out['snomed_hierarchy'] = {'concept': ix2.concept('SNOMED', '44054006'), 'parents': ix2.snomed_parents('44054006'),
    'ancestors': [(a['code'], a['pt'], a['depth']) for a in anc],
    'has_diabetes_mellitus': 'Diabetes mellitus' in names, 'has_disorder_of_glucose_metabolism': 'Disorder of glucose metabolism' in names,
    'children_of_diabetes_mellitus': len(ix2.snomed_children('73211009')),
    'descendants_of_diabetes_mellitus': len(ix2.snomed_descendants('73211009')),
    'finding_site_of_T2DM': ix2.snomed_attributes('44054006', '363698007')}
# US/GB spelling check
c = sqlite3.connect('file:%s?mode=ro' % V2, uri=True)
out['spelling_pairs'] = {}
for a, b in [('anaemia', 'anemia'), ('oesophagus', 'esophagus'), ('haemoglobin', 'hemoglobin'), ('oedema', 'edema'), ('tumour', 'tumor')]:
    ca = {r[0] for r in c.execute("select t.cid from terms t join concepts k using(cid) where k.system='SNOMED' and lower(t.term)=?", (a,))}
    cb = {r[0] for r in c.execute("select t.cid from terms t join concepts k using(cid) where k.system='SNOMED' and lower(t.term)=?", (b,))}
    out['spelling_pairs'][a + '/' + b] = {'gb_concepts': len(ca), 'us_concepts': len(cb), 'concepts_with_both': len(ca & cb)}

# ---------------- LOINC panels, radiology, map-to
out['loinc_panels'] = {}
for p in ['58410-2', '57021-8', '24331-1', '24323-8', '57698-3']:
    m = ix2.loinc_panel_members(p)
    out['loinc_panels'][p] = {'name': (ix2.concept('LOINC', p) or {}).get('pt'), 'members': len(m), 'member_names': [x['loinc_name'] for x in m][:10]}
out['loinc_radiology'] = {}
for p in ['36643-5', '24627-2', '30799-1']:
    parts = ix2.loinc_radiology_parts(p)
    out['loinc_radiology'][p] = {'name': (ix2.concept('LOINC', p) or {}).get('pt'), 'rpid': sorted({x['rpid'] for x in parts}),
                                 'parts': [(x['part_type_name'], x['part_name']) for x in parts]}
mt = c.execute('select loinc, map_to from loinc_map_to limit 3').fetchall()
out['loinc_map_to'] = [{'loinc': a, 'status': (ix2.loinc_details(a) or {}).get('status'), 'replacement': ix2.loinc_replacement(a)} for a, b in mt]

# ---------------- prose_binding lookup-only on 50 texts (pilot mentions, no LLM)
import prose_binding as pb
ment = json.load(open(os.path.join(HERE, 'prose_binding/pilot/extract_0000.json')))['mentions']
tids = [k for k, v in ment.items() if v][:50]
def run(db):
    pb._IX = Index(db)
    res = {}; t0 = time.perf_counter(); nm = 0
    for tid in tids:
        for m in ment[tid]:
            nm += 1
            lt = pb.LOOKUP_TYPE.get(m['type'], m['type'])
            cs = pb._cands((m['query'], m['mention'], lt))
            d = pb.deterministic(cs, m['type'], m['query'])
            res[(tid, m['mention'], m['type'])] = {'n_cands': len(cs), 'top': (cs[0]['system'], cs[0]['code']) if cs else None,
                                                   'det': (d['system'], d['code'], d['pt']) if d else None}
    return res, nm, time.perf_counter() - t0
r1, nm, s1 = run(V1); r2, nm2, s2 = run(V2)
same_top = sum(1 for k in r1 if r1[k]['top'] == r2[k]['top'])
det1 = sum(1 for k in r1 if r1[k]['det']); det2 = sum(1 for k in r2 if r2[k]['det'])
same_det = sum(1 for k in r1 if r1[k]['det'] and r2[k]['det'] and r1[k]['det'][:2] == r2[k]['det'][:2])
changed = [{'mention': k[1], 'type': k[2], 'v1': r1[k]['det'], 'v2': r2[k]['det']} for k in r1 if (r1[k]['det'] or (None,))[:2] != (r2[k]['det'] or (None,))[:2]]
out['prose_binding_50_texts'] = {'texts': len(tids), 'mentions': nm, 'errors': 0,
    'v1_with_candidates': sum(1 for k in r1 if r1[k]['n_cands']), 'v2_with_candidates': sum(1 for k in r2 if r2[k]['n_cands']),
    'v1_deterministic': det1, 'v2_deterministic': det2, 'deterministic_same_concept': same_det,
    'top_candidate_same': same_top, 'seconds_v1': round(s1, 2), 'seconds_v2': round(s2, 2),
    'deterministic_changes': changed[:25], 'n_deterministic_changes': len(changed),
    'v2_deterministic_examples': [{'mention': k[1], 'type': k[2], 'det': r2[k]['det']} for k in list(r2)[:200] if r2[k]['det']][:10]}
print(json.dumps(out, indent=1, default=str))
json.dump(out, open('/workspace/top14/verify_v2.json', 'w'), indent=1, default=str)
