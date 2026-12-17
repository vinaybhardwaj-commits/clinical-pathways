"""LLM mention extraction for flowchart node labels (public guideline text only, no patient data)."""
import json, os, sys, time, urllib.request, concurrent.futures as cf
MODEL = sys.argv[1] if len(sys.argv) > 1 else 'google/gemini-3.8-flash'
TAG = sys.argv[2] if len(sys.argv) > 2 else 'gemini'
PROMPT = """You extract clinical concepts from boxes of clinical guideline flowcharts (NCCN, ICMR, WHO, ESC, SIGN, NICE).
For each item, return the clinical mentions in its label (use details only to resolve abbreviations or pronouns).
Rules:
- A mention is a condition/diagnosis, symptom/sign, test/lab/imaging/procedure, drug/drug class/regimen, or clinical action (e.g., surgery, surveillance, referral).
- Copy the mention text as it appears (mention), and give a normalized search term (query): expand abbreviations (e.g., hs-cTn -> high sensitivity cardiac troponin; DAPT -> dual antiplatelet therapy; CBC -> complete blood count), use US spelling, singular base form, drop doses, routes, frequencies, durations, thresholds, staging codes and qualifiers like 'consider', 'preferred'.
- Give type: condition | symptom | test | procedure | drug | drug_class | regimen | action | anatomy | other.
- Give role: subject (what the box is about), target (disease treated or tested for), qualifier, contraindication, negated.
- Give assertion: present | negated | conditional | historical | suspected | risk_of.
- Give thresholds as a list of strings if present (e.g., 'SpO2 <90%', 'PEF <50%').
- Mark node_class: clinical | generic_structural (e.g., 'Yes', 'Progression', 'Treat', 'High-risk' with no concept) | administrative (references, footnotes, page navigation, headers, logos, staging-only strings).
- If the box has no clinical concept, return an empty mentions list.
Return JSON only: {"items":[{"idx":int,"node_class":str,"mentions":[{"mention":str,"query":str,"type":str,"role":str,"assertion":str}],"thresholds":[str]}]}

Items:
"""
def call(batch):
    items = [{'idx': n['pilot_idx'], 'label': n['label'], 'details': (n.get('details') or '')[:400], 'kind': n['kind'], 'guideline': n['title']} for n in batch]
    body = {'model': MODEL, 'temperature': 0, 'response_format': {'type': 'json_object'},
            'messages': [{'role': 'user', 'content': PROMPT + json.dumps(items, ensure_ascii=False)}],
            'usage': {'include': True}}
    req = urllib.request.Request('https://openrouter.ai/api/v1/chat/completions', data=json.dumps(body).encode(), method='POST',
        headers={'Authorization': 'Bearer ' + os.environ['OPENROUTER_API_KEY'], 'Content-Type': 'application/json'})
    for a in range(4):
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                d = json.loads(r.read())
            txt = d['choices'][0]['message']['content']
            txt = txt.strip()
            if txt.startswith('```'): txt = txt.strip('`').split('\n', 1)[1]
            return json.loads(txt), d.get('usage', {})
        except Exception as e:
            err = str(e)[:200]; time.sleep(3 * (a + 1))
    try:
        import urllib.error
        err = err + " " + (e.read().decode()[:300] if hasattr(e, "read") else "")
    except Exception: pass
    return {"_error": err}, {}

if __name__ == '__main__':
    S = json.load(open('pilot_sample_100.json'))
    B = 10
    batches = [S[i:i+B] for i in range(0, len(S), B)]
    t0 = time.time()
    with cf.ThreadPoolExecutor(5) as ex:
        res = list(ex.map(call, batches))
    items, usage = [], {'prompt_tokens': 0, 'completion_tokens': 0, 'cost': 0.0}
    for r, u in res:
        if '_error' in r: print('ERR', r); continue
        items += r.get('items', [])
        for k in usage:
            usage[k] += u.get(k, 0) or 0
    items.sort(key=lambda x: x['idx'])
    json.dump({'model': MODEL, 'items': items, 'usage': usage, 'secs': round(time.time()-t0, 1)}, open(f'pilot_llm_mentions_{TAG}.json', 'w'), indent=1)
    print(MODEL, 'items', len(items), 'usage', usage, 'secs', round(time.time()-t0, 1))
    for it in items:
        print(it['idx'], it.get('node_class'), '|', [(m.get('mention'), '->', m.get('query'), m.get('type'), m.get('assertion')) for m in it.get('mentions', [])], it.get('thresholds'))
