"""Build a candidate pool per LLM mention and let Bedrock Claude pick the best concept (or none)."""
import json, sys, time, re, concurrent.futures as cf
import term_clients as T
from bind_llm_mentions import variants, strip_tag
sys.path.insert(0, '/home/box/shared/cdmss-cohort-runner')
from bedrock_auth import BedrockAuth
MODEL = sys.argv[1] if len(sys.argv) > 1 else 'global.anthropic.claude-haiku-4-5-20251001-v1:0'
TAG = sys.argv[2] if len(sys.argv) > 2 else 'haiku'
AUTH = BedrockAuth('/home/box/shared/bedrock/sa-key.json', '588427270277', 'arn:aws:iam::782595373278:role/GCPBedrockRole')

def pool(m):
    typ = m.get('type') or 'other'
    q0 = (m.get('query') or m.get('mention') or '').strip()
    cands = []
    for q in variants(q0):
        cands += T.ols_snomed(q, 25)
        cands += T.rxnorm_exact(q)
        if len(q.split()) <= 5: cands += T.rxnorm_approx(q, 4)
        cands += T.loinc(q, 10)
        cands += T.nlm_conditions(q, 6)
        cands += T.icd10cm(q, 6)
    seen, out = set(), []
    for c in cands:
        k = (c['system'], c['code'])
        if k in seen or not c.get('code'): continue
        seen.add(k); out.append({'system': c['system'], 'code': c['code'], 'term': c['term']})
    return out[:60]

SYS_PROMPT = """You link clinical mentions from guideline flowchart boxes to standard terminology concepts.
For each mention you get the flowchart box text, the mention, its normalized query, its type, and a numbered candidate list (SNOMED CT, RxNorm, LOINC, ICD-10-CM).
Pick the ONE candidate that means the same thing as the mention (a synonym or the same concept at the same specificity).
Rules: do not pick a narrower concept (e.g. 'skin biopsy specimen' for 'skin biopsy'; 'radiation therapist' for 'radiation therapy'; 'VQ scan normal' for 'V/Q scan'), do not pick a broader or different concept (e.g. 'non-small cell lung cancer' for 'small cell lung cancer'), do not pick a related organism, product or qualifier.
If the mention is a drug, prefer RxNorm; if a lab test, LOINC or SNOMED procedure are both fine; if a disease or symptom, prefer SNOMED CT, else ICD-10-CM.
If no candidate is a correct match, answer 0.
Return JSON only: {"answers":[{"id":int,"pick":int,"confidence":number}]}"""

def ask(batch):
    lines = []
    for j in batch:
        c = '\n'.join(f"  {i+1}. [{x['system']} {x['code']}] {x['term']}" for i, x in enumerate(j['cands'])) or '  (no candidates)'
        lines.append(f"Mention id {j['id']}:\nBox: {j['label'][:300]}\nMention: {j['mention']} | query: {j['query']} | type: {j['type']}\nCandidates:\n{c}")
    txt_in = SYS_PROMPT + '\n\n' + '\n\n'.join(lines)
    err = ''
    for a in range(5):
        try:
            r = AUTH.client().converse(modelId=MODEL, messages=[{'role': 'user', 'content': [{'text': txt_in}]}], inferenceConfig={'maxTokens': 3000, 'temperature': 0})
            txt = ''.join(c.get('text', '') for c in r['output']['message']['content']).strip()
            i, k = txt.find('{'), txt.rfind('}')
            return json.loads(txt[i:k+1]).get('answers', []), r['usage']
        except Exception as e:
            err = str(e)[:200]; time.sleep(3 * (a + 1))
    print('ERR', err)
    return [], {}

if __name__ == '__main__':
    L = json.load(open('pilot_bindings_llm_haiku.json'))
    jobs = []
    for o in L:
        for mi, m in enumerate(o['mentions']):
            jobs.append({'id': len(jobs), 'idx': o['pilot_idx'], 'mi': mi, 'label': o['label'], 'mention': m.get('mention'), 'query': m.get('query'), 'type': m.get('type'), 'm': m})
    t0 = time.time()
    with cf.ThreadPoolExecutor(8) as ex:
        pools = list(ex.map(lambda j: pool(j['m']), jobs))
    for j, p in zip(jobs, pools): j['cands'] = p
    print('pools built', round(time.time()-t0, 1), 's; avg pool', round(sum(len(p) for p in pools)/len(pools), 1))
    B = 8
    batches = [jobs[i:i+B] for i in range(0, len(jobs), B)]
    t1 = time.time()
    with cf.ThreadPoolExecutor(6) as ex:
        res = list(ex.map(ask, batches))
    usage = {'inputTokens': 0, 'outputTokens': 0}
    ans = {}
    for a, u in res:
        for x in a: ans[x['id']] = x
        for k in usage: usage[k] += u.get(k, 0) or 0
    out = []
    for j in jobs:
        a = ans.get(j['id'], {})
        pick = a.get('pick', 0) or 0
        chosen = j['cands'][pick-1] if 1 <= pick <= len(j['cands']) else None
        out.append({'id': j['id'], 'pilot_idx': j['idx'], 'mi': j['mi'], 'mention': j['mention'], 'query': j['query'], 'type': j['type'],
                    'lexical_status': j['m']['status'], 'lexical_best': j['m']['best'], 'pick': pick, 'confidence': a.get('confidence'),
                    'chosen': chosen, 'n_cands': len(j['cands']), 'cands': j['cands']})
    json.dump({'model': MODEL, 'usage': usage, 'secs': round(time.time()-t1, 1), 'items': out}, open(f'pilot_rerank_{TAG}.json', 'w'), indent=1)
    print('rerank done', usage, round(time.time()-t1, 1), 's; answered', len(ans), 'of', len(jobs))
