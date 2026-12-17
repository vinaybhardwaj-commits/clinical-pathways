"""Map RxNorm brand names (BN) to ingredients (IN/MIN) via RxNav related.json. Output: terminology_src/rxnorm_bn_in.json"""
import json, os, time, urllib.request, concurrent.futures as cf
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, 'terminology_src')
def rel(cui):
    url = 'https://rxnav.nlm.nih.gov/REST/rxcui/%s/related.json?tty=IN+MIN' % cui
    for a in range(5):
        try:
            with urllib.request.urlopen(url, timeout=30) as r:
                d = json.loads(r.read())
            out = []
            for g in d.get('relatedGroup', {}).get('conceptGroup', []) or []:
                for c in g.get('conceptProperties', []) or []:
                    out.append(c['rxcui'])
            return cui, out
        except Exception:
            time.sleep(1 + a)
    return cui, None
if __name__ == '__main__':
    m = json.load(open(os.path.join(SRC, 'rxnorm_allconcepts.json')))['minConceptGroup']['minConcept']
    bns = [x['rxcui'] for x in m if x['tty'] == 'BN']
    res = {}
    with cf.ThreadPoolExecutor(12) as ex:
        for cui, out in ex.map(rel, bns):
            res[cui] = out
    json.dump(res, open(os.path.join(SRC, 'rxnorm_bn_in.json'), 'w'))
    print('DONE', len(res), sum(1 for v in res.values() if v), 'mapped')
