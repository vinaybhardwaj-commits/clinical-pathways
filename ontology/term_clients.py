"""Lightweight clients for open terminology endpoints, with on-disk JSON cache."""
import json, os, time, hashlib, threading, urllib.request, urllib.parse, urllib.error
Q = urllib.parse.quote
CACHE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'cache')
os.makedirs(CACHE, exist_ok=True)
STATS = {}
_lock = threading.Lock()
UA = {'User-Agent': 'clinical-pathways-ontology-pilot/0.1', 'Accept': 'application/json'}

def _get(url, tries=4):
    key = hashlib.sha1(url.encode()).hexdigest()
    p = os.path.join(CACHE, key + '.json')
    if os.path.exists(p):
        return json.load(open(p))
    for a in range(tries):
        t = time.time()
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                d = json.loads(r.read())
            dt = time.time() - t
            host = urllib.parse.urlparse(url).netloc
            with _lock:
                STATS.setdefault(host, []).append(dt)
            json.dump(d, open(p, 'w'))
            return d
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504):
                time.sleep(2 * (a + 1) * (3 if e.code == 429 else 1)); continue
            return {'_error': e.code}
        except Exception as e:
            time.sleep(1.5 * (a + 1))
    return {'_error': 'failed'}

def ols_snomed(term, rows=8):
    d = _get(f'https://www.ebi.ac.uk/ols4/api/search?q={Q(term)}&ontology=snomed&rows={rows}')
    out = []
    for x in (d.get('response') or {}).get('docs', []):
        out.append({'system': 'SNOMED', 'code': x['short_form'].replace('SNOMED_', ''), 'term': x.get('label'), 'iri': x.get('iri')})
    return out

def ols_snomed_detail(code):
    iri = Q(Q(f'http://snomed.info/id/{code}', safe=''), safe='')
    d = _get(f'https://www.ebi.ac.uk/ols4/api/ontologies/snomed/terms?iri=http%3A%2F%2Fsnomed.info%2Fid%2F{code}')
    ts = (d.get('_embedded') or {}).get('terms') or []
    if not ts: return {}
    t = ts[0]
    ann = t.get('annotation') or {}
    return {'preferred': (ann.get('preferred label') or [t.get('label')])[0], 'synonyms': ann.get('alternative label') or [], 'label': t.get('label')}

def ols_snomed_parents(code):
    d = _get(f'https://www.ebi.ac.uk/ols4/api/ontologies/snomed/terms/http%253A%252F%252Fsnomed.info%252Fid%252F{code}/parents')
    ts = (d.get('_embedded') or {}).get('terms') or []
    return [{'code': t['short_form'].replace('SNOMED_', ''), 'label': t.get('label')} for t in ts]

def rxnorm_exact(term):
    d = _get(f'https://rxnav.nlm.nih.gov/REST/rxcui.json?name={Q(term)}&search=2')
    ids = (d.get('idGroup') or {}).get('rxnormId') or []
    out = []
    for i in ids:
        p = _get(f'https://rxnav.nlm.nih.gov/REST/rxcui/{i}/properties.json').get('properties') or {}
        out.append({'system': 'RxNorm', 'code': i, 'term': p.get('name'), 'tty': p.get('tty'), 'match': 'exact'})
    return out

def rxnorm_approx(term, n=5):
    d = _get(f'https://rxnav.nlm.nih.gov/REST/approximateTerm.json?term={Q(term)}&maxEntries={n}&option=1')
    seen, out = set(), []
    for c in (d.get('approximateGroup') or {}).get('candidate', []):
        cui = c.get('rxcui')
        if not cui or cui in seen: continue
        seen.add(cui)
        p = _get(f'https://rxnav.nlm.nih.gov/REST/rxcui/{cui}/properties.json').get('properties') or {}
        if not p.get('name'):  # not a current RxNorm concept
            continue
        out.append({'system': 'RxNorm', 'code': cui, 'term': p.get('name'), 'tty': p.get('tty'), 'match': 'approx', 'score': float(c.get('score', 0))})
    return out

def loinc(term, n=8):
    d = _get(f'https://clinicaltables.nlm.nih.gov/api/loinc_items/v3/search?terms={Q(term)}&maxList={n}&df=LOINC_NUM,LONG_COMMON_NAME')
    if not isinstance(d, list) or len(d) < 4: return []
    return [{'system': 'LOINC', 'code': r[0], 'term': r[1]} for r in d[3]]

def icd10cm(term, n=6):
    d = _get(f'https://clinicaltables.nlm.nih.gov/api/icd10cm/v3/search?sf=code,name&terms={Q(term)}&maxList={n}')
    if not isinstance(d, list) or len(d) < 4: return []
    return [{'system': 'ICD10', 'code': r[0], 'term': r[1]} for r in d[3]]

def nlm_conditions(term, n=6):
    d = _get(f'https://clinicaltables.nlm.nih.gov/api/conditions/v3/search?terms={Q(term)}&maxList={n}&df=primary_name,icd10cm_codes&ef=synonyms,consumer_name')
    if not isinstance(d, list) or len(d) < 4: return []
    ex = d[2] or {}
    out = []
    for i, r in enumerate(d[3]):
        syn = (ex.get('synonyms') or [[]])[i] if ex.get('synonyms') else []
        cons = (ex.get('consumer_name') or [None] * len(d[3]))[i] if ex.get('consumer_name') else None
        out.append({'system': 'ICD10', 'code': r[1] or None, 'term': r[0], 'synonyms': (syn or []) + ([cons] if cons else []), 'via': 'nlm_conditions'})
    return out
