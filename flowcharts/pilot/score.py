import json, sys, glob
sys.path.insert(0, '/workspace/clinical-pathways/pilot')
from merge_lib import clean, merge
S = json.load(open('/workspace/clinical-pathways/pilot/selected.json'))
def load(m):
    D = {}
    for f in glob.glob('/workspace/clinical-pathways/pilot/out/%s/*.jsonl' % m):
        for l in open(f):
            x = json.loads(l); D[(x['r2_key'], x['page_no'])] = x
    return D
OUT = {'e4b': load('e4b'), 'ft': load('ft-26b-r7')}
def js_of(m, s):
    x = OUT[m][(s['key'], s['page'])] if (s['key'], s['page']) in OUT[m] else OUT[m][('projects/clinical-pathways/' + s['key'], s['page'])]
    try: return json.loads(x['output'])
    except Exception: return None
R = [json.loads(l) for l in open('/workspace/clinical-pathways/pilot/reviews.jsonl')]
def nid(i): return 'n%d' % i
tot = {}
def add(name, **kw):
    t = tot.setdefault(name, dict(pages=0, ref_n=0, ref_e=0, pred_n=0, corr_n=0, pred_e=0, corr_e=0, invalid=0, empty=0, halluc=0, usable=0))
    for k, v in kw.items(): t[k] += v
def single(m, rv, s):
    js = js_of(m, s); N, E = clean(js) if js else ([], [])
    J = rv[m]; corr = min(len(J['correct']), rv['ref_n']); ce = min(len(J['edges_ok']), rv['ref_e'])
    nrec = corr / rv['ref_n']; erec = ce / rv['ref_e']
    add(m, pages=1, ref_n=rv['ref_n'], ref_e=rv['ref_e'], pred_n=len(N), corr_n=corr, pred_e=len(E), corr_e=ce,
        invalid=int(js is None), empty=int(js is not None and not N), halluc=len(J['halluc']), usable=int(nrec >= .85 and erec >= .8 and len(J['halluc']) == 0 and J.get('wrong_thresholds', 0) == 0))
    return nrec, erec
def merged_eval(rv, s, mode, pref='B'):
    jsA, jsB = js_of('e4b', s), js_of('ft', s)
    okA = jsA is not None and clean(jsA)[0]; okB = jsB is not None and clean(jsB)[0]
    if mode == 'fallback':
        if pref == 'B': use = 'ft' if okB else ('e4b' if okA else None)
        else: use = 'e4b' if okA else ('ft' if okB else None)
        name = 'fallback_' + pref
        if use is None:
            add(name, pages=1, ref_n=rv['ref_n'], ref_e=rv['ref_e'], invalid=1); return
        js = jsA if use == 'e4b' else jsB; N, E = clean(js); J = rv[use]
        corr = min(len(J['correct']), rv['ref_n']); ce = min(len(J['edges_ok']), rv['ref_e'])
        add(name, pages=1, ref_n=rv['ref_n'], ref_e=rv['ref_e'], pred_n=len(N), corr_n=corr, pred_e=len(E), corr_e=ce, halluc=len(J['halluc']),
            usable=int(corr / rv['ref_n'] >= .85 and ce / rv['ref_e'] >= .8 and not J['halluc'] and J.get('wrong_thresholds', 0) == 0))
        return use
    nodes, edges = merge(jsA if okA else None, jsB if okB else None, pref=pref, rule=mode)
    # true identity via union-find over 'same' pairs among correct nodes
    par = {}
    def f(x):
        par.setdefault(x, x)
        while par[x] != x: x = par[x]
        return x
    for a, b in rv['same']: par[f(('e4b', nid(a)))] = f(('ft', nid(b)))
    cA = {nid(i) for i in rv['e4b']['correct']}; cB = {nid(i) for i in rv['ft']['correct']}
    hA = {nid(i) for i in rv['e4b']['halluc']}; hB = {nid(i) for i in rv['ft']['halluc']}
    ident = {}; seen = set(); corr = 0; hal = 0
    for n in nodes:
        ids = []
        if n['src'].get('e4b') in cA: ids.append(f(('e4b', n['src']['e4b'])))
        if n['src'].get('ft') in cB: ids.append(f(('ft', n['src']['ft'])))
        if ids:
            ident[n['id']] = ids[0]
            if ids[0] not in seen: seen.add(ids[0]); corr += 1
        elif n['src'].get('e4b') in hA or n['src'].get('ft') in hB: hal += 1
    okE = {'e4b': set(rv['e4b']['edges_ok']), 'ft': set(rv['ft']['edges_ok'])}
    eseen = set(); ce = 0
    for e in edges:
        good = False
        for tag, (a, b) in e['src'].items():
            if '%s>%s' % (a[1:], b[1:]) in okE[tag]: good = True
        if good:
            k = (ident.get(e['from'], e['from']), ident.get(e['to'], e['to']))
            if k not in eseen: eseen.add(k); ce += 1
    name = '%s_%s' % (mode, pref)
    wt = rv['e4b'].get('wrong_thresholds', 0) if okA else 0
    add(name, pages=1, ref_n=rv['ref_n'], ref_e=rv['ref_e'], pred_n=len(nodes), corr_n=min(corr, rv['ref_n']), pred_e=len(edges), corr_e=min(ce, rv['ref_e']),
        invalid=int(not okA and not okB), halluc=hal, usable=int(min(corr, rv['ref_n']) / rv['ref_n'] >= .85 and min(ce, rv['ref_e']) / rv['ref_e'] >= .8 and hal == 0 and wt == 0))
    return dict(nodes=nodes, edges=edges)
uniq = {'e4b': 0, 'ft': 0}; perpage = []
for rv in R:
    s = S[rv['idx']]
    a = single('e4b', rv, s); b = single('ft', rv, s)
    pairedA = {x for x, _ in rv['same']}; pairedB = {y for _, y in rv['same']}
    ua = len([i for i in rv['e4b']['correct'] if i not in pairedA]); ub = len([i for i in rv['ft']['correct'] if i not in pairedB])
    uniq['e4b'] += ua; uniq['ft'] += ub
    perpage.append((rv['idx'], s['source'], round(a[0], 2), round(a[1], 2), round(b[0], 2), round(b[1], 2), ua, ub))
    for mode in ('union', 'pref_plus_connected'):
        for pref in ('A', 'B'): merged_eval(rv, s, mode, pref)
    merged_eval(rv, s, 'fallback', 'A'); merged_eval(rv, s, 'fallback', 'B')
print('per page (idx, src, e4b nodeRec, e4b edgeRec, ft nodeRec, ft edgeRec, e4b-only correct, ft-only correct)')
for p in perpage: print(p)
print('unique correct nodes', uniq)
print('%-26s %5s %7s %7s %7s %7s %7s %5s %5s %6s' % ('variant', 'pages', 'nodeRec', 'nodePrc', 'edgeRec', 'edgePrc', 'F1n', 'inval', 'hall', 'usable'))
for k, t in tot.items():
    nr = t['corr_n'] / t['ref_n']; npr = t['corr_n'] / max(1, t['pred_n']); er = t['corr_e'] / t['ref_e']; ep = t['corr_e'] / max(1, t['pred_e'])
    print('%-26s %5d %7.2f %7.2f %7.2f %7.2f %7.2f %5d %5d %6d' % (k, t['pages'], nr, npr, er, ep, 2 * nr * npr / max(1e-9, nr + npr), t['invalid'] + t['empty'], t['halluc'], t['usable']))
json.dump(tot, open('/workspace/clinical-pathways/pilot/scores.json', 'w'))
