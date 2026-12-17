#!/usr/bin/env python3
"""Prose-to-steps extraction (prompt prose-v1) for prose-only clinical guidelines.

Reads pathways.full_text (read-only; Neon is never written), chunks it by section/heading
(NICE markdown) or by page with heading hints (PDF text from WHO/SIGN/ESC/ICMR/NCCN), asks
Bedrock Claude Haiku 4.5 for structured clinical steps + directed links, validates the JSON,
checks every quote and number against the source chunk, and emits rows shaped for
kg.units / kg.unit_links / kg.thresholds (schema_v1.sql).  Public guideline text only.

Usage:
  python extract_prose_steps.py --ids 1172,1081 [--workers 8] [--out pilot_out]
  python extract_prose_steps.py --dry-run --ids-file audit/gap_ids.json   # chunk + token stats only, no LLM
"""
import argparse, concurrent.futures as cf, difflib, hashlib, json, os, re, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
PROMPT_VERSION = os.environ.get('PROSE_PROMPT', 'prose-v3')
MODEL = 'global.anthropic.claude-haiku-4-5-20251001-v1:0'
PRICE_IN, PRICE_OUT = 1.00, 5.00          # USD per million tokens, Claude Haiku 4.5
SRC_CODE = {1: 'ICMR', 2: 'NCCN', 4: 'ACR', 5: 'SIGN', 6: 'ESC', 7: 'NICE', 8: 'WHO', 22: 'EVEN'}
KINDS = {'condition', 'symptom', 'decision', 'test', 'action', 'outcome'}
NODE_CLASS = {'clinical', 'administrative'}
LINK_TYPES = {'flow', 'alternative', 'exception'}
STRENGTH = {'strong', 'conditional', 'against', 'not_stated'}
OPS = {'<', '<=', '>', '>=', '=', 'between', None}

# ---------------------------------------------------------------- chunking
SKIP_HEAD = re.compile(r'(rationale|terms used|recommendations? for research|^context$|finding more information|'
    r'update information|putting this guideline into practice|committee|evidence review|acknowledg|declaration|'
    r'conflicts? of interest|^references|bibliography|^contents|abbreviations|glossary|methodolog|funding|'
    r'how this guideline was developed|guideline development group|annex|appendix|supplementary)', re.I)
REF_LINE = re.compile(r'(doi[:.]|et al\.?|\b(19|20)\d\d\s*;\s*\d|https?://|PMID|\bvol\.|\bpp?\.\s*\d)', re.I)
TOC_LINE = re.compile(r'\.{5,}\s*\d+\s*$|\s{3,}\d{1,3}\s*$')

def md_sections(text):
    """Split markdown on headings; return [(start, end, heading_path)]."""
    heads = [(m.start(), len(m.group(1)), m.group(2).strip()) for m in re.finditer(r'^(#{1,6})\s+(.+)$', text, re.M)]
    if not heads: return [(0, len(text), [])]
    out, path = [], []
    if heads[0][0] > 0: out.append((0, heads[0][0], []))
    for i, (pos, lvl, title) in enumerate(heads):
        path = [p for p in path if p[0] < lvl] + [(lvl, title)]
        end = heads[i + 1][0] if i + 1 < len(heads) else len(text)
        out.append((pos, end, [t for _, t in path]))
    return out

def pdf_pages(text):
    """Split pdftotext output on form feeds; returns [(start, end, page_no, heading_hint)]."""
    out, pos = [], 0
    for n, pg in enumerate(text.split('\f'), 1):
        hint = ''
        for l in pg.split('\n')[:40]:
            s = l.strip()
            if 4 <= len(s) <= 90 and (re.match(r'^\d+(\.\d+)*\.?\s+[A-Z][^.]{3,}$', s) or (s.isupper() and sum(c.isalpha() for c in s) > 6)):
                hint = s; break
        out.append((pos, pos + len(pg), n, hint)); pos += len(pg) + 1
    return out

def skip_reason(body, heading='', md=False):
    if heading and SKIP_HEAD.search(heading): return 'heading:' + SKIP_HEAD.search(heading).group(0).lower()
    if md: body = re.sub(r'\]\([^)]*\)', ']', body)          # markdown link targets are not references
    lines = [l for l in body.split('\n') if l.strip()]
    if not lines: return 'empty'
    if not md and len(body.strip()) < 200: return 'tiny'
    if len(lines) >= 4 and sum(bool(REF_LINE.search(l)) for l in lines) / len(lines) > 0.30: return 'references'
    if len(lines) >= 4 and sum(bool(TOC_LINE.search(l)) for l in lines) / len(lines) > 0.35: return 'toc'
    head = body[:400].lower()
    for w in ('acknowledgements', 'declarations of interest', 'declaration of interests', 'conflict of interest', 'contents\n', 'list of contributors', 'guideline development group'):
        if w in head: return 'front:' + w.strip()
    return None

def chunk(text, max_chars=14000):
    """Return chunks [{spans:[[s,e],...], headings, page_from, page_to}] and skipped spans.
    Skipped spans (references, rationale, front matter...) are cut out; a chunk can join non-adjacent kept spans."""
    is_md = len(re.findall(r'^#{1,6} ', text, re.M)) >= 5
    units, skipped = [], []
    if is_md:
        for s, e, path in md_sections(text):
            body = text[s:e]; head = ' > '.join(path)
            hit = next((p for p in path if SKIP_HEAD.search(p)), None)
            r = ('heading:' + SKIP_HEAD.search(hit).group(0).lower()) if hit else skip_reason(body, '', md=True)
            if r: skipped.append({'start': s, 'end': e, 'why': r, 'heading': head}); continue
            units.append({'start': s, 'end': e, 'heading': ' > '.join(path[-2:]), 'page': None})
    else:
        for s, e, n, hint in pdf_pages(text):
            body = text[s:e]; r = skip_reason(body)
            if r: skipped.append({'start': s, 'end': e, 'why': r, 'page': n}); continue
            units.append({'start': s, 'end': e, 'heading': hint, 'page': n})
    fine = []
    for u in units:
        if u['end'] - u['start'] <= max_chars: fine.append(u); continue
        s = u['start']
        while s < u['end']:
            e = min(u['end'], s + max_chars)
            if e < u['end']:
                cut = text.rfind('\n\n', s + max_chars // 2, e)
                e = cut if cut > 0 else e
            fine.append(dict(u, start=s, end=e)); s = e
    chunks, cur = [], None
    for u in fine:
        size = u['end'] - u['start']
        if cur and cur['size'] + size <= max_chars:
            if cur['spans'][-1][1] >= u['start'] - 2: cur['spans'][-1][1] = u['end']
            else: cur['spans'].append([u['start'], u['end']])
            cur['size'] += size; cur['headings'].append(u['heading'])
            if u['page']: cur['page_to'] = u['page']
        else:
            if cur: chunks.append(cur)
            cur = {'spans': [[u['start'], u['end']]], 'size': size, 'headings': [u['heading']], 'page_from': u['page'], 'page_to': u['page']}
    if cur: chunks.append(cur)
    for c in chunks:
        c['headings'] = [h for i, h in enumerate(c['headings']) if h and h not in c['headings'][:i]]
    return chunks, skipped, ('markdown' if is_md else 'pdf_text')

def chunk_text(text, ch):
    return '\n'.join(text[s:e] for s, e in ch['spans'])

# ---------------------------------------------------------------- prompt
PROMPT = """You convert clinical guideline text into a structured clinical step graph.
Guideline: {title} ({src}). Section(s): {heads}.{pages}

Extract every clinically actionable recommendation in the TEXT as atomic steps, plus the directed links between them.
Unit kinds:
- symptom: presenting symptom/sign/finding that triggers care
- condition: diagnosis, patient group or clinical state a recommendation applies to
- decision: an explicit branching question or criterion (e.g. "Is pyuria present?", "CURB-65 >= 3?")
- test: investigation, examination, assessment tool or monitoring
- action: treatment, drug, referral, procedure, advice or management step
- outcome: an end state or result (e.g. "UTI confirmed", "discharge", "treatment failure")
Rules:
1. Only use what the TEXT says. Never add drugs, doses, thresholds, durations or ages that are not written in it. Copy numbers exactly.
2. One unit = one step. Split "do X and Y" into two units when they are distinct steps. Merge pure restatements.
3. label: <= 120 chars, self-contained (name the drug/test/condition, not "it"). details: <= 300 chars of extra specifics from the text (dose, route, timing, population, exceptions) or "".
4. quote: a VERBATIM excerpt (15-160 chars) copied from the TEXT that supports the unit. Copy exactly, including odd spacing words; do not paraphrase.
5. thresholds: every numeric cut-off / dose / duration / age limit in the unit, each {{"raw_text": verbatim, "operator": "<|<=|>|>=|=|between|null", "value_low": number|null, "value_high": number|null, "unit": str|null}}.
6. strength: ONLY when the TEXT shows an explicit grading for that recommendation: ESC Class/Level (e.g. "Class I, Level A"), GRADE wording ("strong recommendation", "conditional recommendation", "weak recommendation" with certainty), SIGN grades/"R"/good practice point, or, for NICE only, the offer/consider/do not wording that NICE defines. strength_raw = that verbatim grading. strength = strong | conditional | against | not_stated (NICE: offer/refer/measure/must = strong; consider = conditional; do not = against). If no explicit grading is shown, strength = not_stated and strength_raw = null; never infer strength from words like should, may, recommended, indicated. evidence = certainty/level text or null.
7. rec_id: the guideline's recommendation number if shown (e.g. "1.1.4", "R3") else null.
8. node_class: clinical, or administrative (service organisation, documentation, training, policy).
9. links: directed edges in care order, from the trigger/condition to the test/decision to the action/outcome. link_type: flow (default; next step), alternative (two options for the same situation), exception (step that applies instead when a condition holds). condition: the branch label when the text gives one (e.g. "if positive", "if eGFR < 30", "in pregnancy") else null. Every unit should be connected when the text implies an order; do not invent order that is not implied.
10. Skip background, epidemiology, evidence summaries, methods, research recommendations, references and implementation advice. If the TEXT has no clinical recommendations return {{"units": [], "links": []}}.
12. RECOMMENDATIONS ONLY. Never turn study results, trial or cohort findings, effect sizes (RR, OR, HR, CI, p values, % reductions, participant counts), prevalence figures or evidence summaries into units, even when they mention a threshold or an outcome. If a study and a recommendation give different cut-offs, use only the recommendation's cut-off. Do not extract comparator arms or outcome measures from evidence reviews (e.g. "phenytoin vs magnesium sulfate", "maternal death", "perinatal death", "Apgar <7" listed as trial outcomes): an outcome unit is only a clinical end state that the recommended care pathway leads to. An intervention the guideline does not recommend appears only as an explicit against-recommendation. Never add numbers or definitions the TEXT does not state (e.g. do not expand "at term" to a week count).{rule11}
Return ONLY compact single-line JSON (no indentation, no markdown fence): {{"units": [{{"key": "u1", "kind": ..., "label": ..., "details": ..., "quote": ..., "thresholds": [...], "strength": ..., "strength_raw": ..., "evidence": ..., "rec_id": ..., "population": str|null, "node_class": ...}}], "links": [{{"from": "u1", "to": "u2", "link_type": "flow", "condition": null}}]}}

TEXT:
<<<
{text}
>>>"""

RULE11 = """
11. Work through the WHOLE TEXT in order, to its very last paragraph; do not stop early. Every numbered or graded recommendation in the TEXT must yield at least one unit carrying its rec_id."""
REC_ID_RE = re.compile(r'^#+\s*(\d+\.\d+\.\d+)\b', re.M)   # NICE markdown recommendation headings

def rec_ids_in(text): return set(REC_ID_RE.findall(text))
def rec_ids_out(obj): return {x for u in obj.get('units', []) for x in re.findall(r'\d+\.\d+\.\d+', str(u.get('rec_id') or ''))}

# ---------------------------------------------------------------- validation
def norm(s):
    s = (s or '').lower().replace('\u00ad', '').replace('\u2010', '-').replace('\u2011', '-').replace('\u2013', '-').replace('\u2014', '-')
    s = re.sub(r'-\s*\n\s*', '', s)
    s = re.sub(r'\[([^\]]*)\]\([^)]*\)', r'\1', s)          # markdown links -> text
    s = re.sub(r'[*_#|>]', ' ', s)
    s = re.sub(r'[\u2018\u2019\u201c\u201d"\']', '', s)
    return re.sub(r'\s+', ' ', s).strip()

NUM = re.compile(r'(?<![\w.])\d+(?:[.,]\d+)?')
def nums(s):
    s = (s or '').replace('\u00b7', '.').replace('^', '').replace('\u2009', ' ').replace('\u202f', ' ')
    s = re.sub(r'(?<=\d)[, ](?=\d{3}\b)', '', s)      # 1,000 / 1 000 -> 1000; 0·5 -> 0.5; 10^9 -> 109 (pdftotext drops superscripts)
    return {n.replace(',', '.') for n in NUM.findall(s)}

def quote_status(q, src_norm):
    qn = norm(q)
    if not qn: return 'missing'
    if qn in src_norm: return 'exact'
    sm = difflib.SequenceMatcher(None, src_norm, qn, autojunk=False)
    m = sm.find_longest_match(0, len(src_norm), 0, len(qn))
    if m.size >= 0.6 * len(qn): return 'partial'
    words = qn.split(); grams = [' '.join(words[i:i + 3]) for i in range(max(1, len(words) - 2))]   # 3-grams survive 2-column PDF interleaving
    hit = sum(g in src_norm for g in grams) / len(grams)
    return 'partial' if hit >= 0.6 else 'not_found'

def validate(obj, src_text, ext_keys=()):
    errs = []
    if not isinstance(obj, dict) or not isinstance(obj.get('units'), list) or not isinstance(obj.get('links'), list):
        return ['top-level must be {units:[], links:[]}'], {}
    keys, stats = set(), {'units': 0, 'links': 0, 'quote_exact': 0, 'quote_partial': 0, 'quote_not_found': 0, 'ungrounded_numbers': []}
    src_norm = norm(src_text); src_nums = nums(src_text) | nums(src_norm) | nums(src_text.replace(',', '.'))
    for u in obj['units']:
        k = u.get('key')
        if not k or k in keys: errs.append('bad/duplicate key %r' % k)
        keys.add(k)
        if u.get('kind') not in KINDS: errs.append('%s kind %r' % (k, u.get('kind')))
        if not isinstance(u.get('label'), str) or not u['label'].strip(): errs.append('%s empty label' % k)
        if u.get('strength', 'not_stated') not in STRENGTH: errs.append('%s strength %r' % (k, u.get('strength')))
        if u.get('node_class', 'clinical') not in NODE_CLASS: errs.append('%s node_class %r' % (k, u.get('node_class')))
        if not isinstance(u.get('thresholds', []), list): errs.append('%s thresholds not list' % k)
        for t in u.get('thresholds') or []:
            if not isinstance(t, dict) or not t.get('raw_text'): errs.append('%s threshold without raw_text' % k)
            elif t.get('operator') not in OPS: errs.append('%s threshold op %r' % (k, t.get('operator')))
            for f in ('value_low', 'value_high'):
                if isinstance(t, dict) and t.get(f) is not None and not isinstance(t.get(f), (int, float)): errs.append('%s threshold %s not number' % (k, f))
        qs = quote_status(u.get('quote'), src_norm); u['_quote'] = qs; stats['quote_' + ('exact' if qs == 'exact' else 'partial' if qs == 'partial' else 'not_found')] += 1
        claimed = nums(u.get('label')) | nums(u.get('details')) | set().union(*[nums(t.get('raw_text')) for t in u.get('thresholds') or [] if isinstance(t, dict)] or [set()])
        bad = sorted(n for n in claimed if n not in src_nums)
        u['_ungrounded_numbers'] = bad
        if bad: stats['ungrounded_numbers'].append({'key': k, 'label': u.get('label'), 'numbers': bad})
    for l in obj['links']:
        if l.get('from') not in (keys | set(ext_keys)) or l.get('to') not in (keys | set(ext_keys)): errs.append('link endpoint missing %r->%r' % (l.get('from'), l.get('to')))
        elif l.get('from') == l.get('to'): errs.append('self loop %r' % l.get('from'))
        if l.get('link_type', 'flow') not in LINK_TYPES: errs.append('link_type %r' % l.get('link_type'))
    stats['units'], stats['links'] = len(obj['units']), len(obj['links'])
    return errs, stats

# ---------------------------------------------------------------- LLM
_AUTH = None
def auth():
    global _AUTH
    if _AUTH is None:
        sys.path.insert(0, '/home/box/shared/cdmss-cohort-runner')
        from bedrock_auth import BedrockAuth
        _AUTH = BedrockAuth('/home/box/shared/bedrock/sa-key.json', '588427270277', 'arn:aws:iam::782595373278:role/GCPBedrockRole')
    return _AUTH

def parse_json(txt):
    txt = txt.strip()
    if txt.startswith('```'): txt = txt.split('\n', 1)[1].rsplit('```', 1)[0]
    i, j = txt.find('{'), txt.rfind('}')
    return json.loads(txt[i:j + 1])

def call_llm(prompt, max_tokens):
    last = ''
    for a in range(8):
        try:
            r = auth().client().converse(modelId=MODEL, messages=[{'role': 'user', 'content': [{'text': prompt}]}],
                                         inferenceConfig={'maxTokens': max_tokens, 'temperature': 0})
            return ''.join(c.get('text', '') for c in r['output']['message']['content']), r['usage'], r.get('stopReason')
        except Exception as e:
            last = str(e)[:300]
            if 'xpired' in last or 'ecurity token' in last: auth().invalidate()
            time.sleep(min(60, 5 * (a + 1)) + (a * 2))
    raise RuntimeError(last)

def split_half(text):
    mid = len(text) // 2
    cut = text.rfind('\n\n', len(text) // 4, mid + len(text) // 4)
    if cut <= 0: cut = text.rfind('\n', 0, mid + 1)
    if cut <= 0: cut = mid
    return text[:cut], text[cut:]

def extract_text(job, text, depth=0):
    """One LLM pass on text; on output truncation split the text in half (max depth 2). Returns (obj|None, usage, tries)."""
    p, ch = job['p'], job['ch']
    pages = '' if not ch['page_from'] else ' PDF pages %s-%s.' % (ch['page_from'], ch['page_to'])
    prompt = PROMPT.format(title=p['title'], src=job['src'], heads=' | '.join(ch['headings'][:6])[:400] or 'n/a', pages=pages, text=text, rule11=RULE11 if PROMPT_VERSION != 'prose-v1' else '')
    if job.get('only_recs'):
        prompt += ('\n\nONLY extract units for these numbered recommendations, which were missed earlier: %s. New unit keys must be m1, m2, ... '
                   'These units already exist; do not repeat them, but DO link your new units to them (use their keys in links) wherever the care order connects:\n%s'
                   % (', '.join(job['only_recs']), '\n'.join(job.get('ext_list', []))[:12000]))
    usage = {'inputTokens': 0, 'outputTokens': 0}; tries = []; last = None
    for attempt in range(2):
        try:
            out, u, stop = call_llm(prompt, 16000)
        except Exception as e:
            tries.append({'error': str(e)[:200], 'depth': depth}); continue
        for k in usage: usage[k] += u.get(k, 0)
        if stop == 'max_tokens' and depth < 2:
            tries.append({'stop': 'max_tokens', 'depth': depth, 'action': 'split'})
            objs = []
            for i, half in enumerate(split_half(text)):
                o, uu, tt = extract_text(job, half, depth + 1)
                for k in usage: usage[k] += uu[k]
                tries += tt
                if o is None: return None, usage, tries
                pre = 'ab'[i]
                for x in o['units']: x['key'] = pre + str(x['key'])
                for l in o['links']: l['from'] = pre + str(l.get('from')); l['to'] = pre + str(l.get('to'))
                objs.append(o)
            return {'units': objs[0]['units'] + objs[1]['units'], 'links': objs[0]['links'] + objs[1]['links']}, usage, tries
        try:
            obj = parse_json(out)
        except Exception as e:
            tries.append({'parse_error': str(e)[:120], 'stop': stop, 'depth': depth})
            prompt += '\n\nYour previous answer was not valid JSON. Return ONLY valid compact JSON.'; continue
        errs, _ = validate(json.loads(json.dumps(obj)), text, job.get('ext_keys', ()))
        tries.append({'schema_errors': errs[:20], 'stop': stop, 'depth': depth})
        if not errs: return obj, usage, tries
        last = obj
        prompt += '\n\nYour previous JSON failed validation: %s. Fix these and return the full JSON again.' % '; '.join(errs[:10])
    return (None, usage, tries) if last is None else (dict(last, _invalid=True), usage, tries)

def extract_chunk(job):
    obj, usage, tries = extract_text(job, job['text'])
    res = {'ci': job['ci'], 'usage': usage, 'tries': tries, 'attempts': sum(1 for t in tries if 'action' not in t)}
    if obj is None: return dict(res, ok=False)
    if PROMPT_VERSION != 'prose-v1':          # completeness loop: re-ask for numbered recommendations that got no unit
        missing = sorted(rec_ids_in(job['text']) - rec_ids_out(obj), key=lambda s: [int(x) for x in s.split('.')])
        res['missing_rec_ids_first_pass'] = missing
        if missing:
            ext = ['%s | %s | %s%s' % (u.get('key'), u.get('kind'), (u.get('label') or '')[:110], (' | rec ' + str(u.get('rec_id'))) if u.get('rec_id') else '') for u in obj['units']]
            o2, u2, t2 = extract_text(dict(job, only_recs=missing, ext_keys=[u.get('key') for u in obj['units']], ext_list=ext), job['text'])
            for k in usage: usage[k] += u2[k]
            res['tries'] = tries + [dict(t, followup=True) for t in t2]
            if o2 is not None:
                o2.pop('_invalid', None)
                have = {u['key'] for u in obj['units']}; ren = {}
                for x in o2['units']:
                    k = str(x['key']); nk = k if k.startswith('m') and k not in have else 'm' + k
                    while nk in have or nk in ren.values(): nk += 'x'
                    ren[k] = nk; x['key'] = nk
                nl = []
                for l in o2['links']:
                    a = ren.get(str(l.get('from')), l.get('from') if l.get('from') in have else None)
                    b = ren.get(str(l.get('to')), l.get('to') if l.get('to') in have else None)
                    if a and b and a != b: nl.append(dict(l, **{'from': a, 'to': b}))
                res['followup_links_to_existing'] = sum(1 for l in nl if (l['from'] in have) != (l['to'] in have))
                obj = {'units': obj['units'] + o2['units'], 'links': obj['links'] + nl}
        res['missing_rec_ids_final'] = sorted(rec_ids_in(job['text']) - rec_ids_out(obj))
    invalid = obj.pop('_invalid', False)
    res['postfilter'] = postfilter(obj, job['src'], job['text'])
    errs, st = validate(obj, job['text'])
    if invalid or errs:   # keep only well-formed parts so a single bad link does not drop a chunk
        keys = {u.get('key') for u in obj['units'] if u.get('kind') in KINDS and u.get('label')}
        obj['units'] = [u for u in obj['units'] if u.get('key') in keys]
        obj['links'] = [l for l in obj['links'] if l.get('from') in keys and l.get('to') in keys and l.get('from') != l.get('to')]
        errs2, st = validate(obj, job['text'])
        return dict(res, ok=False, repaired=True, residual_errors=errs2[:10], obj=obj, stats=st)
    return dict(res, ok=True, obj=obj, stats=st)

STUDY_RE = re.compile(r"(\bRR\b|\baOR\b|\bOR\s*[=:]?\s*\d|\bHR\s*[=:]?\s*\d|95\s*%\s*CI|\bCI\s*[:,]?\s*\d|confidence interval|\bp\s*[<=>]\s*0?\.\d|meta-analys|\bcohort\b|\b\d[\d,. ]*\s*(women|patients|participants|people|individuals|infants|children)\b.*\b(trials?|studies|study)\b|\b(trials?|studies|RCTs?)\b[^.]{0,40}\b\d[\d,. ]*\s*(women|patients|participants)|reclassified|statistically significant|relative risk|odds ratio|hazard ratio|risk reduction of)", re.I)
GRADED_RE = re.compile(r"(class\s*(i{1,3}|iia|iib|1|2a|2b|3)\b|level\s*(of evidence\s*)?[abc]\b|grade\s*[a-d]\b|\bgrade\b|\b(strong|conditional|weak|context-specific|discretionary)\b|good practice|\bGPP\b|^\s*R\s*$|\bR\d*\b|\u2713|\bcertainty\b|quality of evidence|\bLoE\b|\bCoR\b)", re.I)
NICE_RE = re.compile(r"\b(offer|consider|do not|must|must not|refer|measure|arrange|give|use|ensure|advise|recommend(ed)?|discuss|assess|explain|perform|start|stop|test|record|provide|be aware|think about)\b", re.I)
def postfilter(obj, src, text=''):
    """v3 deterministic guards: drop study-result units; keep strength only when explicitly graded."""
    drop = set(); reset = 0; stripped = 0
    nice_style = src == 'NICE' or 'BTS/NICE/SIGN' in text
    src_n = (nums(text) | nums(norm(text)) | nums(text.replace(',', '.'))) if text else None
    for u in obj['units']:
        if src_n is not None:   # remove parentheticals that carry numbers absent from the source (inferred definitions)
            for f in ('label', 'details'):
                v = u.get(f) or ''
                bad = [n for n in nums(v) if n not in src_n]
                if bad:
                    v2 = re.sub(r'\s*[\(\[][^\)\]]*(%s)[^\)\]]*[\)\]]' % '|'.join(re.escape(b) for b in bad), '', v)
                    if v2 != v: u[f] = v2.strip(); stripped += 1
        txt = ' '.join(str(u.get(k) or '') for k in ('label', 'details', 'quote'))
        if STUDY_RE.search(txt): drop.add(u.get('key')); continue
        sr = str(u.get('strength_raw') or '')
        if u.get('strength') not in (None, 'not_stated'):
            ok = bool(GRADED_RE.search(sr)) or (nice_style and bool(NICE_RE.search(sr)))
            if not ok:
                u['wording'] = u.get('strength_raw'); u['strength'] = 'not_stated'; u['strength_raw'] = None; reset += 1
    if drop:
        obj['units'] = [u for u in obj['units'] if u.get('key') not in drop]
        obj['links'] = [l for l in obj['links'] if l.get('from') not in drop and l.get('to') not in drop]
    return {'study_dropped': len(drop), 'strength_reset': reset, 'inferred_numbers_stripped': stripped}

STOP = set('a an the of for in on with and or to by at as be is are if when who whose than that this these those from into per'.split())
def _toks(s): return [w for w in re.findall(r'[a-z0-9.<>=\u2265\u2264%]+', (s or '').lower()) if w not in STOP]
def dedupe(units, links, thresholds):
    """Merge repeated recommendations inside one guideline (exec summary / body / summary tables).
    Same kind + same token set, or same kind + same numbers + label similarity >= 0.92. Keeps first unit,
    records the others' provenance in extra.also_in, redirects links, drops duplicate links/self-loops."""
    import difflib
    canon, by_key, keep, seen_list, keep_idx = {}, {}, [], {}, {}
    for u in units:
        t = _toks(u['text']); key = (u['kind'], ' '.join(sorted(set(t))))
        nums_ = tuple(sorted(nums(u['text'])))
        tgt = by_key.get(key)
        if tgt is None:   # near-duplicate: same kind, same numbers, token sets differ only by a word variant (dose/doses)
            ts = set(t)
            for c in seen_list.get((u['kind'], nums_), []):
                cs = set(c[0].split()); x, y = ts - cs, cs - ts
                if len(x) == 1 and len(y) == 1 and len(ts) >= 3 and len(os.path.commonprefix([next(iter(x)), next(iter(y))])) >= 4:
                    tgt = c[1]; break
        if tgt is not None:
            canon[u['uid']] = tgt
            k = keep_idx[tgt]
            k['extra'].setdefault('also_in', []).append({'uid': u['uid'], 'chunk': u['extra']['chunk'], 'pages': u['extra']['pages'], 'quote': u['extra']['quote'], 'rec_id': u['extra']['rec_id']})
            if not k['details'] and u['details']: k['details'] = u['details']
            if k['extra'].get('strength') in (None, 'not_stated') and u['extra'].get('strength') not in (None, 'not_stated'):
                for f in ('strength', 'strength_raw', 'evidence'): k['extra'][f] = u['extra'].get(f)
            continue
        keep.append(u); keep_idx[u['uid']] = u; by_key[key] = u['uid']
        seen_list.setdefault((u['kind'], nums_), []).append((' '.join(t), u['uid']))
    out, sig = [], set()
    for l in links:
        a, b = canon.get(l['from_unit'], l['from_unit']), canon.get(l['to_unit'], l['to_unit'])
        if a == b: continue
        k = (a, b, l['link_type'], (l['condition_text'] or '').lower())
        if k in sig: continue
        sig.add(k); out.append(dict(l, from_unit=a, to_unit=b))
    th = [t for t in thresholds if t['unit_uid'] not in canon]
    return keep, out, th, len(canon)

# ---------------------------------------------------------------- kg row emission
def to_kg(p, chunks, results, full_text):
    src_id = int(p['source_id']); code = SRC_CODE.get(src_id, str(src_id)); pid = int(p['id'])
    units, links, thresholds = [], [], []
    for r in sorted(results, key=lambda r: r['ci']):
        if not r.get('obj'): continue
        ch = chunks[r['ci']]
        keymap = {}
        for u in r['obj']['units']:
            uid = '%s:%d:recommendation:%s-c%03d-%s' % (code, pid, PROMPT_VERSION, r['ci'], u['key'])
            keymap[u['key']] = uid
            span, span_exact = None, False
            q = (u.get('quote') or '').strip()
            if q:
                i = full_text.find(q, ch['spans'][0][0])
                if i >= 0: span, span_exact = '[%d,%d)' % (i, i + len(q)), True
                elif len(q) >= 40:
                    i = full_text.find(q[:40], ch['spans'][0][0])
                    if i >= 0: span = '[%d,%d)' % (i, i + len(q))
            label = u['label'].strip()[:300]
            units.append({
                'uid': uid, 'unit_type': 'recommendation', 'source_id': src_id, 'pathway_id': pid,
                'page_id': None, 'page_no': ch['page_from'], 'flow_node_id': None, 'flow_edge_id': None, 'acr_variant': None,
                'json_path': ' > '.join(ch['headings'][:3])[:300] or None, 'text_span': span, 'r2_key': p.get('r2_key'),
                'text': label, 'details': (u.get('details') or None), 'kind': u['kind'], 'node_class': u.get('node_class', 'clinical'),
                'content_hash': hashlib.sha1((label + '|' + (u.get('details') or '')).encode()).hexdigest()[:16], 'active': True,
                'extra': {
                    'prompt_version': PROMPT_VERSION, 'model': MODEL, 'chunk': r['ci'], 'pages': [ch['page_from'], ch['page_to']],
                    'section_heading': (ch['headings'][0] if ch['headings'] else None),
                    'rec_id': u.get('rec_id'), 'strength': u.get('strength'), 'strength_raw': u.get('strength_raw'), 'evidence': u.get('evidence'),
                    'wording': u.get('wording'), 'population': u.get('population'), 'quote': q, 'quote_match': u.get('_quote'),
                    'span_exact': span_exact, 'text_source': p.get('text_source'), 'ungrounded_numbers': u.get('_ungrounded_numbers')}})
            for t in u.get('thresholds') or []:
                thresholds.append({'unit_uid': uid, 'raw_text': t.get('raw_text'), 'operator': t.get('operator'),
                                   'value_low': t.get('value_low'), 'value_high': t.get('value_high'), 'unit': t.get('unit'), 'stage_text': None})
        for l in r['obj']['links']:
            if l.get('from') in keymap and l.get('to') in keymap:
                links.append({'from_unit': keymap[l['from']], 'to_unit': keymap[l['to']], 'link_type': l.get('link_type') or 'flow',
                              'condition_text': l.get('condition'), 'rating': None, 'category': None, 'flow_edge_id': None,
                              'extra': {'prompt_version': PROMPT_VERSION, 'chunk': r['ci']}})
    n_raw = len(units)
    units, links, thresholds, merged = dedupe(units, links, thresholds)
    return units, links, thresholds, {'units_before_dedupe': n_raw, 'dedupe_merged': merged}

# ---------------------------------------------------------------- text loading
FULL_DIR = os.path.join(HERE, 'full_texts'); BACKFILL_DIR = os.path.join(HERE, 'backfill_texts')
def resolve_text(p):
    """Complete R2 PDF text (no 400k cap) > backfilled text > Neon full_text."""
    pid = int(p['id'])
    for d, tag in ((FULL_DIR, 'r2_full_pdf_text'), (BACKFILL_DIR, 'backfill')):
        for ext in ('.txt', '.md'):
            f = os.path.join(d, '%d%s' % (pid, ext))
            if os.path.exists(f) and os.path.getsize(f) > 0:
                p['full_text'] = open(f, encoding='utf-8', errors='replace').read(); p['text_source'] = '%s:%s' % (tag, os.path.basename(f)); return p
    p['text_source'] = 'neon:pathways.full_text'; return p

def load_pathways(ids, cache_dir=None):
    cache = cache_dir or os.path.join(HERE, 'pilot_input'); got, need = {}, []
    for i in ids:
        f = os.path.join(cache, '%d.json' % i)
        if os.path.exists(f):
            d = json.load(open(f))
            if 'source_id' in d: got[i] = d; continue
        need.append(i)
    if need:
        from db import rows   # SELECT only
        for k in range(0, len(need), 20):
            for r in rows("select pw.id, pw.source_id, s.name src, pw.title, pw.url, pw.r2_key, pw.version_or_date, pw.full_text "
                          "from pathways pw join sources s on s.id=pw.source_id where pw.id = any($1::bigint[])", [need[k:k + 20]]):
                got[int(r['id'])] = r
    return {i: resolve_text(dict(got[i])) for i in ids if i in got}

# ---------------------------------------------------------------- main
def finish_guideline(p, m, R, out_dir):
    units, links, thr, dd = to_kg(p, m['chunks'], R, p.get('full_text') or '')
    usage = {k: sum(r['usage'][k] for r in R) for k in ('inputTokens', 'outputTokens')}
    pf = {k: sum((r.get('postfilter') or {}).get(k, 0) for r in R) for k in ('study_dropped', 'strength_reset')}
    st = {'chunks': len(R), 'chunks_ok_first': sum(r['ok'] and r['attempts'] == 1 for r in R), 'chunks_split': sum(any(t.get('action') == 'split' for t in r['tries']) for r in R),
          'chunks_ok': sum(r['ok'] for r in R), 'chunks_failed': sum(1 for r in R if not r.get('obj')),
          'units': len(units), 'links': len(links), 'thresholds': len(thr), **dd, **pf,
          'followup_links_to_existing': sum(r.get('followup_links_to_existing', 0) for r in R),
          'quote_exact': sum(u['extra']['quote_match'] == 'exact' for u in units), 'quote_partial': sum(u['extra']['quote_match'] == 'partial' for u in units),
          'quote_not_found': sum(u['extra']['quote_match'] not in ('exact', 'partial') for u in units),
          'units_with_ungrounded_numbers': sum(bool(u['extra']['ungrounded_numbers']) for u in units),
          'isolated_units': len({u['uid'] for u in units} - {l['from_unit'] for l in links} - {l['to_unit'] for l in links}),
          'graded_units': sum(u['extra']['strength'] not in (None, 'not_stated') for u in units),
          'kinds': {k: sum(u['kind'] == k for u in units) for k in sorted(KINDS)}, 'usage': usage,
          'cost_usd': round(usage['inputTokens'] * PRICE_IN / 1e6 + usage['outputTokens'] * PRICE_OUT / 1e6, 4),
          'nice_rec_ids_in_text': len(rec_ids_in(p.get('full_text') or '')), 'nice_rec_ids_missing': sorted({x for r in R for x in r.get('missing_rec_ids_final', [])})}
    out = {'pathway': {k: p.get(k) for k in ('id', 'source_id', 'title', 'url', 'version_or_date', 'text_source')}, 'prompt_version': PROMPT_VERSION, 'model': MODEL,
           'chunking': {k: m[k] for k in ('mode', 'chars', 'kept_chars', 'n_chunks', 'skipped')}, 'stats': st,
           'kg': {'units': units, 'unit_links': links, 'thresholds': thr},
           'chunk_runs': [{k: v for k, v in r.items() if k != 'obj'} for r in sorted(R, key=lambda r: r['ci'])]}
    tmp = os.path.join(out_dir, '%d.kg.json.tmp' % int(p['id']))
    json.dump(out, open(tmp, 'w'), indent=1, ensure_ascii=False); os.replace(tmp, os.path.join(out_dir, '%d.kg.json' % int(p['id'])))
    return st

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--ids'); ap.add_argument('--ids-file'); ap.add_argument('--out', default=os.path.join(HERE, 'pilot_out'))
    ap.add_argument('--workers', type=int, default=8); ap.add_argument('--max-chars', type=int, default=9000)
    ap.add_argument('--dry-run', action='store_true'); ap.add_argument('--input-cache')
    ap.add_argument('--budget-usd', type=float, default=1e9, help='stop submitting new chunks once spent + projected exceeds this')
    a = ap.parse_args()
    ids = [int(x) for x in a.ids.split(',')] if a.ids else [int(x) for x in json.load(open(a.ids_file))]
    os.makedirs(a.out, exist_ok=True); cdir = os.path.join(a.out, '_chunks'); os.makedirs(cdir, exist_ok=True)
    todo = [i for i in ids if not os.path.exists(os.path.join(a.out, '%d.kg.json' % i))]
    print('guidelines', len(ids), 'already done', len(ids) - len(todo), flush=True)
    P = load_pathways(todo, a.input_cache)
    jobs, meta = [], {}
    for pid in todo:
        if pid not in P: continue
        p = P[pid]; t = p.get('full_text') or ''
        chunks, skipped, mode = chunk(t, a.max_chars)
        meta[pid] = {'id': pid, 'title': p['title'], 'source': SRC_CODE.get(int(p['source_id'])), 'mode': mode, 'chars': len(t), 'text_source': p['text_source'],
                     'kept_chars': sum(c['size'] for c in chunks), 'n_chunks': len(chunks), 'skipped': skipped, 'chunks': chunks}
        for ci, ch in enumerate(chunks):
            jobs.append({'p': p, 'pid': pid, 'ci': ci, 'ch': ch, 'text': chunk_text(t, ch), 'src': SRC_CODE.get(int(p['source_id']))})
    if a.dry_run:
        json.dump({k: {kk: vv for kk, vv in v.items() if kk != 'chunks'} for k, v in meta.items()}, open(os.path.join(a.out, 'dry_run.json'), 'w'), indent=1)
        print(json.dumps({'guidelines': len(meta), 'chars': sum(m['chars'] for m in meta.values()), 'kept_chars': sum(m['kept_chars'] for m in meta.values()), 'chunks': len(jobs)})); return
    total_kept = sum(len(j['text']) for j in jobs) or 1
    import threading
    lock = threading.Lock(); spent = {'in': 0, 'out': 0, 'usd': 0.0, 'chars_done': 0, 'chunks_done': 0, 'stopped': False}
    results = {pid: {} for pid in meta}; t0 = time.time()
    prog_f = os.path.join(a.out, '_progress.json')
    def run(j):
        cf_ = os.path.join(cdir, '%d_%03d.json' % (j['pid'], j['ci']))
        if os.path.exists(cf_):
            return j, json.load(open(cf_)), True
        with lock:
            if spent['stopped']: return j, None, False
        r = extract_chunk(j)
        if r.get('obj') is not None:   # only successful chunks are cached; API failures are retried on resume
            json.dump(r, open(cf_ + '.tmp', 'w'), ensure_ascii=False); os.replace(cf_ + '.tmp', cf_)
        return j, r, False
    with cf.ThreadPoolExecutor(a.workers) as ex:
        futs = [ex.submit(run, j) for j in jobs]
        for fu in cf.as_completed(futs):
            j, r, cached = fu.result()
            if r is None: continue
            with lock:
                if not cached:
                    spent['in'] += r['usage']['inputTokens']; spent['out'] += r['usage']['outputTokens']
                    spent['usd'] = spent['in'] * PRICE_IN / 1e6 + spent['out'] * PRICE_OUT / 1e6
                spent['chars_done'] += len(j['text']); spent['chunks_done'] += 1
                proj = spent['usd'] / max(spent['chars_done'], 1) * total_kept if spent['chars_done'] > 200000 else 0
                if spent['usd'] > a.budget_usd:
                    if not spent['stopped']: print('BUDGET STOP: spent %.2f projected %.2f budget %.2f' % (spent['usd'], proj, a.budget_usd), flush=True)
                    spent['stopped'] = True
            results[j['pid']][j['ci']] = r
            if len(results[j['pid']]) == meta[j['pid']]['n_chunks'] and all(x.get('obj') is not None for x in results[j['pid']].values()):
                st = finish_guideline(P[j['pid']], meta[j['pid']], list(results[j['pid']].values()), a.out)
                print('GUIDELINE', j['pid'], meta[j['pid']]['source'], 'units', st['units'], 'links', st['links'], 'usd %.3f' % st['cost_usd'], flush=True)
            if spent['chunks_done'] % 25 == 0:
                json.dump(dict(spent, chunks_total=len(jobs), chars_total=total_kept, secs=round(time.time() - t0), projected_usd=round(proj, 2)), open(prog_f, 'w'))
    for pid, m in meta.items():   # guidelines with zero chunks (no text) still get a file
        if m['n_chunks'] == 0: finish_guideline(P[pid], m, [], a.out)
    json.dump(dict(spent, chunks_total=len(jobs), chars_total=total_kept, secs=round(time.time() - t0), done=True), open(prog_f, 'w'))
    print('wall secs', round(time.time() - t0, 1), 'spent usd %.3f' % spent['usd'], flush=True)

if __name__ == '__main__':
    main()
