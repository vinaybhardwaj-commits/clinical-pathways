"""Snapshot of Neon kg totals (used before/after v0.6.0)."""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
import db
def snap():
    s = {}
    for t in ['units', 'unit_links', 'thresholds', 'concepts', 'concept_synonyms', 'concept_relations', 'mentions', 'mention_concepts', 'binding_runs', 'binding_status_log']:
        try:
            s[t] = int(db.rows(f'select count(*) n from kg.{t}')[0]['n'])
        except Exception:
            s[t] = None
    s['concepts_by_system'] = {r['system']: int(r['n']) for r in db.rows('select system, count(*) n from kg.concepts group by 1 order by 1')}
    s['concepts_by_kind'] = {str(r['k']): int(r['n']) for r in db.rows('select concept_kind k, count(*) n from kg.concepts group by 1')}
    s['bindings_by_status'] = {r['status']: int(r['n']) for r in db.rows('select status, count(*) n from kg.mention_concepts group by 1')}
    s['primary_by_status'] = {r['status']: int(r['n']) for r in db.rows('select status, count(*) n from kg.mention_concepts where is_primary group by 1')}
    s['mentions_by_best_status'] = {r['st']: int(r['n']) for r in db.rows("""select case when exists(select 1 from kg.mention_concepts a where a.mention_id=m.mention_id and a.status='accepted') then 'accepted'
        when exists(select 1 from kg.mention_concepts a where a.mention_id=m.mention_id and a.status='needs_review') then 'needs_review'
        when exists(select 1 from kg.mention_concepts a where a.mention_id=m.mention_id) then 'rejected_only' else 'unbound' end st, count(*) n from kg.mentions m group by 1""")}
    s['relations_by_type'] = {f"{r['relation']}|{r['source']}": int(r['n']) for r in db.rows('select relation, source, count(*) n from kg.concept_relations group by 1,2 order by 3 desc')}
    s['accepted_concepts'] = int(db.rows("select count(distinct concept_id) n from kg.mention_concepts where status='accepted'")[0]['n'])
    link = db.rows("""with c as (select mc.concept_id, count(distinct u.source_id) ns from kg.mention_concepts mc join kg.mentions m using (mention_id)
                 join kg.units u using (unit_id) where mc.status='accepted' group by 1)
                 select count(*) filter (where ns>=2) s2, count(*) filter (where ns>=3) s3, count(*) filter (where ns>=4) s4,
                        count(*) filter (where ns>=6) s6, count(*) filter (where ns>=8) s8 from c""")[0]
    s['accepted_concepts_linking_sources'] = {k: int(v) for k, v in link.items()}
    return s
if __name__ == '__main__':
    out = sys.argv[1]
    s = snap(); json.dump(s, open(out, 'w'), indent=1); print(json.dumps(s, indent=1))
