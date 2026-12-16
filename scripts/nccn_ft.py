import os, re, json, subprocess, hashlib, sys, concurrent.futures as cf
sys.path.insert(0,'/workspace/clinical-pathways')
from db import q, rows
RC=['rclone','--config','/home/box/.config/tailnet-box/rclone.conf']
D=os.path.expanduser('~/Downloads/nccn')
db={r['pdf_url'].rsplit('/',1)[-1]:r for r in rows("select id,url,pdf_url,title from pathways where source_id=2 and pdf_url is not null")}
def one(fn):
    f=os.path.join(D,fn); r=db.get(fn)
    if not r: return fn,False,'no matching row'
    if open(f,'rb').read(5)!=b'%PDF-': return fn,False,'not a PDF'
    info=subprocess.run(['pdfinfo',f],capture_output=True,text=True).stdout
    m=re.search(r'Pages:\s+(\d+)',info); pages=int(m.group(1)) if m else None
    t=subprocess.run(['pdftotext','-layout',f,'-'],capture_output=True,text=True).stdout
    t=re.sub(r'[ \t]+\n','\n',t).replace('\x00','').strip()
    if len(re.sub(r'\s','',t))<2000: return fn,False,'little/no text (%d chars)'%len(t)
    h=hashlib.sha256(open(f,'rb').read()).hexdigest()
    key='projects/clinical-pathways/nccn/'+fn
    if subprocess.run(RC+['copyto',f,'box:tailnet-box/'+key]).returncode!=0: return fn,False,'R2 upload failed'
    ex={'pdf_download_ok':True,'pdf_pages':pages,'pdf_text_extracted':True,'full_text_truncated':len(t)>400000,'full_text_chars':len(t)}
    q("""update pathways set full_text=$2, r2_key=$3, content_hash=$4, retrieved_at=now(),
         extra=(coalesce(extra,'{}'::jsonb) - 'catalogue_only' - 'reason' - 'licence_note' - 'private_use_only') || $5::jsonb where id=$1""",
      [r['id'],t[:400000],key,h,json.dumps(ex)])
    os.remove(f)
    return fn,True,'%s pages, %d chars'%(pages,len(t))
fs=sorted(x for x in os.listdir(D) if x.lower().endswith('.pdf'))
res=[]
with cf.ThreadPoolExecutor(8) as ex:
    for fn,ok,msg in ex.map(one,fs):
        res.append((fn,ok,msg))
        if not ok: print('FAIL',fn,msg,flush=True)
print('ok',sum(1 for x in res if x[1]),'of',len(res))
print('unmatched rows',[k for k in db if k not in fs])
