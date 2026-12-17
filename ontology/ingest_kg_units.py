"""Load the canonical knowledge units into Neon kg.units and kg.unit_links.

Idempotent: every unit and link has a stable text id (uid / link_uid). Re-runs upsert on that id
and touch a row only when its content hash changes. It reads the raw tables and never writes them.

Scope (v0.2.0):
  * Run 7 default flowchart graph: pages.run_id = 7 and in_default = true
      flow_node units  uid  <SRC>:<pathway_id>:<page_no>:node:<node_key>
      flow_edge units  uid  <SRC>:<pathway_id>:<page_no>:edge:<from_key>><to_key>[~k]
      flow links       link_uid  flow:<flow_edge uid>  (from node unit -> to node unit)
  * ACR Appropriateness Criteria (pathways.diagnostic_steps)
      pathway units    ACR:<pathway_id>:pathway
      acr_scenario     ACR:<pathway_id>:v<variant>
      acr_procedure_rating  ACR:<pathway_id>:v<variant>:proc:<ordinal>  (header row skipped)
      links  contains (pathway -> scenario), scenario_recommends (scenario -> rating)
  * Even standards (source 22): one pathway unit per document (32, incl. the metadata-only one)
      even_criterion   EVEN:<pathway_id>:<json key>[<index>]
      links  contains (pathway -> criterion)

Run: python3 ontology/ingest_kg_units.py [--verify-only]
"""
import json, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE)); sys.path.insert(0, HERE)
from db import q, rows
from label_class import classify

SCRIPT_VERSION = '0.2.0'
RUN_ID = 7
SRC = "(case pw.source_id when 1 then 'ICMR' when 2 then 'NCCN' when 4 then 'ACR' when 5 then 'SIGN' when 6 then 'ESC' when 7 then 'NICE' when 8 then 'WHO' when 22 then 'EVEN' end)"
EXPECT = {'flow_node': 30726, 'flow_edge': 22768, 'acr_scenario': 1382, 'acr_procedure_rating': 16546,
          'even_criterion_docs': 31, 'even_pathway': 32}
UPSERT = """on conflict (uid) do update set text = excluded.text, details = excluded.details, kind = excluded.kind,
  attrs = excluded.attrs, content_hash = excluded.content_hash, page_id = excluded.page_id
  where kg.units.content_hash is distinct from excluded.content_hash"""

def start_run():
    return rows("insert into kg.ingest_runs (script, script_version, source_run_id, notes) values ($1,$2,$3,$4) returning ingest_id",
                ['ontology/ingest_kg_units.py', SCRIPT_VERSION, RUN_ID, 'Run 7 default graph + ACR + Even'])[0]['ingest_id']

def ingest_flow(ing):
    for sid in (1, 2, 5, 6, 7, 8):
        t = time.time()
        q(f"""insert into kg.units (uid, unit_type, source_id, pathway_id, page_id, page_no, extraction_run_id, flow_node_id,
                 r2_key, text, details, kind, attrs, content_hash, ingest_id)
            select {SRC} || ':' || pw.id || ':' || p.page_no || ':node:' || n.node_key, 'flow_node', pw.source_id, pw.id, p.id, p.page_no,
                   p.run_id, n.id, pw.r2_key, coalesce(n.label, ''), nullif(n.details, ''), n.kind,
                   jsonb_build_object('provenance', n.provenance, 'agreement', n.agreement, 'node_key', n.node_key, 'page_type', p.page_type),
                   md5(coalesce(n.label,'') || '|' || coalesce(n.details,'') || '|' || coalesce(n.kind,'')), $1
            from flow_nodes n join pages p on p.id = n.page_id join pathways pw on pw.id = p.pathway_id
            where n.in_default and p.run_id = $2 and pw.source_id = $3
            {UPSERT}""", [ing, RUN_ID, sid])
        q(f"""insert into kg.units (uid, unit_type, source_id, pathway_id, page_id, page_no, extraction_run_id, flow_edge_id,
                 r2_key, text, kind, attrs, content_hash, ingest_id)
            select x.uid || case when x.k > 1 then '~' || x.k else '' end, 'flow_edge', x.source_id, x.pid, x.page_id, x.page_no,
                   x.run_id, x.eid, x.r2_key, coalesce(nullif(x.cond, ''), '(unconditional)'), 'edge',
                   jsonb_build_object('provenance', x.provenance, 'agreement', x.agreement, 'from_key', x.fk, 'to_key', x.tk,
                                      'alt_conditions', x.alt), md5(coalesce(x.cond, '') || '|' || x.fk || '>' || x.tk), $1
            from (select {SRC} || ':' || pw.id || ':' || p.page_no || ':edge:' || a.node_key || '>' || b.node_key as uid,
                         row_number() over (partition by p.id, a.node_key, b.node_key order by e.id) k,
                         pw.source_id, pw.id pid, p.id page_id, p.page_no, p.run_id, e.id eid, pw.r2_key, e.condition_label cond,
                         e.provenance, e.agreement, a.node_key fk, b.node_key tk, e.alt_conditions alt
                  from flow_edges e join pages p on p.id = e.page_id join pathways pw on pw.id = p.pathway_id
                  join flow_nodes a on a.id = e.from_node join flow_nodes b on b.id = e.to_node
                  where e.in_default and p.run_id = $2 and pw.source_id = $3) x
            {UPSERT}""", [ing, RUN_ID, sid])
        q("""insert into kg.unit_links (link_uid, from_unit, to_unit, link_type, condition_text, flow_edge_id, ingest_id)
             select 'flow:' || eu.uid, fu.unit_id, tu.unit_id, 'flow', nullif(e.condition_label, ''), e.id, $1
             from kg.units eu join flow_edges e on e.id = eu.flow_edge_id
             join kg.units fu on fu.flow_node_id = e.from_node join kg.units tu on tu.flow_node_id = e.to_node
             where eu.unit_type = 'flow_edge' and eu.source_id = $2
             on conflict (link_uid) do nothing""", [ing, sid])
        print('flow source', sid, round(time.time() - t, 1), 's', flush=True)

def set_node_class():
    data = rows("select unit_id, text from kg.units where unit_type = 'flow_node' and node_class is null")
    m = {'atomic': 'clinical', 'compound': 'clinical', 'admin_or_nav': 'administrative',
         'generic_structural': 'generic_structural', 'empty': 'unknown'}
    for i in range(0, len(data), 5000):
        chunk = data[i:i + 5000]
        q("""update kg.units u set node_class = x.c from (select unnest($1::bigint[]) id, unnest($2::text[]) c) x
             where u.unit_id = x.id""", [[int(r['unit_id']) for r in chunk], [m.get(classify(r['text']), 'unknown') for r in chunk]])
    q("update kg.units set node_class = 'clinical' where node_class is null and unit_type in ('acr_scenario','acr_procedure_rating','even_criterion')")
    print('node_class set on', len(data), 'flow nodes', flush=True)

def ingest_acr(ing):
    q("""insert into kg.units (uid, unit_type, source_id, pathway_id, r2_key, text, details, kind, attrs, content_hash, ingest_id)
         select 'ACR:' || pw.id || ':pathway', 'pathway', pw.source_id, pw.id, pw.r2_key, pw.title, pw.summary, 'acr_topic',
                jsonb_build_object('url', pw.url, 'version', pw.version_or_date), md5(pw.title || coalesce(pw.summary, '')), $1
         from pathways pw where pw.source_id = 4
         """ + UPSERT, [ing])
    q("""insert into kg.units (uid, unit_type, source_id, pathway_id, acr_variant, json_path, r2_key, text, kind, attrs, content_hash, ingest_id)
         select 'ACR:' || pw.id || ':v' || (v->>'variant'), 'acr_scenario', pw.source_id, pw.id, (v->>'variant')::int,
                '$[' || (o - 1) || ']', pw.r2_key, coalesce(v->>'description', ''), 'scenario',
                jsonb_build_object('topic', pw.title), md5(coalesce(v->>'description', '')), $1
         from pathways pw, jsonb_array_elements(pw.diagnostic_steps) with ordinality t(v, o) where pw.source_id = 4
         """ + UPSERT, [ing])
    q("""insert into kg.units (uid, unit_type, source_id, pathway_id, acr_variant, json_path, r2_key, text, kind, attrs, content_hash, ingest_id)
         select 'ACR:' || pw.id || ':v' || (v->>'variant') || ':proc:' || (po - 1), 'acr_procedure_rating', pw.source_id, pw.id,
                (v->>'variant')::int, '$[' || (o - 1) || '].procedures[' || (po - 1) || ']', pw.r2_key, pr->>'procedure', 'imaging_procedure',
                jsonb_strip_nulls(jsonb_build_object('rating', pr->'rating', 'median', pr->'median', 'category', pr->>'category',
                  'adult_rrl', pr->>'adult_rrl', 'peds_rrl', pr->>'peds_rrl', 'soe', pr->>'strength_of_evidence')),
                md5(pr::text), $1
         from pathways pw, jsonb_array_elements(pw.diagnostic_steps) with ordinality t(v, o),
              jsonb_array_elements(v->'procedures') with ordinality t2(pr, po)
         where pw.source_id = 4 and pr->>'procedure' is distinct from 'Procedure'
         """ + UPSERT, [ing])
    q("""insert into kg.unit_links (link_uid, from_unit, to_unit, link_type, ingest_id)
         select 'contains:' || s.uid, p.unit_id, s.unit_id, 'contains', $1
         from kg.units s join kg.units p on p.uid = 'ACR:' || s.pathway_id || ':pathway'
         where s.unit_type = 'acr_scenario' on conflict (link_uid) do nothing""", [ing])
    q("""insert into kg.unit_links (link_uid, from_unit, to_unit, link_type, rating, category, extra, ingest_id)
         select 'recommends:' || r.uid, s.unit_id, r.unit_id, 'scenario_recommends',
                case when (r.attrs->>'rating') ~ '^[0-9.]+$' then (r.attrs->>'rating')::numeric end, r.attrs->>'category',
                jsonb_strip_nulls(jsonb_build_object('soe', r.attrs->>'soe', 'adult_rrl', r.attrs->>'adult_rrl')), $1
         from kg.units r join kg.units s on s.uid = 'ACR:' || r.pathway_id || ':v' || r.acr_variant
         where r.unit_type = 'acr_procedure_rating' on conflict (link_uid) do nothing""", [ing])
    print('acr done', flush=True)

def flat(v):
    if isinstance(v, dict):
        return '; '.join(f'{k}: {flat(x)}' for k, x in v.items() if x not in (None, '', [], {}))
    if isinstance(v, list):
        return ' | '.join(flat(x) for x in v)
    return str(v)

def ingest_even(ing):
    q("""insert into kg.units (uid, unit_type, source_id, pathway_id, r2_key, text, details, kind, attrs, content_hash, ingest_id)
         select 'EVEN:' || pw.id || ':pathway', 'pathway', pw.source_id, pw.id, pw.r2_key, pw.title, pw.summary,
                case when jsonb_typeof(pw.diagnostic_steps) = 'object' then 'even_standard' else 'even_standard_metadata' end,
                jsonb_strip_nulls(jsonb_build_object('specialty', pw.specialty, 'document_type', pw.document_type,
                  'version', pw.version_or_date, 'has_structured', jsonb_typeof(pw.diagnostic_steps) = 'object')),
                md5(pw.title || coalesce(pw.summary, '') || coalesce(pw.diagnostic_steps::text, '')), $1
         from pathways pw where pw.source_id = 22
         """ + UPSERT, [ing])
    recs = []
    for d in rows("select id, r2_key, diagnostic_steps from pathways where source_id = 22 and jsonb_typeof(diagnostic_steps) = 'object' order by id"):
        for key, val in d['diagnostic_steps'].items():
            items = list(enumerate(val)) if isinstance(val, list) else [(None, val)]
            for idx, item in items:
                text = flat(item).strip()
                if not text:
                    continue
                path = f'$.{key}' + (f'[{idx}]' if idx is not None else '')
                uid = f"EVEN:{d['id']}:{key}" + (f'[{idx}]' if idx is not None else '')
                recs.append({'uid': uid, 'pid': int(d['id']), 'path': path, 'r2': d['r2_key'], 'text': text[:20000], 'kind': key,
                             'attrs': item if isinstance(item, dict) else None})
    q("""insert into kg.units (uid, unit_type, source_id, pathway_id, json_path, r2_key, text, kind, attrs, content_hash, ingest_id)
         select r.uid, 'even_criterion', 22, r.pid, r.path, r.r2, r.text, r.kind, r.attrs, md5(r.text), $2
         from jsonb_to_recordset($1::jsonb) r(uid text, pid bigint, path text, r2 text, text text, kind text, attrs jsonb)
         """ + UPSERT, [json.dumps(recs), ing])
    q("""insert into kg.unit_links (link_uid, from_unit, to_unit, link_type, ingest_id)
         select 'contains:' || c.uid, p.unit_id, c.unit_id, 'contains', $1
         from kg.units c join kg.units p on p.uid = 'EVEN:' || c.pathway_id || ':pathway'
         where c.unit_type = 'even_criterion' on conflict (link_uid) do nothing""", [ing])
    print('even criteria', len(recs), flush=True)

def verify():
    out = {}
    out['units_by_type'] = {f"{r['unit_type']}|{r['src']}": int(r['n']) for r in rows(
        "select unit_type, sp.source_code src, count(*) n from kg.units u join kg.source_precedence sp using (source_id) group by 1, 2 order by 1, 2")}
    out['units_total'] = {r['unit_type']: int(r['n']) for r in rows("select unit_type, count(*) n from kg.units group by 1")}
    out['links_total'] = {r['link_type']: int(r['n']) for r in rows("select link_type, count(*) n from kg.unit_links group by 1")}
    out['orphan_links'] = int(rows("""select count(*) n from kg.unit_links l left join kg.units a on a.unit_id = l.from_unit
                                      left join kg.units b on b.unit_id = l.to_unit where a.unit_id is null or b.unit_id is null""")[0]['n'])
    out['flow_edges_without_link'] = int(rows("""select count(*) n from kg.units u left join kg.unit_links l on l.flow_edge_id = u.flow_edge_id
                                                 where u.unit_type = 'flow_edge' and l.link_id is null""")[0]['n'])
    out['even_docs_with_criteria'] = int(rows("select count(distinct pathway_id) n from kg.units where unit_type = 'even_criterion'")[0]['n'])
    out['even_pathway_units'] = int(rows("select count(*) n from kg.units where unit_type = 'pathway' and source_id = 22")[0]['n'])
    out['node_class'] = {r['c'] or 'null': int(r['n']) for r in rows("select node_class c, count(*) n from kg.units where unit_type='flow_node' group by 1")}
    t = out['units_total']
    out['checks'] = {
        'flow_node': t.get('flow_node') == EXPECT['flow_node'], 'flow_edge': t.get('flow_edge') == EXPECT['flow_edge'],
        'flow_links': out['links_total'].get('flow') == EXPECT['flow_edge'],
        'acr_scenario': t.get('acr_scenario') == EXPECT['acr_scenario'],
        'acr_procedure_rating': t.get('acr_procedure_rating') == EXPECT['acr_procedure_rating'],
        'even_docs': out['even_docs_with_criteria'] == EXPECT['even_criterion_docs'],
        'even_pathways': out['even_pathway_units'] == EXPECT['even_pathway'],
        'zero_orphans': out['orphan_links'] == 0 and out['flow_edges_without_link'] == 0}
    return out

if __name__ == '__main__':
    if '--verify-only' not in sys.argv:
        ing = start_run()
        ingest_flow(ing); ingest_acr(ing); ingest_even(ing); set_node_class()
        res = verify()
        q("update kg.ingest_runs set ended_at = now(), counts = $1::jsonb where ingest_id = $2", [json.dumps(res), ing])
    else:
        res = verify()
    print(json.dumps(res, indent=1))
    json.dump(res, open(os.path.join(HERE, 'kg_ingest_verify.json'), 'w'), indent=1)
