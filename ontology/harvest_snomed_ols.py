"""Harvest SNOMED CT (International) concepts with synonyms + parents from EBI OLS4 v2 (50 per page).
Writes one compact JSONL per page into terminology_src/snomed_pages/ (resumable)."""
import json, os, sys, time, ast, urllib.request, concurrent.futures as cf
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'terminology_src', 'snomed_pages')
URL = 'https://www.ebi.ac.uk/ols4/api/v2/ontologies/snomed/classes?size=50&page=%d'
def aslist(v):
    if v is None: return []
    return v if isinstance(v, list) else [v]
def fetch(p):
    fn = os.path.join(OUT, '%05d.jsonl' % p)
    if os.path.exists(fn): return p, 'skip'
    for a in range(6):
        try:
            with urllib.request.urlopen(urllib.request.Request(URL % p, headers={'User-Agent': 'clinical-pathways-kg/0.2'}), timeout=120) as r:
                d = json.loads(r.read())
            rows = []
            for x in d.get('elements', []):
                labels = [l for l in aslist(x.get('label')) if isinstance(l, str)]
                fsn = x.get('http://www.w3.org/2000/01/rdf-schema#label')
                pt = x.get('http://www.w3.org/2004/02/skos/core#prefLabel')
                alt = [s for s in aslist(x.get('http://www.w3.org/2004/02/skos/core#altLabel')) if isinstance(s, str)]
                par = [s.rsplit('/', 1)[-1] for s in aslist(x.get('directParent')) if isinstance(s, str)]
                rows.append({'c': x.get('shortForm', '').replace('SNOMED_', ''), 'f': fsn if isinstance(fsn, str) else (labels[0] if labels else None),
                             'p': pt if isinstance(pt, str) else (labels[-1] if labels else None), 's': alt, 'pa': par,
                             'o': str(x.get('isObsolete')).lower() == 'true'})
            tmp = fn + '.tmp'
            with open(tmp, 'w') as f:
                for r_ in rows: f.write(json.dumps(r_, ensure_ascii=False) + '\n')
            os.replace(tmp, fn)
            return p, len(rows)
        except Exception as e:
            time.sleep(5 * (a + 1))
    return p, 'fail'
if __name__ == '__main__':
    total = int(sys.argv[1]) if len(sys.argv) > 1 else 7530
    workers = int(sys.argv[2]) if len(sys.argv) > 2 else 16
    t0 = time.time(); done = 0; fails = []
    with cf.ThreadPoolExecutor(workers) as ex:
        for p, n in ex.map(fetch, range(total)):
            done += 1
            if n == 'fail': fails.append(p)
            if done % 200 == 0: print(done, 'pages', round(time.time() - t0), 's', 'fails', len(fails), flush=True)
    print('DONE', done, 'fails', fails[:50], round(time.time() - t0), 's', flush=True)
