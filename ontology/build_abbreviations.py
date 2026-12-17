"""Build the corpus-derived abbreviation dictionary (Schwartz-Hearst style "long form (SF)" pairs).

Corpus: pathways.full_text for all sources, plus Run 7 default node labels and details.
Excludes page and section codes (EMZLG-6, BINV-1, ST-1A), numbers, years, roman numerals and single letters.
Merges the curated dictionary from bind_pilot.py (curated wins).
Outputs: ontology/abbreviations_v1.json and Neon kg.abbreviation_overrides (idempotent upsert).
Run: python3 ontology/build_abbreviations.py [--no-db]
"""
import collections, json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE)); sys.path.insert(0, HERE)
from db import q, rows

DICT_VERSION = 'abbr-v1'
# Curated additions for abbreviations that the corpus never defines in "long form (SF)" style.
CURATED_EXTRA = {'hs-ctn': 'high sensitivity cardiac troponin', 'ctn': 'cardiac troponin', 'hs-ctni': 'high sensitivity cardiac troponin I',
                 'hs-ctnt': 'high sensitivity cardiac troponin T', 'usg': 'ultrasonography', 'rx': 'treatment', 'dx': 'diagnosis',
                 'hx': 'history', 'sx': 'symptom', 'tx': 'treatment', 'fu': 'follow-up', 'abx': 'antibiotic', 'mgmt': 'management',
                 'lft': 'liver function test', 'rft': 'renal function test', 'kft': 'kidney function test', 'ncct': 'non-contrast computed tomography',
                 'cect': 'contrast enhanced computed tomography', 'hpe': 'histopathological examination', 'ivf': 'intravenous fluid',
                 'ors': 'oral rehydration salts', 'sbrt': 'stereotactic body radiation therapy', 'ebrt': 'external beam radiation therapy',
                 'rt': 'radiation therapy', 'ceus': 'contrast enhanced ultrasonography', 'reirradiation': 'reirradiation', 'chemort': 'chemoradiation', 'crt': 'chemoradiation'}
CODE = {1: 'ICMR', 2: 'NCCN', 4: 'ACR', 5: 'SIGN', 6: 'ESC', 7: 'NICE', 8: 'WHO', 22: 'EVEN'}
CACHE = os.path.join(HERE, 'terminology_src', 'corpus_fulltext.jsonl')
PAGE_CODE = re.compile(r'^[A-Z]{1,8}-?[0-9]+[A-Z]?(-[0-9A-Z]+)?$|^[A-Z]{2,}-[A-Z0-9]+$')
ROMAN = re.compile(r'^(?=[ivxlcdm]+$)m{0,3}(cm|cd|d?c{0,3})(xc|xl|l?x{0,3})(ix|iv|v?i{0,3})$', re.I)
PAREN = re.compile(r'\(([^()]{1,12})\)')
STOP_LF = {'and', 'or', 'of', 'the', 'in', 'for', 'with', 'to', 'a', 'an', 'by', 'on', 'at', 'as', 'is', 'are', 'was'}

def load_corpus():
    if os.path.exists(CACHE):
        for line in open(CACHE):
            yield json.loads(line)
        return
    ids = [r['id'] for r in rows('select id from pathways order by id')]
    with open(CACHE, 'w') as f:
        for i in range(0, len(ids), 25):
            for r in rows('select id, source_id, full_text from pathways where id = any($1::bigint[])', [ids[i:i + 25]]):
                rec = {'id': int(r['id']), 'src': CODE.get(r['source_id'], str(r['source_id'])), 'text': r['full_text'] or ''}
                f.write(json.dumps(rec, ensure_ascii=False) + '\n')
                yield rec
    nodes = json.load(open(os.path.join(HERE, 'default_nodes_run7.json')))
    by = collections.defaultdict(list)
    for n in nodes:
        by[(CODE.get(n['source_id'], '?'), n['pathway_id'])].append((n['label'] or '') + '. ' + (n['details'] or ''))
    with open(CACHE, 'a') as f:
        for (src, pid), texts in by.items():
            rec = {'id': -int(pid), 'src': src, 'text': '\n'.join(texts)}
            f.write(json.dumps(rec, ensure_ascii=False) + '\n')
            yield rec

def valid_sf(sf):
    if not (2 <= len(sf) <= 10) or not sf[0].isalnum() or not re.search('[A-Za-z]', sf):
        return False
    if ' ' in sf.strip() and len(sf.split()) > 2:
        return False
    if PAGE_CODE.match(sf) or ROMAN.match(sf) or re.fullmatch(r'[0-9.,%\-+]+[a-z]{0,3}', sf):
        return False
    if sf.lower() == sf and not re.search('[0-9]', sf):
        return False                          # all lower-case words (e.g. "(see)") are not abbreviations
    if sum(c.isupper() for c in sf) < 1:
        return False
    if re.fullmatch(r'(19|20)[0-9]{2}[a-z]?', sf):
        return False
    return True

def initials_long_form(sf, words):
    """Prefer an exact first-letter match (proton pump inhibitor -> PPI); stop words may be skipped."""
    s = [c.lower() for c in sf if c.isalpha()]
    if len(s) < 2:
        return None
    toks = [t for w in words for t in re.split(r'[-/]', w) if t]
    for k in range(len(toks), 0, -1):
        cand = toks[-k:]
        content = [t for t in cand if t.lower() not in STOP_LF]
        if cand[0].lower() in STOP_LF:
            continue
        if [t[0].lower() for t in content if t[0].isalpha()] == s:
            joined = ' '.join(words)
            idx = joined.lower().rfind(cand[0].lower(), 0, len(joined) - len(' '.join(toks[-k + 1:])) if k > 1 else len(joined))
            return joined[idx:].strip(' ,;:-') if idx >= 0 else None
    return None

def best_long_form(sf, words):
    lf = initials_long_form(sf, words)
    if lf:
        return lf
    return sh_long_form(sf, words)

def sh_long_form(sf, words):
    """Schwartz & Hearst (2003): match SF characters right-to-left inside the candidate long form."""
    s = [c.lower() for c in sf if c.isalnum()]
    lf = ' '.join(words)
    si, li = len(s) - 1, len(lf) - 1
    while si >= 0:
        c = s[si]
        while li >= 0 and (lf[li].lower() != c or (si == 0 and li > 0 and lf[li - 1].isalnum())):
            li -= 1
        if li < 0:
            return None
        si -= 1; li -= 1
    start = lf.rfind(' ', 0, li + 1) + 1
    out = lf[start:].strip(' ,;:-')
    toks = out.split()
    if not toks or len(toks) > min(len(sf) + 5, 2 * len(sf)) or out.lower().replace(' ', '') == sf.lower():
        return None
    if toks[0].lower() in STOP_LF:
        return None
    if len(toks) == 1 and len(toks[0]) <= len(sf) + 1:
        return None
    return out

def norm_lf(lf):
    t = re.sub(r'[^a-z0-9+ ]', ' ', lf.lower().replace('-', ' '))
    t = ' '.join(t.split())
    return re.sub(r'(?<=[a-z]{3})s\b', '', t)

def extract():
    pairs = collections.Counter(); srcs = collections.defaultdict(collections.Counter); surface = {}
    for doc in load_corpus():
        text = doc['text']
        for m in PAREN.finditer(text):
            sf = m.group(1).strip()
            if ';' in sf or ',' in sf:
                sf = re.split('[;,]', sf)[0].strip()
            if not valid_sf(sf):
                continue
            pre = text[max(0, m.start() - 200):m.start()]
            pre = re.split(r'[.;:()\[\]\n]', pre)[-1]
            words = pre.split()[-min(len(sf) + 5, 2 * len(sf)):]
            if not words:
                continue
            lf = best_long_form(sf, words)
            if not lf:
                continue
            key = (sf, norm_lf(lf))
            pairs[key] += 1; srcs[key][doc['src']] += 1
            surface.setdefault(key, collections.Counter())[lf] += 1
    return pairs, srcs, surface

def build():
    pairs, srcs, surface = extract()
    by_sf = collections.defaultdict(list)
    for (sf, lfn), n in pairs.items():
        by_sf[sf.lower()].append((n, sf, lfn))
    out = {}
    for sfl, lst in by_sf.items():
        lst.sort(reverse=True)
        total = sum(n for n, _, _ in lst)
        n, sf, lfn = lst[0]
        if total < 2:
            continue
        key = (sf, lfn)
        lf = surface[key].most_common(1)[0][0]
        alts = [{'expansion': surface[(s, l)].most_common(1)[0][0], 'n': c} for c, s, l in lst[1:6]]
        sc = collections.Counter()
        for c, s, l in lst:
            sc.update(srcs[(s, l)])
        top_src = srcs[key]
        out[sfl] = {'abbr': sf, 'expansion': lf, 'origin': 'corpus', 'n_occurrences': n, 'n_total': total,
                    'n_sources': len(top_src), 'source_counts': dict(top_src), 'alternates': alts,
                    'ambiguous': bool(alts) and alts[0]['n'] >= 0.25 * n,
                    'context_source': next(iter(top_src)) if len(top_src) == 1 else None}
    import bind_pilot
    curated = dict(bind_pilot.ABBR); curated.update(CURATED_EXTRA)
    for k, v in curated.items():
        prev = out.get(k.lower())
        out[k.lower()] = {'abbr': prev['abbr'] if prev else k.upper(), 'expansion': v, 'origin': 'curated',
                          'n_occurrences': prev['n_occurrences'] if prev else None, 'n_total': prev['n_total'] if prev else None,
                          'n_sources': prev['n_sources'] if prev else None, 'source_counts': prev['source_counts'] if prev else None,
                          'alternates': ([{'expansion': prev['expansion'], 'n': prev['n_occurrences']}] + prev['alternates'])[:6] if prev and norm_lf(prev['expansion']) != norm_lf(v) else (prev['alternates'] if prev else []),
                          'ambiguous': False, 'context_source': None}
    return dict(sorted(out.items()))

def to_db(d):
    recs = [{'abbr': v['abbr'], 'abbr_norm': k, 'expansion': v['expansion'], 'origin': v['origin'], 'n': v['n_occurrences'],
             'ns': v['n_sources'], 'sc': v['source_counts'], 'alt': v['alternates'], 'amb': v['ambiguous'], 'ctx': v['context_source']}
            for k, v in d.items()]
    q('delete from kg.abbreviation_overrides where dict_version = $1', [DICT_VERSION])
    for i in range(0, len(recs), 2000):
        q("""insert into kg.abbreviation_overrides (abbr, abbr_norm, expansion, origin, n_occurrences, n_sources, source_counts,
                    alternates, ambiguous, context_source, dict_version)
             select abbr, abbr_norm, expansion, origin, n, ns, sc, alt, amb, ctx, $2
             from jsonb_to_recordset($1::jsonb) r(abbr text, abbr_norm text, expansion text, origin text, n int, ns int, sc jsonb,
                  alt jsonb, amb boolean, ctx text)
             on conflict (abbr_norm, expansion) do update set n_occurrences = excluded.n_occurrences, alternates = excluded.alternates,
                  source_counts = excluded.source_counts, ambiguous = excluded.ambiguous, origin = excluded.origin""",
          [json.dumps(recs[i:i + 2000]), DICT_VERSION])
    al = json.load(open(os.path.join(HERE, 'curated_aliases_v1.json')))
    import sqlite3
    con = sqlite3.connect(os.path.join(HERE, 'terminology.db'))
    arecs = []
    for a in al['aliases']:
        pt = con.execute('select pt from concepts where system=? and code=?', (a['system'], a['code'])).fetchone()
        arecs.append({'abbr': a['alias'], 'abbr_norm': a['alias'].lower(), 'expansion': '%s %s %s' % (a['system'], a['code'], pt[0] if pt else ''),
                      'origin': 'curated_alias', 'ctx': a['exactness'], 'note': a['note']})
    q('delete from kg.abbreviation_overrides where dict_version = $1', [al['version']])
    q("""insert into kg.abbreviation_overrides (abbr, abbr_norm, expansion, origin, ambiguous, context_source, alternates, dict_version)
         select abbr, abbr_norm, expansion, origin, false, ctx, jsonb_build_object('exactness', ctx, 'note', note), $2
         from jsonb_to_recordset($1::jsonb) r(abbr text, abbr_norm text, expansion text, origin text, ctx text, note text)
         on conflict (abbr_norm, expansion) do nothing""", [json.dumps(arecs), al['version']])
    return rows('select origin, count(*) n, sum(ambiguous::int) amb from kg.abbreviation_overrides group by 1')

if __name__ == '__main__':
    d = build()
    json.dump({'version': DICT_VERSION, 'n': len(d), 'entries': d}, open(os.path.join(HERE, 'abbreviations_v1.json'), 'w'), indent=1, ensure_ascii=False)
    print('entries', len(d), collections.Counter(v['origin'] for v in d.values()), 'ambiguous', sum(v['ambiguous'] for v in d.values()))
    if '--no-db' not in sys.argv:
        print(to_db(d))
