import json, sys, hashlib
from db import q, rows
name, base, path = sys.argv[1], sys.argv[2], sys.argv[3]
sid = rows("insert into sources(name,base_url) values($1,$2) on conflict(name) do update set base_url=excluded.base_url returning id", [name, base])[0]['id']
items = json.load(open(path)); n = 0
for it in items:
    ft = it.get('full_text')
    h = hashlib.sha256(ft.encode()).hexdigest() if ft else it.get('content_hash')
    q("""insert into pathways(source_id,title,specialty,condition,document_type,version_or_date,url,pdf_url,r2_key,summary,full_text,diagnostic_steps,extra,content_hash,retrieved_at)
      values($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12::jsonb,$13::jsonb,$14,now())
      on conflict(url) do update set title=excluded.title, specialty=coalesce(excluded.specialty,pathways.specialty), condition=coalesce(excluded.condition,pathways.condition),
        document_type=excluded.document_type, version_or_date=coalesce(excluded.version_or_date,pathways.version_or_date), pdf_url=coalesce(excluded.pdf_url,pathways.pdf_url),
        r2_key=coalesce(excluded.r2_key,pathways.r2_key), summary=coalesce(excluded.summary,pathways.summary), full_text=coalesce(excluded.full_text,pathways.full_text),
        diagnostic_steps=coalesce(excluded.diagnostic_steps,pathways.diagnostic_steps), extra=coalesce(pathways.extra,'{}'::jsonb)||coalesce(excluded.extra,'{}'::jsonb),
        content_hash=coalesce(excluded.content_hash,pathways.content_hash), retrieved_at=now()""",
      [sid, it['title'], it.get('specialty'), it.get('condition'), it['document_type'], it.get('version_or_date'), it['url'], it.get('pdf_url'), it.get('r2_key'),
       it.get('summary'), ft, json.dumps(it['diagnostic_steps']) if it.get('diagnostic_steps') is not None else None, json.dumps(it.get('extra') or {}), h])
    n += 1
print(name, n)
