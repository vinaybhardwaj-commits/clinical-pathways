"""v0.6.0 roll-up verification: guideline mentions reachable from a class concept through the new hierarchy edges."""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import db

ROLLUP_SQL = """
with recursive seed as (
  select concept_id from kg.concepts where (system, code) in (select * from jsonb_to_recordset($1::jsonb) r(s text, c text))
), down(concept_id) as (
  select concept_id from seed
  union
  select x.cid from down d cross join lateral (
      select r.from_concept cid from kg.concept_relations r
       where r.to_concept = d.concept_id and r.relation in ('is_a', 'in_atc_class', 'tradename_of', 'form_of', 'has_ingredient', 'has_active_ingredient')
      union all
      select r.to_concept from kg.concept_relations r where r.from_concept = d.concept_id and r.relation = 'same_as'
      union all
      select r.from_concept from kg.concept_relations r where r.to_concept = d.concept_id and r.relation = 'same_as') x
)
select (select count(*) from down) n_concepts,
       count(distinct mc.concept_id) n_bound_concepts, count(distinct m.mention_id) n_mentions, count(distinct u.unit_id) n_units,
       count(distinct sp.source_code) n_sources, coalesce(jsonb_object_agg_strict(sp.source_code, 1) filter (where sp.source_code is not null), '{}') srcs
from down d join kg.mention_concepts mc on mc.concept_id = d.concept_id and mc.status = 'accepted' and mc.is_primary
join kg.mentions m on m.mention_id = mc.mention_id join kg.units u on u.unit_id = m.unit_id
join kg.source_precedence sp on sp.source_id = u.source_id
"""

CHECKS = {
    'Diabetes mellitus (SNOMED 73211009)': [('SNOMED', '73211009')],
    'Viral hepatitis (SNOMED 3738000)': [('SNOMED', '3738000')],
    'Beta-adrenergic receptor antagonist (SNOMED 373254001 substance + 33252009 product) + ATC C07': [('SNOMED', '373254001'), ('SNOMED', '33252009'), ('ATC', 'C07')],
    'ATC C07 beta blocking agents only': [('ATC', 'C07')],
    'ATC C10AA HMG CoA reductase inhibitors (statins)': [('ATC', 'C10AA')],
    'Statins: SNOMED 372912004 substance + 96302009 product + ATC C10AA': [('SNOMED', '372912004'), ('SNOMED', '96302009'), ('ATC', 'C10AA')],
}

def main():
    out = {}
    for name, seed in CHECKS.items():
        p = json.dumps([{'s': s, 'c': c} for s, c in seed])
        head = db.rows(ROLLUP_SQL.replace("coalesce(jsonb_object_agg_strict(sp.source_code, 1) filter (where sp.source_code is not null), '{}') srcs", "1 x"), [p])[0]
        rows = db.rows("""with recursive seed as (select concept_id from kg.concepts where (system, code) in (select * from jsonb_to_recordset($1::jsonb) r(s text, c text))),
            down(concept_id) as (select concept_id from seed union select x.cid from down d cross join lateral (
              select r.from_concept cid from kg.concept_relations r where r.to_concept = d.concept_id and r.relation in ('is_a','in_atc_class','tradename_of','form_of','has_ingredient','has_active_ingredient')
              union all select r.to_concept from kg.concept_relations r where r.from_concept = d.concept_id and r.relation = 'same_as'
              union all select r.from_concept from kg.concept_relations r where r.to_concept = d.concept_id and r.relation = 'same_as') x)
            select sp.source_code src, count(distinct m.mention_id) n, (array_agg(distinct c.preferred_term))[1:6] ex
            from down d join kg.mention_concepts mc on mc.concept_id = d.concept_id and mc.status = 'accepted' and mc.is_primary
            join kg.concepts c on c.concept_id = d.concept_id
            join kg.mentions m on m.mention_id = mc.mention_id join kg.units u on u.unit_id = m.unit_id join kg.source_precedence sp on sp.source_id = u.source_id
            group by 1 order by 2 desc""", [p])
        out[name] = {k: head[k] for k in ('n_concepts', 'n_bound_concepts', 'n_mentions', 'n_units', 'n_sources')}
        out[name]['by_source'] = {r['src']: int(r['n']) for r in rows}
        out[name]['example_concepts'] = sorted({e for r in rows for e in (r['ex'] or [])})[:12]
        print(name, json.dumps(out[name]), flush=True)
    return out

if __name__ == '__main__':
    res = main()
    json.dump(res, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'kg_enrich_v060', 'p1_rollups.json'), 'w'), indent=1)
