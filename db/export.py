# Export sources and pathways from the live DB to gzipped JSONL (the search column is left out; it is generated).
# Usage: python3 db/export.py <out_dir>   (uses the clinical-pathways db.py helper, which reads the connection string from a private env file)
import gzip, json, os, sys
sys.path.insert(0, '/workspace/clinical-pathways')
from db import rows
out = sys.argv[1]; os.makedirs(out, exist_ok=True)
COLS = {'sources': 'id,name,base_url,licence_summary,licence_url,notes',
        'pathways': 'id,source_id,title,specialty,condition,document_type,version_or_date,url,pdf_url,r2_key,summary,full_text,diagnostic_steps,extra,retrieved_at,content_hash'}
LIMIT = 40 * 1024 * 1024  # compressed bytes per part, approx
counts = {}
for t, cols in COLS.items():
    part, n, last = 0, 0, 0
    newf = lambda p: gzip.GzipFile(os.path.join(out, '%s.part%03d.jsonl.gz' % (t, p)), 'wb', mtime=0)
    f = newf(part)
    while True:
        rs = rows('select %s from %s where id > $1 order by id limit 20' % (cols, t), [last])
        if not rs: break
        for r in rs:
            f.write((json.dumps(r, ensure_ascii=False) + '\n').encode('utf-8')); n += 1; last = int(r['id'])
        f.flush()
        if f.fileobj.tell() > LIMIT:
            f.close(); part += 1; f = newf(part)
    f.close()
    counts[t] = n
json.dump(counts, open(os.path.join(out, 'counts.json'), 'w'), indent=1)
print(counts)
