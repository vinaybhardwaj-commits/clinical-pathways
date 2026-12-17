import json, glob, sys
sys.path.insert(0, '/workspace/clinical-pathways/pilot')
from merge_lib import clean
def load(m):
    D = {}
    for f in glob.glob('/workspace/clinical-pathways/pilot/out/%s/*.jsonl' % m):
        for l in open(f):
            x = json.loads(l); D[(x['r2_key'], x['page_no'])] = x
    return D
E, F = load('e4b'), load('ft-26b-r7')
def show(key, page, w=70):
    for tag, D in (('E4B', E), ('FT', F)):
        x = D.get(('projects/clinical-pathways/' + key, page)) or D.get((key, page))
        if not x: print(tag, 'missing'); continue
        js = None
        try: js = json.loads(x['output'])
        except Exception: pass
        print('==', tag, 'ok' if js else 'INVALID JSON', x['finish'], 'tok', x['out_tok'])
        if not js: continue
        N, Ed = clean(js)
        print(' ', ' | '.join('%s:%s %s%s' % (n['id'][1:], (n.get('kind') or '?')[0], (n.get('label') or '')[:w].replace('\n', ' '),
              (' {' + (n.get('details') or '')[:40].replace('\n', ' ') + '}') if n.get('details') and n.get('details') != n.get('label') else '') for n in N))
        print('  E:', ' '.join('%s>%s%s' % (str(e['from'])[1:], str(e['to'])[1:], ('(' + (e.get('condition') or '')[:25] + ')') if e.get('condition') else '') for e in Ed))
if __name__ == '__main__':
    for a in sys.argv[1:]:
        k, p = a.rsplit('#', 1); print('#####', a); show(k, int(p))
