import json, urllib.request, time, concurrent.futures as cf
C=json.load(open('esc_ft/cands.json'))
from db import rows
done={r['url'] for r in rows("select url from pathways where source_id=6 and full_text is not null")}
left=[u for u in C if u not in done]
def get(u):
    for a in range(3):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'mailto:vinay.bhardwaj@even.in'}),timeout=60))
        except Exception as e: time.sleep(3)
def one(u):
    doi=C[u]['doi']; new=[]
    j=get('https://api.openalex.org/works/doi:%s?mailto=vinay.bhardwaj@even.in'%doi)
    if j:
        for l in j.get('locations') or []:
            for k in ('pdf_url','landing_page_url'):
                if l.get(k): new.append(l[k])
        ids=j.get('ids') or {}
        if ids.get('pmcid'): C[u]['pmcid']=ids['pmcid'].rstrip('/').split('/')[-1]
    s=get('https://api.semanticscholar.org/graph/v1/paper/DOI:%s?fields=openAccessPdf,externalIds'%doi)
    if s:
        if (s.get('openAccessPdf') or {}).get('url'): new.append(s['openAccessPdf']['url'])
        if (s.get('externalIds') or {}).get('PubMedCentral'): C[u]['pmcid']='PMC'+s['externalIds']['PubMedCentral']
    pdfs=[p for p in new if p.lower().endswith('.pdf') or '/download' in p or 'bitstream' in p or '/files/' in p]
    rest=[p for p in new if p not in pdfs]
    C[u]['pdfs']=list(dict.fromkeys(pdfs+C[u]['pdfs']+rest))
    return u
with cf.ThreadPoolExecutor(8) as ex: list(ex.map(one,left))
json.dump(C,open('esc_ft/cands.json','w'),indent=1)
for u in left: print(u.split('/')[-1][:28],C[u].get('pmcid'),len(C[u]['pdfs']),[p[:80] for p in C[u]['pdfs'] if 'oup.com' not in p][:6])
