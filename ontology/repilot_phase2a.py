"""Phase 2A re-pilot (method E2): Haiku mention extraction v2 with abbreviation hints -> local terminology index
candidates -> Haiku pick. Same 100-node sample as Phase 1. Public guideline text only.
Run: /home/box/shared/cdmss-cohort-runner/.venv/bin/python ontology/repilot_phase2a.py
"""
import json, os, re, sys, time, concurrent.futures as cf
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
sys.path.insert(0, '/home/box/shared/cdmss-cohort-runner')
from bedrock_auth import BedrockAuth
from terminology import Index
MODEL = 'global.anthropic.claude-haiku-4-5-20251001-v1:0'
AUTH = BedrockAuth('/home/box/shared/bedrock/sa-key.json', '588427270277', 'arn:aws:iam::782595373278:role/GCPBedrockRole')
IX = Index()

PROMPT = """You extract clinical concepts from boxes of clinical guideline flowcharts (NCCN, ICMR, WHO, ESC, SIGN, NICE).
For each item, return the clinical mentions in its label. Use details only to resolve abbreviations or pronouns.
Rules:
- A mention is a condition/diagnosis, symptom/sign, test, lab, imaging study, procedure, drug, drug class, regimen, or clinical action (surgery, surveillance, referral).
- Split coordinated mentions into separate mentions: 'CT/MRI' -> CT, MRI; 'chest x-ray and ECG' -> two; 'diarrhoea/dysentery' -> two.
- Copy the mention text as it appears (mention). Give a normalized search term (query): expand abbreviations with the hints given, use the plain clinical name a terminology would use (e.g. 'chest USG' -> 'ultrasonography of chest'; 'Rx with antifungals' -> 'antifungal agent'), singular form, no doses, routes, frequencies, durations, thresholds, stages or qualifiers such as 'consider', 'preferred', 'severe' unless the qualifier changes the disease.
- Never invent a concept that is not in the label. Keep page codes (e.g. EMZLG-6, BINV-1) and references out.
- type: condition | symptom | lab | imaging | test | procedure | drug | drug_class | regimen | action | anatomy | other.
- role: subject | target | qualifier | contraindication | negated.  assertion: present | negated | conditional | historical | suspected | risk_of.
- thresholds: list of strings if present (e.g. 'SpO2 <90%').
- node_class: clinical | generic_structural (e.g. 'Yes', 'Progression', 'Treat', 'High-risk') | administrative (references, footnotes, navigation, headers, staging-only strings).
Return JSON only: {"items":[{"idx":int,"node_class":str,"mentions":[{"mention":str,"query":str,"type":str,"role":str,"assertion":str}],"thresholds":[str]}]}

Items:
"""

PICK = """You link clinical mentions from guideline flowchart boxes to standard terminology concepts.
Each mention has the box text, the mention, its query, its type, and a numbered candidate list (SNOMED CT, RxNorm, LOINC, ICD-10-CM).
Pick the ONE candidate that means the same thing as the mention: a synonym or the same concept at the same specificity.
Do not pick a narrower concept (e.g. 'amoebic dysentery' for 'dysentery', 'skin biopsy specimen' for 'skin biopsy'), a broader or different concept
(e.g. 'non-small cell lung cancer' for 'small cell lung cancer'), a laterality variant, an organism, a product or a qualifier.
Drug: prefer RxNorm ingredient; drug class: prefer the SNOMED substance or product class. Lab: LOINC or SNOMED procedure.
Disease or symptom: prefer SNOMED CT disorder or finding, else ICD-10-CM. Procedure or imaging: SNOMED CT procedure.
If no candidate is correct, answer 0.
Return JSON only: {"answers":[{"id":int,"pick":int,"confidence":number}]}"""

TYPE_MAP = {'symptom': 'finding', 'drug_class': 'drug', 'regimen': 'drug', 'action': 'procedure'}

def converse(text, max_tokens):
    err = ''
    for a in range(5):
        try:
            r = AUTH.client().converse(modelId=MODEL, messages=[{'role': 'user', 'content': [{'text': text}]}],
                                       inferenceConfig={'maxTokens': max_tokens, 'temperature': 0})
            txt = ''.join(c.get('text', '') for c in r['output']['message']['content']).strip()
            i, j = txt.find('{'), txt.rfind('}')
            return json.loads(txt[i:j + 1]), r['usage']
        except Exception as e:
            err = str(e)[:200]; time.sleep(3 * (a + 1))
    print('ERR', err); return {}, {}

def hints(n):
    text = (n['label'] or '') + ' ' + (n.get('details') or '')[:400]
    out = {}
    for tok in set(re.findall(r'[A-Za-z][A-Za-z0-9\-+]{1,9}', text)):
        if tok.lower() in IX.abbr and (any(c.isupper() for c in tok[1:]) or tok.isupper()) and not re.fullmatch(r'[A-Z]+-\d+', tok):
            out[tok] = IX.abbr[tok.lower()]['expansion']
    return out

def extract(batch):
    items = [{'idx': n['pilot_idx'], 'label': n['label'], 'details': (n.get('details') or '')[:400], 'kind': n['kind'],
              'guideline': n['title'], 'abbreviation_hints': hints(n)} for n in batch]
    return converse(PROMPT + json.dumps(items, ensure_ascii=False), 6000)

def pool(m):
    typ = TYPE_MAP.get(m.get('type') or '', m.get('type'))
    q = (m.get('query') or m.get('mention') or '').strip()
    a, exp = IX.candidates(q, typ, 14)
    b, _ = IX.candidates(m.get('mention') or '', typ, 6)
    seen, out = set(), []
    for c in a + b:
        k = (c['system'], c['code'])
        if k not in seen:
            seen.add(k); out.append(c)
    return out[:20], exp

def ask(batch):
    lines = []
    for j in batch:
        c = '\n'.join(f"  {i + 1}. [{x['system']} {x['code']}] {x['pt']}" + (f" ({x['tag']})" if x['tag'] else '') +
                      (f" | matched: {x['matched']}" if x['matched'].lower() != x['pt'].lower() else '') for i, x in enumerate(j['cands'])) or '  (no candidates)'
        lines.append(f"Mention id {j['id']}:\nBox: {j['label'][:300]}\nMention: {j['mention']} | query: {j['query']} | type: {j['type']}\nCandidates:\n{c}")
    r, u = converse(PICK + '\n\n' + '\n\n'.join(lines), 3000)
    return r.get('answers', []), u

if __name__ == '__main__':
    S = json.load(open(os.path.join(HERE, 'pilot_sample_100.json')))
    t0 = time.time()
    with cf.ThreadPoolExecutor(5) as ex:
        res = list(ex.map(extract, [S[i:i + 10] for i in range(0, len(S), 10)]))
    items, use1 = [], {'inputTokens': 0, 'outputTokens': 0}
    for r, u in res:
        items += r.get('items', [])
        for k in use1: use1[k] += u.get(k, 0) or 0
    items.sort(key=lambda x: x['idx'])
    t1 = time.time()
    lab = {n['pilot_idx']: n for n in S}
    jobs = []
    for it in items:
        for mi, m in enumerate(it.get('mentions', [])):
            cands, exp = pool(m)
            jobs.append({'id': len(jobs), 'idx': it['idx'], 'mi': mi, 'label': lab[it['idx']]['label'], 'mention': m.get('mention'),
                         'query': m.get('query'), 'type': m.get('type'), 'assertion': m.get('assertion'), 'cands': cands, 'expanded': exp})
    t2 = time.time()
    with cf.ThreadPoolExecutor(6) as ex:
        res = list(ex.map(ask, [jobs[i:i + 8] for i in range(0, len(jobs), 8)]))
    ans, use2 = {}, {'inputTokens': 0, 'outputTokens': 0}
    for a, u in res:
        for x in a: ans[x['id']] = x
        for k in use2: use2[k] += u.get(k, 0) or 0
    for j in jobs:
        a = ans.get(j['id'], {}); p = a.get('pick', 0) or 0
        j['pick'] = p; j['confidence'] = a.get('confidence')
        j['chosen'] = j['cands'][p - 1] if 1 <= p <= len(j['cands']) else None
        j['exact_in_pool'] = any(c['how'] in ('exact', 'abbr_exact') for c in j['cands'])
    nodes = []
    for n in S:
        it = next((x for x in items if x['idx'] == n['pilot_idx']), {})
        bs = [{'mention': j['mention'], 'system': j['chosen']['system'], 'code': j['chosen']['code'], 'term': j['chosen']['pt'],
               'matched': j['chosen']['matched'], 'origin': 'label', 'assertion': j['assertion'], 'job': j['id']}
              for j in jobs if j['idx'] == n['pilot_idx'] and j['chosen']]
        nodes.append({'pilot_idx': n['pilot_idx'], 'label': n['label'], 'node_class': it.get('node_class'), 'mentions': it.get('mentions', []),
                      'bindings': bs})
    usage = {'extract': use1, 'pick': use2,
             'cost_usd_est': round((use1['inputTokens'] + use2['inputTokens']) * 1e-6 + (use1['outputTokens'] + use2['outputTokens']) * 5e-6, 3)}
    json.dump({'model': MODEL, 'usage': usage, 'secs': {'extract': round(t1 - t0, 1), 'pool': round(t2 - t1, 1), 'pick': round(time.time() - t2, 1)},
               'jobs': jobs, 'nodes': nodes}, open(os.path.join(HERE, 'pilot_repilot_e2.json'), 'w'), indent=1)
    print('mentions', len(jobs), 'picks', sum(1 for j in jobs if j['chosen']), 'usage', usage)
