# read-only dump of mention/binding rows for local analysis
import sys; sys.path.insert(0, '/workspace/clinical-pathways')
import db, csv, gzip
sql = """
select m.mention_id, m.run_id, m.origin, m.mention_type, m.role, m.assertion, m.mention_text, m.query_text,
 s.name as source_name, u.source_id, u.unit_type, m.extractor,
 mc.concept_id, mc.rank, mc.match_method, mc.llm_confidence, mc.status, mc.is_primary,
 c.system, c.code, c.preferred_term, c.semantic_tag, c.tty
from kg.mentions m
join kg.units u on u.unit_id=m.unit_id
join public.sources s on s.id=u.source_id
left join kg.mention_concepts mc on mc.mention_id=m.mention_id
left join kg.concepts c on c.concept_id=mc.concept_id
where m.mention_id > {lo} and m.mention_id <= {hi}
order by m.mention_id, mc.rank
"""
mx = int(db.rows('select max(mention_id) m from kg.mentions')[0]['m'])
rows = []
step = 40000
for lo in range(0, mx + 1, step):
    part = db.rows(sql.format(lo=lo, hi=lo + step)); rows += part; print(lo, len(part), flush=True)
cols = list(rows[0].keys())
with gzip.open('/workspace/clinical-pathways/ontology/audit/mention_bindings.csv.gz', 'wt', newline='') as f:
    w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerows(rows)
print(len(rows), cols)
