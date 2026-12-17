import sys, os, json, collections
sys.path.insert(0, '/workspace/clinical-pathways'); sys.path.insert(0, '/workspace/clinical-pathways/modal_driver')
from db import q, rows
from merge_lib import clean, merge
from common import norm_kind
APPLY = len(sys.argv) > 1 and sys.argv[1] == 'apply'
S = {(int(s['pathway_id']), s['page']): s for s in json.load(open('/workspace/clinical-pathways/full/selected_full.json'))}
def J(v): return json.loads(v) if isinstance(v, str) else v
R = rows("""select a.pathway_id, a.page_no, a.id ida, a.extracted ea, b.id idb, b.extracted eb, m.id mid
 from pages a join pages b on a.pathway_id=b.pathway_id and a.page_no=b.page_no and b.run_id=5
 join pages m on m.pathway_id=a.pathway_id and m.page_no=a.page_no and m.run_id=7
 where a.run_id=6 and a.parse_ok and b.page_type='not_flowchart' and coalesce(a.page_type,'')<>'not_flowchart'
   and jsonb_array_length(coalesce(a.extracted->'nodes','[]'::jsonb))>0""")
R = [r for r in R if S[(int(r['pathway_id']), r['page_no'])]['source'] == 'icmr']
print('ICMR candidates', len(R))
out = []; skipped = []
for r in R:
    k = (int(r['pathway_id']), r['page_no']); s = S[k]
    jA = J(r['ea']); jB = J(r['eb'])
    okA = bool(jA and clean(jA)[0]); okB = bool(jB and clean(jB)[0])
    if not okA or okB: skipped.append(k); continue
    nodes, edges = merge(jA, None, pref='B', rule='union')
    base = 'e4b'
    for n in nodes:
        n['in_default'] = n['provenance'] in ('both', base); n['kind'] = norm_kind(n['kind']); n['agreement'] = 'icmr_ft_not_flowchart_e4b_base'
    for e in edges:
        e['in_default'] = e['provenance'] in ('both', base); e['agreement'] = 'icmr_ft_not_flowchart_e4b_base'
    ptype = jA.get('page_type') or 'flowchart'
    doc = dict(page_type=ptype, base=base, ft_not_flowchart=True, e4b_only_graph_kept=False,
               merge_override='icmr-2026-12-17: ft said not_flowchart, e4b graph used as base (Vinay approved)',
               nodes=nodes, edges=edges, src_pages={'e4b': int(r['ida']), 'ft': int(r['idb'])})
    out.append((k, int(r['mid']), s, doc))
print('to update', len(out), 'skipped', skipped)
print('default nodes', sum(n['in_default'] for *_, d in out for n in d['nodes']), 'default edges', sum(e['in_default'] for *_, d in out for e in d['edges']),
      'prov', dict(collections.Counter(n['provenance'] for *_, d in out for n in d['nodes'])))
if not APPLY: sys.exit()
# backup current state
mids = [m for _, m, _, _ in out]
bk = dict(pages=rows("select * from pages where id = any($1)", [mids]),
          nodes=rows("select * from flow_nodes where page_id = any($1)", [mids]),
          edges=rows("select * from flow_edges where page_id = any($1)", [mids]))
json.dump(bk, open('backup/run7_icmr42_before.json', 'w'), default=str)
print('backup pages', len(bk['pages']), 'nodes', len(bk['nodes']), 'edges', len(bk['edges']))
with open('icmr42_override.jsonl', 'w') as f:
    for k, mid, s, doc in out:
        q("delete from flow_edges where page_id=$1", [mid])
        q("delete from flow_nodes where page_id=$1", [mid])
        q("update pages set extracted=$2::jsonb, page_type=$3, parse_ok=true where id=$1 and run_id=7", [mid, json.dumps(doc), doc['page_type']])
        if doc['nodes']:
            NN = [dict(id=n['id'], kind=n['kind'], label=(n['label'] or '(blank)')[:2000], details=(n['details'] or '')[:4000], prov=n['provenance'], agr=n['agreement'], d=n['in_default'], src=n['src']) for n in doc['nodes']]
            q("""insert into flow_nodes(page_id,node_key,kind,label,details,provenance,agreement,in_default,src)
                 select $1, x.id, x.kind, x.label, x.details, x.prov, x.agr, x.d, x.src from jsonb_to_recordset($2::jsonb)
                 as x(id text, kind text, label text, details text, prov text, agr text, d boolean, src jsonb) on conflict do nothing""", [mid, json.dumps(NN)])
        if doc['edges']:
            EE = [dict(f=e['from'], t=e['to'], c=e['condition'] or '', prov=e['provenance'], agr=e['agreement'], d=e['in_default'], alt=e['alt_conditions']) for e in doc['edges']]
            q("""insert into flow_edges(page_id,from_node,to_node,condition_label,provenance,agreement,in_default,alt_conditions)
                 select $1, a.id, b.id, x.c, x.prov, x.agr, x.d, x.alt from jsonb_to_recordset($2::jsonb) as x(f text, t text, c text, prov text, agr text, d boolean, alt jsonb)
                 join flow_nodes a on a.page_id=$1 and a.node_key=x.f join flow_nodes b on b.page_id=$1 and b.node_key=x.t""", [mid, json.dumps(EE)])
        f.write(json.dumps(dict(run_id=7, source=s['source'], pathway_id=str(k[0]), r2_key=s['key'], page_no=k[1], **doc)) + '\n')
print('applied', len(out))
