import json, urllib.request, re, time, sys
d=json.load(open('esc_items.json'))
fix={'dyslipidaemias':'10.1093/eurheartj/ehaf190','elevated-blood-pressure-and-hypertension':'10.1093/eurheartj/ehae178','endocarditis':'10.1093/eurheartj/ehad193','non-cardiac-surgery':'10.1093/eurheartj/ehac270','adult-congenital-heart-disease':'10.1093/eurheartj/ehaa554','sports-cardiology-and-exercise':'10.1093/eurheartj/ehaa605','neonatal-electrocardiogram':'10.1053/euhj.2002.3274','cvd-prevention':'10.1093/eurheartj/ehab484'}
m={}
for it in d:
    slug=it['url'].rstrip('/').split('/')[-1]
    doi=fix.get(slug)
    if not doi:
        mm=re.search(r'(10\.\d+/[^/?#]+/[a-z0-9.]+)',it['extra'].get('ehj_url',''))
        doi=mm.group(1) if mm else None
    t='?'
    for a in range(4):
        try:
            j=json.load(urllib.request.urlopen('https://api.crossref.org/works/'+doi+'?mailto=vinay.bhardwaj@even.in',timeout=60))['message']; t=(j.get('title') or [''])[0][:80]; break
        except Exception as e: t=str(e); time.sleep(3)
    m[it['url']]=doi
    print(slug[:30],doi,'|',t, flush=True)
    time.sleep(0.5)
json.dump(m,open('esc_ft/dois.json','w'),indent=1)
