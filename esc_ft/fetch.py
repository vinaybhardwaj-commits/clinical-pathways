import json, re, subprocess, hashlib, os, sys, time, urllib.parse, concurrent.futures as cf
sys.path.insert(0,'/workspace/clinical-pathways')
from db import q, rows
RC=['rclone','--config','/home/box/.config/tailnet-box/rclone.conf']
TMP='/tmp/cp_esc'; os.makedirs(TMP,exist_ok=True)
C=json.load(open('esc_ft/cands.json'))
items={i['url']:i for i in json.load(open('esc_items.json'))}
only=set(sys.argv[1:])
UA='Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36'
STOP=set('the for of and in with on esc guidelines guideline management developed collaboration patients 2018 2019 2020 2021 2022 2023 2024 2025 2026 eacts eas ers diagnosis'.split())
def kw(t): return [w for w in re.findall(r'[a-z]+',t.lower()) if w not in STOP and len(w)>3][:4]
def curl(u,f):
    r=subprocess.run(['curl','-sSL','--retry','2','--max-time','600','-A',UA,'-H','Accept: application/pdf,text/html;q=0.9,*/*;q=0.8','-o',f,'-w','%{http_code} %{url_effective}',u],capture_output=True,text=True)
    return r.stdout
def ispdf(f): 
    try: return open(f,'rb').read(5)==b'%PDF-'
    except: return False
def links(html,base):
    out=[]
    for h in re.findall(r'href="([^"]+)"',html):
        h=h.replace('&amp;','&')
        if re.search(r'\.pdf($|\?)|/download/|/bitstream/|/ws/files/|/retrieve/|/files/\d',h,re.I): out.append(urllib.parse.urljoin(base,h))
    return list(dict.fromkeys(out))[:6]
def check(f,t):
    first=subprocess.run(['pdftotext','-l','4',f,'-'],capture_output=True,text=True).stdout.lower()
    k=kw(t); hit=sum(1 for w in k if w in first)
    return hit>=max(1,len(k)-1), k, hit
def one(url):
    it=items[url]; c=C[url]; slug=url.rstrip('/').split('/')[-1]
    f=os.path.join(TMP,slug+'.pdf'); tried=[]
    title=it['title']
    cands=[p for p in c['pdfs'] if 'academic.oup.com' not in p and 'scopus' not in p]+[p for p in c['pdfs'] if 'academic.oup.com' in p]
    if c.get('pmcid'): cands.insert(0,'https://europepmc.org/articles/%s?pdf=render'%c['pmcid'])
    queue=list(cands); seen=set(); got=None
    while queue and len(seen)<30:
        u=queue.pop(0)
        if u in seen: continue
        seen.add(u)
        st=curl(u,f)
        if ispdf(f):
            ok,k,hit=check(f,title)
            if ok: got=u; break
            tried.append('%s nomatch %s'%(u[:60],hit))
        else:
            tried.append('%s %s'%(u[:60],st.split(' ')[0]))
            try: html=open(f,'r',errors='ignore').read()
            except: html=''
            if '<html' in html.lower()[:5000] or '<!doctype' in html.lower()[:200]:
                for l in links(html,st.split(' ',1)[-1] if ' ' in st else u): 
                    if l not in seen: queue.insert(0,l)
        if os.path.exists(f): os.remove(f)
    if not got:
        if os.path.exists(f): os.remove(f)
        return url,False,tried
    try:
        h=hashlib.sha256(open(f,'rb').read()).hexdigest()
        info=subprocess.run(['pdfinfo',f],capture_output=True,text=True).stdout
        m=re.search(r'Pages:\s+(\d+)',info); pages=int(m.group(1)) if m else None
        t=subprocess.run(['pdftotext','-layout',f,'-'],capture_output=True,text=True).stdout
        t=re.sub(r'[ \t]+\n','\n',t).replace('\x00','').strip()
        text=t[:400000] if len(re.sub(r'\s','',t))>200 else None
        key='projects/clinical-pathways/esc/%s.pdf'%slug
        r2=key if subprocess.run(RC+['copyto',f,'box:tailnet-box/'+key]).returncode==0 else None
    finally:
        if os.path.exists(f): os.remove(f)
    ex={'doi':c['doi'],'pdf_source':got,'pdf_download_ok':True,'pdf_pages':pages,'pdf_text_extracted':bool(text),'full_text_truncated':len(t)>400000}
    q("""update pathways set pdf_url=$2, r2_key=coalesce($3,r2_key), full_text=coalesce($4,full_text), content_hash=$5, retrieved_at=now(),
        extra=(coalesce(extra,'{}'::jsonb) - 'licence_note' - 'private_use_only' - 'reason' - 'catalogue_only') || $6::jsonb where url=$1""",
      [url,got,r2,text,h,json.dumps(ex)])
    return url,bool(text and r2),[got,pages,len(t)]
todo=[u for u in C if not only or u.rstrip('/').split('/')[-1] in only]
with cf.ThreadPoolExecutor(16) as ex:
    for url,ok,info in ex.map(one,todo):
        print(ok,url.split('/')[-1][:30],json.dumps(info)[:400],flush=True)
