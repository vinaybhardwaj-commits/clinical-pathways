# usage: pdf_load.py "<source name>" <base_url> <items.json> <r2 subfolder>
import json, re, subprocess, hashlib, os, sys, time
from db import q, rows
name, base, path, sub = sys.argv[1:5]
RC = ['rclone','--config','/home/box/.config/tailnet-box/rclone.conf']
TMP = '/tmp/cp_' + sub + '_b'; os.makedirs(TMP, exist_ok=True)
sid = rows("insert into sources(name,base_url) values($1,$2) on conflict(name) do update set base_url=excluded.base_url returning id", [name, base])[0]['id']
have = {r['url']: r for r in rows("select url, r2_key from pathways where source_id=$1", [sid])}
def slug(s): return re.sub(r'[^a-z0-9]+','-',s.lower()).strip('-')[:90]
log = open(sub + '_b_pdf_log.txt', 'a')
for it in json.load(open(path)):
    r2 = None; text = None; h = None; pages = None; ok = None
    if it.get('pdf_url') and not (have.get(it['url']) or {}).get('r2_key'):
        f = os.path.join(TMP, slug(it['title']) + '.pdf')
        ok = subprocess.run(['curl','-sSfL','--retry','3','--max-time','600','-A','Mozilla/5.0 (clinical pathway research catalogue)','-o',f,it['pdf_url']]).returncode == 0
        if ok:
            h = hashlib.sha256(open(f,'rb').read()).hexdigest()
            info = subprocess.run(['pdfinfo', f], capture_output=True, text=True).stdout
            m = re.search(r'Pages:\s+(\d+)', info); pages = int(m.group(1)) if m else None
            t = subprocess.run(['pdftotext','-layout',f,'-'], capture_output=True, text=True).stdout
            t = re.sub(r'[ \t]+\n','\n', t).replace('\x00','').strip()
            text = t[:400000] if len(re.sub(r'\s','',t)) > 200 else None
            key = 'projects/clinical-pathways/%s/%s.pdf' % (sub, slug(it['title']))
            if subprocess.run(RC + ['copyto', f, 'box:tailnet-box/' + key]).returncode == 0: r2 = key
        if os.path.exists(f): os.remove(f)
        time.sleep(1)
    ex = dict(it.get('extra') or {}); 
    if ok is not None: ex.update({'pdf_download_ok': ok, 'pdf_pages': pages, 'pdf_text_extracted': bool(text)})
    q("""insert into pathways(source_id,title,specialty,condition,document_type,version_or_date,url,pdf_url,r2_key,summary,full_text,diagnostic_steps,extra,content_hash,retrieved_at)
      values($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12::jsonb,$13::jsonb,$14,now())
      on conflict(url) do update set title=excluded.title, specialty=excluded.specialty, condition=excluded.condition, document_type=excluded.document_type,
        version_or_date=excluded.version_or_date, pdf_url=excluded.pdf_url, r2_key=coalesce(excluded.r2_key,pathways.r2_key), summary=coalesce(excluded.summary,pathways.summary),
        full_text=coalesce(excluded.full_text,pathways.full_text), diagnostic_steps=coalesce(excluded.diagnostic_steps,pathways.diagnostic_steps),
        extra=coalesce(pathways.extra,'{}'::jsonb)||excluded.extra, content_hash=coalesce(excluded.content_hash,pathways.content_hash), retrieved_at=now()""",
      [sid, it['title'], it.get('specialty'), it.get('condition'), it['document_type'], it.get('version_or_date'), it['url'], it.get('pdf_url'), r2,
       it.get('summary'), it.get('full_text') or text, json.dumps(it['diagnostic_steps']) if it.get('diagnostic_steps') else None, json.dumps(ex), h])
    log.write('%s\t%s\t%s\n' % (ok, r2, it['title'])); log.flush()
print('done', name)
