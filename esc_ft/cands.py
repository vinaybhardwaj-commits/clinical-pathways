import json, urllib.request, urllib.parse, time, concurrent.futures as cf
m=json.load(open('esc_ft/dois.json'))
def get(u):
    for a in range(4):
        try: return json.load(urllib.request.urlopen(u,timeout=60))
        except urllib.error.HTTPError as e:
            if e.code==429: time.sleep(5*(a+1)); continue
            return None
        except Exception: time.sleep(2)
def one(kv):
    url,doi=kv
    c={'doi':doi,'pdfs':[],'pmcid':None}
    j=get('https://api.unpaywall.org/v2/%s?email=vinay.bhardwaj@even.in'%doi)
    if j:
        c['is_oa']=j.get('is_oa')
        for l in j.get('oa_locations') or []:
            if l.get('url_for_pdf'): c['pdfs'].append(l['url_for_pdf'])
            elif l.get('url'): c['pdfs'].append(l['url'])
    e=get('https://www.ebi.ac.uk/europepmc/webservices/rest/search?'+urllib.parse.urlencode({'query':'DOI:"%s"'%doi,'format':'json','resultType':'lite'}))
    if e:
        for r in e.get('resultList',{}).get('result',[]):
            if r.get('pmcid'): c['pmcid']=r['pmcid']
    return url,c
with cf.ThreadPoolExecutor(16) as ex: res=dict(ex.map(one,m.items()))
json.dump(res,open('esc_ft/cands.json','w'),indent=1)
for u,c in res.items(): print(u.split('/')[-1][:28],c['doi'][-8:],c.get('is_oa'),c['pmcid'],len(c['pdfs']),[p[:70] for p in c['pdfs'][:3]])
