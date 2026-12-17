"""Load Phase 2B binding shards into Neon kg (idempotent, additive).

Writes kg.binding_runs, kg.concepts (+ synonyms and relations among bound concepts), kg.mentions,
kg.mention_concepts and kg.binding_review_queue. It never writes kg.units.
Run: python3 ontology/load_bindings.py [load|verify|sample]
"""
import collections, csv, glob, json, os, random, sqlite3, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
from db import q, rows
WORK = os.path.join(HERE, 'full_binding')
TAG = 'phase2b-full-v1'
ASSERT = {'present', 'negated', 'conditional', 'historical', 'suspected', 'risk_of', 'planned'}
CHUNK = 3000

def shards():
    for fn in sorted(glob.glob(os.path.join(WORK, 'shard_*.json'))):
        yield json.load(open(fn))

def run_id():
    r = rows("select run_id from kg.binding_runs where params->>'tag' = $1", [TAG])
    if r:
        return r[0]['run_id']
    return rows("""insert into kg.binding_runs (source_run_id, mention_model, linker, terminology, params, notes)
                   values (7, 'bedrock:global.anthropic.claude-haiku-4-5-20251001-v1:0', 'local terminology.db candidates + Haiku pick',
                           $1::jsonb, $2::jsonb, 'Phase 2B full concept binding') returning run_id""",
                [json.dumps(json.load(open(os.path.join(HERE, 'terminology_index_stats.json')))),
                 json.dumps({'tag': TAG, 'accept_how': ['exact', 'abbr_exact', 'alias_exact'],
                             'needs_review_how': ['fts', 'fts_or', 'sub_exact', 'alias_approx'],
                             'node_class_gate': ['administrative', 'generic_structural'], 'script': 'ontology/full_binding.py'})])[0]['run_id']

def chunked(lst, n=CHUNK):
    for i in range(0, len(lst), n):
        yield lst[i:i + n]

def load():
    rid = run_id()
    ment, mc, concepts = [], [], {}
    gated = 0; units_done = 0
    for d in shards():
        for it in d['items']:
            if it.get('gated'):
                gated += 1
            units_done += len(it['unit_ids'])
            for uid_i, (unit_id, uid) in enumerate(zip(it['unit_ids'], it['uids'])):
                for mi, m in enumerate(it['mentions']):
                    key = f"r{rid}:{uid}:{m['origin']}:{mi}"
                    a = (m.get('assertion') or 'present').lower()
                    ment.append({'k': key, 'u': unit_id, 'o': m['origin'], 't': m['mention'], 'qt': m['query'], 'ty': m.get('type'),
                                 'ro': m.get('role'), 'a': a if a in ASSERT else 'present'})
                    ch = m.get('chosen')
                    if ch:
                        concepts[(ch['system'], ch['code'])] = 1
                        conf = m.get('confidence')
                        try:
                            conf = float(conf) if conf is not None else None
                        except Exception:
                            conf = None
                        mc.append({'k': key, 's': ch['system'], 'c': ch['code'], 'h': ch['how'], 'lc': conf, 'st': m['status']})
    print('mentions', len(ment), 'bindings', len(mc), 'concepts', len(concepts), 'gated units', gated, flush=True)
    # concepts from the local index
    con = sqlite3.connect(os.path.join(HERE, 'terminology.db'))
    crow = []
    cids = {}
    for (s, c) in concepts:
        r = con.execute('select cid, pt, fsn, tag, tty, active from concepts where system = ? and code = ?', (s, c)).fetchone()
        cids[(s, c)] = r[0]
        crow.append({'s': s, 'c': c, 'pt': r[1], 'f': r[2], 'tag': r[3], 'tty': r[4], 'a': bool(r[5])})
    for ch in chunked(crow):
        q("""insert into kg.concepts (system, code, preferred_term, fsn, semantic_tag, tty, active)
             select s, c, pt, f, tag, tty, a from jsonb_to_recordset($1::jsonb) r(s text, c text, pt text, f text, tag text, tty text, a boolean)
             on conflict (system, code) do nothing""", [json.dumps(ch)])
    print('concepts loaded', flush=True)
    # synonyms and relations among bound concepts
    inv = {v: k for k, v in cids.items()}
    syn = []
    for cid_local, (s, c) in inv.items():
        for term, norm, kind in con.execute('select term, norm, kind from terms where cid = ?', (cid_local,)):
            syn.append({'s': s, 'c': c, 't': term, 'n': norm, 'k': kind})
    for ch in chunked(syn, 5000):
        q("""insert into kg.concept_synonyms (concept_id, synonym, synonym_norm, kind)
             select k.concept_id, r.t, r.n, r.k from jsonb_to_recordset($1::jsonb) r(s text, c text, t text, n text, k text)
             join kg.concepts k on k.system = r.s and k.code = r.c on conflict do nothing""", [json.dumps(ch)])
    rel = []
    local = set(inv)
    for a, b, rr in con.execute('select src, dst, rel from relations'):
        if a in local and b in local:
            rel.append({'fs': inv[a][0], 'fc': inv[a][1], 'ts': inv[b][0], 'tc': inv[b][1], 'r': rr})
    for ch in chunked(rel, 5000):
        q("""insert into kg.concept_relations (from_concept, to_concept, relation, source)
             select f.concept_id, t.concept_id, r.r, 'terminology.db' from jsonb_to_recordset($1::jsonb) r(fs text, fc text, ts text, tc text, r text)
             join kg.concepts f on f.system = r.fs and f.code = r.fc join kg.concepts t on t.system = r.ts and t.code = r.tc
             on conflict do nothing""", [json.dumps(ch)])
    print('synonyms', len(syn), 'relations', len(rel), flush=True)
    for ch in chunked(ment):
        q("""insert into kg.mentions (run_id, unit_id, origin, mention_text, query_text, mention_type, role, assertion, extractor, mention_key)
             select $2, u, o, t, qt, ty, ro, a, 'haiku-4.5 full_binding.py', k
             from jsonb_to_recordset($1::jsonb) r(k text, u bigint, o text, t text, qt text, ty text, ro text, a text)
             on conflict (mention_key) do nothing""", [json.dumps(ch), rid])
    print('mentions loaded', flush=True)
    for ch in chunked(mc):
        q("""insert into kg.mention_concepts (mention_id, concept_id, rank, match_method, llm_confidence, status, is_primary)
             select m.mention_id, k.concept_id, 1, r.h, r.lc, r.st, true
             from jsonb_to_recordset($1::jsonb) r(k text, s text, c text, h text, lc numeric, st text)
             join kg.mentions m on m.mention_key = r.k join kg.concepts k on k.system = r.s and k.code = r.c
             on conflict (mention_id, concept_id) do nothing""", [json.dumps(ch)])
    print('mention_concepts loaded', flush=True)
    # link curated aliases to their concepts
    q("""update kg.abbreviation_overrides a set concept_id = k.concept_id from kg.concepts k
         where a.origin = 'curated_alias' and a.expansion like k.system || ' ' || k.code || ' %'""")
    L = json.load(open(os.path.join(WORK, 'ledger.json')))
    q("""update kg.binding_runs set ended_at = now(), cost_usd = $2,
           params = params || jsonb_build_object('tokens_in', $3::bigint, 'tokens_out', $4::bigint, 'calls', $5::int, 'gated_units', $6::int)
         where run_id = $1""", [rid, L['usd_spent'], L['tokens_in'], L['tokens_out'], L['calls'], gated])
    return rid

def verify():
    rid = run_id()
    V = {'run_id': rid}
    V['counts'] = {t: int(rows(f'select count(*) n from kg.{t}')[0]['n']) for t in
                   ('concepts', 'concept_synonyms', 'concept_relations', 'mentions', 'mention_concepts', 'binding_runs', 'binding_review_queue', 'units', 'unit_links')}
    V['orphans'] = {
        'mentions_without_unit': int(rows('select count(*) n from kg.mentions m left join kg.units u using (unit_id) where u.unit_id is null')[0]['n']),
        'mc_without_mention': int(rows('select count(*) n from kg.mention_concepts mc left join kg.mentions m using (mention_id) where m.mention_id is null')[0]['n']),
        'mc_without_concept': int(rows('select count(*) n from kg.mention_concepts mc left join kg.concepts c using (concept_id) where c.concept_id is null')[0]['n']),
        'concepts_unused': int(rows('select count(*) n from kg.concepts c where not exists (select 1 from kg.mention_concepts mc where mc.concept_id = c.concept_id)')[0]['n'])}
    V['status'] = {r['status']: int(r['n']) for r in rows('select status, count(*) n from kg.mention_concepts group by 1')}
    V['status_by_method'] = [dict(r) for r in rows('select match_method, status, count(*) n from kg.mention_concepts group by 1, 2 order by 3 desc')]
    V['status_by_system'] = [dict(r) for r in rows("""select c.system, mc.status, count(*) n from kg.mention_concepts mc join kg.concepts c using (concept_id)
                                                       group by 1, 2 order by 1, 2""")]
    V['mentions_by_origin'] = [dict(r) for r in rows("""select m.origin, count(*) mentions, count(mc.mention_id) bound,
                                   sum((mc.status = 'accepted')::int) accepted from kg.mentions m left join kg.mention_concepts mc using (mention_id) group by 1 order by 1""")]
    V['coverage'] = [dict(r) for r in rows("""
        with t as (select u.unit_id, sp.source_code, u.unit_type,
                     bool_or(m.mention_id is not null) has_m, bool_or(mc.status = 'accepted') has_acc, bool_or(mc.mention_id is not null) has_any
                   from kg.units u join kg.source_precedence sp using (source_id)
                   left join kg.mentions m on m.unit_id = u.unit_id left join kg.mention_concepts mc on mc.mention_id = m.mention_id
                   where (u.unit_type = 'flow_node' and u.node_class = 'clinical') or u.unit_type in ('acr_scenario', 'acr_procedure_rating', 'even_criterion')
                   group by 1, 2, 3)
        select source_code, unit_type, count(*) units, sum(has_m::int) with_mentions, sum(coalesce(has_any, false)::int) with_binding,
               sum(coalesce(has_acc, false)::int) with_accepted from t group by 1, 2 order by 1, 2""")]
    ov = """with x as (select c.concept_id, c.system, count(distinct u.source_id) nsrc
              from kg.mention_concepts mc join kg.concepts c using (concept_id) join kg.mentions m using (mention_id) join kg.units u using (unit_id)
              where %s group by 1, 2)
            select system, count(*) concepts, sum((nsrc >= 2)::int) src2, sum((nsrc >= 3)::int) src3, sum((nsrc >= 4)::int) src4, max(nsrc) maxsrc
            from x group by rollup (system) order by system nulls last"""
    V['overlap_accepted'] = [dict(r) for r in rows(ov % "mc.status = 'accepted'")]
    V['overlap_all'] = [dict(r) for r in rows(ov % 'true')]
    V['top_shared'] = [dict(r) for r in rows("""select c.system, c.code, c.preferred_term, count(distinct u.source_id) nsrc, count(distinct m.unit_id) units,
          string_agg(distinct sp.source_code, ',') sources
        from kg.mention_concepts mc join kg.concepts c using (concept_id) join kg.mentions m using (mention_id) join kg.units u using (unit_id)
        join kg.source_precedence sp on sp.source_id = u.source_id where mc.status = 'accepted'
        group by 1, 2, 3 order by 4 desc, 5 desc limit 25""")]
    V['pairs'] = [dict(r) for r in rows("""with x as (select distinct mc.concept_id, sp.source_code s from kg.mention_concepts mc join kg.mentions m using (mention_id)
          join kg.units u using (unit_id) join kg.source_precedence sp on sp.source_id = u.source_id where mc.status = 'accepted')
        select a.s || '-' || b.s pair, count(*) shared from x a join x b on a.concept_id = b.concept_id and a.s < b.s group by 1 order by 2 desc""")]
    json.dump(V, open(os.path.join(HERE, 'kg_binding_verify.json'), 'w'), indent=1, default=str)
    print(json.dumps(V, indent=1, default=str))

def sample(n=300, seed=20261217):
    rid = run_id()
    data = rows("""select mc.mention_id, mc.concept_id, mc.status, mc.match_method, mc.llm_confidence, sp.source_code, u.unit_type, u.uid,
                          left(u.text, 300) unit_text, m.origin, m.mention_text, m.query_text, m.mention_type, c.system, c.code, c.preferred_term, c.semantic_tag
                   from kg.mention_concepts mc join kg.mentions m using (mention_id) join kg.units u using (unit_id)
                   join kg.source_precedence sp on sp.source_id = u.source_id join kg.concepts c using (concept_id)
                   where m.run_id = $1 and mod(abs(hashtext(m.mention_key)), 20) = 0""", [rid])
    rnd = random.Random(seed)
    strata = collections.defaultdict(list)
    for r in data:
        strata[(r['status'], r['source_code'])].append(r)
    # half accepted, half needs_review; within each, at least 8 per source, the rest proportional
    picks = []
    for st, share in (('accepted', n // 2), ('needs_review', n - n // 2)):
        srcs = {k[1]: v for k, v in strata.items() if k[0] == st}
        tot = sum(len(v) for v in srcs.values())
        alloc = {s: min(len(v), max(8, round(share * len(v) / tot))) for s, v in srcs.items()}
        while sum(alloc.values()) > share:
            big = max(alloc, key=alloc.get); alloc[big] -= 1
        while sum(alloc.values()) < share:
            big = max((s for s in alloc if alloc[s] < len(srcs[s])), key=lambda s: len(srcs[s]) - alloc[s]); alloc[big] += 1
        for s, k in sorted(alloc.items()):
            for r in rnd.sample(srcs[s], k):
                r['stratum'] = f'{st}|{s}'; picks.append(r)
    picks.sort(key=lambda r: (r['stratum'], r['uid']))
    fn = os.path.join(HERE, 'review_sample_300.csv')
    cols = ['sample_id', 'stratum', 'status', 'source', 'unit_type', 'unit_uid', 'unit_text', 'origin', 'mention', 'query', 'mention_type',
            'system', 'code', 'concept', 'semantic_tag', 'match_method', 'llm_confidence', 'verdict', 'corrected_system', 'corrected_code', 'reviewer', 'notes']
    with open(fn, 'w', newline='') as f:
        w = csv.writer(f); w.writerow(cols)
        for i, r in enumerate(picks, 1):
            r['sample_id'] = 'rs300-%03d' % i
            w.writerow([r['sample_id'], r['stratum'], r['status'], r['source_code'], r['unit_type'], r['uid'], r['unit_text'], r['origin'],
                        r['mention_text'], r['query_text'], r['mention_type'], r['system'], r['code'], r['preferred_term'], r['semantic_tag'],
                        r['match_method'], r['llm_confidence'], '', '', '', '', ''])
    q("""insert into kg.binding_review_queue (sample_id, sample_name, mention_id, concept_id, stratum)
         select sid, 'review_sample_300', mid, cid, st from jsonb_to_recordset($1::jsonb) r(sid text, mid bigint, cid bigint, st text)
         on conflict (sample_id) do nothing""", [json.dumps([{'sid': r['sample_id'], 'mid': int(r['mention_id']), 'cid': int(r['concept_id']), 'st': r['stratum']} for r in picks])])
    print('sample', len(picks), collections.Counter(r['stratum'] for r in picks))

if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'load'
    if cmd == 'load':
        load(); verify()
    elif cmd == 'verify':
        verify()
    elif cmd == 'sample':
        sample()
