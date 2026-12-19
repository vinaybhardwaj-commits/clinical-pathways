#!/usr/bin/env python3
"""Load ADA Standards of Care in Diabetes 2027, Section 9 (ada_s9_items.json) into Neon: source, precedence, pathways row, kg.units, kg.unit_links.

Idempotent: a second run with the same items inserts and updates nothing (it reuses the ingest run recorded for the same item hash).
Usage: DATABASE_URL=... python3 -I ada/load_ada_s9.py [--dry]      (without DATABASE_URL, ~/scratch/lemma-kg/cp.uri is read)
Even holds ADA's permission to use the Standards of Care (stated by V, 19 Dec 2026), so the full text is loaded.
"""
import hashlib, json, os, sys, urllib.request, urllib.error

HERE = os.path.dirname(os.path.abspath(__file__))
DB = os.environ.get('DATABASE_URL') or open(os.path.expanduser('~/scratch/lemma-kg/cp.uri')).read().strip()
HOST = DB.split('@')[1].split('/')[0]
DRY = '--dry' in sys.argv
SCRIPT, VERSION = 'ada/load_ada_s9.py', '1.0.0'
R2_KEY = 'projects/clinical-pathways/ada/ada-soc-2027-s9.pdf'
URL = 'https://doi.org/10.2337/dc27-S009'
SRC_NAME = 'ADA Standards of Care in Diabetes'
PRECEDENCE = [('EVEN', 1), ('ICMR', 2), ('ADA', 3), ('NICE', 4), ('SIGN', 5), ('WHO', 6), ('ESC', 7), ('NCCN', 8), ('ACR', 9)]
REGION = 'USA (international use)'
KIND = {'recommendation': 'ada_recommendation', 'prose': 'ada_prose', 'preface': 'ada_preface', 'table_row': 'ada_table_row', 'table_caption': 'ada_table_caption',
        'table_note': 'ada_table_note', 'figure_node': 'ada_figure_node', 'figure_caption': 'ada_figure_caption', 'figure_flow': 'ada_figure_flow'}


def post(body):
    req = urllib.request.Request('https://%s/sql' % HOST, data=json.dumps(body).encode(), method='POST',
                                 headers={'Neon-Connection-String': DB, 'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        raise RuntimeError(e.read().decode()[:800])


def q(sql, p=None):
    return post({'query': sql, 'params': p or []}).get('rows', [])


def md5(s):
    return hashlib.md5(s.encode()).hexdigest()


doc = json.load(open(os.path.join(HERE, 'ada_s9_items.json')))
items = doc['items']
ihash = md5(json.dumps(items, sort_keys=True, ensure_ascii=False))
full_text = '\n\n'.join(i['text'] for i in items)
title = 'ADA Standards of Care in Diabetes\u20142027: 9. Pharmacologic Approaches to Glycemic Treatment'
summary = ('American Diabetes Association Standards of Care in Diabetes 2027, Section 9. Pharmacologic approaches to glycemic treatment: '
           'insulin therapy and AID in type 1 diabetes, glucose-lowering drug choice by cardiovascular, kidney and liver comorbidity in type 2 diabetes, '
           'insulin initiation, glucagon, cost, and special circumstances. 48 graded recommendations (9.1 to 9.39), Tables 9.1 to 9.3, Figures 9.1 to 9.6. '
           'Diabetes Care 2027;50(Suppl. 1):S209-S246.')
extra = {'doi': '10.2337/dc27-S009', 'citation': doc['citation'], 'pages': doc['pages'], 'pdf_pages': doc['pdf_pages'], 'section': 9, 'loaded': '2026-12-19',
         'permission': 'Even holds ADA permission to use the Standards of Care (stated by V, 19 Dec 2026)', 'internal': False,
         'evidence_grades': 'ADA grades A, B, C, E per recommendation', 'items_sha': ihash,
         'counts': {k: sum(1 for i in items if i['kind'] == k) for k in KIND}}

# ---- source
src = q('select id from sources where name = $1', [SRC_NAME])
if not src:
    if DRY: print('would insert source', SRC_NAME); sid = None
    else:
        src = q("""insert into sources (name, base_url, licence_summary, licence_url, notes) values ($1, $2, $3, $4, $5) returning id""",
                [SRC_NAME, 'https://diabetesjournals.org/care/issue/50/Supplement_1',
                 'ADA copyright. Readers may use the article for educational, not-for-profit purposes if cited and unaltered; reproduction, distribution and text or data mining need ADA written permission. '
                 'Even holds ADA permission to use the Standards of Care (stated by V, 19 Dec 2026).',
                 'https://diabetesjournals.org/pages/copyright-and-permissions',
                 'Standards of Care in Diabetes 2027, Section 9 (Diabetes Care 2027;50 Suppl 1:S209-S246, doi 10.2337/dc27-S009). Source PDF on R2 under projects/clinical-pathways/ada/. Loaded 19 Dec 2026.'])
        sid = int(src[0]['id'])
else:
    sid = int(src[0]['id'])
print('source id', sid)

# ---- precedence: Even 1, ICMR 2, ADA 3, NICE 4, SIGN 5, WHO 6, ESC 7, NCCN 8, ACR 9
cur = {r['source_code']: int(r['precedence']) for r in q('select source_code, precedence from kg.source_precedence')}
want = dict(PRECEDENCE)
if cur != want:
    ids = {r['source_code']: int(r['source_id']) for r in q('select source_code, source_id from kg.source_precedence')}
    if DRY: print('would renumber precedence', cur, '->', want)
    else:
        stm = [{'query': 'update kg.source_precedence set precedence = precedence + 100', 'params': []}]
        if 'ADA' not in cur:
            stm.append({'query': "insert into kg.source_precedence (source_id, source_code, precedence, region, decided_by, decided_at) values ($1, 'ADA', 1000, $2, 'Vinay Bhardwaj', now())", 'params': [sid, REGION]})
        for code, n in PRECEDENCE:
            stm.append({'query': 'update kg.source_precedence set precedence = $1 where source_code = $2', 'params': [n, code]})
        post({'queries': stm})
        print('precedence renumbered')
else:
    print('precedence already', want)
if DRY: sys.exit()

# ---- ingest run (reused when the same items were loaded before)
ir = q("select ingest_id from kg.ingest_runs where script = $1 and notes like $2 order by ingest_id limit 1", [SCRIPT, '%items_sha:' + ihash + '%'])
new_run = not ir
if new_run:
    ir = q("insert into kg.ingest_runs (script, script_version, notes) values ($1, $2, $3) returning ingest_id",
           [SCRIPT, VERSION, 'ADA Standards of Care in Diabetes 2027, Section 9 (S209-S246), loaded 19 Dec 2026; items_sha:' + ihash])
ing = int(ir[0]['ingest_id'])

# ---- pathways row
pw = q("""insert into pathways (source_id, title, specialty, condition, document_type, version_or_date, url, pdf_url, r2_key, summary, full_text, diagnostic_steps, extra, content_hash, retrieved_at)
          values ($1, $2, 'Endocrinology', 'Diabetes mellitus (type 1 and type 2): glycemic treatment', 'guideline', '2027 (Diabetes Care 50 Suppl 1, January 2027)', $3,
                  'https://diabetesjournals.org/care/article-pdf/50/Supplement_1/S209/903319/dc27s009.pdf', $4, $5, $6, null, $7::jsonb, $8, now())
          on conflict (url) do update set title = excluded.title, summary = excluded.summary, full_text = excluded.full_text, extra = excluded.extra,
            r2_key = excluded.r2_key, content_hash = excluded.content_hash, retrieved_at = now()
          where pathways.content_hash is distinct from excluded.content_hash returning id""",
        [sid, title, URL, R2_KEY, summary, full_text, json.dumps(extra), ihash])
pid = int((pw or q('select id from pathways where url = $1', [URL]))[0]['id'])
print('pathway id', pid, 'source', sid, 'ingest', ing, '(new run)' if new_run else '(reused run)')

# ---- units
q("""insert into kg.units (uid, unit_type, source_id, pathway_id, r2_key, page_no, text, details, kind, attrs, content_hash, ingest_id, node_class)
     values ($1, 'pathway', $2, $3, $4, null, $5, $6, 'ada_standard', $7::jsonb, $8, $9, 'clinical')
     on conflict (uid) do update set text = excluded.text, details = excluded.details, attrs = excluded.attrs, content_hash = excluded.content_hash
     where kg.units.content_hash is distinct from excluded.content_hash""",
  ['ADA:%d:pathway' % pid, sid, pid, R2_KEY, title, summary, json.dumps({'document_type': 'guideline', 'specialty': 'Endocrinology', 'doi': doc['doi'], 'pages': doc['pages']}), md5(title + summary), ing])
recs = []
for it in items:
    a = it['attrs']; k = it['kind']
    section = a.get('section') or []
    attrs = dict(a); attrs.update(page=it['page'], pdf_page=it['pdf_page'], source_key=it['key'])
    recs.append({'uid': 'ADA:%d:%s' % (pid, it['key']), 'type': 'recommendation' if k == 'recommendation' else 'section', 'page_no': it['pdf_page'], 'text': it['text'],
                 'kind': KIND[k], 'attrs': attrs, 'hash': md5(json.dumps([it['text'], k, a, it['page']], sort_keys=True, ensure_ascii=False)),
                 'rec_id': a.get('rec_id'), 'grade': a.get('grade'), 'heading': section[-1] if section else None,
                 'node_class': 'administrative' if k in ('preface', 'table_caption') else 'clinical'})
for i in range(0, len(recs), 100):
    q("""insert into kg.units (uid, unit_type, source_id, pathway_id, r2_key, page_no, text, kind, attrs, content_hash, ingest_id, node_class, rec_id, recommendation_strength, evidence_level, section_heading)
         select r.uid, r.type, $2, $3, $4, r.page_no, r.text, r.kind, r.attrs, r.hash, $5, r.node_class, r.rec_id,
                case when r.rec_id is not null then 'not_stated' end, r.grade, r.heading
         from jsonb_to_recordset($1::jsonb) r(uid text, type text, page_no int, text text, kind text, attrs jsonb, hash text, node_class text, rec_id text, grade text, heading text)
         on conflict (uid) do update set text = excluded.text, kind = excluded.kind, attrs = excluded.attrs, content_hash = excluded.content_hash, page_no = excluded.page_no,
           rec_id = excluded.rec_id, evidence_level = excluded.evidence_level, section_heading = excluded.section_heading, node_class = excluded.node_class
         where kg.units.content_hash is distinct from excluded.content_hash""", [json.dumps(recs[i:i + 100]), sid, pid, R2_KEY, ing])
q("""insert into kg.unit_links (link_uid, from_unit, to_unit, link_type, ingest_id)
     select 'contains:' || c.uid, p.unit_id, c.unit_id, 'contains', $1
     from kg.units c join kg.units p on p.uid = 'ADA:' || c.pathway_id || ':pathway'
     where c.pathway_id = $2 and c.unit_type in ('recommendation', 'section') on conflict (link_uid) do nothing""", [ing, pid])
cnt = q("""select (select count(*) from kg.units where pathway_id = $1 and unit_type = 'recommendation') recs,
                  (select count(*) from kg.units where pathway_id = $1 and unit_type = 'section') sections,
                  (select count(*) from kg.units where pathway_id = $1 and unit_type = 'pathway') pathway_units,
                  (select count(*) from kg.unit_links l join kg.units u on u.unit_id = l.to_unit where u.pathway_id = $1) links""", [pid])[0]
kinds = {r['kind']: int(r['n']) for r in q("select kind, count(*) n from kg.units where pathway_id = $1 group by 1 order by 1", [pid])}
if new_run:
    q("update kg.ingest_runs set ended_at = now(), counts = $2::jsonb where ingest_id = $1", [ing, json.dumps({'pathway_id': pid, 'items_expected': len(items), **{k: int(v) for k, v in cnt.items()}, 'kinds': kinds})])
print('expected items', len(items), cnt, kinds)
