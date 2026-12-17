import json, sys, glob, os
sys.path.insert(0, '/workspace/clinical-pathways'); sys.path.insert(0, '/workspace/clinical-pathways/pilot')
from db import q, rows
from merge_lib import clean, merge
P = '/workspace/clinical-pathways/pilot'
for s in ["alter table flow_nodes add column if not exists provenance text",
          "alter table flow_nodes add column if not exists agreement text",
          "alter table flow_nodes add column if not exists in_default boolean",
          "alter table flow_nodes add column if not exists src jsonb",
          "alter table flow_edges add column if not exists provenance text",
          "alter table flow_edges add column if not exists agreement text",
          "alter table flow_edges add column if not exists in_default boolean",
          "alter table flow_edges add column if not exists alt_conditions jsonb",
          "alter table flow_nodes drop constraint if exists flow_nodes_kind_check",
          "alter table flow_nodes add constraint flow_nodes_kind_check check (kind is null or kind in ('symptom','test','decision','action','outcome'))"]:
    q(s)
runs = {r['model_key']: r['id'] for r in rows("select id, model_key from extraction_runs where ended_at is not null")}
RA, RB = runs['e4b'], runs['ft/26b-r7']
RULE = ("merge-v1: match nodes across models by label similarity >=0.6 (token Jaccard / SequenceMatcher / containment), greedy. "
        "Union of nodes and edges stored with provenance (e4b|ft|both) and agreement (agree|kind_conflict|condition_conflict|single). "
        "Default view (in_default): if ft output is valid and non-empty, ft nodes/edges (with e4b agreement flags); else the whole e4b graph. "
        "e4b-only nodes are kept with in_default=false.")
old = rows("select id from extraction_runs where model_key='merge(e4b+ft/26b-r7)'")
for o in old: q("delete from pages where run_id=$1", [o['id']]); q("delete from extraction_runs where id=$1", [o['id']])
mid = rows("insert into extraction_runs(model_key,prompt_version,settings,notes,ended_at) values('merge(e4b+ft/26b-r7)','merge-v1',$1::jsonb,$2,now()) returning id",
           [json.dumps(dict(source_runs=[RA, RB], rule=RULE)), RULE])[0]['id']
pa = {(r['pathway_id'], r['page_no']): r for r in rows("select id, pathway_id, page_no, extracted from pages where run_id=$1", [RA])}
pb = {(r['pathway_id'], r['page_no']): r for r in rows("select id, pathway_id, page_no, extracted from pages where run_id=$1", [RB])}
S = json.load(open(P + '/selected.json'))
os.makedirs(P + '/out/merged', exist_ok=True)
stats = dict(pages=0, base_ft=0, base_e4b=0, none=0, nodes=0, both=0, conflicts=0)
for s in S:
    k = (s['pathway_id'], s['page'])
    jA = pa[k]['extracted']; jB = pb[k]['extracted']
    if isinstance(jA, str): jA = json.loads(jA)
    if isinstance(jB, str): jB = json.loads(jB)
    okA = bool(jA and clean(jA)[0]); okB = bool(jB and clean(jB)[0])
    nodes, edges = merge(jA if okA else None, jB if okB else None, pref='B', rule='union')
    base = 'ft' if okB else ('e4b' if okA else None)
    for n in nodes: n['in_default'] = base is not None and (n['provenance'] in ('both', base))
    for e in edges:
        e['in_default'] = base is not None and (e['provenance'] in ('both', base))
    stats['pages'] += 1; stats['base_' + base if base else 'none'] += 1; stats['nodes'] += len(nodes)
    stats['both'] += sum(n['provenance'] == 'both' for n in nodes); stats['conflicts'] += sum(n['agreement'] != 'agree' and n['agreement'] != 'single' for n in nodes) + sum(e['agreement'] == 'condition_conflict' for e in edges)
    ptype = ((jB if okB else jA) or {}).get('page_type')
    doc = dict(page_type=ptype, base=base, nodes=nodes, edges=edges, src_pages={'e4b': pa[k]['id'], 'ft': pb[k]['id']})
    pid = rows("insert into pages(pathway_id,page_no,page_type,run_id,extracted,parse_ok) values($1,$2,$3,$4,$5::jsonb,$6) returning id",
               [k[0], k[1], ptype, mid, json.dumps(doc), base is not None])[0]['id']
    with open(P + '/out/merged/%s.jsonl' % s['source'], 'a') as f:
        f.write(json.dumps(dict(run_id=mid, source=s['source'], pathway_id=k[0], r2_key=s['key'], page_no=k[1], **doc)) + '\n')
    if nodes:
        NN = [dict(id=n['id'], kind=n['kind'] if n['kind'] in ('symptom', 'test', 'decision', 'action', 'outcome') else None, label=(n['label'] or '(blank)')[:2000],
                   details=(n['details'] or '')[:4000], prov=n['provenance'], agr=n['agreement'], d=n['in_default'], src=n['src']) for n in nodes]
        q("""insert into flow_nodes(page_id,node_key,kind,label,details,provenance,agreement,in_default,src)
             select $1, x.id, x.kind, x.label, x.details, x.prov, x.agr, x.d, x.src from jsonb_to_recordset($2::jsonb)
             as x(id text, kind text, label text, details text, prov text, agr text, d boolean, src jsonb)""", [pid, json.dumps(NN)])
    if edges:
        EE = [dict(f=e['from'], t=e['to'], c=e['condition'] or '', prov=e['provenance'], agr=e['agreement'], d=e['in_default'], alt=e['alt_conditions']) for e in edges]
        q("""insert into flow_edges(page_id,from_node,to_node,condition_label,provenance,agreement,in_default,alt_conditions)
             select $1, a.id, b.id, x.c, x.prov, x.agr, x.d, x.alt from jsonb_to_recordset($2::jsonb) as x(f text, t text, c text, prov text, agr text, d boolean, alt jsonb)
             join flow_nodes a on a.page_id=$1 and a.node_key=x.f join flow_nodes b on b.page_id=$1 and b.node_key=x.t""", [pid, json.dumps(EE)])
print('merge run', mid, stats)
# hand-check scores into page_reviews (per model page)
R = [json.loads(l) for l in open(P + '/reviews.jsonl')]
q("delete from page_reviews where reviewer='topol-pilot-2026-12-16'")
for rv in R:
    s = S[rv['idx']]; k = (s['pathway_id'], s['page'])
    for m, D in (('e4b', pa), ('ft', pb)):
        J = rv[m]
        q("insert into page_reviews(page_id,missed_branches,wrong_conditions,made_up_nodes,usable,notes,reviewer) values($1,$2,$3,$4,$5,$6,'topol-pilot-2026-12-16')",
          [D[k]['id'], max(0, rv['ref_e'] - len(J['edges_ok'])), J.get('wrong_thresholds', 0), len(J['halluc']),
           len(J['correct']) / rv['ref_n'] >= .85 and min(len(J['edges_ok']), rv['ref_e']) / rv['ref_e'] >= .8 and not J['halluc'] and not J.get('wrong_thresholds', 0),
           json.dumps(dict(ref_nodes=rv['ref_n'], ref_edges=rv['ref_e'], correct_nodes=len(J['correct']), correct_edges=len(J['edges_ok']), note=rv['notes']))])
print(rows("select r.model_key, count(p.*) pages, count(*) filter (where p.parse_ok) ok from pages p join extraction_runs r on r.id=p.run_id group by 1"))
print(rows("select count(*) from page_reviews"))
print(rows("select provenance, in_default, count(*) from flow_nodes n join pages p on p.id=n.page_id where p.run_id=$1 group by 1,2 order by 1,2", [mid]))
