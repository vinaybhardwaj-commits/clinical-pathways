"""Auto-evaluate Phase 1 method E and Phase 2A method E2 against gold_mentions.G with the same scorer."""
import json, os, sys, collections
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); os.chdir(HERE)
from evaluate_pilot import evaluate
from gold_mentions import G

def e1_nodes():
    R = json.load(open('pilot_rerank_haiku.json'))['items']
    S = json.load(open('pilot_sample_100.json'))
    by = collections.defaultdict(list)
    for x in R:
        if x['chosen']:
            by[x['pilot_idx']].append({'mention': x['mention'], 'system': x['chosen']['system'], 'code': x['chosen']['code'], 'term': x['chosen']['term'], 'origin': 'label'})
    return [{'pilot_idx': n['pilot_idx'], 'label': n['label'], 'bindings': by.get(n['pilot_idx'], [])} for n in S]

def e2_nodes():
    return json.load(open('pilot_repilot_e2.json'))['nodes']

if __name__ == '__main__':
    out = {}
    for name, nodes in (('E_phase1', e1_nodes()), ('E2_phase2a', e2_nodes())):
        res, per_node, fps, misses = evaluate(nodes, lambda o: o['bindings'], name)
        resl, _, _, _ = evaluate(nodes, lambda o: o['bindings'], name, label_only_gold=True)
        res['recall_label_scope_only'] = resl['recall']
        out[name] = {'metrics': res, 'false_positives': fps, 'missed': misses}
        print(json.dumps(res))
    json.dump(out, open('pilot_evaluation_repilot_auto.json', 'w'), indent=1)
    # review sheet for manual judgement
    S = {n['pilot_idx']: n for n in json.load(open('pilot_sample_100.json'))}
    E1 = {n['pilot_idx']: n['bindings'] for n in e1_nodes()}
    E2 = {n['pilot_idx']: n for n in e2_nodes()}
    jobs = json.load(open('pilot_repilot_e2.json'))['jobs']
    with open('review_repilot_e2.txt', 'w') as f:
        for idx in sorted(S):
            cls, gold = G[idx]
            f.write(f"#{idx} [{S[idx]['source']}] {cls} | {S[idx]['label'][:160]!r}\n   gold: {[g[0] for g in gold]}\n")
            f.write(f"   E1: {[(b['mention'], b['system'], b['term']) for b in E1[idx]]}\n")
            for j in jobs:
                if j['idx'] == idx:
                    ch = j['chosen']
                    f.write(f"   E2 m{j['id']}: {j['mention']!r} q={j['query']!r} {j['type']} -> " + (f"{ch['system']} {ch['code']} {ch['pt']} ({ch['tag']}) [{ch['how']}]" if ch else f"NONE (pool {len(j['cands'])}, exact_in_pool={j['exact_in_pool']})") + '\n')
            f.write('\n')
