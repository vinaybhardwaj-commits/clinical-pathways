import re, json
from difflib import SequenceMatcher
def norm(s): return ' '.join(re.findall(r'[a-z0-9<>=%.]+', (s or '').lower()))
def sim(a, b):
    la, lb = norm(a.get('label')), norm(b.get('label'))
    if not la or not lb: return 0
    ta, tb = set(la.split()), set(lb.split())
    j = len(ta & tb) / max(1, len(ta | tb))
    r = SequenceMatcher(None, la, lb).ratio()
    # label vs other's label+details containment
    da = norm((a.get('label') or '') + ' ' + (a.get('details') or '')); db = norm((b.get('label') or '') + ' ' + (b.get('details') or ''))
    c = 0
    if len(la) > 8 and la in db: c = 0.8
    if len(lb) > 8 and lb in da: c = max(c, 0.8)
    return max(j, r, c)
def clean(js):
    if not js: return [], []
    seen = set(); N = []
    for n in js.get('nodes', []):
        k = str(n.get('id', '')).strip()
        if k and k not in seen: seen.add(k); N.append(n)
    ks = {n['id'] for n in N}
    E = [e for e in js.get('edges', []) if str(e.get('from')) in ks and str(e.get('to')) in ks]
    return N, E
def match(NA, NB, thr=0.6):
    pairs = sorted(((sim(a, b), a['id'], b['id']) for a in NA for b in NB), reverse=True)
    ua, ub, M = set(), set(), {}
    for s, ia, ib in pairs:
        if s < thr: break
        if ia in ua or ib in ub: continue
        ua.add(ia); ub.add(ib); M[ia] = ib
    return M
def merge(jsA, jsB, pref='B', tagA='e4b', tagB='ft', rule='union'):
    """A=e4b, B=ft. returns merged nodes/edges with provenance."""
    NA, EA = clean(jsA); NB, EB = clean(jsB)
    M = match(NA, NB); Minv = {v: k for k, v in M.items()}
    nodes = []; idmapA = {}; idmapB = {}
    bA = {n['id']: n for n in NA}; bB = {n['id']: n for n in NB}
    k = 0
    for a in NA:
        k += 1; mid = 'm%d' % k; idmapA[a['id']] = mid
        if a['id'] in M:
            b = bB[M[a['id']]]; idmapB[b['id']] = mid
            P, O = (b, a) if pref == 'B' else (a, b)
            det = max([P.get('details') or '', O.get('details') or ''], key=len)
            nodes.append(dict(id=mid, kind=P.get('kind'), label=P.get('label'), details=det, provenance='both',
                              agreement='agree' if a.get('kind') == b.get('kind') else 'kind_conflict', src={tagA: a['id'], tagB: b['id']}))
        else:
            nodes.append(dict(id=mid, kind=a.get('kind'), label=a.get('label'), details=a.get('details') or '', provenance=tagA, agreement='single', src={tagA: a['id']}))
    for b in NB:
        if b['id'] in idmapB: continue
        k += 1; mid = 'm%d' % k; idmapB[b['id']] = mid
        nodes.append(dict(id=mid, kind=b.get('kind'), label=b.get('label'), details=b.get('details') or '', provenance=tagB, agreement='single', src={tagB: b['id']}))
    edges = {}
    for tag, E, mp in ((tagA, EA, idmapA), (tagB, EB, idmapB)):
        for e in E:
            f, t = mp.get(str(e['from'])), mp.get(str(e['to']))
            if not f or not t or f == t: continue
            key = (f, t); c = e.get('condition') or ''
            if key in edges:
                x = edges[key]
                if tag not in x['prov']:
                    x['prov'].append(tag); x['src'][tag] = [str(e['from']), str(e['to'])]
                    if norm(x['cond'].get(tagA, '')) != norm(c) and x['cond'].get(tagA) is not None:
                        x['agreement'] = 'condition_conflict'
                    else: x['agreement'] = 'agree'
                    x['cond'][tag] = c
            else:
                edges[key] = dict(prov=[tag], cond={tag: c}, agreement='single', src={tag: [str(e['from']), str(e['to'])]})
    E = []
    for (f, t), x in edges.items():
        prov = 'both' if len(x['prov']) == 2 else x['prov'][0]
        cond = x['cond'].get(tagB if pref == 'B' else tagA, x['cond'].get(x['prov'][0]))
        E.append(dict(**{'from': f, 'to': t}, condition=cond, provenance=prov, agreement=x['agreement'], alt_conditions=x['cond'], src=x['src']))
    if rule == 'pref_plus_connected':
        # keep preferred model's nodes + other-model nodes that connect via an edge to a 'both' node
        keep = set()
        ptag = tagB if pref == 'B' else tagA
        for n in nodes:
            if n['provenance'] in ('both', ptag): keep.add(n['id'])
        bothids = {n['id'] for n in nodes if n['provenance'] == 'both'}
        for e in E:
            if e['from'] in bothids: keep.add(e['to'])
            if e['to'] in bothids: keep.add(e['from'])
        nodes = [n for n in nodes if n['id'] in keep]
        E = [e for e in E if e['from'] in keep and e['to'] in keep]
    return nodes, E
