import json, re, subprocess, hashlib, os, time, sys
from db import q, rows
RC = ['rclone','--config','/home/box/.config/tailnet-box/rclone.conf']
TMP = '/tmp/cp_icmr'; os.makedirs(TMP, exist_ok=True)
sid = rows("insert into sources(name,base_url) values('ICMR Standard Treatment Workflows','https://www.icmr.gov.in/standard-treatment-workflows-stws') on conflict(name) do update set base_url=excluded.base_url returning id")[0]['id']
items = json.load(open('icmr_items.json'))
def slug(s): return re.sub(r'[^a-z0-9]+','-',s.lower()).strip('-')[:90]
done = {r['url'] for r in rows("select url from pathways where source_id=$1 and r2_key is not null", [sid])}
log = open('icmr_log.txt','a')
for i, it in enumerate(items):
    title = it['title'].replace('*','').strip()
    spec = it['specialty'].replace('*','').strip()
    url = it['pdf']
    if url in done: continue
    s = slug(spec) + '--' + slug(title)
    key = 'projects/clinical-pathways/icmr/%s.pdf' % s
    f = os.path.join(TMP, s + '.pdf')
    ok = subprocess.run(['curl','-sSfL','--retry','3','-A','Mozilla/5.0 (research catalogue; contact via even.in)','-o',f,url]).returncode == 0
    text = None; pages = None; h = None; r2 = None
    if ok:
        h = hashlib.sha256(open(f,'rb').read()).hexdigest()
        try:
            info = subprocess.run(['pdfinfo', f], capture_output=True, text=True).stdout
            m = re.search(r'Pages:\s+(\d+)', info); pages = int(m.group(1)) if m else None
        except Exception: pass
        t = subprocess.run(['pdftotext','-layout',f,'-'], capture_output=True, text=True).stdout
        t = re.sub(r'[ \t]+\n','\n', t).replace('\x00','').strip()
        text = t if len(re.sub(r'\s','',t)) > 200 else None
        if subprocess.run(RC + ['copyto', f, 'box:tailnet-box/' + key]).returncode == 0: r2 = key
        os.remove(f)
    comp = it.get('compendium')
    q("""insert into pathways(source_id,title,specialty,condition,document_type,version_or_date,url,pdf_url,r2_key,full_text,content_hash,extra,retrieved_at)
         values($1,$2,$3,$4,$5,$6,$7,$7,$8,$9,$10,$11,now())
         on conflict(url) do update set title=excluded.title,specialty=excluded.specialty,condition=excluded.condition,document_type=excluded.document_type,
         version_or_date=excluded.version_or_date,r2_key=excluded.r2_key,full_text=excluded.full_text,content_hash=excluded.content_hash,extra=excluded.extra,retrieved_at=now()""",
      [sid, title, spec, None if comp else title, 'compendium' if comp else 'workflow', it['volume'], url, r2,
       None if comp else (text[:400000] if text else None), h,
       json.dumps({'volume': it['volume'], 'pages': pages, 'listed_size': it.get('size'), 'text_extracted': bool(text), 'download_ok': ok})])
    log.write('%d\t%s\t%s\t%s\t%s\n' % (i, ok, bool(text), r2, title)); log.flush()
    time.sleep(1)
print('done')
