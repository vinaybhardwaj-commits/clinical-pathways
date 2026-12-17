import json, time, urllib.request, urllib.parse, statistics
UA={'User-Agent':'clinical-pathways-ontology-pilot/0.1','Accept':'application/json'}
def get(url, timeout=30):
    t=time.time()
    try:
        req=urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=timeout) as r:
            b=r.read(); return r.status, time.time()-t, b
    except urllib.error.HTTPError as e:
        return e.code, time.time()-t, e.read()[:300]
    except Exception as e:
        return 'ERR:'+type(e).__name__+':'+str(e)[:120], time.time()-t, b''
Q=urllib.parse.quote
tests = {
 'snowstorm_browser': lambda q: f"https://browser.ihtsdotools.org/snowstorm/snomed-ct/browser/MAIN/descriptions?term={Q(q)}&conceptActive=true&groupByConcept=true&limit=5",
 'snowstorm_public': lambda q: f"https://snowstorm.ihtsdotools.org/snowstorm/snomed-ct/browser/MAIN/descriptions?term={Q(q)}&conceptActive=true&groupByConcept=true&limit=5",
 'ols4_snomed': lambda q: f"https://www.ebi.ac.uk/ols4/api/search?q={Q(q)}&ontology=snomed&rows=5",
 'ols4_mondo': lambda q: f"https://www.ebi.ac.uk/ols4/api/search?q={Q(q)}&ontology=mondo&rows=5",
 'nlm_conditions': lambda q: f"https://clinicaltables.nlm.nih.gov/api/conditions/v3/search?terms={Q(q)}&maxList=5&df=primary_name,icd10cm_codes",
 'nlm_procedures': lambda q: f"https://clinicaltables.nlm.nih.gov/api/procedures/v3/search?terms={Q(q)}&maxList=5",
 'rxnav_rxcui': lambda q: f"https://rxnav.nlm.nih.gov/REST/rxcui.json?name={Q(q)}&search=2",
 'rxnav_approx': lambda q: f"https://rxnav.nlm.nih.gov/REST/approximateTerm.json?term={Q(q)}&maxEntries=5",
 'nlm_rxterms': lambda q: f"https://clinicaltables.nlm.nih.gov/api/rxterms/v3/search?terms={Q(q)}&maxList=5",
 'nlm_loinc': lambda q: f"https://clinicaltables.nlm.nih.gov/api/loinc_items/v3/search?terms={Q(q)}&maxList=5",
 'nlm_icd10cm': lambda q: f"https://clinicaltables.nlm.nih.gov/api/icd10cm/v3/search?sf=code,name&terms={Q(q)}&maxList=5",
}
terms = ['myocardial infarction','aspirin','hemoglobin','diabetes mellitus','ECG','troponin']
out={}
for name, f in tests.items():
    res=[]
    for t in terms[:3]:
        st, dt, b = get(f(t))
        res.append((t, st, round(dt,2), len(b)))
    st, dt, b = get(f(terms[0]))
    snippet = b[:400].decode('utf-8','replace').replace('\n',' ')
    out[name]=res
    print(name, res)
    print('    ', snippet[:380])
