"""Optimized concept binding for prose recommendation units in Neon kg (unit_type = 'recommendation').

Design (cost and precision):
  1. Exact text dedup: the distinct normalized texts are bound once; bindings fan out to every unit_id on load.
  2. Step 1 extraction: 28 short recommendations per Bedrock Claude Haiku 4.5 call. The static system prompt
     (instructions, few-shot examples, abbreviation glossary, pick rules) is shared by Step 1 and Step 3 calls and
     ends in a Bedrock cachePoint, so after the first call it is read from the prompt cache.
     Output is a compact array format to keep output tokens low.
  3. Global (normalized query, semantic type) cache: each pair gets candidates and a decision once.
  4. Deterministic exact resolution: a pair resolves without an LLM call when its exact / abbr_exact / alias_exact
     terminology hits give exactly one concept in the preferred system and semantic tag for its type.
     Ambiguous pairs, fuzzy-only pairs and very short queries go to the Step 3 Haiku pick (15 pairs per call).
     Status: accepted only for exact / abbr_exact / alias_exact concepts; fuzzy picks are needs_review.
  5. Sharded checkpoints, resumable; token and USD ledger with a hard stop-guard.

Usage:
  python ontology/prose_binding.py export                    # texts.jsonl from Neon (dedup)
  python ontology/prose_binding.py pilot [--n 500]           # stratified pilot in prose_binding/pilot/
  python ontology/prose_binding.py run --confirm-terminology # full run (only after the upgraded terminology.db is in place)
  python ontology/prose_binding.py ledger
  python ontology/prose_binding.py load [--dry-run]          # fan out to unit_ids and load into Neon kg
"""
import collections, glob, hashlib, json, math, os, random, re, sys, threading, time, unicodedata, concurrent.futures as cf, multiprocessing as mp
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
from termnorm import norm
ROOT = os.path.join(HERE, 'prose_binding'); os.makedirs(ROOT, exist_ok=True)
MODEL = 'global.anthropic.claude-haiku-4-5-20251001-v1:0'
P_IN, P_OUT, P_CW, P_CR = 1.0 / 1e6, 5.0 / 1e6, 1.25 / 1e6, 0.10 / 1e6
STOP_USD = float(os.environ.get('PB_STOP_USD', '280'))
EXTRACT_BATCH, PICK_BATCH, SHARD_TEXTS = 28, 15, 1400
THREADS = int(os.environ.get('PB_THREADS', '24'))
ACCEPT_HOW = {'exact', 'abbr_exact', 'alias_exact'}
NONCLINICAL_TAGS = {'qualifier value', 'attribute', 'unit', 'linkage concept', 'namespace concept', 'core metadata concept'}
TYPES = {'C': 'condition', 'F': 'symptom', 'L': 'lab', 'I': 'imaging', 'T': 'test', 'P': 'procedure', 'D': 'drug', 'K': 'drug_class',
         'R': 'regimen', 'A': 'action', 'N': 'anatomy', 'G': 'organism', 'X': 'population', 'V': 'device', 'O': 'other'}
LOOKUP_TYPE = {'symptom': 'finding', 'drug_class': 'drug', 'regimen': 'drug', 'action': 'procedure', 'population': 'finding', 'device': None, 'other': None}
ASSERT = {'p': 'present', 'n': 'negated', 'c': 'conditional', 'h': 'historical', 's': 'suspected', 'r': 'risk_of', 'l': 'planned'}
SOURCES = ['WHO', 'NICE', 'ESC', 'SIGN', 'ICMR', 'NCCN']

def ntext(t):
    t = unicodedata.normalize('NFKC', t or '').lower()
    return re.sub(r'\s+', ' ', t).strip(' .;:')

def tid(t):
    return hashlib.md5(ntext(t).encode()).hexdigest()[:16]

# ----------------------------------------------------------------------------- system prompt (cached)
def glossary(n=340):
    import sqlite3
    con = sqlite3.connect(os.path.join(HERE, 'terminology.db'))
    bad = re.compile(r'©|®|Organi[sz]ation|Group|Society|Council|Network|Institute|Catalogu|Workflow|Association|College|Ministry|Committee|Department|Agency|Programme|Program\b|Guideline|Panel|Federation|Board', re.I)
    out = []
    for a, e in con.execute('select abbr, expansion from abbreviations where ambiguous = 0 order by n desc'):
        if bad.search(e or '') or not a or len(a) < 2 or len(e) > 60:
            continue
        out.append(f'{a}={e}')
        if len(out) >= n:
            break
    return '; '.join(out)

SYS_TMPL = """You are a clinical terminology coder for a clinical knowledge graph built from guideline recommendations (WHO, NICE, ESC, SIGN, ICMR, NCCN).
You do two tasks. The user message starts with TASK: EXTRACT or TASK: PICK.

=== TASK: EXTRACT ===
Input: numbered lines "k<TAB>recommendation text". Each text is one short recommendation or decision step.
For every line, list the codable clinical mentions in the text.
A mention is a specific: condition/diagnosis (C), symptom/sign/finding (F), lab test or analyte (L), imaging study (I), other test or assessment tool (T),
procedure/surgery/therapy that is not a drug (P), drug (D), drug class (K), named regimen (R), specific clinical action such as referral, screening,
vaccination, counselling, monitoring of a named parameter (A), anatomy (N), organism (G), clinical population or physiological state such as pregnancy,
neonate, older adult, people with HIV (X), device (V), other codable clinical concept (O).
Rules:
- mention: the words exactly as written in the text (verbatim substring). query: the plain clinical name a terminology would use: singular, abbreviations expanded,
  British spelling allowed, no doses, routes, frequencies, durations, numeric thresholds, stages or grades, and no verbs or qualifiers such as offer, consider,
  preferred, routine, adequate, appropriate.
- Split coordinated mentions: "TCA, SSRI or (S)NRI" -> three drug classes; "CT/MRI" -> CT, MRI; "HIV and syphilis testing" -> HIV test, syphilis test.
- A disease named inside a test or treatment phrase: code the phrase when it is a real test or procedure ("syphilis self-testing" -> query "syphilis test", type L);
  code the disease separately only when the text is about the disease itself.
- Do not code: generic words (treatment, therapy, management, care, assessment, patient, people, clinician, staff, service, health, intervention, review, follow-up),
  organisations, guideline names, settings (hospital, primary care) unless clinically specific (intensive care unit is fine as O), programme names, numbers.
- Never output a mention that is only a number, duration, time, dose, rate, unit or score value ("24-48 hours", "1 ml/kg/hr").
- Never invent a concept that is not in the text. If a text has no codable mention, return an empty list for it.
- Assertion code: p present, n negated (absence/without/no), c conditional (if/when/in case of), h historical (history of, previous), s suspected, r risk of, l planned/goal.
- At most 8 mentions per line, most specific first.
Output JSON only, compact, one object per input line:
{"r":[{"k":1,"m":[["mention","query","TYPE","a"], ...]}, ...]}

Examples (input line -> output object):
1	Offer syphilis self-testing without HIV detection to people with HIV
-> {"k":1,"m":[["syphilis self-testing","syphilis test","L","p"],["HIV detection","HIV test","L","n"],["people with HIV","HIV infection","X","p"]]}
2	Consider TCA, SSRI or (S)NRI for history of severe depression with mild presentation
-> {"k":2,"m":[["TCA","tricyclic antidepressant","K","p"],["SSRI","selective serotonin reuptake inhibitor","K","p"],["(S)NRI","serotonin and norepinephrine reuptake inhibitor","K","p"],["severe depression","severe depression","C","h"]]}
3	Administer neuromuscular blockade by continuous infusion
-> {"k":3,"m":[["neuromuscular blockade","neuromuscular blocking agent","K","p"]]}
4	Is infant age ≤18 months?
-> {"k":4,"m":[["infant","infant","X","c"]]}
5	Intracoronary pressure and flow measurements (FFR or iFR)
-> {"k":5,"m":[["FFR","fractional flow reserve measurement","T","p"],["iFR","instantaneous wave-free ratio","T","p"]]}
6	Provide education and training to healthcare professionals on nutrition support
-> {"k":6,"m":[["nutrition support","nutritional support","P","p"]]}
7	Check HbA1c every 3-6 months until stable on unchanged therapy
-> {"k":7,"m":[["HbA1c","hemoglobin A1c","L","p"]]}
8	Do not routinely offer antibiotics for acute cough without fever
-> {"k":8,"m":[["antibiotics","antibacterial","K","n"],["acute cough","acute cough","F","p"],["fever","fever","F","n"]]}
9	Start metformin 500 mg once daily in adults with type 2 diabetes and eGFR ≥30
-> {"k":9,"m":[["metformin","metformin","D","p"],["type 2 diabetes","type 2 diabetes mellitus","C","p"],["eGFR","estimated glomerular filtration rate","L","c"]]}
10	Refer urgently to a stroke unit if suspected TIA within the last 7 days
-> {"k":10,"m":[["stroke unit","stroke unit","O","p"],["TIA","transient ischemic attack","C","s"]]}
11	Collect and analyse local data on suicide and self-harm
-> {"k":11,"m":[["suicide","suicide","C","p"],["self-harm","self-harm","C","p"]]}
12	CT pulmonary angiography for suspected PE in pregnancy
-> {"k":12,"m":[["CT pulmonary angiography","computed tomography angiography of pulmonary arteries","I","p"],["PE","pulmonary embolism","C","s"],["pregnancy","pregnancy","X","p"]]}
13	Ensure staff undertaking assessments have required knowledge and skills
-> {"k":13,"m":[]}
14	Give rifampicin, isoniazid, pyrazinamide and ethambutol (2HRZE) for 2 months
-> {"k":14,"m":[["rifampicin","rifampicin","D","p"],["isoniazid","isoniazid","D","p"],["pyrazinamide","pyrazinamide","D","p"],["ethambutol","ethambutol","D","p"],["2HRZE","HRZE regimen","R","p"]]}
15	Measure serum potassium and creatinine before starting an ACE inhibitor
-> {"k":15,"m":[["serum potassium","potassium in serum","L","p"],["creatinine","creatinine in serum","L","p"],["ACE inhibitor","angiotensin-converting enzyme inhibitor","K","l"]]}
16	Assess frailty with the Clinical Frailty Scale in people aged 65 and over
-> {"k":16,"m":[["Clinical Frailty Scale","Clinical Frailty Scale","T","p"],["frailty","frailty","F","p"],["people aged 65 and over","older adult","X","p"]]}
17	Vaccinate household contacts against hepatitis B
-> {"k":17,"m":[["Vaccinate ... against hepatitis B","hepatitis B vaccination","A","p"],["hepatitis B","hepatitis B","C","r"]]}
18	Perform lumbar puncture unless signs of raised intracranial pressure
-> {"k":18,"m":[["lumbar puncture","lumbar puncture","P","p"],["raised intracranial pressure","raised intracranial pressure","F","n"]]}
19	Monitor for QT prolongation with ECG when using bedaquiline
-> {"k":19,"m":[["QT prolongation","prolonged QT interval","F","r"],["ECG","electrocardiogram","T","p"],["bedaquiline","bedaquiline","D","c"]]}
20	Offer CBT-I as first-line treatment for chronic insomnia
-> {"k":20,"m":[["CBT-I","cognitive behavioral therapy for insomnia","P","p"],["chronic insomnia","chronic insomnia","C","p"]]}

Abbreviation glossary (use when the text does not define the abbreviation otherwise):
GLOSSARY

=== TASK: PICK ===
Input: numbered mentions. Each has the query, its type, an example recommendation text, and a numbered candidate list (SNOMED CT, RxNorm, LOINC, ICD-10-CM).
Pick the ONE candidate that means the same thing as the query: a synonym or the same concept at the same specificity.
Do not pick a narrower concept (e.g. 'amoebic dysentery' for 'dysentery'), a broader or different concept (e.g. 'non-small cell lung cancer' for 'small cell lung cancer'),
a laterality variant, an organism for a disease, a product for a substance class, or a qualifier value.
Drug: prefer the RxNorm ingredient. Drug class: prefer the SNOMED CT substance or product class. Lab: LOINC or SNOMED CT procedure/observable.
Disease or symptom: prefer the SNOMED CT disorder or finding, else ICD-10-CM. Procedure, imaging or action: SNOMED CT procedure / regime. Population: SNOMED CT finding or person.
If no candidate is correct, answer 0.
Output JSON only: {"answers":[{"id":int,"pick":int}]}
"""
_SYS = None
def system_prompt():
    global _SYS
    if _SYS is None:
        _SYS = SYS_TMPL.replace('GLOSSARY', glossary())
    return _SYS

# ----------------------------------------------------------------------------- bedrock with cache + ledger
class Stop(Exception):
    pass

class Ledger:
    def __init__(self, base_usd=0.0):
        self.lock = threading.Lock(); self.base = base_usd
        self.u = collections.Counter()
    def add(self, step, u):
        with self.lock:
            for k, v in u.items():
                self.u[f'{step}.{k}'] += v; self.u[k] += v
    def usd(self, step=None):
        p = (step + '.') if step else ''
        return (self.u[p + 'in'] * P_IN + self.u[p + 'out'] * P_OUT + self.u[p + 'cw'] * P_CW + self.u[p + 'cr'] * P_CR)
    def total(self):
        return self.base + self.usd()
    def dump(self):
        d = dict(self.u); d['usd'] = round(self.usd(), 4); d['usd_extract'] = round(self.usd('extract'), 4); d['usd_pick'] = round(self.usd('pick'), 4)
        return d

_auth = None; _alock = threading.Lock()
def client():
    global _auth
    with _alock:
        if _auth is None:
            sys.path.insert(0, '/home/box/shared/cdmss-cohort-runner')
            import bedrock_auth
            from botocore.config import Config as _Cfg
            bedrock_auth.Config = lambda **kw: _Cfg(**{**kw, 'connect_timeout': 15, 'read_timeout': 90})   # no wedged calls
            from bedrock_auth import BedrockAuth
            _auth = BedrockAuth('/home/box/shared/bedrock/sa-key.json', '588427270277', 'arn:aws:iam::782595373278:role/GCPBedrockRole')
    return _auth.client()

def call(ledger, step, user, max_tokens):
    if ledger.total() > STOP_USD:
        raise Stop('stop-guard %.2f > %.2f' % (ledger.total(), STOP_USD))
    last = ''
    for a in range(7):
        try:
            r = client().converse(modelId=MODEL, system=[{'text': system_prompt()}, {'cachePoint': {'type': 'default'}}],
                                  messages=[{'role': 'user', 'content': [{'text': user}]}],
                                  inferenceConfig={'maxTokens': max_tokens, 'temperature': 0})
            u = r.get('usage', {})
            ledger.add(step, {'in': u.get('inputTokens', 0), 'out': u.get('outputTokens', 0), 'cr': u.get('cacheReadInputTokens', 0),
                              'cw': u.get('cacheWriteInputTokens', 0), 'calls': 1})
            txt = ''.join(c.get('text', '') for c in r['output']['message']['content']).strip()
            i, j = txt.find('{'), txt.rfind('}')
            return json.loads(txt[i:j + 1])
        except Stop:
            raise
        except Exception as e:
            last = str(e)[:200]; ledger.add(step, {'errors': 1})
            time.sleep(min(60, 4 * (a + 1)) if ('Throttl' in last or 'Too many' in last) else 2 * (a + 1))
    return {'_error': last}

# ----------------------------------------------------------------------------- export
def export():
    from db import rows
    groups = {}; n = 0; last = 0
    while True:
        rs = rows("""select u.unit_id, u.uid, sp.source_code src, u.text from kg.units u join kg.source_precedence sp using (source_id)
                     where u.unit_type = 'recommendation' and u.unit_id > $1 order by u.unit_id limit 20000""", [last])
        if not rs:
            break
        for r in rs:
            n += 1; last = int(r['unit_id'])
            k = tid(r['text'])
            g = groups.setdefault(k, {'tid': k, 'text': r['text'].strip(), 'unit_ids': [], 'uids': [], 'srcs': collections.Counter()})
            g['unit_ids'].append(int(r['unit_id'])); g['uids'].append(r['uid']); g['srcs'][r['src']] += 1
    with open(os.path.join(ROOT, 'texts.jsonl'), 'w') as f:
        for g in groups.values():
            g['src'] = g['srcs'].most_common(1)[0][0]; g['srcs'] = dict(g['srcs'])
            f.write(json.dumps(g, ensure_ascii=False) + '\n')
    st = {'units': n, 'distinct_texts': len(groups), 'avg_chars': round(sum(len(g['text']) for g in groups.values()) / len(groups), 1),
          'by_src_texts': dict(collections.Counter(g['src'] for g in groups.values())), 'exported_at': time.strftime('%Y-%m-%d %H:%M %Z')}
    json.dump(st, open(os.path.join(ROOT, 'export_stats.json'), 'w'), indent=1)
    print(json.dumps(st, indent=1))

def load_texts():
    return [json.loads(l) for l in open(os.path.join(ROOT, 'texts.jsonl'))]

# ----------------------------------------------------------------------------- step 1
def hints(abbr, gl, text):
    out = {}
    for tok in set(re.findall(r'[A-Za-z][A-Za-z0-9\-+]{1,9}', text)):
        k = tok.lower()
        if k in abbr and tok not in gl and (tok.isupper() or any(c.isupper() for c in tok[1:])) and not re.fullmatch(r'[A-Z]+-\d+', tok):
            out[tok] = abbr[k]
    return out

def extract_batch(ledger, batch, abbr, gl):
    lines = []; h = {}
    for i, t in enumerate(batch):
        txt = re.sub(r'\s+', ' ', t['text'])[:400]
        lines.append(f'{i + 1}\t{txt}'); h.update(hints(abbr, gl, txt))
    user = 'TASK: EXTRACT\n' + ('Extra abbreviation hints: ' + '; '.join(f'{a}={e}' for a, e in list(h.items())[:20]) + '\n' if h else '') + '\n'.join(lines)
    r = call(ledger, 'extract', user, 4000)
    if '_error' in r and len(batch) > 1:
        m = len(batch) // 2
        return extract_batch(ledger, batch[:m], abbr, gl) + extract_batch(ledger, batch[m:], abbr, gl)
    out = [None] * len(batch)
    for x in (r.get('r') or []) if isinstance(r, dict) else []:
        try:
            k = int(x.get('k')) - 1
        except Exception:
            continue
        if 0 <= k < len(batch):
            ms = []
            for m in (x.get('m') or [])[:8]:
                if isinstance(m, list) and len(m) >= 3 and (m[0] or m[1]):
                    ty = TYPES.get(str(m[2]).upper()[:1], 'other')
                    ms.append({'mention': str(m[0] or m[1])[:200], 'query': str(m[1] or m[0])[:200], 'type': ty,
                               'assertion': ASSERT.get(str(m[3] if len(m) > 3 else 'p').lower()[:1], 'present')})
            out[k] = ms
    return [(t['tid'], ms) for t, ms in zip(batch, out)]

def run_extract(texts, outdir, ledger, shard_texts=SHARD_TEXTS):
    from terminology import Index
    os.makedirs(outdir, exist_ok=True)
    ix = Index(); abbr = {k: v['expansion'] for k, v in ix.abbr.items() if not v['ambiguous']}
    gl = set(x.split('=')[0] for x in glossary().split('; '))
    res = {}
    for si, i in enumerate(range(0, len(texts), shard_texts)):
        fn = os.path.join(outdir, 'extract_%04d.json' % si)
        if os.path.exists(fn):
            d = json.load(open(fn)); res.update(d['mentions']); ledger.base += d['usd']; continue
        part = texts[i:i + shard_texts]
        before = ledger.usd('extract')
        sub = {}
        batches = [part[j:j + EXTRACT_BATCH] for j in range(0, len(part), EXTRACT_BATCH)]
        for k, ms in extract_batch(ledger, batches[0], abbr, gl):      # warm the prompt cache before fanning out
            sub[k] = ms
        with cf.ThreadPoolExecutor(THREADS) as ex:
            for out in ex.map(lambda b: extract_batch(ledger, b, abbr, gl), batches[1:]):
                for k, ms in out:
                    sub[k] = ms
        d = {'shard': si, 'n_texts': len(part), 'extracted': sum(1 for v in sub.values() if v is not None), 'usd': round(ledger.usd('extract') - before, 5),
             'finished_at': time.strftime('%Y-%m-%d %H:%M:%S %Z'), 'mentions': sub}
        tmp = fn + '.tmp'; json.dump(d, open(tmp, 'w'), ensure_ascii=False); os.replace(tmp, fn)
        res.update(sub)
        print('extract shard', si, 'texts', len(part), 'extracted', d['extracted'], 'usd', d['usd'], 'total', round(ledger.total(), 3), flush=True)
    return res

# ----------------------------------------------------------------------------- steps 2-4
_IX = None
def _init():
    global _IX
    from terminology import Index
    _IX = Index()

def _cands(args):
    q, mention, lt = args
    a, exp = _IX.candidates(q, lt, 12)
    b, _ = _IX.candidates(mention, lt, 4) if mention and norm(mention) != norm(q) else ([], None)
    seen, out = set(), []
    for c in a + b:
        k = (c['system'], c['code'])
        if k not in seen and not (c['pt'] or '').lower().startswith('deprecated '):
            seen.add(k); out.append({x: c[x] for x in ('system', 'code', 'pt', 'tag', 'matched', 'how')})
    return out[:14]

def pair_key(m):
    return norm(m['query']) + '|' + m['type']

def deterministic(cands, typ, query):
    from terminology import TYPE_SYSTEMS, TAG_PREF
    lt = LOOKUP_TYPE.get(typ, typ)
    acc = [c for c in cands if c['how'] in ACCEPT_HOW and (c['tag'] or '') not in NONCLINICAL_TAGS]
    if not acc:
        return None
    if len(norm(query).replace(' ', '')) <= 3 and not any(c['how'] == 'abbr_exact' for c in acc):
        return None
    pref = TYPE_SYSTEMS.get(lt or '', []); tags = TAG_PREF.get(lt or '', set())
    hits = []
    for s in (pref or [None]):
        hits = [c for c in acc if (s is None or c['system'] == s) and (not tags or (c['tag'] or '') in tags or (c['system'] == 'LOINC' and not c['tag']))]
        if hits:
            break
    codes = {(c['system'], c['code']) for c in hits}
    return hits[0] if len(codes) == 1 else None

def resolve(mentions_by_tid, texts_by_tid, outdir, ledger, pool_procs=4):
    """Global pair cache: candidates + deterministic or LLM decision once per (normalized query, type)."""
    cache_fn = os.path.join(outdir, 'pair_cache.jsonl')
    cache = {}
    if os.path.exists(cache_fn):
        for l in open(cache_fn):
            d = json.loads(l); cache[d['key']] = d
    occ = collections.Counter(); first = {}
    for t, ms in mentions_by_tid.items():
        for m in ms or []:
            k = pair_key(m); occ[k] += 1
            first.setdefault(k, (m, t))
    todo = [k for k in occ if k not in cache]
    print('pairs', len(occ), 'cached', len(occ) - len(todo), 'new', len(todo), flush=True)
    pool = mp.Pool(pool_procs, initializer=_init)
    args = [(first[k][0]['query'], first[k][0]['mention'], LOOKUP_TYPE.get(first[k][0]['type'], first[k][0]['type'])) for k in todo]
    cands = pool.map(_cands, args, chunksize=32); pool.close()
    new = {}
    llm = []
    for k, cs in zip(todo, cands):
        m, t = first[k]
        d = {'key': k, 'query': m['query'], 'type': m['type'], 'n_cands': len(cs), 'cands': cs[:5]}
        det = deterministic(cs, m['type'], m['query'])
        if det:
            d.update({'resolver': 'det', 'chosen': det, 'status': 'accepted'})
        elif not cs:
            d.update({'resolver': 'no_candidates', 'chosen': None, 'status': None})
        else:
            d['_cands'] = cs; d['_example'] = texts_by_tid[t]['text'][:160]; llm.append(d)
        new[k] = d
    def ask(batch):
        lines = []
        for jid, d in batch:
            c = '\n'.join(f"  {i + 1}. [{x['system']} {x['code']}] {x['pt']}" + (f" ({x['tag']})" if x['tag'] else '') +
                          (f" | matched: {x['matched']}" if x['matched'] and x['matched'].lower() != x['pt'].lower() else '') for i, x in enumerate(d['_cands']))
            lines.append(f"Mention id {jid}: query: {d['query']} | type: {d['type']}\nExample text: {d['_example']}\nCandidates:\n{c}")
        return batch, call(ledger, 'pick', 'TASK: PICK\n\n' + '\n\n'.join(lines), 1200)
    numbered = list(enumerate(llm))
    stopped = None
    with cf.ThreadPoolExecutor(THREADS) as ex:
        futs = [ex.submit(ask, numbered[i:i + PICK_BATCH]) for i in range(0, len(numbered), PICK_BATCH)]
        with open(cache_fn, 'a') as cf_out:
            for fu in cf.as_completed(futs):
                try:
                    batch, r = fu.result()
                except Stop as e:
                    stopped = str(e); continue
                ans = {}
                for a in (r.get('answers') or []) if isinstance(r, dict) else []:
                    try:
                        ans[int(a['id'])] = int(a.get('pick') or 0)
                    except Exception:
                        pass
                for jid, d in batch:
                    if jid not in ans:
                        d['resolver'] = 'llm_missing'; d['chosen'] = None; d['status'] = None
                        continue                       # not cached: retried on resume
                    p = ans[jid]; d['resolver'] = 'llm'; d['pick'] = p
                    if 1 <= p <= len(d['_cands']) and (d['_cands'][p - 1]['tag'] or '') not in NONCLINICAL_TAGS:
                        ch = d['_cands'][p - 1]; d['chosen'] = ch; d['status'] = 'accepted' if ch['how'] in ACCEPT_HOW else 'needs_review'
                    else:
                        d['chosen'] = None; d['status'] = None
                    cf_out.write(json.dumps({x: v for x, v in d.items() if not x.startswith('_')}, ensure_ascii=False) + '\n')
            for d in new.values():
                if d['resolver'] in ('det', 'no_candidates'):
                    cf_out.write(json.dumps(d, ensure_ascii=False) + '\n')
    for k, d in new.items():
        cache[k] = {x: v for x, v in d.items() if not x.startswith('_')}
    return cache, occ, len(llm), stopped

# ----------------------------------------------------------------------------- metrics / projection
def heaps_phase2b():
    """Unique (query, type) pairs vs mentions in the Phase 2B shards: fit V = K * N^beta."""
    ms = []
    for fn in sorted(glob.glob(os.path.join(HERE, 'full_binding', 'shard_*.json'))):
        for it in json.load(open(fn))['items']:
            for m in it.get('mentions') or []:
                ms.append(norm(m['query']) + '|' + (m.get('type') or ''))
    random.Random(1).shuffle(ms)
    pts = []; seen = set()
    for i, k in enumerate(ms, 1):
        seen.add(k)
        if i in (500, 1000, 2000, 5000, 10000, 20000, 40000, 60000) or i == len(ms):
            pts.append((i, len(seen)))
    xs = [math.log(a) for a, _ in pts]; ys = [math.log(b) for _, b in pts]
    n = len(xs); mx = sum(xs) / n; my = sum(ys) / n
    beta = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sum((x - mx) ** 2 for x in xs)
    return {'points': pts, 'beta': round(beta, 4)}

# ----------------------------------------------------------------------------- pilot
def pilot(n=500):
    out = os.path.join(ROOT, 'pilot'); os.makedirs(out, exist_ok=True)
    texts = load_texts()
    sel_fn = os.path.join(out, 'sample.json')
    if os.path.exists(sel_fn):
        sample = json.load(open(sel_fn))
    else:
        rnd = random.Random(2026); by = collections.defaultdict(list)
        for t in texts:
            by[t['src']].append(t)
        per = {s: n // len(SOURCES) + (1 if i < n % len(SOURCES) else 0) for i, s in enumerate(SOURCES)}
        sample = []
        for s in SOURCES:
            sample += rnd.sample(by[s], per[s])
        json.dump(sample, open(sel_fn, 'w'), ensure_ascii=False)
    led = Ledger()
    t0 = time.time()
    ment = run_extract(sample, out, led, shard_texts=10 ** 9)
    t1 = time.time()
    by_tid = {t['tid']: t for t in sample}
    cache, occ, n_llm_pairs, stopped = resolve(ment, by_tid, out, led)
    t2 = time.time()
    # fan out
    rows_ = []
    for t in sample:
        for m in ment.get(t['tid']) or []:
            d = cache.get(pair_key(m), {})
            rows_.append({'tid': t['tid'], 'src': t['src'], 'text': t['text'], 'n_units': len(t['unit_ids']), **m,
                          'resolver': d.get('resolver'), 'status': d.get('status'), 'chosen': d.get('chosen')})
    json.dump(rows_, open(os.path.join(out, 'bindings.json'), 'w'), ensure_ascii=False, indent=0)
    L = led.dump()
    n_m = len(rows_); st = collections.Counter(r['status'] for r in rows_)
    res = collections.Counter(r['resolver'] for r in rows_)
    llm_occ = sum(occ[k] for k, d in cache.items() if d.get('resolver') == 'llm' and k in occ)
    det_pairs = sum(1 for k in occ if cache.get(k, {}).get('resolver') == 'det')
    M = {'texts': len(sample), 'units_covered': sum(len(t['unit_ids']) for t in sample), 'by_src': dict(collections.Counter(t['src'] for t in sample)),
         'texts_extracted': sum(1 for t in sample if ment.get(t['tid']) is not None), 'texts_with_mentions': sum(1 for t in sample if ment.get(t['tid'])),
         'mentions': n_m, 'mentions_per_text': round(n_m / len(sample), 3), 'unique_pairs': len(occ),
         'pairs_deterministic': det_pairs, 'pairs_llm': n_llm_pairs, 'pairs_no_candidates': sum(1 for k in occ if cache.get(k, {}).get('resolver') == 'no_candidates'),
         'mention_resolver': dict(res), 'status': {str(k): v for k, v in st.items()},
         'accepted_rate_of_mentions': round(st['accepted'] / max(1, n_m), 4), 'bound_rate_of_mentions': round((st['accepted'] + st['needs_review']) / max(1, n_m), 4),
         'step3_cache_hit_rate': round(1 - n_llm_pairs / max(1, llm_occ), 4), 'pair_reuse_rate_all': round(1 - len(occ) / max(1, n_m), 4),
         'det_rate_of_pairs': round(det_pairs / max(1, len(occ)), 4), 'usage': L, 'stopped': stopped,
         'secs': {'extract': round(t1 - t0, 1), 'resolve': round(t2 - t1, 1)}}
    # projection
    ex = json.load(open(os.path.join(ROOT, 'export_stats.json')))
    N = ex['distinct_texts']
    usd_ext_per_text = L['usd_extract'] / len(sample)
    usd_pick_per_pair = L['usd_pick'] / max(1, n_llm_pairs)
    H = heaps_phase2b(); beta = H['beta']
    m_full = M['mentions_per_text'] * N
    v_full = len(occ) * (m_full / max(1, n_m)) ** beta                    # Heaps' law, Phase 2B exponent
    v_lin = len(occ) * (m_full / max(1, n_m))                             # no reuse beyond pilot level (upper bound)
    llm_share = n_llm_pairs / max(1, len(occ))
    P = {'distinct_texts': N, 'units': ex['units'], 'usd_extract_per_text': round(usd_ext_per_text, 6), 'usd_pick_per_llm_pair': round(usd_pick_per_pair, 6),
         'heaps_beta_phase2b': beta, 'heaps_points_phase2b': H['points'], 'projected_mentions': round(m_full), 'projected_unique_pairs_heaps': round(v_full),
         'projected_unique_pairs_upper': round(v_lin), 'llm_share_of_pairs': round(llm_share, 4),
         'usd_extract_full': round(usd_ext_per_text * N, 2), 'usd_pick_full_heaps': round(v_full * llm_share * usd_pick_per_pair, 2),
         'usd_pick_full_upper': round(v_lin * llm_share * usd_pick_per_pair, 2)}
    P['usd_total_full_heaps'] = round(P['usd_extract_full'] + P['usd_pick_full_heaps'], 2)
    P['usd_total_full_upper'] = round(P['usd_extract_full'] + P['usd_pick_full_upper'], 2)
    M['projection'] = P
    json.dump(M, open(os.path.join(out, 'pilot_metrics.json'), 'w'), indent=1)
    print(json.dumps(M, indent=1))

# ----------------------------------------------------------------------------- full run
def run():
    texts = load_texts()
    led = Ledger()
    ment = run_extract(texts, os.path.join(ROOT, 'full'), led)
    by_tid = {t['tid']: t for t in texts}
    cache, occ, n_llm, stopped = resolve(ment, by_tid, os.path.join(ROOT, 'full'), led)
    L = led.dump(); L['total_usd_incl_resumed'] = round(led.total(), 4); L['stopped'] = stopped
    json.dump(L, open(os.path.join(ROOT, 'full', 'ledger.json'), 'w'), indent=1)
    print(json.dumps(L, indent=1))

def load(dry_run=False):
    """Fan out text-level bindings to every unit_id and load into Neon kg (tag prose-binding-v1). Idempotent via mention_key."""
    from db import q, rows
    from load_bindings import chunked
    import sqlite3
    d = os.path.join(ROOT, 'full')
    texts = {t['tid']: t for t in load_texts()}
    ment = {}
    for fn in sorted(glob.glob(os.path.join(d, 'extract_*.json'))):
        ment.update(json.load(open(fn))['mentions'])
    cache = {}
    for l in open(os.path.join(d, 'pair_cache.jsonl')):
        x = json.loads(l); cache[x['key']] = x
    TAG = 'prose-binding-v1'
    rid = None if dry_run else (rows("select run_id from kg.binding_runs where params->>'tag' = $1", [TAG]) or
           rows("""insert into kg.binding_runs (mention_model, linker, terminology, params, notes) values
                   ('bedrock:global.anthropic.claude-haiku-4-5-20251001-v1:0', 'pair cache: deterministic exact or Haiku pick over terminology.db candidates',
                    $1::jsonb, $2::jsonb, 'Prose recommendation concept binding') returning run_id""",
                [json.dumps(json.load(open(os.path.join(HERE, 'terminology_index_stats.json')))), json.dumps({'tag': TAG, 'script': 'ontology/prose_binding.py'})]))[0]['run_id']
    ment_rows, mc_rows, concepts = [], [], set()
    for t, ms in ment.items():
        for mi, m in enumerate(ms or []):
            c = cache.get(pair_key(m), {})
            for unit_id, uid in zip(texts[t]['unit_ids'], texts[t]['uids']):
                key = f"r{rid}:{uid}:text:{mi}"
                ment_rows.append({'k': key, 'u': unit_id, 't': m['mention'], 'qt': m['query'], 'ty': m['type'], 'a': m['assertion']})
                if c.get('chosen'):
                    ch = c['chosen']; concepts.add((ch['system'], ch['code']))
                    mc_rows.append({'k': key, 's': ch['system'], 'c': ch['code'], 'h': ch['how'] + (':det' if c['resolver'] == 'det' else ''), 'st': c['status']})
    exp = {'mentions': len(ment_rows), 'bindings': len(mc_rows), 'accepted': sum(1 for x in mc_rows if x['st'] == 'accepted'),
           'needs_review': sum(1 for x in mc_rows if x['st'] == 'needs_review'), 'concepts': len(concepts),
           'units_with_mentions': len({x['u'] for x in ment_rows}), 'texts': len(texts), 'texts_extracted': sum(1 for v in ment.values() if v is not None)}
    json.dump(exp, open(os.path.join(d, 'load_expected.json'), 'w'), indent=1)
    print(json.dumps(exp), flush=True)
    if dry_run:
        return
    con = sqlite3.connect(os.path.join(HERE, 'terminology.db'))
    crow = []
    for (s, c) in concepts:
        x = con.execute('select pt, fsn, tag, tty, active from concepts where system = ? and code = ?', (s, c)).fetchone()
        crow.append({'s': s, 'c': c, 'pt': x[0], 'f': x[1], 'tag': x[2], 'tty': x[3], 'a': bool(x[4])})
    for ch in chunked(crow):
        q("""insert into kg.concepts (system, code, preferred_term, fsn, semantic_tag, tty, active)
             select s, c, pt, f, tag, tty, a from jsonb_to_recordset($1::jsonb) r(s text, c text, pt text, f text, tag text, tty text, a boolean)
             on conflict (system, code) do nothing""", [json.dumps(ch)])
    syn = []
    for (s, c) in concepts:
        for term, nrm, kind in con.execute('select t.term, t.norm, t.kind from terms t join concepts k on k.cid = t.cid where k.system = ? and k.code = ?', (s, c)):
            syn.append({'s': s, 'c': c, 't': term, 'n': nrm, 'k': kind})
    for ch in chunked(syn, 4000):
        q("""insert into kg.concept_synonyms (concept_id, synonym, synonym_norm, kind)
             select k.concept_id, r.t, r.n, r.k from jsonb_to_recordset($1::jsonb) r(s text, c text, t text, n text, k text)
             join kg.concepts k on k.system = r.s and k.code = r.c on conflict do nothing""", [json.dumps(ch)])
    print('concepts and synonyms loaded', len(crow), len(syn), flush=True)
    for ch in chunked(ment_rows):
        q("""insert into kg.mentions (run_id, unit_id, origin, mention_text, query_text, mention_type, assertion, extractor, mention_key)
             select $2, u, 'text', t, qt, ty, a, 'haiku-4.5 prose_binding.py', k from jsonb_to_recordset($1::jsonb) r(k text, u bigint, t text, qt text, ty text, a text)
             on conflict (mention_key) do nothing""", [json.dumps(ch), rid])
    for ch in chunked(mc_rows):
        q("""insert into kg.mention_concepts (mention_id, concept_id, rank, match_method, status, is_primary)
             select m.mention_id, k.concept_id, 1, r.h, r.st, true from jsonb_to_recordset($1::jsonb) r(k text, s text, c text, h text, st text)
             join kg.mentions m on m.mention_key = r.k join kg.concepts k on k.system = r.s and k.code = r.c
             on conflict (mention_id, concept_id) do nothing""", [json.dumps(ch)])

def verify():
    from db import rows
    d = os.path.join(ROOT, 'full')
    exp = json.load(open(os.path.join(d, 'load_expected.json')))
    rid = rows("select run_id from kg.binding_runs where params->>'tag' = 'prose-binding-v1'")[0]['run_id']
    V = {'run_id': rid, 'expected': exp}
    g = rows("""select count(distinct m.mention_id) mentions, count(mc.mention_id) bindings, count(*) filter (where mc.status = 'accepted') accepted,
                count(*) filter (where mc.status = 'needs_review') needs_review, count(distinct m.unit_id) units_with_mentions, count(distinct mc.concept_id) concepts
                from kg.mentions m left join kg.mention_concepts mc using (mention_id) where m.run_id = $1""", [rid])[0]
    V['neon_run'] = {k: int(v) for k, v in g.items()}
    V['exact_match'] = all(V['neon_run'][k] == exp[k] for k in ('mentions', 'bindings', 'accepted', 'needs_review', 'units_with_mentions', 'concepts'))
    V['counts'] = {t: int(rows(f'select count(*) n from kg.{t}')[0]['n']) for t in
                   ('concepts', 'concept_synonyms', 'concept_relations', 'mentions', 'mention_concepts', 'binding_runs', 'binding_review_queue', 'units', 'unit_links', 'thresholds')}
    V['status_all'] = {r['status']: int(r['n']) for r in rows('select status, count(*) n from kg.mention_concepts group by 1')}
    V['orphans'] = {
        'mentions_without_unit': int(rows('select count(*) n from kg.mentions m left join kg.units u using (unit_id) where u.unit_id is null')[0]['n']),
        'mentions_without_run': int(rows('select count(*) n from kg.mentions m left join kg.binding_runs r using (run_id) where r.run_id is null')[0]['n']),
        'mc_without_mention': int(rows('select count(*) n from kg.mention_concepts mc left join kg.mentions m using (mention_id) where m.mention_id is null')[0]['n']),
        'mc_without_concept': int(rows('select count(*) n from kg.mention_concepts mc left join kg.concepts c using (concept_id) where c.concept_id is null')[0]['n']),
        'synonyms_without_concept': int(rows('select count(*) n from kg.concept_synonyms s left join kg.concepts c using (concept_id) where c.concept_id is null')[0]['n']),
        'concepts_unused': int(rows('select count(*) n from kg.concepts c where not exists (select 1 from kg.mention_concepts mc where mc.concept_id = c.concept_id)')[0]['n']),
        'mentions_with_2plus_primary': int(rows('select count(*) n from (select mention_id from kg.mention_concepts where is_primary group by 1 having count(*) > 1) x')[0]['n'])}
    V['by_source_prose'] = rows("""select sp.source_code src, count(distinct u.unit_id) units,
            count(distinct m.unit_id) units_with_mentions, count(distinct m.mention_id) mentions, count(mc.mention_id) bindings,
            count(*) filter (where mc.status = 'accepted') accepted, count(*) filter (where mc.status = 'needs_review') needs_review
          from kg.units u join kg.source_precedence sp using (source_id) left join kg.mentions m on m.unit_id = u.unit_id and m.run_id = $1
          left join kg.mention_concepts mc on mc.mention_id = m.mention_id where u.unit_type = 'recommendation' group by 1 order by 1""", [rid])
    link = """with cs as (select mc.concept_id, sp.source_code from kg.mention_concepts mc join kg.mentions m using (mention_id) join kg.units u using (unit_id)
                       join kg.source_precedence sp using (source_id) where mc.status = any($1) and mc.is_primary group by 1, 2),
               n as (select concept_id, count(*) k from cs group by 1)
              select count(*) concepts, count(*) filter (where k >= 2) s2, count(*) filter (where k >= 3) s3, count(*) filter (where k >= 4) s4,
                     count(*) filter (where k >= 6) s6, max(k) mx from n"""
    V['linkage_accepted'] = {k: int(v) for k, v in rows(link, [['accepted']])[0].items()}
    V['linkage_all'] = {k: int(v) for k, v in rows(link, [['accepted', 'needs_review']])[0].items()}
    V['top_cross_source'] = rows("""with cs as (select mc.concept_id, sp.source_code, count(*) n from kg.mention_concepts mc join kg.mentions m using (mention_id) join kg.units u using (unit_id)
                       join kg.source_precedence sp using (source_id) where mc.status = 'accepted' and mc.is_primary group by 1, 2)
            select c.system, c.code, c.preferred_term, count(*) sources, sum(n) bindings, string_agg(cs.source_code, ',' order by cs.source_code) srcs
            from cs join kg.concepts c using (concept_id) group by 1, 2, 3 order by 4 desc, 5 desc limit 25""")
    V['by_system_accepted'] = rows("""select c.system, count(distinct c.concept_id) concepts, count(*) bindings from kg.mention_concepts mc join kg.concepts c using (concept_id)
            where mc.status = 'accepted' group by 1 order by 1""")
    json.dump(V, open(os.path.join(HERE, 'prose_binding_verify.json'), 'w'), indent=1, default=str)
    print(json.dumps({k: V[k] for k in ('neon_run', 'exact_match', 'counts', 'orphans', 'linkage_accepted', 'linkage_all')}, indent=1))

def sample(n=100, seed=20261217):
    import csv
    from db import rows
    rid = rows("select run_id from kg.binding_runs where params->>'tag' = 'prose-binding-v1'")[0]['run_id']
    data = rows("""select mc.status, mc.match_method, sp.source_code, u.uid, left(u.text, 300) unit_text, m.mention_text, m.query_text, m.mention_type,
                          c.system, c.code, c.preferred_term, c.semantic_tag
                   from kg.mention_concepts mc join kg.mentions m using (mention_id) join kg.units u using (unit_id)
                   join kg.source_precedence sp on sp.source_id = u.source_id join kg.concepts c using (concept_id)
                   where m.run_id = $1 and mod(abs(hashtext(m.mention_key)), 50) = 0""", [rid])
    rnd = random.Random(seed); strata = collections.defaultdict(list)
    for r in data:
        strata[(r['status'], r['source_code'])].append(r)
    picks = []
    for st, share in (('accepted', n // 2), ('needs_review', n - n // 2)):
        srcs = {k[1]: v for k, v in strata.items() if k[0] == st}
        tot = sum(len(v) for v in srcs.values())
        alloc = {s: min(len(v), max(4, round(share * len(v) / tot))) for s, v in srcs.items()}
        while sum(alloc.values()) > share:
            big = max(alloc, key=alloc.get); alloc[big] -= 1
        while sum(alloc.values()) < share:
            big = max((s for s in alloc if alloc[s] < len(srcs[s])), key=lambda s: len(srcs[s]) - alloc[s]); alloc[big] += 1
        for s, k in sorted(alloc.items()):
            for r in rnd.sample(srcs[s], k):
                r['stratum'] = f'{st}|{s}'; picks.append(r)
    picks.sort(key=lambda r: (r['stratum'], r['uid']))
    cols = ['sample_id', 'stratum', 'status', 'source', 'unit_uid', 'unit_text', 'mention', 'query', 'mention_type', 'system', 'code', 'concept',
            'semantic_tag', 'match_method', 'verdict', 'corrected_system', 'corrected_code', 'reviewer', 'notes']
    with open(os.path.join(HERE, 'prose_review_sample_100.csv'), 'w', newline='') as f:
        w = csv.writer(f); w.writerow(cols)
        for i, r in enumerate(picks, 1):
            w.writerow(['ps100-%03d' % i, r['stratum'], r['status'], r['source_code'], r['uid'], r['unit_text'], r['mention_text'], r['query_text'],
                        r['mention_type'], r['system'], r['code'], r['preferred_term'], r['semantic_tag'], r['match_method'], '', '', '', '', ''])
    print('sample', len(picks), dict(collections.Counter(r['stratum'] for r in picks)))

if __name__ == '__main__':
    a = sys.argv; cmd = a[1]
    if cmd == 'export': export()
    elif cmd == 'pilot': pilot(int(a[a.index('--n') + 1]) if '--n' in a else 500)
    elif cmd == 'run':
        if '--confirm-terminology' not in a:
            sys.exit('refusing: the full run waits for the upgraded terminology.db (pass --confirm-terminology once it is in place)')
        run()
    elif cmd == 'load': load('--dry-run' in a)
    elif cmd == 'verify': verify()
    elif cmd == 'sample': sample()
    elif cmd == 'system-prompt': print(system_prompt())
