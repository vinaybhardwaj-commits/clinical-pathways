# merges pages finished by both models (pilot rule merge-v1); loops until both workers finish. resumable.
import sys, os, json, time, subprocess
sys.path.insert(0, '/workspace/clinical-pathways/full'); sys.path.insert(0, '/workspace/clinical-pathways/pilot')
from common import *
from db import q, rows
from merge_lib import clean, merge
LOG = open(F + '/log_merge.txt', 'a', buffering=1)
def log(*a): LOG.write(now() + ' ' + ' '.join(str(x) for x in a) + '\n')
RULE = ("merge-v1 (pilot): nodes matched across models by label similarity >=0.6 (token Jaccard / SequenceMatcher / containment), greedy; "
        "union stored with provenance (e4b|ft|both) and agreement (agree|kind_conflict|condition_conflict|single). "
        "in_default: ft graph when ft output valid and non-empty; if ft says not_flowchart, nothing is default (e4b graph kept, flagged ft_not_flowchart); else whole e4b graph; e4b-only nodes kept with in_default=false.")
def runs():
    while True:
        r = json.load(open(F + '/runs.json')) if os.path.exists(F + '/runs.json') else {}
        if 'e4b' in r and 'ft/26b-r7' in r: break
        time.sleep(30)
    if 'merge' not in r:
        r['merge'] = rows("insert into extraction_runs(model_key,prompt_version,settings,notes) values('merge(e4b+ft/26b-r7)','merge-v1',$1::jsonb,$2) returning id",
                          [json.dumps(dict(source_runs=[r['e4b'], r['ft/26b-r7']], rule=RULE)), 'full run 2026-12-16; ' + RULE])[0]['id']
        import fcntl; lf = open(F + '/runs.lock', 'w'); fcntl.flock(lf, fcntl.LOCK_EX)
        r2 = json.load(open(F + '/runs.json')); r2['merge'] = r['merge']; json.dump(r2, open(F + '/runs.json', 'w'))
        fcntl.flock(lf, fcntl.LOCK_UN); lf.close()
    return r
R = runs(); RA, RB, RM = R['e4b'], R['ft/26b-r7'], R['merge']
SEL = json.load(open(F + '/selected_full.json')); SRC = {(s['pathway_id'], s['page']): s for s in SEL}
os.makedirs(F + '/out/merged', exist_ok=True)
st = json.load(open(F + '/merge_stats.json')) if os.path.exists(F + '/merge_stats.json') else dict(merged=0, base_ft=0, base_e4b=0, none=0)
def keys(run): return {(r['pathway_id'], r['page_no']): r['id'] for r in rows("select id, pathway_id, page_no from pages where run_id=$1", [run])}
def ext(ids):
    out = {}
    for i in range(0, len(ids), 40):
        for r in rows("select id, extracted from pages where id = any($1)", [ids[i:i + 40]]):
            j = r['extracted']; out[r['id']] = json.loads(j) if isinstance(j, str) else j
    return out
def merge_page(k, ida, idb, jA, jB):
    okA = bool(jA and clean(jA)[0]); okB = bool(jB and clean(jB)[0])
    nodes, edges = merge(jA if okA else None, jB if okB else None, pref='B', rule='union')
    ft_nf = (not okB) and bool(jB) and jB.get('page_type') == 'not_flowchart'
    base = 'ft' if okB else (None if ft_nf else ('e4b' if okA else None))
    for n in nodes:
        n['in_default'] = base is not None and n['provenance'] in ('both', base); n['kind'] = norm_kind(n['kind'])
        if ft_nf: n['agreement'] = 'ft_not_flowchart'
    for e in edges:
        e['in_default'] = base is not None and e['provenance'] in ('both', base)
        if ft_nf: e['agreement'] = 'ft_not_flowchart'
    ptype = ((jB if okB else jA) or {}).get('page_type') or (jB or {}).get('page_type') or (jA or {}).get('page_type')
    if ft_nf: ptype = 'not_flowchart'
    doc = dict(page_type=ptype, base=base, ft_not_flowchart=ft_nf, e4b_only_graph_kept=bool(ft_nf and nodes), nodes=nodes, edges=edges, src_pages={'e4b': ida, 'ft': idb})
    r = rows("insert into pages(pathway_id,page_no,page_type,run_id,extracted,parse_ok) values($1,$2,$3,$4,$5::jsonb,$6) on conflict (run_id,pathway_id,page_no) do nothing returning id",
             [k[0], k[1], ptype, RM, json.dumps(doc), base is not None])
    if not r: return
    pid = r[0]['id']; s = SRC[k]
    with open(F + '/out/merged/%s.jsonl' % s['source'], 'a') as f:
        f.write(json.dumps(dict(run_id=RM, source=s['source'], pathway_id=k[0], r2_key=s['key'], page_no=k[1], **doc)) + '\n')
    if nodes:
        NN = [dict(id=n['id'], kind=n['kind'], label=(n['label'] or '(blank)')[:2000], details=(n['details'] or '')[:4000], prov=n['provenance'], agr=n['agreement'], d=n['in_default'], src=n['src']) for n in nodes]
        q("""insert into flow_nodes(page_id,node_key,kind,label,details,provenance,agreement,in_default,src)
             select $1, x.id, x.kind, x.label, x.details, x.prov, x.agr, x.d, x.src from jsonb_to_recordset($2::jsonb)
             as x(id text, kind text, label text, details text, prov text, agr text, d boolean, src jsonb) on conflict do nothing""", [pid, json.dumps(NN)])
    if edges:
        EE = [dict(f=e['from'], t=e['to'], c=e['condition'] or '', prov=e['provenance'], agr=e['agreement'], d=e['in_default'], alt=e['alt_conditions']) for e in edges]
        q("""insert into flow_edges(page_id,from_node,to_node,condition_label,provenance,agreement,in_default,alt_conditions)
             select $1, a.id, b.id, x.c, x.prov, x.agr, x.d, x.alt from jsonb_to_recordset($2::jsonb) as x(f text, t text, c text, prov text, agr text, d boolean, alt jsonb)
             join flow_nodes a on a.page_id=$1 and a.node_key=x.f join flow_nodes b on b.page_id=$1 and b.node_key=x.t""", [pid, json.dumps(EE)])
    st['merged'] += 1; kk = ('base_' + base) if base else ('ft_not_flowchart' if ft_nf else 'none'); st[kk] = st.get(kk, 0) + 1
def combined():
    P = {}
    for m in ('e4b', 'ft-26b-r7'):
        f = '%s/progress_%s.json' % (F, m)
        if os.path.exists(f): P[m] = json.load(open(f))
    tot_h = sum(p.get('projected_gpu_h_this_model', 0) for p in P.values())
    etas = [p.get('eta') for p in P.values() if p.get('eta')]
    out = dict(updated=now(), total_pages=len(SEL), merged=st, models={m: {k: p.get(k) for k in ('done', 'valid_first', 'retried', 'valid_after_retry', 'invalid_final', 'not_flowchart', 'errors',
               'rate_pages_per_h', 'eta', 'gpu_s', 'gpu_s_per_page', 'projected_gpu_h_this_model', 'batch', 'batch_trials', 'restarts', 'finished')} for m, p in P.items()},
               projected_gpu_h_both=round(tot_h, 1), projected_usd_both=round(tot_h * USD_PER_A100_H), eta_last=max(etas) if etas else None,
               used_gpu_h=round(sum(p.get('gpu_s', 0) for p in P.values()) / 3600, 2), stop_file=os.path.exists(F + '/STOP'))
    tmp = F + '/progress.json.tmp'; json.dump(out, open(tmp, 'w'), indent=1); os.replace(tmp, F + '/progress.json')
    return P
last_sync = 0
while True:
    try:
        A = keys(RA); B = keys(RB); M = keys(RM)
        ready = [k for k in A if k in B and k not in M]
        if ready:
            E = ext([A[k] for k in ready] + [B[k] for k in ready])
            for k in ready:
                try: merge_page(k, A[k], B[k], E.get(A[k]), E.get(B[k]))
                except Exception as e: log('MERGE ERR', k, str(e)[:300])
            json.dump(st, open(F + '/merge_stats.json', 'w'))
            log('merged', len(ready), 'total', st['merged'])
        P = combined()
        if time.time() - last_sync > 600:
            subprocess.run(['rclone', '--config', RC, 'copy', F + '/out/merged', R2 + '/merged/'], capture_output=True, timeout=1800); last_sync = time.time()
        if os.path.exists(F + '/WORKERS_EXITED') and not ready:
            subprocess.run(['rclone', '--config', RC, 'copy', F + '/out/merged', R2 + '/merged/'], capture_output=True, timeout=1800)
            log('workers exited; final merge pass done'); combined(); break
    except Exception as e:
        log('LOOP ERR', str(e)[:300])
    time.sleep(300)
