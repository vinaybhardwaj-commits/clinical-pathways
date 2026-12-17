import sys,json; sys.path.insert(0,'/workspace/clinical-pathways')
from db import rows
out={}
out['nonprose_units']=rows("select count(*) n, md5(string_agg(md5((to_jsonb(u)-'unit_id')::text), '' order by uid)) h from kg.units u where uid not like '%:recommendation:prose-%'")[0]
out['nonprose_links']=rows("select count(*) n, md5(string_agg(md5((to_jsonb(l)-'link_id')::text), '' order by link_uid)) h from kg.unit_links l join kg.units fu on fu.unit_id=l.from_unit where fu.uid not like '%:recommendation:prose-%'")[0]
out['prose_units']=rows("select count(*) n, md5(string_agg(md5((to_jsonb(u)-'unit_id'-'ingest_id')::text), '' order by uid)) h from kg.units u where uid like '%:recommendation:prose-%'")[0]
out['prose_links']=rows("select count(*) n, md5(string_agg(md5((to_jsonb(l)-'link_id'-'ingest_id')::text), '' order by link_uid)) h from kg.unit_links l join kg.units fu on fu.unit_id=l.from_unit where fu.uid like '%:recommendation:prose-%'")[0]
out['prose_thresholds']=rows("select count(*) n, md5(string_agg(md5((to_jsonb(t)-'threshold_id')::text), '' order by u.uid, t.raw_text, t.operator, t.value_low::text, t.value_high::text, t.unit, t.stage_text)) h from kg.thresholds t join kg.units u on u.unit_id=t.unit_id")[0]
for t,o in [('concepts','concept_id'),('mentions','mention_id'),('mention_concepts','mention_id, concept_id, rank'),('binding_review_queue','1'),('concept_synonyms','1'),('concept_relations','1')]:
    out[t]=rows(f"select count(*) n, md5(string_agg(md5(to_jsonb(x)::text), '' order by {o})) h from kg.{t} x")[0]
print(json.dumps(out,indent=1))
