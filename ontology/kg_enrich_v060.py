"""KG enrichment v0.6.0 on Neon kg: Pass 2 (targeted drug re-bind), Pass 3 (noise rejection + needs_review pair triage),
Pass 1 (SNOMED / RxNorm / ATC hierarchy roll-up). Every write is idempotent and runs inside one Neon HTTP transaction per batch.
Status changes are logged in kg.binding_status_log (run_id, mention_id, concept_id unique).

Usage: python ontology/kg_enrich_v060.py migrate | p2_prepare | p2_resolve | p2_load | p3a | p3b_judge | p3b_apply | p1 | verify
"""
import collections, csv, json, os, re, sqlite3, sys, time, urllib.request, concurrent.futures as cf, multiprocessing as mp
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
import db
from termnorm import norm
OUT = os.path.join(HERE, 'kg_enrich_v060'); os.makedirs(OUT, exist_ok=True)
TDB = os.path.join(HERE, 'terminology.db')
BUDGET_USD = float(os.environ.get('V060_BUDGET_USD', '24'))
DRUG_TYPES = ('drug', 'drug_class', 'regimen')

# ----------------------------------------------------------------------------- Neon helpers
def rows(sql, params=None):
    return db.rows(sql, params)

def tx(stmts):
    """Run [(sql, params), ...] as one transaction over the Neon HTTP endpoint. Returns per-statement results."""
    body = json.dumps({'queries': [{'query': s, 'params': p or []} for s, p in stmts]}).encode()
    for a in range(5):
        req = urllib.request.Request('https://%s/sql' % db.HOST, data=body, method='POST',
            headers={'Neon-Connection-String': db.DB, 'Content-Type': 'application/json', 'Neon-Batch-Isolation-Level': 'ReadCommitted'})
        try:
            with urllib.request.urlopen(req, timeout=300) as r:
                return json.loads(r.read())['results']
        except urllib.error.HTTPError as e:
            raise RuntimeError(e.read().decode()[:800])
        except Exception:
            if a == 4:
                raise
            time.sleep(3 * (a + 1))

def chunked(xs, n=2000):
    for i in range(0, len(xs), n):
        yield xs[i:i + n]

def J(x):
    return json.dumps(x, ensure_ascii=False)

def get_run(tag, linker, notes, model=None):
    r = rows("select run_id from kg.binding_runs where params->>'tag' = $1", [tag])
    if r:
        return r[0]['run_id']
    meta = dict(sqlite3.connect('file:%s?mode=ro' % TDB, uri=True).execute('select k, v from meta').fetchall())
    return rows("""insert into kg.binding_runs (mention_model, linker, terminology, params, notes) values ($1, $2, $3::jsonb, $4::jsonb, $5) returning run_id""",
                [model, linker, J({k: meta.get(k) for k in ('snomed_release', 'loinc_release', 'rxnorm_release', 'rxnorm_source', 'index_version')}),
                 J({'tag': tag, 'script': 'ontology/kg_enrich_v060.py'}), notes])[0]['run_id']

def migrate():
    sql = open(os.path.join(HERE, 'schema_v1_3.sql')).read()
    stmts = [x.strip() for x in re.sub(r'--[^\n]*', '', sql).split(';') if x.strip()]
    tx([(x, []) for x in stmts])
    print(rows("select version from kg.schema_migrations order by applied_at"))

# ----------------------------------------------------------------------------- Bedrock Haiku (shared with prose_binding.py)
import prose_binding as pb
class Budget(pb.Ledger):
    pass

def ledger_file(name):
    return os.path.join(OUT, name + '_ledger.json')

def total_spent(exclude=None):
    s = 0.0
    for n in ('p2', 'p3b'):
        if n != exclude and os.path.exists(ledger_file(n)):
            s += json.load(open(ledger_file(n)))['usd']
    return s

def haiku(ledger, system, user, max_tokens):
    if ledger.total() > BUDGET_USD:
        raise pb.Stop('budget stop-guard %.2f > %.2f' % (ledger.total(), BUDGET_USD))
    last = ''
    for a in range(7):
        try:
            r = pb.client().converse(modelId=pb.MODEL, system=[{'text': system}, {'cachePoint': {'type': 'default'}}],
                                     messages=[{'role': 'user', 'content': [{'text': user}]}],
                                     inferenceConfig={'maxTokens': max_tokens, 'temperature': 0})
            u = r.get('usage', {})
            ledger.add('x', {'in': u.get('inputTokens', 0), 'out': u.get('outputTokens', 0), 'cr': u.get('cacheReadInputTokens', 0),
                             'cw': u.get('cacheWriteInputTokens', 0), 'calls': 1})
            txt = ''.join(c.get('text', '') for c in r['output']['message']['content']).strip()
            i, j = txt.find('{'), txt.rfind('}')
            return json.loads(txt[i:j + 1])
        except pb.Stop:
            raise
        except Exception as e:
            last = str(e)[:200]; ledger.add('x', {'errors': 1})
            time.sleep(min(60, 4 * (a + 1)) if ('Throttl' in last or 'Too many' in last) else 2 * (a + 1))
    return {'_error': last}

# ----------------------------------------------------------------------------- Pass 2
def p2_prepare():
    tg = []
    last = 0
    while True:
        r = rows("""select m.mention_id, m.run_id, m.unit_id, m.mention_text, m.query_text, m.mention_type,
                      pc.concept_id cur_cid, pc.status cur_status, pc.match_method cur_method
               from kg.mentions m
               left join kg.mention_concepts pc on pc.mention_id = m.mention_id and pc.is_primary
               where m.mention_type = any($1::text[]) and m.mention_id > $2
                 and not exists (select 1 from kg.mention_concepts a where a.mention_id = m.mention_id and a.status = 'accepted')
               order by m.mention_id limit 20000""", [list(DRUG_TYPES), last])
        if not r:
            break
        tg += r; last = int(r[-1]['mention_id'])
    print('targets', len(tg), collections.Counter((x['mention_type'], x['cur_status']) for x in tg))
    # accepted primaries of the same mention types: query -> concept votes
    acc = collections.defaultdict(collections.Counter); last = 0
    while True:
        r = rows("""select m.mention_id, m.query_text, m.mention_text, m.mention_type, mc.concept_id from kg.mentions m
                    join kg.mention_concepts mc on mc.mention_id = m.mention_id and mc.is_primary and mc.status = 'accepted'
                    where m.mention_type = any($1::text[]) and m.mention_id > $2 order by m.mention_id limit 40000""", [list(DRUG_TYPES), last])
        if not r:
            break
        for x in r:
            acc[(norm(x['query_text'] or x['mention_text']), x['mention_type'])][int(x['concept_id'])] += 1
        last = int(r[-1]['mention_id'])
    copy = {}
    for k, cnt in acc.items():
        cid, n = cnt.most_common(1)[0]
        if n / sum(cnt.values()) >= 2 / 3:
            copy[k] = {'concept_id': cid, 'votes': n, 'of': sum(cnt.values())}
    for x in tg:
        x['key'] = norm(x['query_text'] or x['mention_text']) + '|' + x['mention_type']
    json.dump({'targets': tg, 'copy': {'%s|%s' % k: v for k, v in copy.items()}}, open(os.path.join(OUT, 'p2_targets.json'), 'w'))
    keys = {x['key'] for x in tg}
    print('distinct pairs', len(keys), 'copyable pairs', sum(1 for k in keys if k in {'%s|%s' % kk for kk in copy}),
          'copyable mentions', sum(1 for x in tg if x['key'] in {'%s|%s' % kk for kk in copy}))

_IX = None
def _init():
    global _IX
    from terminology import Index
    _IX = Index(TDB)

def _cands(args):
    pb._IX = _IX
    return pb._cands(args)

def p2_resolve():
    d = json.load(open(os.path.join(OUT, 'p2_targets.json')))
    tg, copy = d['targets'], d['copy']
    first = {}
    for x in tg:
        first.setdefault(x['key'], x)
    todo = [k for k in first if k not in copy]
    cache_fn = os.path.join(OUT, 'p2_pairs.jsonl')
    done = {}
    if os.path.exists(cache_fn):
        for l in open(cache_fn):
            y = json.loads(l); done[y['key']] = y
    todo = [k for k in todo if k not in done or done[k]['resolver'] == 'llm_missing']
    print('pairs total', len(first), 'copy', len(first) - len([k for k in first if k not in copy]), 'to resolve', len(todo), flush=True)
    # example texts
    ex = {}
    uids = list({int(first[k]['unit_id']) for k in todo})
    for ch in chunked(uids, 5000):
        for r in rows('select unit_id, left(text, 200) t from kg.units where unit_id = any($1::bigint[])', [ch]):
            ex[int(r['unit_id'])] = r['t']
    pool = mp.Pool(4, initializer=_init)
    args = [(first[k]['query_text'] or first[k]['mention_text'], first[k]['mention_text'], pb.LOOKUP_TYPE.get(first[k]['mention_type'], first[k]['mention_type'])) for k in todo]
    cands = pool.map(_cands, args, chunksize=32); pool.close()
    ledger = Budget(base_usd=total_spent(exclude='p2'))
    out = open(cache_fn, 'a'); llm = []
    for k, cs in zip(todo, cands):
        m = first[k]; q = m['query_text'] or m['mention_text']
        y = {'key': k, 'query': q, 'type': m['mention_type'], 'n_cands': len(cs), 'cands': cs[:6]}
        det = pb.deterministic(cs, m['mention_type'], q)
        if det:
            y.update(resolver='det', chosen=det, status='accepted'); out.write(J(y) + '\n')
        elif not cs:
            y.update(resolver='no_candidates', chosen=None, status=None); out.write(J(y) + '\n')
        else:
            y['_cands'] = cs; y['_example'] = ex.get(int(m['unit_id']), ''); llm.append(y)
    out.flush()
    print('det/no-cand written; llm pairs', len(llm), flush=True)
    sysp = pb.system_prompt()
    def ask(batch):
        lines = []
        for jid, y in batch:
            c = '\n'.join(f"  {i + 1}. [{x['system']} {x['code']}] {x['pt']}" + (f" ({x['tag']})" if x['tag'] else '') +
                          (f" | matched: {x['matched']}" if x['matched'] and x['matched'].lower() != x['pt'].lower() else '') for i, x in enumerate(y['_cands']))
            lines.append(f"Mention id {jid}: query: {y['query']} | type: {y['type']}\nExample text: {y['_example']}\nCandidates:\n{c}")
        return batch, haiku(ledger, sysp, 'TASK: PICK\n\n' + '\n\n'.join(lines), 1200)
    numbered = list(enumerate(llm)); stopped = None
    with cf.ThreadPoolExecutor(16) as exr:
        futs = [exr.submit(ask, numbered[i:i + pb.PICK_BATCH]) for i in range(0, len(numbered), pb.PICK_BATCH)]
        for fu in cf.as_completed(futs):
            try:
                batch, r = fu.result()
            except pb.Stop as e:
                stopped = str(e); continue
            ans = {}
            for a in (r.get('answers') or []) if isinstance(r, dict) else []:
                try:
                    ans[int(a['id'])] = int(a.get('pick') or 0)
                except Exception:
                    pass
            for jid, y in batch:
                if jid not in ans:
                    y['resolver'] = 'llm_missing'; y['chosen'] = None; y['status'] = None
                else:
                    p = ans[jid]; y['resolver'] = 'llm'; y['pick'] = p
                    if 1 <= p <= len(y['_cands']) and (y['_cands'][p - 1]['tag'] or '') not in pb.NONCLINICAL_TAGS:
                        ch = y['_cands'][p - 1]; y['chosen'] = ch; y['status'] = 'accepted' if ch['how'] in pb.ACCEPT_HOW else 'needs_review'
                    else:
                        y['chosen'] = None; y['status'] = None
                out.write(J({a: v for a, v in y.items() if not a.startswith('_')}) + '\n')
            out.flush()
    out.close()
    led = ledger.dump(); led['usd'] = round(ledger.usd(), 4)
    prev = json.load(open(ledger_file('p2'))) if os.path.exists(ledger_file('p2')) else {'usd': 0}
    led['usd_cumulative'] = round(prev.get('usd_cumulative', prev['usd']) + led['usd'], 4); led['usd'] = led['usd_cumulative']
    json.dump(led, open(ledger_file('p2'), 'w'), indent=1)
    print('ledger', led, 'stopped', stopped)

def ensure_concepts(keys):
    """Insert (system, code) concepts from terminology.db (plus synonyms); returns {(system, code): concept_id}."""
    con = sqlite3.connect('file:%s?mode=ro' % TDB, uri=True)
    keys = sorted(set(keys)); crow, syn = [], []
    for s, c in keys:
        x = con.execute('select cid, pt, fsn, tag, tty, active from concepts where system = ? and code = ?', (s, c)).fetchone()
        if not x:
            continue
        crow.append({'s': s, 'c': c, 'pt': x[1], 'f': x[2], 'tag': x[3], 'tty': x[4], 'a': bool(x[5])})
        for term, nrm, kind in con.execute('select term, norm, kind from terms where cid = ?', (x[0],)):
            syn.append({'s': s, 'c': c, 't': term, 'n': nrm, 'k': kind})
    for ch in chunked(crow, 3000):
        tx([("""insert into kg.concepts (system, code, preferred_term, fsn, semantic_tag, tty, active)
             select s, c, pt, f, tag, tty, a from jsonb_to_recordset($1::jsonb) r(s text, c text, pt text, f text, tag text, tty text, a boolean)
             on conflict (system, code) do nothing""", [J(ch)])])
    for ch in chunked(syn, 4000):
        tx([("""insert into kg.concept_synonyms (concept_id, synonym, synonym_norm, kind)
             select k.concept_id, r.t, r.n, r.k from jsonb_to_recordset($1::jsonb) r(s text, c text, t text, n text, k text)
             join kg.concepts k on k.system = r.s and k.code = r.c on conflict do nothing""", [J(ch)])])
    ids = {}
    for ch in chunked([{'s': s, 'c': c} for s, c in keys], 5000):
        for r in rows("""select k.system, k.code, k.concept_id from jsonb_to_recordset($1::jsonb) r(s text, c text)
                         join kg.concepts k on k.system = r.s and k.code = r.c""", [J(ch)]):
            ids[(r['system'], r['code'])] = int(r['concept_id'])
    return ids, len(crow), len(syn)


DRUG_OK_TAGS = {'ingredient', 'precise ingredient', 'multiple ingredients', 'brand name', 'clinical drug', 'branded drug', 'clinical drug component',
                'clinical drug form', 'branded drug form', 'branded drug component', 'dose form', 'dose form group', 'generic pack', 'brand pack',
                'substance', 'product', 'medicinal product', 'regime/therapy', 'procedure'}
GENERIC_PT = {'therapy', 'therapeutic regimen', 'combination therapy', 'receptor antagonist', 'intervention regime', 'drug therapy',
              'general treatment', 'medication', 'preventive procedure', 'support', 'medicinal product', 'drug or medicament', 'substance',
              'pharmaceutical biologic product', 'vaccine product', 'medical therapy', 'treatment'}
def p2_guard(y):
    """Precision guards for drug-type pairs: returns (status, reason) with status None = drop."""
    from termnorm import compact
    c = y['chosen']
    if c['system'] in ('ICD10CM', 'LOINC') or (c['system'] == 'SNOMED' and (c['tag'] or '') not in DRUG_OK_TAGS):
        return None, 'tag_not_drug'
    st = y['status']
    if st == 'accepted':
        q, mt = y['query'], c.get('matched') or c['pt']
        if norm(mt) == norm(q) or compact(mt) == compact(q):
            return 'accepted', 'exact_text'
        if c['system'] == 'RXNORM' and set(norm(mt).split()) <= set(norm(q).split()):
            return 'accepted', 'rxnorm_head'
        if len(compact(mt)) <= 5:
            return None, 'abbreviation_collision'
        return 'needs_review', 'downgraded_partial'
    pt = norm(c['pt'])
    if pt in GENERIC_PT or re.search(r'\b(review|monitoring|education|counseling|assessment)\b', pt):
        return None, 'generic_fallback'
    return st, 'llm_fuzzy'

APPLY_SQL = [
    # 1. demote the current primary when the new primary is a different concept
    ("""update kg.mention_concepts mc set is_primary = false, status = 'rejected'
        from jsonb_to_recordset($1::jsonb) r(m bigint, old bigint, new bigint, st text, h text)
        where mc.mention_id = r.m and mc.concept_id = r.old and r.old is not null and r.old <> r.new and mc.is_primary""", None),
    # 2. upsert the new primary
    ("""insert into kg.mention_concepts (mention_id, concept_id, rank, match_method, status, is_primary)
        select r.m, r.new, 1, r.h, r.st, true from jsonb_to_recordset($1::jsonb) r(m bigint, old bigint, new bigint, st text, h text)
        on conflict (mention_id, concept_id) do update set status = excluded.status, is_primary = true, rank = 1,
           match_method = case when kg.mention_concepts.concept_id = excluded.concept_id and kg.mention_concepts.status = 'needs_review'
                               then excluded.match_method else kg.mention_concepts.match_method end""", None),
]

def log_sql(run_id):
    return ("""insert into kg.binding_status_log (run_id, mention_id, concept_id, old_status, new_status, old_concept_id, rule, note)
        select %d, r.m, r.new, r.os, r.st, r.old, r.rule, r.note from jsonb_to_recordset($1::jsonb)
        r(m bigint, new bigint, os text, st text, old bigint, rule text, note text)
        on conflict (run_id, mention_id, concept_id) do nothing""" % run_id)

def p2_load(dry=False):
    d = json.load(open(os.path.join(OUT, 'p2_targets.json')))
    tg, copy = d['targets'], d['copy']
    pairs = {}
    for l in open(os.path.join(OUT, 'p2_pairs.jsonl')):
        y = json.loads(l); pairs[y['key']] = y
    need = set()
    for y in pairs.values():
        if y.get('chosen') and p2_guard(y)[0]:
            need.add((y['chosen']['system'], y['chosen']['code']))
    ids, nc, ns = ({}, 0, 0) if dry else ensure_concepts(need)
    acts = []; stat = collections.Counter()
    for x in tg:
        k = x['key']; cur = int(x['cur_cid']) if x['cur_cid'] else None; cst = x['cur_status']
        if k in copy:
            new, st, h, rule = copy[k]['concept_id'], 'accepted', 'copy_accepted:det', 'p2_copy_accepted'
        else:
            y = pairs.get(k)
            if not y or not y.get('chosen'):
                stat[('no_result', cst)] += 1; continue
            st, why = p2_guard(y)
            stat[('guard:' + why, y['status'])] += 1
            if st is None:
                stat[('guard_dropped', cst)] += 1; continue
            new = ids.get((y['chosen']['system'], y['chosen']['code'])) if not dry else -1
            if new is None:
                stat[('concept_missing', cst)] += 1; continue
            h = y['chosen']['how'] + (':det' if y['resolver'] == 'det' else '')
            rule = 'p2_det_exact' if y['resolver'] == 'det' else 'p2_llm_pick'
        if cst is None:
            pass
        elif cst == 'needs_review':
            if st != 'accepted':
                stat[('nr_kept_fuzzy', cst)] += 1; continue
        else:
            stat[('skip_status_' + str(cst), cst)] += 1; continue
        same = cur == new
        stat[(rule + ':' + st + (':same' if same else (':new' if cur is None else ':replaced')), cst)] += 1
        acts.append({'m': int(x['mention_id']), 'old': cur, 'new': new, 'st': st, 'h': h, 'os': cst, 'rule': rule,
                     'note': 'v0.6.0 Pass 2 drug re-bind' + ('' if same or cur is None else '; replaced concept %s' % cur)})
    for k, v in sorted(stat.items(), key=lambda z: -z[1]):
        print(k, v)
    exp = {'actions': len(acts), 'accepted': sum(a['st'] == 'accepted' for a in acts), 'needs_review': sum(a['st'] == 'needs_review' for a in acts),
           'unbound_to_bound': sum(a['old'] is None for a in acts), 'nr_to_accepted_same': sum(a['old'] is not None and a['old'] == a['new'] for a in acts),
           'nr_to_accepted_new_concept': sum(a['old'] is not None and a['old'] != a['new'] for a in acts), 'concepts_inserted_or_present': nc, 'synonyms': ns,
           'stats': {f'{a}|{b}': v for (a, b), v in stat.items()}}
    json.dump(exp, open(os.path.join(OUT, 'p2_load_expected.json'), 'w'), indent=1)
    print(json.dumps({k: v for k, v in exp.items() if k != 'stats'}))
    if dry:
        return
    led = json.load(open(ledger_file('p2'))) if os.path.exists(ledger_file('p2')) else {'usd': 0}
    run = get_run('v060-pass2-drug-rebind', 'copy of accepted bindings, deterministic exact or Haiku pick over terminology.db v2 + RxNorm 12_26 candidates',
                  'v0.6.0 Pass 2: targeted drug / drug_class / regimen re-bind', 'bedrock:' + pb.MODEL)
    for ch in chunked(acts, 2000):
        p = J(ch)
        tx([(s, [p]) for s, _ in APPLY_SQL] + [(log_sql(run), [p])])
    tx([("update kg.binding_runs set ended_at = now(), cost_usd = $2 where run_id = $1", [run, led['usd']])])
    print('loaded run', run)


# ----------------------------------------------------------------------------- Pass 3A: Tier 1 programmatic noise
T1_EXACT = {'training', 'train', 'trained', 'retraining', 'refresher training', 'staff training', 'health worker training', 'healthcare worker training',
 'supervision', 'supervisory visit', 'supervisory visits', 'supportive supervision', 'storage', 'store', 'reporting', 'reports', 'report',
 'documentation', 'record keeping', 'record-keeping', 'data collection', 'data', 'implementation', 'implement', 'supply', 'supplies', 'supply chain',
 'procurement', 'stock', 'stock-outs', 'stockouts', 'logistics', 'transport', 'transportation', 'dissemination', 'funding', 'budget', 'costs', 'cost',
 'policy', 'policies', 'quality assurance', 'quality improvement', 'audit', 'stakeholders', 'governance', 'leadership', 'capacity building',
 'mentoring', 'mentorship', 'advocacy', 'research', 'meetings', 'meeting', 'workforce', 'programmes', 'programme', 'programs', 'program',
 'health services', 'services', 'service', 'support services', 'linkage', 'staff'}
_WHO = r'(?:staff|health[- ]?care workers?|health workers?|hcws?|providers?|personnel|lay providers?|community health workers?|managers?|supervisors?|contact supervisors?)'
_ACT = r'(?:train\w*|supervis\w*|mentor\w*)'
T1B = re.compile(_WHO + '.*' + _ACT + '|' + _ACT + '.*' + _WHO)
T1C_KEEP = re.compile(r'pelvic|exercise|muscle|balance|strength|fitness|gait|bladder|bowel|cognitive|memory|physical|resistance|rehab|walking|breathing|toilet|speech|vocational')
T1D = re.compile(r'(?:^|[^a-z0-9])(?:guidelines?|guidance)(?:$|[^a-z0-9])')
T1D_KEEP = re.compile(r'ultraso|imaging|image|directed|needle|biopsy|wire|catheter|fluoroscop|stereotactic|radiation|dietary|specialist provides|expert')
T1E_TAGS = {'foundation metadata concept', 'supplier'}

def lnorm(t):
    return ' '.join((t or '').lower().split())

def t1_rule(text, pt, tag):
    n = lnorm(text); pt = (pt or '').lower()
    if n in T1_EXACT:
        return 'T1a_bare_programmatic'
    if T1B.search(n):
        return 'T1b_staff_training_supervision'
    if pt == 'functional training' and not T1C_KEEP.search(n):
        return 'T1c_functional_training_staff'
    if T1D.search(n) and not T1D_KEEP.search(n):
        return 'T1d_guideline_document_reference'
    if (tag or '') in T1E_TAGS:
        return 'T1e_metadata_supplier_concept'
    return None

def all_mentions(extra_where=''):
    out = []; last = 0
    while True:
        r = rows(f"""select m.mention_id, m.mention_text, m.query_text, m.mention_type, sp.source_code src, pc.concept_id, pc.status, pc.match_method,
                    c.system, c.code, c.preferred_term, c.semantic_tag
                    from kg.mentions m join kg.units u on u.unit_id = m.unit_id join kg.source_precedence sp on sp.source_id = u.source_id
                    left join kg.mention_concepts pc on pc.mention_id = m.mention_id and pc.is_primary
                    left join kg.concepts c on c.concept_id = pc.concept_id
                    where m.mention_id > $1 {extra_where} order by m.mention_id limit 40000""", [last])
        if not r:
            return out
        out += r; last = int(r[-1]['mention_id'])

def p3a():
    ms = all_mentions()
    hits = []
    for m in ms:
        rule = t1_rule(m['mention_text'], m['preferred_term'], m['semantic_tag'])
        if rule:
            hits.append(dict(m, rule=rule))
    # mentions already rejected by an earlier run of this pass have no primary: find them through the log
    prev = {int(r['mention_id']): r for r in rows("""select l.mention_id, l.old_status, l.rule from kg.binding_status_log l join kg.binding_runs b using (run_id)
                                                    where b.params->>'tag' = 'v060-pass3a-noise'""")}
    run = get_run('v060-pass3a-noise', 'Tier 1 programmatic / non-clinical noise rules (no LLM)', 'v0.6.0 Pass 3A: noise rejection', None)
    acts = [h for h in hits if h['status'] in ('accepted', 'needs_review')]
    print('tier1 mentions', len(hits) + 0, 'with live primary binding', len(acts), 'previously rejected by this pass', len(prev))
    for ch in chunked(acts, 2000):
        p = J([{'m': int(a['mention_id']), 'new': int(a['concept_id']), 'os': a['status'], 'st': 'rejected', 'old': int(a['concept_id']),
                'rule': a['rule'], 'note': 'v0.6.0 Pass 3A Tier 1 noise'} for a in ch])
        tx([("""update kg.mention_concepts mc set status = 'rejected', is_primary = false
                from jsonb_to_recordset($1::jsonb) r(m bigint) where mc.mention_id = r.m and mc.status <> 'rejected'""", [p]),
            (log_sql(run), [p])])
    tx([("update kg.binding_runs set ended_at = now(), cost_usd = 0 where run_id = $1", [run])])
    # export: every Tier 1 mention (live + previously rejected) with its outcome
    logged = {int(r['mention_id']): r for r in rows("select mention_id, old_status, rule, concept_id from kg.binding_status_log where run_id = $1", [run])}
    fn = os.path.join(HERE, 'pass3a_rejected_noise.csv')
    with open(fn, 'w', newline='') as f:
        w = csv.writer(f); w.writerow(['mention_id', 'source', 'mention_text', 'mention_type', 'rule', 'previous_status', 'outcome', 'system', 'code', 'concept'])
        cmap = {}
        cids = list({int(l['concept_id']) for l in logged.values() if l['concept_id']})
        for chn in chunked(cids, 5000):
            for r in rows('select concept_id, system, code, preferred_term from kg.concepts where concept_id = any($1::bigint[])', [chn]):
                cmap[int(r['concept_id'])] = r
        seen = set()
        for h in hits:
            mid = int(h['mention_id']); seen.add(mid)
            lg = logged.get(mid)
            if lg:
                c = cmap.get(int(lg['concept_id']), {})
                w.writerow([mid, h['src'], h['mention_text'], h['mention_type'], lg['rule'], lg['old_status'], 'rejected', c.get('system'), c.get('code'), c.get('preferred_term')])
            else:
                w.writerow([mid, h['src'], h['mention_text'], h['mention_type'], h['rule'], h['status'] or 'unbound', 'unbound_flagged' if not h['status'] else 'unchanged', h['system'], h['code'], h['preferred_term']])
        for mid, lg in logged.items():
            if mid not in seen:
                m = next((x for x in ms if int(x['mention_id']) == mid), None)
                c = cmap.get(int(lg['concept_id']), {})
                w.writerow([mid, m and m['src'], m and m['mention_text'], m and m['mention_type'], lg['rule'], lg['old_status'], 'rejected', c.get('system'), c.get('code'), c.get('preferred_term')])
    st = collections.Counter((l['old_status'], l['rule']) for l in logged.values())
    res = {'tier1_mentions': len(set(int(h['mention_id']) for h in hits) | set(logged)), 'rejected_total': len(logged),
           'accepted_to_rejected': sum(v for (a, _), v in st.items() if a == 'accepted'), 'needs_review_to_rejected': sum(v for (a, _), v in st.items() if a == 'needs_review'),
           'unbound_flagged': sum(1 for h in hits if not h['status'] and int(h['mention_id']) not in logged),
           'by_rule': collections.Counter(l['rule'] for l in logged.values()), 'by_rule_status': {f'{a}|{b}': v for (a, b), v in st.items()},
           'by_source': collections.Counter(h['src'] for h in hits if int(h['mention_id']) in logged)}
    json.dump(res, open(os.path.join(OUT, 'p3a_result.json'), 'w'), indent=1); print(json.dumps(res, indent=1))


# ----------------------------------------------------------------------------- Pass 3B: conservative needs_review pair triage
P3B_N = 2000; P3B_BATCH = 25
P3B_SYSTEM = """You are a conservative clinical terminology reviewer for a knowledge graph built from clinical practice guidelines
(WHO, NICE, SIGN, ESC, NCCN, ICMR, ACR and others). Each item is a (query, concept) pair: a phrase extracted from guideline text
(the query, with its entity type) and the terminology concept (SNOMED CT, RxNorm, LOINC or ICD-10-CM) a fuzzy matcher bound it to.
The binding is currently in 'needs_review'. Decide one of three verdicts for every item.

promote      The concept means exactly what the query means in this guideline context: a true synonym, an exact match,
             a spelling/plural/word-order/abbreviation variant, or the obvious standard concept for the phrase
             (e.g. 'type 2 diabetes' -> Diabetes mellitus type 2; 'MI' -> Myocardial infarction; 'statins' -> HMG-CoA reductase inhibitor;
             'blood pressure' (finding/observable) -> Blood pressure; 'ART' in an HIV guideline -> Antiretroviral therapy).
             Same clinical meaning at the same level of specificity. The concept's semantic type must fit the query's type
             (a drug query should not be promoted to a procedure such as 'Administration of X', unless the query itself is the act).
reject       The concept is clearly a different thing from the query: a systematic mismatch that would mislead anyone using the graph.
             Examples: 'screening' -> HIV screening (adds a specific disease the query does not have); 'drug susceptibility test' -> E test
             (one specific method, not the query); an abbreviation resolved to the wrong expansion (e.g. 'PE' meaning pulmonary embolism bound
             to Physical examination when the text is about embolism); a homonym in the wrong domain (e.g. 'cold' meaning temperature bound to
             Common cold); a concept that is a different disease, drug, body site or test; a narrower concept that adds a specific qualifier the
             query does not have (laterality, organism, stage, drug, dose) when the query is generic.
keep_review  Everything else: the concept is a broader head-noun fallback (query 'severe community acquired pneumonia' -> Pneumonia;
             'oral anticoagulant therapy' -> Anticoagulant), partially right, plausibly right but uncertain, related but not identical,
             or you are unsure. When in doubt choose keep_review. Do not promote broader or narrower concepts.

Be strict: promote only when you are confident the meaning is identical; reject only when you are confident it is wrong.
Read the example text to resolve abbreviations and ambiguity.

Answer with JSON only, no prose: {"answers": [{"id": <item id>, "verdict": "promote" | "reject" | "keep_review", "why": "<= 12 words"}, ...]}
Include every item id exactly once."""

def p3b_prepare():
    acc = collections.defaultdict(list); last = 0
    while True:
        r = rows("""select m.mention_id, m.unit_id, coalesce(m.query_text, m.mention_text) q, m.mention_text, m.mention_type, pc.concept_id, sp.source_code src
                    from kg.mention_concepts pc join kg.mentions m on m.mention_id = pc.mention_id
                    join kg.units u on u.unit_id = m.unit_id join kg.source_precedence sp on sp.source_id = u.source_id
                    where pc.is_primary and pc.status = 'needs_review' and pc.mention_id > $1 order by pc.mention_id limit 40000""", [last])
        if not r:
            break
        for x in r:
            acc[(norm(x['q']), int(x['concept_id']))].append(x)
        last = int(r[-1]['mention_id'])
    ranked = sorted(acc.items(), key=lambda kv: (-len(kv[1]), kv[0][0], kv[0][1]))
    top = ranked[:P3B_N]
    print('needs_review primary mentions', sum(len(v) for v in acc.values()), 'pairs', len(acc), 'top', len(top), 'mentions in top', sum(len(v) for _, v in top))
    cids = list({k[1] for k, _ in top}); cmap = {}
    for ch in chunked(cids, 3000):
        for c in rows('select concept_id, system, code, preferred_term, semantic_tag from kg.concepts where concept_id = any($1::bigint[])', [ch]):
            cmap[int(c['concept_id'])] = c
    units = {}
    ex_units = [int(v[0]['unit_id']) for _, v in top] + [int(v[len(v) // 2]['unit_id']) for _, v in top]
    for ch in chunked(list(set(ex_units)), 2000):
        for u in rows('select unit_id, left(text, 1500) t from kg.units where unit_id = any($1::bigint[])', [ch]):
            units[int(u['unit_id'])] = u['t'] or ''
    def snip(m):
        t = ' '.join(units.get(int(m['unit_id']), '').split()); i = t.lower().find((m['mention_text'] or '').lower())
        i = max(0, i - 120) if i >= 0 else 0
        return t[i:i + 280]
    out = []
    for (q, cid), v in top:
        c = cmap[cid]
        out.append({'q': q, 'cid': cid, 'n': len(v), 'types': dict(collections.Counter(x['mention_type'] for x in v)),
                    'srcs': dict(collections.Counter(x['src'] for x in v)), 'system': c['system'], 'code': c['code'], 'pt': c['preferred_term'],
                    'tag': c['semantic_tag'], 'ex': [snip(v[0])] + ([snip(v[len(v) // 2])] if len(v) > 1 else []),
                    'mids': [int(x['mention_id']) for x in v]})
    json.dump(out, open(os.path.join(OUT, 'p3b_pairs.json'), 'w'))

def p3b_judge():
    pairs = json.load(open(os.path.join(OUT, 'p3b_pairs.json')))
    fn = os.path.join(OUT, 'p3b_verdicts.jsonl'); done = {}
    if os.path.exists(fn):
        for l in open(fn):
            y = json.loads(l); done[(y['q'], y['cid'])] = y
    todo = [(i, p) for i, p in enumerate(pairs) if (p['q'], p['cid']) not in done]
    print('pairs', len(pairs), 'done', len(done), 'todo', len(todo), flush=True)
    ledger = Budget(base_usd=total_spent(exclude='p3b'))
    if os.path.exists(ledger_file('p3b')):
        old = json.load(open(ledger_file('p3b')))
        for k, v in old.items():
            if k in ('in', 'out', 'cr', 'cw', 'calls', 'errors'):
                ledger.u[k] += v
    def ask(batch):
        lines = []
        for i, p in batch:
            ty = '/'.join(p['types']); tag = f" ({p['tag']})" if p['tag'] else ''
            exs = '\n'.join(f'  Example: "...{e}..."' for e in p['ex'])
            lines.append(f"Item id {i}: query: {p['q']} | type: {ty} | mentions: {p['n']}\n  Concept: [{p['system']} {p['code']}] {p['pt']}{tag}\n{exs}")
        return batch, haiku(ledger, P3B_SYSTEM, 'Judge these items.\n\n' + '\n\n'.join(lines), 2500)
    out = open(fn, 'a'); stopped = None
    with cf.ThreadPoolExecutor(12) as exr:
        futs = [exr.submit(ask, todo[i:i + P3B_BATCH]) for i in range(0, len(todo), P3B_BATCH)]
        for fu in cf.as_completed(futs):
            try:
                batch, r = fu.result()
            except pb.Stop as e:
                stopped = str(e); continue
            ans = {}
            for a in (r.get('answers') or []) if isinstance(r, dict) else []:
                try:
                    if a.get('verdict') in ('promote', 'reject', 'keep_review'):
                        ans[int(a['id'])] = a
                except Exception:
                    pass
            for i, p in batch:
                if i in ans:
                    out.write(J({'q': p['q'], 'cid': p['cid'], 'verdict': ans[i]['verdict'], 'why': ans[i].get('why', '')}) + '\n')
            out.flush()
    out.close()
    led = {k: v for k, v in ledger.u.items() if '.' not in k}; led['usd'] = round(ledger.usd(), 4)
    json.dump(led, open(ledger_file('p3b'), 'w'), indent=1)
    print('p3b ledger', led, 'total spent', round(total_spent(), 4), 'stopped', stopped)


P3B_STOP = {'of', 'the', 'and', 'in', 'with', 'for', 'a', 'an', 'to', 'on', 'by', 'or'}
P3B_UMBRELLA = GENERIC_PT | {'disease', 'disorder', 'finding', 'procedure', 'regimen', 'population', 'person', 'bag', 'device', 'test'}
def _stems(t):
    t = re.sub(r'\([^)]*\)', ' ', (t or '').lower())
    return {w[:6] for w in re.findall(r'[a-z0-9]+', t) if w not in P3B_STOP}

def p3b_final(p, raw):
    """Deterministic conservative overrides on the judge's verdict.
    A concept whose words are all contained in the query is a broader head-noun fallback: never promoted,
    and not rejected either (kept for review) unless it is an uninformative umbrella concept."""
    pt = norm(re.sub(r'\([^)]*\)\s*$', '', p['pt'] or ''))
    cs, qs = _stems(p['pt']), _stems(p['q'])
    broader = bool(cs) and cs < qs
    if raw == 'promote' and (broader or pt in P3B_UMBRELLA):
        return 'keep_review', 'override: broader or umbrella concept, not promoted'
    if raw == 'reject' and broader and pt not in P3B_UMBRELLA:
        return 'keep_review', 'override: broader head-noun fallback kept for review'
    return raw, ''


P3B_VERIFY_SYSTEM = """You are a strict clinical terminologist doing a second, independent check of proposed terminology bindings.
Each item is a phrase from a clinical guideline (the query) and a terminology concept proposed as its exact equivalent.
Answer 'exact' ONLY if a terminologist would record the two as equivalent: same clinical meaning, same specificity, same kind of thing.
Allowed: spelling, plural, word order, abbreviation expansion, standard synonym (e.g. 'heart attack' = Myocardial infarction,
'FNA' = Fine needle aspiration biopsy, 'statin' = HMG-CoA reductase inhibitor), a lab/observable query bound to the matching measurement.
Answer 'not_exact' if ANY of these hold:
 - the concept is broader (drops a qualifier in the query such as severity, stage, 'advanced', 'secondary', site, population, drug class member);
 - the concept is narrower (adds acute/chronic, laterality, organism, method, setting, 'continuous', 'history of', etc. not in the query);
 - the concept is a different kind of thing (an act such as referral, promotion, education, administration, assessment, recommendation
   or care plan, when the query names the condition/intervention/thing itself; or vice versa);
 - the concept is a generic umbrella (Care plan, Therapy, Disease, Administration of drug or medicament).
Example not_exact: 'advanced ovarian cancer' -> Malignant neoplasm of ovary (broader); 'peer support' -> Referral to peer support (different act);
'decompensated heart failure' -> Decompensated chronic heart failure (narrower); 'symptom assessment' -> Assessment of symptom control (different).
Answer with JSON only: {"answers": [{"id": <item id>, "v": "exact" | "not_exact"}, ...]} covering every item once."""

def p3b_verify():
    pairs = json.load(open(os.path.join(OUT, 'p3b_pairs.json')))
    ver = {}
    for l in open(os.path.join(OUT, 'p3b_verdicts.jsonl')):
        y = json.loads(l); ver[(y['q'], y['cid'])] = y
    fn = os.path.join(OUT, 'p3b_verify.jsonl'); done = set()
    if os.path.exists(fn):
        done = {(y['q'], y['cid']) for y in map(json.loads, open(fn))}
    todo = [(i, p) for i, p in enumerate(pairs) if (p['q'], p['cid']) in ver and ver[(p['q'], p['cid'])]['verdict'] == 'promote'
            and p3b_final(p, 'promote')[0] == 'promote' and (p['q'], p['cid']) not in done]
    print('verify todo', len(todo), flush=True)
    ledger = Budget(base_usd=total_spent(exclude='p3b'))
    old = json.load(open(ledger_file('p3b')))
    for k, v in old.items():
        if k in ('in', 'out', 'cr', 'cw', 'calls', 'errors'):
            ledger.u[k] += v
    def ask(batch):
        lines = []
        for i, p in batch:
            tag = f" ({p['tag']})" if p['tag'] else ''
            lines.append(f"Item id {i}: query: {p['q']} | type: {'/'.join(p['types'])}\n  Concept: [{p['system']}] {p['pt']}{tag}\n  Example: \"...{p['ex'][0] if p['ex'] else ''}...\"")
        return batch, haiku(ledger, P3B_VERIFY_SYSTEM, 'Check these items.\n\n' + '\n\n'.join(lines), 1500)
    out = open(fn, 'a'); stopped = None
    with cf.ThreadPoolExecutor(12) as exr:
        futs = [exr.submit(ask, todo[i:i + P3B_BATCH]) for i in range(0, len(todo), P3B_BATCH)]
        for fu in cf.as_completed(futs):
            try:
                batch, r = fu.result()
            except pb.Stop as e:
                stopped = str(e); continue
            ans = {}
            for a in (r.get('answers') or []) if isinstance(r, dict) else []:
                try:
                    if a.get('v') in ('exact', 'not_exact'):
                        ans[int(a['id'])] = a['v']
                except Exception:
                    pass
            for i, p in batch:
                if i in ans:
                    out.write(J({'q': p['q'], 'cid': p['cid'], 'v': ans[i]}) + '\n')
            out.flush()
    out.close()
    led = {k: v for k, v in ledger.u.items() if '.' not in k}; led['usd'] = round(ledger.usd(), 4)
    json.dump(led, open(ledger_file('p3b'), 'w'), indent=1)
    print('p3b ledger', led, 'total spent', round(total_spent(), 4), 'stopped', stopped)

def p3b_apply(dry=False):
    pairs = json.load(open(os.path.join(OUT, 'p3b_pairs.json')))
    ver = {}
    for l in open(os.path.join(OUT, 'p3b_verdicts.jsonl')):
        y = json.loads(l); ver[(y['q'], y['cid'])] = y
    pmap = {(p['q'], p['cid']): p for p in pairs}
    for k, y in ver.items():
        y['raw'] = y['verdict']; y['verdict'], y['override'] = p3b_final(pmap[k], y['raw']) if k in pmap else (y['raw'], '')
    vf = os.path.join(OUT, 'p3b_verify.jsonl')
    vv = {(y['q'], y['cid']): y['v'] for y in map(json.loads, open(vf))} if os.path.exists(vf) else {}
    for k, y in ver.items():
        if y['verdict'] == 'promote' and vv.get(k) != 'exact':
            y['verdict'], y['override'] = 'keep_review', 'override: second check did not confirm exact equivalence'
    promoted_c = {k[1] for k, y in ver.items() if y['verdict'] == 'promote'}
    for k, y in ver.items():
        if y['verdict'] == 'reject' and k[1] in promoted_c:
            y['verdict'], y['override'] = 'keep_review', 'override: concept confirmed exact for another query, not rejected'
    print('raw', collections.Counter(v['raw'] for v in ver.values()))
    missing = [p for p in pairs if (p['q'], p['cid']) not in ver]
    print('verdicts', collections.Counter(v['verdict'] for v in ver.values()), 'missing', len(missing))
    fn = os.path.join(HERE, 'pass3b_pair_triage_2000.csv')
    with open(fn, 'w', newline='') as f:
        w = csv.writer(f); w.writerow(['rank', 'query', 'mentions', 'mention_types', 'sources', 'system', 'code', 'concept', 'semantic_tag', 'judge_verdict', 'verdict', 'override', 'reason', 'example'])
        for i, p in enumerate(pairs):
            v = ver.get((p['q'], p['cid']), {'raw': '', 'verdict': 'keep_review', 'override': 'no verdict returned', 'why': ''})
            w.writerow([i + 1, p['q'], p['n'], ';'.join(p['types']), ';'.join(f'{a}:{b}' for a, b in p['srcs'].items()), p['system'], p['code'], p['pt'],
                        p['tag'], v.get('raw', ''), v['verdict'], v.get('override', ''), v.get('why', ''), p['ex'][0] if p['ex'] else ''])
    if dry:
        return
    run = get_run('v060-pass3b-pair-triage', 'Conservative Haiku pair judge (promote / reject / keep_review)', 'v0.6.0 Pass 3B: top-2000 needs_review pair triage', pb.MODEL)
    acts = []
    for p in pairs:
        v = ver.get((p['q'], p['cid']))
        if not v or v['verdict'] == 'keep_review':
            continue
        st = 'accepted' if v['verdict'] == 'promote' else 'rejected'
        for mid in p['mids']:
            acts.append({'m': mid, 'new': p['cid'], 'old': p['cid'], 'os': 'needs_review', 'st': st, 'rule': 'p3b_' + v['verdict'], 'note': ('judge: ' + (v.get('why') or ''))[:200]})
    for ch in chunked(acts, 2000):
        pj = J(ch)
        tx([("""update kg.mention_concepts mc set status = r.st, is_primary = (r.st = 'accepted')
                from jsonb_to_recordset($1::jsonb) r(m bigint, new bigint, st text)
                where mc.mention_id = r.m and mc.concept_id = r.new and mc.is_primary and mc.status = 'needs_review'""", [pj]),
            (log_sql(run), [pj])])
    led = json.load(open(ledger_file('p3b')))
    tx([("update kg.binding_runs set ended_at = now(), cost_usd = $2 where run_id = $1", [run, led['usd']])])
    res = rows("select rule, new_status, count(*) n from kg.binding_status_log where run_id = $1 group by 1, 2", [run])
    print('applied', res)


# ----------------------------------------------------------------------------- Pass 1: hierarchy and cross-terminology edges (no LLM)
SNOMED_SRC = 'snomed_rf2_20251201'; RX_SRC = 'rxnorm_bq_12_26'; ISA_TYPE = '116680003'
ATC_L1 = {'A': 'Alimentary tract and metabolism', 'B': 'Blood and blood forming organs', 'C': 'Cardiovascular system',
          'D': 'Dermatologicals', 'G': 'Genito-urinary system and sex hormones', 'H': 'Systemic hormonal preparations, excluding sex hormones and insulins',
          'J': 'Antiinfectives for systemic use', 'L': 'Antineoplastic and immunomodulating agents', 'M': 'Musculo-skeletal system',
          'N': 'Nervous system', 'P': 'Antiparasitic products, insecticides and repellents', 'R': 'Respiratory system', 'S': 'Sensory organs', 'V': 'Various'}
# RxNorm relations kept (one direction each), read as "from REL to" after direction normalisation
RX_KEEP = {'tradename_of', 'form_of', 'has_precise_ingredient', 'has_ingredient', 'isa'}

def kg_ids(system=None):
    out = {}; last = 0
    while True:
        r = rows("select concept_id, system, code from kg.concepts where concept_id > $1" + (" and system = $2" if system else "") +
                 " order by concept_id limit 50000", [last] + ([system] if system else []))
        if not r:
            return out
        for x in r:
            out[(x['system'], x['code'])] = int(x['concept_id'])
        last = int(r[-1]['concept_id'])

def insert_concepts(items):
    """items: [{'s','c','pt','f','tag','tty','a','kind'}] -> insert (idempotent) and return count of payload rows."""
    for ch in chunked(items, 3000):
        tx([("""insert into kg.concepts (system, code, preferred_term, fsn, semantic_tag, tty, active, concept_kind)
             select s, c, pt, f, tag, tty, a, kind from jsonb_to_recordset($1::jsonb) r(s text, c text, pt text, f text, tag text, tty text, a boolean, kind text)
             on conflict (system, code) do nothing""", [J(ch)])])

def insert_synonyms(con, keys):
    syn = []
    for s, c in keys:
        x = con.execute('select cid from concepts where system = ? and code = ?', (s, c)).fetchone()
        if x:
            for term, nrm, kind in con.execute('select term, norm, kind from terms where cid = ?', (x[0],)):
                syn.append({'s': s, 'c': c, 't': term, 'n': nrm, 'k': kind})
    for ch in chunked(syn, 4000):
        tx([("""insert into kg.concept_synonyms (concept_id, synonym, synonym_norm, kind)
             select k.concept_id, r.t, r.n, r.k from jsonb_to_recordset($1::jsonb) r(s text, c text, t text, n text, k text)
             join kg.concepts k on k.system = r.s and k.code = r.c on conflict do nothing""", [J(ch)])])
    return len(syn)

def insert_edges(edges, source):
    """edges: iterable of (from_id, to_id, relation); idempotent."""
    edges = sorted(set(edges))
    for ch in chunked([{'f': a, 't': b, 'r': r} for a, b, r in edges], 5000):
        tx([("""insert into kg.concept_relations (from_concept, to_concept, relation, source)
             select f, t, r, $2 from jsonb_to_recordset($1::jsonb) x(f bigint, t bigint, r text) on conflict do nothing""", [J(ch), source])])
    return len(edges)

def tconcept(con, system, code):
    return con.execute('select pt, fsn, tag, tty, active from concepts where system = ? and code = ?', (system, code)).fetchone()

def snake(t):
    return re.sub(r'[^a-z0-9]+', '_', re.sub(r'\s*\([^)]*\)\s*$', '', t or '').lower()).strip('_')

def p1():
    con = sqlite3.connect('file:%s?mode=ro' % TDB, uri=True)
    st = {}
    ids = kg_ids()
    rx = sorted(c for s, c in ids if s == 'RXNORM')
    # --- RxNorm -> ATC (level 5 from xref; parents by prefix) and RxNorm -> SNOMED crosswalk bridges
    atc_names, rx_atc, rx_sct = {}, collections.defaultdict(set), collections.defaultdict(set)
    for rxcui, sab, code, tty, name in con.execute("select rxcui, sab, code, tty, str from rxnorm_xref where sab in ('ATC', 'SNOMEDCT_US')"):
        if sab == 'ATC':
            if tty in ('PT', 'RXN_PT') or len(code) == 7:
                atc_names.setdefault(code, name) if tty != 'RXN_PT' else None
            if (('RXNORM', rxcui) in ids):
                rx_atc[rxcui].add(code)
        elif ('RXNORM', rxcui) in ids:
            rx_sct[rxcui].add(code)
    atc_needed = set()
    for codes in rx_atc.values():
        for c in codes:
            for L in (1, 3, 4, 5, 7):
                if len(c) >= L:
                    atc_needed.add(c[:L])
    def atc_name(c):
        if c in atc_names: return atc_names[c]
        if len(c) == 1 and c in ATC_L1: return ATC_L1[c]
        return 'ATC group ' + c
    lvl = {1: 'anatomical main group', 3: 'therapeutic subgroup', 4: 'pharmacological subgroup', 5: 'chemical subgroup', 7: 'chemical substance'}
    insert_concepts([{'s': 'ATC', 'c': c, 'pt': atc_name(c), 'f': None, 'tag': 'ATC ' + lvl.get(len(c), 'group'), 'tty': None, 'a': True, 'kind': 'atc_class'}
                     for c in sorted(atc_needed)])
    st['atc_concepts'] = len(atc_needed); st['atc_named_from_source'] = sum(1 for c in atc_needed if c in atc_names or (len(c) == 1 and c in ATC_L1))
    sct_bridge = {c for cs in rx_sct.values() for c in cs if ('SNOMED', c) not in ids and tconcept(con, 'SNOMED', c)}
    sct_missing = {c for cs in rx_sct.values() for c in cs if ('SNOMED', c) not in ids and not tconcept(con, 'SNOMED', c)}
    items = []
    for c in sorted(sct_bridge):
        x = tconcept(con, 'SNOMED', c)
        items.append({'s': 'SNOMED', 'c': c, 'pt': x[0], 'f': x[1], 'tag': x[2], 'tty': x[3], 'a': bool(x[4]), 'kind': 'crosswalk_bridge'})
    insert_concepts(items); st['snomed_crosswalk_bridge_concepts'] = len(items); st['snomed_crosswalk_targets_not_in_release'] = len(sct_missing)
    st['synonyms_bridge'] = insert_synonyms(con, [('SNOMED', c) for c in sct_bridge])
    # --- SNOMED ancestors closure of every SNOMED concept in kg
    ids = kg_ids()
    sn = {c for s, c in ids if s == 'SNOMED'}
    parents = collections.defaultdict(list)
    for ch, pa in con.execute('select child_code, parent_code from snomed_isa'):
        parents[ch].append(pa)
    anc = set(); stack = list(sn)
    while stack:
        c = stack.pop()
        for pa in parents.get(c, ()):
            if pa not in anc:
                anc.add(pa); stack.append(pa)
    missing = sorted(a for a in anc if a not in sn)
    items = []
    for c in missing:
        x = tconcept(con, 'SNOMED', c)
        if x:
            items.append({'s': 'SNOMED', 'c': c, 'pt': x[0], 'f': x[1], 'tag': x[2], 'tty': x[3], 'a': bool(x[4]), 'kind': 'hierarchy_ancestor'})
    insert_concepts(items); st['snomed_ancestors_inserted'] = len(items); st['snomed_ancestors_not_in_release'] = len(missing) - len(items)
    st['synonyms_ancestors'] = insert_synonyms(con, [('SNOMED', i['c']) for i in items])
    ids = kg_ids()
    sid = {c: i for (s, c), i in ids.items() if s == 'SNOMED'}
    isa = [(sid[ch], sid[pa], 'is_a') for ch in sid for pa in parents.get(ch, ()) if pa in sid]
    st['snomed_is_a_edges'] = insert_edges(isa, SNOMED_SRC)
    # --- SNOMED defining attribute relationships, both ends in kg
    tname = {}
    attr = []
    q = 'select source_code, type_id, destination_code from snomed_relationships where type_id <> ?'
    for a, t, b in con.execute(q, (ISA_TYPE,)):
        if a in sid and b in sid:
            if t not in tname:
                x = tconcept(con, 'SNOMED', t); tname[t] = snake(x[0]) if x else 'attr_' + t
            attr.append((sid[a], sid[b], tname[t]))
    st['snomed_attribute_edges'] = insert_edges(attr, SNOMED_SRC)
    st['snomed_attribute_edges_by_relation'] = dict(collections.Counter(r for _, _, r in set(attr)).most_common(25))
    # --- RxNorm internal relations (both ends in kg), direction normalised to "from REL to"
    rid = {c: i for (s, c), i in ids.items() if s == 'RXNORM'}
    rxe = []; dirs = collections.Counter()
    for sc, stty, dc, dtty, rel in con.execute("""select a.code, a.tty, b.code, b.tty, r.rel from relations r join concepts a on a.cid = r.src join concepts b on b.cid = r.dst
                                                 where a.system = 'RXNORM' and b.system = 'RXNORM'"""):
        if rel not in RX_KEEP or sc not in rid or dc not in rid:
            continue
        if rel == 'has_ingredient' and stty == 'BN' and dtty == 'IN':      # carried-over brand row: already brand -> ingredient
            f, t = sc, dc; dirs['carried_brand_to_ingredient'] += 1
        else:                                                              # RRF row (RXCUI1, RXCUI2, REL) reads "RXCUI2 REL RXCUI1"
            f, t = dc, sc; dirs['rrf_swapped'] += 1
        rxe.append((rid[f], rid[t], rel))
    st['rxnorm_edges'] = insert_edges(rxe, RX_SRC); st['rxnorm_edges_by_relation'] = dict(collections.Counter(r for _, _, r in set(rxe)))
    st['rxnorm_direction_rows'] = dict(dirs)
    # --- ATC membership + ATC hierarchy + RxNorm->SNOMED same_as
    aid = {c: i for (s, c), i in ids.items() if s == 'ATC'}
    ae = [(rid[r], aid[c], 'in_atc_class') for r, cs in rx_atc.items() for c in cs if r in rid and c in aid]
    ah = []
    for c in aid:
        par = {7: 5, 5: 4, 4: 3, 3: 1}.get(len(c))
        if par and c[:par] in aid:
            ah.append((aid[c], aid[c[:par]], 'is_a'))
    sa = [(rid[r], sid[c], 'same_as') for r, cs in rx_sct.items() for c in cs if r in rid and c in sid]
    st['atc_membership_edges'] = insert_edges(ae, RX_SRC); st['atc_is_a_edges'] = insert_edges(ah, RX_SRC); st['rxnorm_snomed_same_as_edges'] = insert_edges(sa, RX_SRC)
    st['kg_rxnorm_with_atc'] = sum(1 for r in rx_atc if r in rid); st['kg_rxnorm_with_snomed'] = sum(1 for r in rx_sct if r in rid)
    json.dump(st, open(os.path.join(OUT, 'p1_result.json'), 'w'), indent=1); print(json.dumps(st, indent=1))

if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd in ('p2_load', 'p3b_apply'):
        globals()[cmd]('--dry-run' in sys.argv)
    else:
        globals()[cmd]()
