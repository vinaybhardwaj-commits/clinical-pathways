# Load the Even protocol and governance-metric rows (even_protocol_items.json) into pathways (source 22) and kg.units/kg.unit_links.
# Same uid scheme as ontology/ingest_kg_units.py: EVEN:<pathway_id>:pathway and EVEN:<pathway_id>:<key>[<i>]. Idempotent (upserts).
# Usage: DATABASE_URL=... python3 -I even/protocols/load_even_protocols.py   (run from even/protocols/)
import json, urllib.request, hashlib, sys, os
DB=os.environ['DATABASE_URL']
HOST=DB.split('@')[1].split('/')[0]
def q(sql,params=None):
    body=json.dumps({"query":sql,"params":params or []}).encode()
    req=urllib.request.Request("https://%s/sql"%HOST,data=body,method="POST",headers={"Neon-Connection-String":DB,"Content-Type":"application/json"})
    try:
        with urllib.request.urlopen(req,timeout=180) as r: return json.loads(r.read()).get('rows',[])
    except urllib.error.HTTPError as e: raise RuntimeError(e.read().decode()[:800])
def flat(v):
    if isinstance(v,dict): return '; '.join(f'{k}: {flat(x)}' for k,x in v.items() if x not in (None,'',[],{}))
    if isinstance(v,list): return ' | '.join(flat(x) for x in v)
    return str(v)
items=json.load(open('even_protocol_items.json'))
sid=22
ing=q("insert into kg.ingest_runs(script,script_version,notes) values('even/load_even_protocols.py','1.1.0','Even Clinical Protocols at EVEN-FINAL and Clinical Gov Metrics - Monitoring (Google Docs), plus image transcriptions, 17 Dec 2026') returning ingest_id")[0]['ingest_id']
pids=[]
for it in items:
    ex=dict(it['extra']); ex['internal']=True
    r=q("""insert into pathways(source_id,title,specialty,condition,document_type,version_or_date,url,pdf_url,r2_key,summary,full_text,diagnostic_steps,extra,content_hash,retrieved_at)
      values($1,$2,$3,$4,$5,null,$6,null,null,$7,$8,$9::jsonb,$10::jsonb,$11,now())
      on conflict(url) do update set title=excluded.title,specialty=excluded.specialty,condition=excluded.condition,document_type=excluded.document_type,
      summary=excluded.summary,full_text=excluded.full_text,diagnostic_steps=excluded.diagnostic_steps,extra=excluded.extra,content_hash=excluded.content_hash,retrieved_at=now() returning id""",
      [sid,it['title'],it['specialty'],it['condition'],it['document_type'],it['url'],it['summary'],it['full_text'],json.dumps(it['diagnostic_steps']) if it['diagnostic_steps'] else None,json.dumps(ex),it['content_hash']])
    pids.append(int(r[0]['id']))
UP=" on conflict (uid) do update set text=excluded.text, details=excluded.details, kind=excluded.kind, attrs=excluded.attrs, content_hash=excluded.content_hash, ingest_id=excluded.ingest_id, json_path=excluded.json_path"
q("""insert into kg.units (uid, unit_type, source_id, pathway_id, r2_key, text, details, kind, attrs, content_hash, ingest_id, node_class)
     select 'EVEN:' || pw.id || ':pathway', 'pathway', pw.source_id, pw.id, pw.r2_key, pw.title, pw.summary,
            case when jsonb_typeof(pw.diagnostic_steps) = 'object' then 'even_standard' else 'even_standard_metadata' end,
            jsonb_strip_nulls(jsonb_build_object('specialty', pw.specialty, 'document_type', pw.document_type, 'has_structured', jsonb_typeof(pw.diagnostic_steps) = 'object')),
            md5(pw.title || coalesce(pw.summary,'') || coalesce(pw.diagnostic_steps::text,'')), $1, 'clinical'
     from pathways pw where pw.id = any($2::bigint[])"""+UP.replace(', json_path=excluded.json_path',''),[ing,pids])
recs=[]
for d in q("select id, diagnostic_steps from pathways where id = any($1::bigint[]) and jsonb_typeof(diagnostic_steps)='object' order by id",[pids]):
    for key,val in d['diagnostic_steps'].items():
        for idx,item in (enumerate(val) if isinstance(val,list) else [(None,val)]):
            text=flat(item).strip()
            if not text: continue
            path=f'$.{key}'+(f'[{idx}]' if idx is not None else '')
            uid=f"EVEN:{d['id']}:{key}"+(f'[{idx}]' if idx is not None else '')
            recs.append({'uid':uid,'pid':int(d['id']),'path':path,'text':text[:20000],'kind':key,'attrs':item if isinstance(item,dict) else None})
for i in range(0,len(recs),500):
    q("""insert into kg.units (uid, unit_type, source_id, pathway_id, json_path, text, kind, attrs, content_hash, ingest_id, node_class)
         select r.uid, 'even_criterion', 22, r.pid, r.path, r.text, r.kind, r.attrs, md5(r.text), $2, 'clinical'
         from jsonb_to_recordset($1::jsonb) r(uid text, pid bigint, path text, text text, kind text, attrs jsonb)"""+UP,[json.dumps(recs[i:i+500]),ing])
q("""insert into kg.unit_links (link_uid, from_unit, to_unit, link_type, ingest_id)
     select 'contains:' || c.uid, p.unit_id, c.unit_id, 'contains', $1
     from kg.units c join kg.units p on p.uid = 'EVEN:' || c.pathway_id || ':pathway'
     where c.unit_type = 'even_criterion' and c.pathway_id = any($2::bigint[]) on conflict (link_uid) do nothing""",[ing,pids])
cnt=q("""select (select count(*) from pathways where id=any($1::bigint[])) pw,
  (select count(*) from kg.units where pathway_id=any($1::bigint[]) and unit_type='even_criterion') crit,
  (select count(*) from kg.units where pathway_id=any($1::bigint[]) and unit_type='pathway') pu,
  (select count(*) from kg.unit_links l join kg.units u on u.unit_id=l.to_unit where u.pathway_id=any($1::bigint[])) links""",[pids])[0]
q("update kg.ingest_runs set ended_at=now(), counts=$2::jsonb where ingest_id=$1",[ing,json.dumps({'pathways':len(pids),'criteria_expected':len(recs),**{k:int(v) for k,v in cnt.items()}})])
print('ingest',ing,'pathway ids',min(pids),'-',max(pids),'expected criteria',len(recs),cnt)
