import json, re, collections, sys
from gold_mentions import G
from label_class import norm
def strip_tag(t): return re.sub(r'\s*\([a-z\- /]+\)\s*$', '', t or '').lower().strip()

def rule_bindings(o, mode):
    out = []
    for m in o['mentions']:
        if m['accepted'] and m['best']:
            out.append({'mention': m['mention'], 'system': m['best']['system'], 'code': m['best']['code'], 'term': m['best']['term'], 'origin': 'label'})
        elif mode == 'rules_with_close':
            t = m['top'][0] if m['top'] else None
            if t and t['sim'] >= 0.70:
                out.append({'mention': m['mention'], 'system': t['system'], 'code': t['code'], 'term': t['term'], 'origin': 'label'})
    return out

def llm_bindings(o, mode):
    out = []
    lab = norm(o['label'])
    for m in o['mentions']:
        origin = 'label' if norm(m.get('mention') or '') and norm(m.get('mention'))[:12] in lab else 'details_or_context'
        if mode == 'llm_exact':
            if m['status'] == 'exact' and m['best']:
                b = m['best']; out.append({'mention': m.get('mention'), 'system': b['system'], 'code': b['code'], 'term': b['term'], 'origin': origin, 'assertion': m.get('assertion')})
        elif mode in ('llm_exact_close', 'llm_persys'):
            if m['status'] in ('exact', 'close'):
                if mode == 'llm_persys':
                    for s, b in m['per_system'].items():
                        out.append({'mention': m.get('mention'), 'system': s, 'code': b['code'], 'term': b['term'], 'origin': origin, 'assertion': m.get('assertion')})
                else:
                    b = m['best']; out.append({'mention': m.get('mention'), 'system': b['system'], 'code': b['code'], 'term': b['term'], 'origin': origin, 'assertion': m.get('assertion')})
    return out

def evaluate(nodes, get_bindings, name, label_only_gold=False):
    tp_b = fp_b = 0; gold_total = 0; gold_hit = 0; nodes_clin = 0; nodes_with_correct = 0; nodes_nonclin = 0; nonclin_with_binding = 0
    per_node = []
    fps = []; misses = []
    for o in nodes:
        idx = o['pilot_idx']; cls, gold = G[idx]
        if label_only_gold: gold = [g for g in gold if g[2] == 'label']
        bs = get_bindings(o)
        judged = []
        for b in bs:
            t = strip_tag(b['term'])
            hit = [g[0] for g in gold if any(re.fullmatch(rx, t) for rx in g[1])]
            ok = bool(hit) and cls == 'clinical'
            judged.append((b, ok, hit))
            if ok: tp_b += 1
            else: fp_b += 1; fps.append((idx, b['mention'], b['system'], b['term']))
        for g in gold:
            gold_total += 1
            if any(g[0] in h for _, ok, h in judged if ok): gold_hit += 1
            else: misses.append((idx, g[0], g[2]))
        if cls == 'clinical':
            nodes_clin += 1
            if any(ok for _, ok, _ in judged): nodes_with_correct += 1
        else:
            nodes_nonclin += 1
            if bs: nonclin_with_binding += 1
        per_node.append({'idx': idx, 'gold_class': cls, 'bindings': [{'mention': b['mention'], 'system': b['system'], 'code': b['code'], 'term': b['term'], 'correct': ok} for b, ok, _ in judged]})
    res = {'method': name, 'bindings': tp_b + fp_b, 'correct_bindings': tp_b, 'precision': round(tp_b / max(1, tp_b + fp_b), 3),
           'gold_mentions': gold_total, 'gold_found': gold_hit, 'recall': round(gold_hit / max(1, gold_total), 3),
           'clinical_nodes': nodes_clin, 'clinical_nodes_with_>=1_correct': nodes_with_correct,
           'node_coverage': round(nodes_with_correct / max(1, nodes_clin), 3),
           'nonclinical_nodes': nodes_nonclin, 'nonclinical_nodes_with_binding': nonclin_with_binding}
    return res, per_node, fps, misses

if __name__ == '__main__':
    R = json.load(open('pilot_bindings_rules.json'))
    L = json.load(open('pilot_bindings_llm_haiku.json'))
    runs = [
        (R, lambda o: rule_bindings(o, 'rules'), 'A_rules_split_strict'),
        (R, lambda o: rule_bindings(o, 'rules_with_close'), 'A2_rules_split_accept_sim>=0.70'),
        (L, lambda o: llm_bindings(o, 'llm_exact'), 'B_llm_mentions_exact_only'),
        (L, lambda o: llm_bindings(o, 'llm_exact_close'), 'C_llm_mentions_exact_or_close'),
        (L, lambda o: llm_bindings(o, 'llm_persys'), 'D_llm_mentions_all_systems_exact_or_close'),
    ]
    allres = []
    detail = {}
    for nodes, fn, name in runs:
        res, per_node, fps, misses = evaluate(nodes, fn, name)
        res_label, _, _, _ = evaluate(nodes, fn, name, label_only_gold=True)
        res['recall_label_scope_only'] = res_label['recall']
        allres.append(res)
        detail[name] = {'per_node': per_node, 'false_positives': fps, 'missed_gold': misses}
        print(json.dumps(res))
    json.dump({'results': allres, 'detail': detail}, open('pilot_evaluation_auto.json', 'w'), indent=1)
