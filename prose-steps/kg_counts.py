#!/usr/bin/env python3
"""kg_counts.py - row counts of all kg tables plus prose / non-prose split (read-only)."""
import sys,json; sys.path.insert(0,'/workspace/clinical-pathways')
from db import rows
T=['units','unit_links','thresholds','concepts','concept_synonyms','concept_relations','concept_systems','mentions','mention_concepts','binding_review_queue','binding_reviews','binding_runs','abbreviation_overrides','ingest_runs','schema_migrations','source_precedence']
out={t:int(rows('select count(*) n from kg.'+t)[0]['n']) for t in T}
out['units_prose_active']=int(rows("select count(*) n from kg.units where uid like '%:recommendation:prose-%' and active")[0]['n'])
out['units_prose_all']=int(rows("select count(*) n from kg.units where uid like '%:recommendation:prose-%'")[0]['n'])
out['units_nonprose']=int(rows("select count(*) n from kg.units where uid not like '%:recommendation:prose-%'")[0]['n'])
out['links_nonprose']=int(rows("select count(*) n from kg.unit_links l join kg.units u on u.unit_id=l.from_unit where u.uid not like '%:recommendation:prose-%'")[0]['n'])
out['thr_nonprose']=int(rows("select count(*) n from kg.thresholds t join kg.units u on u.unit_id=t.unit_id where u.uid not like '%:recommendation:prose-%' or t.mention_id is not null or t.run_id is not null")[0]['n'])
out['prose_pids_db']=sorted(int(r['pathway_id']) for r in rows("select distinct pathway_id from kg.units where uid like '%:recommendation:prose-%'"))
print(json.dumps(out))
