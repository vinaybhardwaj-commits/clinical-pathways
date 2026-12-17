"""LLM mention extraction via Bedrock Claude (public guideline flowchart labels only; no patient data)."""
import json, sys, time, concurrent.futures as cf
sys.path.insert(0, '/home/box/shared/cdmss-cohort-runner')
from bedrock_auth import BedrockAuth
from llm_mentions import PROMPT
MODEL = sys.argv[1] if len(sys.argv) > 1 else 'global.anthropic.claude-haiku-4-5-20251001-v1:0'
TAG = sys.argv[2] if len(sys.argv) > 2 else 'haiku'
AUTH = BedrockAuth('/home/box/shared/bedrock/sa-key.json', '588427270277', 'arn:aws:iam::782595373278:role/GCPBedrockRole')

def call(batch):
    items = [{'idx': n['pilot_idx'], 'label': n['label'], 'details': (n.get('details') or '')[:400], 'kind': n['kind'], 'guideline': n['title']} for n in batch]
    err = ''
    for a in range(5):
        try:
            r = AUTH.client().converse(modelId=MODEL, messages=[{'role': 'user', 'content': [{'text': PROMPT + json.dumps(items, ensure_ascii=False)}]}],
                                       inferenceConfig={'maxTokens': 6000, 'temperature': 0})
            txt = ''.join(c.get('text', '') for c in r['output']['message']['content']).strip()
            if txt.startswith('```'): txt = txt.split('\n', 1)[1].rsplit('```', 1)[0]
            i, j = txt.find('{'), txt.rfind('}')
            return json.loads(txt[i:j+1]), r['usage']
        except Exception as e:
            err = str(e)[:300]; time.sleep(3 * (a + 1))
    return {'_error': err}, {}

if __name__ == '__main__':
    S = json.load(open(sys.argv[3] if len(sys.argv) > 3 else 'pilot_sample_100.json'))
    B = 10
    batches = [S[i:i+B] for i in range(0, len(S), B)]
    t0 = time.time()
    with cf.ThreadPoolExecutor(5) as ex:
        res = list(ex.map(call, batches))
    items, usage = [], {'inputTokens': 0, 'outputTokens': 0}
    for r, u in res:
        if '_error' in r: print('ERR', r); continue
        items += r.get('items', [])
        for k in usage: usage[k] += u.get(k, 0) or 0
    items.sort(key=lambda x: x['idx'])
    json.dump({'model': MODEL, 'items': items, 'usage': usage, 'secs': round(time.time()-t0, 1)}, open(f'pilot_llm_mentions_{TAG}.json', 'w'), indent=1)
    print(MODEL, 'items', len(items), 'usage', usage, 'secs', round(time.time()-t0, 1))
    for it in items:
        print(it['idx'], it.get('node_class'), '|', [(m.get('mention'), '->', m.get('query'), m.get('type'), m.get('assertion')) for m in it.get('mentions', [])], it.get('thresholds'))
