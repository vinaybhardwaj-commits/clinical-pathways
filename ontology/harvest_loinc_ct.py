"""Harvest all LOINC items (names + related names) from NLM Clinical Tables loinc_items.
Partitions by LOINC_NUM prefix so each partition stays under the 7,500 offset cap. Output: terminology_src/loinc_items.jsonl"""
import json, os, time, urllib.request, urllib.parse, concurrent.futures as cf
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'terminology_src', 'loinc_items.jsonl')
BASE = 'https://clinicaltables.nlm.nih.gov/api/loinc_items/v3/search?'
EF = 'SHORTNAME,COMPONENT,LONG_COMMON_NAME,RELATEDNAMES2,CONSUMER_NAME,STATUS,CLASS,SYSTEM,PROPERTY,METHOD_TYP'
def get(prefix, offset=0, count=500):
    url = BASE + urllib.parse.urlencode({'terms': '', 'q': 'LOINC_NUM:%s*' % prefix, 'count': count, 'offset': offset,
                                         'df': 'LOINC_NUM,text', 'ef': EF})
    for a in range(6):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                return json.loads(r.read())
        except Exception:
            time.sleep(2 * (a + 1))
    raise RuntimeError('failed ' + prefix)
def plan(prefix):
    total = get(prefix, 0, 1)[0]
    if total <= 7400:
        return [(prefix, total)]
    out = []
    for ch in '-0123456789':
        out += plan(prefix + ch)
    return out
def pull(part):
    prefix, total = part
    recs = []
    for off in range(0, total, 500):
        d = get(prefix, off, 500)
        codes, ef = d[1], d[2] or {}
        for i, c in enumerate(codes):
            recs.append({'code': c, **{k: (v[i] if v else None) for k, v in ef.items()}})
    return recs
if __name__ == '__main__':
    t0 = time.time()
    parts = []
    with cf.ThreadPoolExecutor(11) as ex:
        for p in ex.map(plan, list('0123456789')):
            parts += p
    parts = [p for p in parts if p[1] > 0]
    print('partitions', len(parts), 'expected', sum(t for _, t in parts), flush=True)
    seen = {}
    with cf.ThreadPoolExecutor(12) as ex:
        for recs in ex.map(pull, parts):
            for r in recs:
                seen[r['code']] = r
    with open(OUT, 'w') as f:
        for r in seen.values():
            f.write(json.dumps(r, ensure_ascii=False) + '\n')
    print('DONE', len(seen), round(time.time() - t0), 's', flush=True)
