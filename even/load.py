import json, subprocess, hashlib, sys
sys.path.insert(0,'/workspace/clinical-pathways')
from db import q, rows
RC=['rclone','--config','/home/box/.config/tailnet-box/rclone.conf']
for f,k in [('standards.md','even-outcome-standards-and-admission-criteria.md'),('governance.md','even-managed-care-and-clinical-governance.md')]:
    assert subprocess.run(RC+['copyto','/workspace/clinical-pathways/even/'+f,'box:tailnet-box/projects/clinical-pathways/even/'+k]).returncode==0
q("alter table pathways drop constraint pathways_document_type_check")
q("alter table pathways add constraint pathways_document_type_check check (document_type = any (array['workflow','guideline','algorithm','appropriateness criteria','quick reference','compendium','diagnostics guidance','care standard','policy','template']))")
sid=rows("insert into sources(name,base_url,notes) values($1,$2,$3) on conflict(name) do update set base_url=excluded.base_url, notes=excluded.notes returning id",
  ['Even Healthcare care standards','internal://even','Internal source: Even Healthcare own care standards, outcome/incentive standards, admission criteria and clinical governance documents, supplied by Vinay Bhardwaj on 16 Dec 2026. Source files on R2 under projects/clinical-pathways/even/.'])[0]['id']
for it in json.load(open('/workspace/clinical-pathways/even/even_items.json')):
    ex=dict(it['extra']); ex['internal']=True
    q("""insert into pathways(source_id,title,specialty,condition,document_type,version_or_date,url,pdf_url,r2_key,summary,full_text,diagnostic_steps,extra,content_hash,retrieved_at)
      values($1,$2,$3,$4,$5,null,$6,null,$7,$8,$9,$10::jsonb,$11::jsonb,$12,now())
      on conflict(url) do update set title=excluded.title,specialty=excluded.specialty,condition=excluded.condition,document_type=excluded.document_type,r2_key=excluded.r2_key,
      summary=excluded.summary,full_text=excluded.full_text,diagnostic_steps=excluded.diagnostic_steps,extra=excluded.extra,content_hash=excluded.content_hash,retrieved_at=now()""",
      [sid,it['title'],it['specialty'],it['condition'],it['document_type'],it['url'],it['r2_key'],it['summary'],it['full_text'],
       json.dumps(it['diagnostic_steps']) if it['diagnostic_steps'] else None,json.dumps(ex),hashlib.sha256(it['full_text'].encode()).hexdigest()])
print('sid',sid)
print(rows("select count(*) n, count(diagnostic_steps) ds, count(full_text) ft, count(r2_key) r2 from pathways where source_id=$1",[sid]))
for term in ['dengue platelet','HerQLes','Kt/V','Glasgow-Blatchford','Physician Index']:
    r=rows("select title, ts_rank(search,websearch_to_tsquery('english',$1)) r from pathways where search @@ websearch_to_tsquery('english',$1) and source_id=$2 order by r desc limit 3",[term,sid])
    print(term,'->',len(r),[x['title'][:60] for x in r])
print(rows("select count(*) from pathways where source_id=$1 and (extra ? 'licence_note' or extra ? 'private_use_only')",[sid]))
