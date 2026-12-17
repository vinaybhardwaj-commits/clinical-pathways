#!/usr/bin/env python3
"""Re-bind drug names on Even OPD protocol units (uid 'EVEN:%') against the full RxNorm 12_26 release (no LLM).

Load rule as in v0.6.0 Pass 2: an exact normalized match on an RxNorm IN / PIN / MIN, or a BN mapped to its
ingredient(s), becomes the accepted primary; a replaced needs_review primary stays as a non-primary 'rejected'
row; accepted bindings are never changed. Drugs with no RxNorm-source atom fall back to the SNOMED CT substance
that RxNorm cross-references, checked active in the SNOMED RF2 release.

Usage: DATABASE_URL=... python3 -I even/protocols/bind_even_rxnorm.py [--dry-run]
       (without DATABASE_URL, ~/scratch/lemma-kg/cp.uri is read)
Inputs: .scratch/rxnorm_bq_12_26/ and .scratch/snomed_rf2_20251201/ (from R2), overridable with RXNORM_DIR, SNOMED_DIR.
"""
import collections, csv, gzip, json, os, re, sys, urllib.request, urllib.error

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.append(os.path.join(ROOT, 'ontology'))
from termnorm import norm

DRY = '--dry-run' in sys.argv
RXDIR = os.environ.get('RXNORM_DIR', os.path.join(ROOT, '.scratch/rxnorm_bq_12_26'))
SCTDIR = os.environ.get('SNOMED_DIR', os.path.join(ROOT, '.scratch/snomed_rf2_20251201'))
TAG, RUN_NAME = 'even-drug-rebind-17dec', 'even-drug-rebind-17dec'
RX_SRC = 'rxnorm_bq_12_26'
DRUG_TYPES = ['drug', 'drug_class', 'regimen']
DB = os.environ.get('DATABASE_URL') or open(os.path.expanduser('~/scratch/lemma-kg/cp.uri')).read().strip()
HOST = DB.split('@')[1].split('/')[0]


def post(body):
    req = urllib.request.Request('https://%s/sql' % HOST, data=json.dumps(body).encode(), method='POST',
                                 headers={'Neon-Connection-String': DB, 'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=600) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        raise RuntimeError(e.read().decode()[:800])


def q(sql, p=None):
    return post({'query': sql, 'params': p or []}).get('rows', [])


def J(x):
    return json.dumps(x, ensure_ascii=False)


# ---------------------------------------------------------------- stop lists
# Never a new mention: everyday English words that are also RxNorm names.
STOP_WORDS = set('''water oxygen fiber fibre starch honey liquid cream alcohol ethanol sugar sucrose fructose lactose
air gas salt oil soap gel wax clay talc coal tar ice milk egg eggs fish wheat rice corn oat oats soy soybean peanut
apple banana orange lemon garlic ginger onion tomato carrot coffee yeast gluten whey casein nitrogen carbon argon
helium ozone silver gold sulfur sulphur iodine chlorine fluorine hydrogen protein proteins amino acids vitamins minerals
electrolytes cholesterol triglycerides charcoal collagen elastin keratin pectin inulin cellulose dextrose gelatin
balance advance active action relief control care clear fresh prevent protect support complete daily today ultra
choice focus target option premium essential complex original relax sleep calm energy vital first health
plasma electrolyte electrolytes carbohydrates glycogen xanthine lipase diamond crocin'''.split()) | {
    'red hot', 'alpha glucosidase', 'intrinsic factor', 'blastocystis hominis'}
# a name followed by one of these is part of a class or enzyme name ("aldosterone antagonist"), not the drug
CLASS_AFTER = re.compile(r'^[\s-]*(oxidase|glucosidase|antagonist|inhibitor|receptor|reductase|synthase|agonist|deficiency)', re.I)
# Lab analytes / body substances: accepted only when the text shows them being given as a medicine.
ANALYTES = set('''calcium glucose iron potassium sodium magnesium phosphorus phosphate zinc copper urea oxalate citrate
lactate lithium bicarbonate chloride creatinine albumin testosterone estradiol progesterone insulin glucagon dopamine
caffeine cocaine water oxygen fiber starch ethanol sucrose barium aldosterone serotonin ammonium acetate fumarate
pyrophosphate glutamate tyrosine cystine pyruvate guanine solanine'''.split()) | {
    'glutamic acid', 'creatinine',
    'vitamin b12', 'vitamin d', 'vitamin d3', 'folic acid', 'parathyroid hormone', 'uric acid'}
DOSE_AFTER = re.compile(r'^\s*(\(?\s*\d[\d.,]*\s*(mg|mcg|µg|g|iu|units?)\b(?!\s*/\s*(d?l|24))|supplement|tablet|injection|infusion|therapy\b)', re.I)
ROUTE_BEFORE = re.compile(r'\b(oral|iv|intravenous|parenteral|tab\.?|tablet|inj\.?|injection|supplement(ation)? with)\s*$', re.I)
LAB_BEFORE = re.compile(r'\b(serum|plasma|urine|urinary|blood|fasting|random|corrected|ioni[sz]ed|24[- ]?h(ou)?r?)\b[^.;|/]{0,15}$', re.I)
LAB_AFTER = re.compile(r'^\s*(levels?|concentration|excretion|test|profile|tolerance|monitoring|balance|<|>|≤|≥)', re.I)


def analyte_ok(text, s, e):
    pre, post_ = text[max(0, s - 30):s], text[e:e + 30]
    if LAB_BEFORE.search(pre) or LAB_AFTER.search(post_):
        return False
    return bool(DOSE_AFTER.search(post_) or ROUTE_BEFORE.search(pre))


# ---------------------------------------------------------------- RxNorm 12_26 + SNOMED RF2
def tsv(path):
    csv.field_size_limit(10 ** 7)
    with gzip.open(path, 'rt') as f:
        yield from csv.DictReader(f, delimiter='\t', quoting=csv.QUOTE_NONE)


RANK = {'IN': 0, 'PIN': 1, 'MIN': 2, 'BN': 3}
SEMTAG = {'IN': 'ingredient', 'PIN': 'precise ingredient', 'MIN': 'multiple ingredients', 'BN': 'brand name'}
rx = {}                                    # rxcui -> {tty, name, syn set}
atc_name, atc_of = {}, collections.defaultdict(set)
atc_in, sct_us = collections.defaultdict(set), collections.defaultdict(set)
extra_syn = collections.defaultdict(set)
for r in tsv(os.path.join(RXDIR, 'rxnconso_12_26.tsv.gz')):
    c, sab, tty = r['rxcui'], r['sab'], r['tty']
    if r['suppress'] not in ('N', ''):
        continue
    if sab == 'RXNORM' and tty in RANK:
        rx[c] = {'tty': tty, 'name': r['str']}
    elif sab == 'RXNORM' and tty in ('SY', 'TMSY'):
        extra_syn[c].add(r['str'])
    elif sab == 'ATC':
        if tty == 'IN' and len(r['code']) == 7:
            atc_of[c].add(r['code']); atc_in[c].add(r['str']); atc_name.setdefault(r['code'], r['str'])
        elif tty in ('PT', 'RXN_PT'):
            if tty == 'PT' or r['code'] not in atc_name:
                atc_name[r['code']] = r['str']
    elif sab == 'SNOMEDCT_US':
        sct_us[c].add(r['code'])

names = collections.defaultdict(set)       # normalized name -> {('RXNORM', rxcui)}
for c, x in rx.items():
    for t in {x['name']} | extra_syn[c]:
        names[norm(t)].add(('RXNORM', c))

brand_ing = collections.defaultdict(set)   # BN rxcui -> ingredient rxcuis ("RXCUI2 tradename_of RXCUI1")
forms = collections.defaultdict(set)       # IN rxcui -> salt / ester PINs ("PIN form_of IN")
for r in tsv(os.path.join(RXDIR, 'rxnrel_12_26.tsv.gz')):
    if r['sab'] == 'RXNORM' and r['rela'] == 'form_of' and rx.get(r['rxcui2'], {}).get('tty') == 'PIN':
        forms[r['rxcui1']].add(r['rxcui2'])
    if r['sab'] == 'RXNORM' and r['rela'] == 'tradename_of':
        b, i = r['rxcui2'], r['rxcui1']
        if rx.get(b, {}).get('tty') == 'BN' and rx.get(i, {}).get('tty') in ('IN', 'PIN', 'MIN'):
            brand_ing[b].add(i)

# drugs RxNorm has no source atom for (e.g. cilnidipine, teneligliptin): SNOMED substance via the SNOMEDCT_US xref
fallback = {c: codes for c, codes in sct_us.items() if c not in rx and c in atc_in}
want = {x for codes in fallback.values() for x in codes}
active = {r['id'] for r in tsv(os.path.join(SCTDIR, 'concept.txt.gz')) if r['active'] == '1' and r['id'] in want}
sct = {}
for r in tsv(os.path.join(SCTDIR, 'description.txt.gz')):
    if r['conceptId'] in active and r['active'] == '1' and r['typeId'] == '900000000000003001' and r['term'].endswith('(substance)'):
        sct[r['conceptId']] = {'fsn': r['term'], 'name': r['term'][:-len('(substance)')].strip(), 'rxcui': None}
sct_atc = collections.defaultdict(set)
for c, codes in fallback.items():
    for code in codes & set(sct):
        for t in atc_in[c] | {sct[code]['name']}:
            names[norm(t)].add(('SNOMED', code))
        sct_atc[code] |= atc_of[c]


def resolve(text):
    """Exact normalized match. Returns (concept keys of the drug(s), matched name, how) or None."""
    n = norm(text)
    hits = names.get(n)
    if not hits:
        return None
    rxh = sorted((c for s, c in hits if s == 'RXNORM'), key=lambda c: (RANK[rx[c]['tty']], int(c)))
    if rxh:
        best = [c for c in rxh if RANK[rx[c]['tty']] == RANK[rx[rxh[0]]['tty']]]
        if len(best) > 1:
            return None
        c = best[0]
        if rx[c]['tty'] != 'BN':
            return [('RXNORM', c)], n, 'exact:rxnorm_12_26_' + rx[c]['tty'].lower()
        ings = sorted(brand_ing.get(c, ()), key=int)
        return ([('RXNORM', i) for i in ings], n, 'brand:rxnorm_12_26_bn') if ings else None
    codes = sorted(c for s, c in hits if s == 'SNOMED')
    return ([('SNOMED', codes[0])], n, 'exact:snomed_substance_20251201') if len(codes) == 1 else None


# ---------------------------------------------------------------- targets
def strip_text(raw):
    return re.sub(r'; section: .*$', '', re.sub(r'^text: ', '', raw))


units = {int(u['unit_id']): u for u in q("select unit_id, uid, text from kg.units where uid like 'EVEN:%' order by unit_id")}
rows = q("""select m.mention_id, m.unit_id, m.mention_text, m.span_start, m.span_end, m.mention_type,
              mc.concept_id, mc.status, mc.is_primary, c.system, c.code
            from kg.mentions m join kg.units u using (unit_id)
            left join kg.mention_concepts mc using (mention_id) left join kg.concepts c using (concept_id)
            where u.uid like 'EVEN:%' order by m.mention_id""")
ments = {}
spans = collections.defaultdict(list)
for r in rows:
    m = ments.setdefault(int(r['mention_id']), {'r': r, 'b': []})
    if r['concept_id'] is not None:
        m['b'].append(r)
for m in ments.values():
    r = m['r']
    if r['span_start'] is not None:
        spans[int(r['unit_id'])].append((r['span_start'], r['span_end']))

binds, stat, unresolved = [], collections.Counter(), collections.Counter()


def add_binds(mid_key, res, status, old_primary, old_status, rule):
    keys, _, how = res
    for i, (s, c) in enumerate(keys):
        binds.append(dict(mid_key, s=s, c=c, rank=i + 1, how=how, st=status, prim=i == 0, old=old_primary, os=old_status, rule=rule))


for mid, m in ments.items():
    r = m['r']
    if r['mention_type'] not in DRUG_TYPES or any(b['status'] == 'accepted' for b in m['b']):
        continue
    res = resolve(r['mention_text'])
    prim = next((b for b in m['b'] if b['is_primary']), None)
    if not res or (m['b'] and not prim):   # no exact match, or every binding was rejected earlier
        unresolved[r['mention_text'].lower()] += 1; stat['existing_no_exact_match'] += 1
        continue
    text = strip_text(units[int(r['unit_id'])]['text'])
    st = 'accepted'
    if res[1] in ANALYTES and not analyte_ok(text, r['span_start'], r['span_end']):
        st = 'needs_review'
    same = prim is not None and (prim['system'], prim['code']) == res[0][0]
    if st == 'needs_review' and prim is not None:
        stat['existing_kept_needs_review_analyte'] += 1
        continue
    stat['existing_%s_%s' % (st, 'same' if same else ('new' if prim is None else 'replaced'))] += 1
    add_binds({'m': mid, 'key': None}, res, st, int(prim['concept_id']) if prim else None,
              prim['status'] if prim else None, 'even_rxnorm_exact')

# new mentions: longest whole-word match not covered by an existing span
ENGLISH = set()
if os.path.exists('/usr/share/dict/words'):
    ENGLISH = {w.strip() for w in open('/usr/share/dict/words') if w[:1].islower()}
new_mentions = []
NEG = re.compile(r'\b(no|not|without|absence of|r/o|rule out|ruling out)\b[^.;|]{0,20}$')
for uid_, u in units.items():
    text = strip_text(u['text'])
    words = [(x.start(), x.end()) for x in re.finditer(r'[A-Za-z0-9]+', text)]
    i = 0
    while i < len(words):
        hit = None
        for L in range(min(6, len(words) - i), 0, -1):
            s, e = words[i][0], words[i + L - 1][1]
            sub = text[s:e]
            if re.search(r'[^A-Za-z0-9 \-]', sub) or any(not (e <= a or s >= b) for a, b in spans[uid_]):
                continue
            n = norm(sub)
            if len(n) < 5 or n in STOP_WORDS:
                continue
            res = resolve(sub)
            if not res or CLASS_AFTER.search(text[e:e + 20]):
                continue
            if res[1] in ANALYTES and not analyte_ok(text, s, e):      # a lab value or body substance, not a drug
                continue
            if res[2].endswith('_bn') and (not sub[0].isupper() or n in ENGLISH):
                continue
            hit = (L, s, e, sub, res)
            break
        if not hit:
            i += 1
            continue
        L, s, e, sub, res = hit
        st = 'accepted'
        key = 'even-rxn1:%s:%d' % (u['uid'], s)
        new_mentions.append({'key': key, 'unit': uid_, 'text': sub, 'q': res[1], 's': s, 'e': e,
                             'asr': 'negated' if NEG.search(text[max(0, s - 25):s].lower()) else 'present',
                             'conf': 1})
        add_binds({'m': None, 'key': key}, res, st, None, None, 'even_rxnorm_new_mention')
        spans[uid_].append((s, e))
        i += L

# ---------------------------------------------------------------- concepts, synonyms, relations
need = {(b['s'], b['c']) for b in binds}
brands = {}                                # BN concepts behind a brand match
for b in binds:
    if b['how'].endswith('_bn'):
        text = next((x['q'] for x in new_mentions if x['key'] == b['key']), None) if b['key'] else norm(ments[b['m']]['r']['mention_text'])
        for s, c in names[text]:
            if s == 'RXNORM' and rx[c]['tty'] == 'BN':
                brands[c] = brand_ing[c]
                need.add(('RXNORM', c))
# ATC membership also for RxNorm / fallback concepts already accepted on Even units
edge_owner = set(need) | {(r['system'], r['code']) for r in rows if r['status'] == 'accepted'
                          and (r['system'] == 'RXNORM' or (r['system'] == 'SNOMED' and r['code'] in sct_atc))}


def atc_codes_for(s, c):
    if s != 'RXNORM':
        return sct_atc.get(c, set())
    # ATC files some drugs only under a salt or ester (olmesartan medoxomil): the ingredient takes those codes
    return atc_of.get(c) or {a for p in forms.get(c, ()) for a in atc_of.get(p, ())}


member = {(k, a) for k in edge_owner for a in atc_codes_for(*k)}
atc_codes = {a[:n] for _, a in member for n in (1, 3, 4, 5, 7)}
ATC_L1 = {'A': 'Alimentary tract and metabolism', 'B': 'Blood and blood forming organs', 'C': 'Cardiovascular system',
          'D': 'Dermatologicals', 'G': 'Genito-urinary system and sex hormones',
          'H': 'Systemic hormonal preparations, excluding sex hormones and insulins', 'J': 'Antiinfectives for systemic use',
          'L': 'Antineoplastic and immunomodulating agents', 'M': 'Musculo-skeletal system', 'N': 'Nervous system',
          'P': 'Antiparasitic products, insecticides and repellents', 'R': 'Respiratory system', 'S': 'Sensory organs', 'V': 'Various'}
LVL = {1: 'anatomical main group', 3: 'therapeutic subgroup', 4: 'pharmacological subgroup', 5: 'chemical subgroup', 7: 'chemical substance'}

crows, syns = [], []
for s, c in sorted(need):
    if s == 'RXNORM':
        x = rx[c]
        crows.append({'s': s, 'c': c, 'pt': x['name'], 'f': None, 'tag': SEMTAG[x['tty']], 'tty': x['tty'], 'kind': None})
        for t, k in [(x['name'], 'preferred')] + [(t, 'synonym') for t in sorted(extra_syn[c])]:
            syns.append({'s': s, 'c': c, 't': t, 'n': norm(t), 'k': k})
    else:
        x = sct[c]
        crows.append({'s': s, 'c': c, 'pt': x['name'], 'f': x['fsn'], 'tag': 'substance', 'tty': None, 'kind': None})
        syns.append({'s': s, 'c': c, 't': x['name'], 'n': norm(x['name']), 'k': 'preferred'})
for c in sorted(atc_codes):
    crows.append({'s': 'ATC', 'c': c, 'pt': atc_name.get(c) or ATC_L1.get(c) or 'ATC group ' + c, 'f': None,
                  'tag': 'ATC ' + LVL.get(len(c), 'group'), 'tty': None, 'kind': 'atc_class'})

edges = [{'fs': k[0], 'fc': k[1], 'ts': 'ATC', 'tc': a, 'r': 'in_atc_class'} for k, a in member]
for c in atc_codes:
    par = {7: 5, 5: 4, 4: 3, 3: 1}.get(len(c))
    if par:
        edges.append({'fs': 'ATC', 'fc': c, 'ts': 'ATC', 'tc': c[:par], 'r': 'is_a'})
edges += [{'fs': 'RXNORM', 'fc': b, 'ts': 'RXNORM', 'tc': i, 'r': 'tradename_of'}
          for b, ings in brands.items() for i in ings if ('RXNORM', i) in need]
edges.sort(key=lambda e: tuple(e.values()))

# ---------------------------------------------------------------- write (one transaction)
have = {(r['system'], r['code']) for r in q("select system, code from kg.concepts where system in ('RXNORM','ATC') or (system='SNOMED' and code = any($1::text[]))", [list(sct)])}
have_edges = {(r['fs'], r['fc'], r['ts'], r['tc'], r['r']) for r in q(
    """select a.system fs, a.code fc, b.system ts, b.code tc, x.relation r from kg.concept_relations x
       join kg.concepts a on a.concept_id = x.from_concept join kg.concepts b on b.concept_id = x.to_concept
       where x.relation in ('in_atc_class', 'is_a', 'tradename_of') and b.system in ('ATC', 'RXNORM')""")}
new_concepts = [c for c in crows if (c['s'], c['c']) not in have]
new_edges = [e for e in edges if (e['fs'], e['fc'], e['ts'], e['tc'], e['r']) not in have_edges]


def counts():
    return q("""select coalesce(mc.status, 'no_binding') status, count(*) filter (where mc.is_primary) primaries, count(*) n_rows
                from kg.mentions m join kg.units u using (unit_id) left join kg.mention_concepts mc using (mention_id)
                where u.uid like 'EVEN:%' and m.mention_type = any($1::text[]) group by 1 order by 1""", [DRUG_TYPES])


print('DRY RUN' if DRY else 'RUN', '| EVEN units', len(units), '| drug bindings before', counts())
print('existing-mention outcomes', dict(stat))
print('new mentions', len(new_mentions), 'binding rows', len(binds), dict(collections.Counter(b['st'] for b in binds)))
print('new concepts', len(new_concepts), dict(collections.Counter((c['s'], c['tty'] or c['kind'] or c['tag']) for c in new_concepts)))
print('new relations', len(new_edges), dict(collections.Counter(e['r'] for e in new_edges)))
print('new-mention names', collections.Counter((x['q'], x['conf']) for x in new_mentions).most_common())
print('brand matches', {rx[b]['name']: [rx[i]['name'] for i in v] for b, v in brands.items()})
print('unresolved existing drug mentions', unresolved.most_common())
if DRY or not (binds or new_concepts or new_edges or new_mentions):
    if not DRY:
        print('nothing to change')
    sys.exit()

RUN = "(select run_id from kg.binding_runs where params->>'tag' = '%s')" % TAG
stm = [
    ("""insert into kg.binding_runs (mention_model, linker, terminology, params, cost_usd, notes)
        select 'none (lexicon)', $1, $2::jsonb, $3::jsonb, 0, $4
        where not exists (select 1 from kg.binding_runs where params->>'tag' = $5)""",
     ['%s: exact normalized RxNorm 12_26 IN/PIN/MIN, BN to ingredient; SNOMED substance fallback' % RUN_NAME,
      J({'rxnorm_release': '12_26', 'rxnorm_source': RX_SRC, 'snomed_release': '20251201'}),
      J({'tag': TAG, 'script': 'even/protocols/bind_even_rxnorm.py'}), RUN_NAME, TAG]),
    ("""insert into kg.concepts (system, code, preferred_term, fsn, semantic_tag, tty, concept_kind, active)
        select s, c, pt, f, tag, tty, kind, true from jsonb_to_recordset($1::jsonb)
        r(s text, c text, pt text, f text, tag text, tty text, kind text) on conflict (system, code) do nothing""", [J(new_concepts)]),
    ("""insert into kg.concept_synonyms (concept_id, synonym, synonym_norm, kind)
        select k.concept_id, r.t, r.n, r.k from jsonb_to_recordset($1::jsonb) r(s text, c text, t text, n text, k text)
        join kg.concepts k on k.system = r.s and k.code = r.c on conflict do nothing""",
     [J([x for x in syns if (x['s'], x['c']) not in have])]),
    ("""insert into kg.concept_relations (from_concept, to_concept, relation, source)
        select a.concept_id, b.concept_id, r.r, $2 from jsonb_to_recordset($1::jsonb) r(fs text, fc text, ts text, tc text, r text)
        join kg.concepts a on a.system = r.fs and a.code = r.fc join kg.concepts b on b.system = r.ts and b.code = r.tc
        on conflict do nothing""", [J(new_edges), RX_SRC]),
    ("""insert into kg.mentions (run_id, unit_id, origin, mention_text, query_text, span_start, span_end, mention_type, role,
          assertion, extractor, confidence, mention_key)
        select %s, unit, 'text', text, q, s, e, 'drug', 'subject', asr, 'even-rxnorm-v1', conf, key from jsonb_to_recordset($1::jsonb)
        r(key text, unit bigint, text text, q text, s int, e int, asr text, conf numeric) on conflict (mention_key) do nothing""" % RUN,
     [J(new_mentions)]),
]
B = """with r as (select coalesce(x.m, mm.mention_id) m, k.concept_id new, x.rank, x.how, x.st, x.prim, x.old, x.os, x.rule
        from jsonb_to_recordset($1::jsonb) x(m bigint, key text, s text, c text, rank int, how text, st text, prim boolean,
             old bigint, os text, rule text)
        join kg.concepts k on k.system = x.s and k.code = x.c
        left join kg.mentions mm on mm.mention_key = x.key) """
P = [J(binds)]
stm += [
    (B + """insert into kg.binding_status_log (run_id, mention_id, concept_id, old_concept_id, old_status, new_status, rule, note)
        select %s, m, new, old, os, st, rule, 'even drug re-bind' from r
        where not exists (select 1 from kg.mention_concepts a where a.mention_id = r.m and a.status = 'accepted')
        on conflict (run_id, mention_id, concept_id) do nothing""" % RUN, P),
    (B + """insert into kg.binding_status_log (run_id, mention_id, concept_id, old_concept_id, old_status, new_status, rule, note)
        select %s, r.m, r.old, r.old, r.os, 'rejected', 'even_rxnorm_replaced', 'replaced by concept ' || r.new from r
        where r.prim and r.old is not null and r.old <> r.new
        on conflict (run_id, mention_id, concept_id) do nothing""" % RUN, P),
    (B + """update kg.mention_concepts mc set is_primary = false, status = 'rejected' from r
        where r.prim and mc.mention_id = r.m and mc.concept_id = r.old and r.old <> r.new and mc.status <> 'accepted'""", P),
    (B + """insert into kg.mention_concepts (mention_id, concept_id, rank, match_method, match_score, status, is_primary)
        select m, new, rank, how, 1, st, prim from r
        on conflict (mention_id, concept_id) do update set status = excluded.status, is_primary = excluded.is_primary,
          rank = excluded.rank, match_method = excluded.match_method where kg.mention_concepts.status <> 'accepted'""", P),
    ("update kg.binding_runs set ended_at = now() where params->>'tag' = $1", [TAG]),
]
post({'queries': [{'query': s, 'params': p} for s, p in stm]})
print('written; run_id', q("select run_id from kg.binding_runs where params->>'tag' = $1", [TAG])[0]['run_id'])
print('drug bindings after', counts())
