#!/usr/bin/env python3
"""ingest_prose_kg.py - idempotent loader for prose-v3 recommendation graphs into kg.units / kg.unit_links / kg.thresholds.

Reads <dir>/<pathway_id>.kg.json (output of extract_prose_steps.py) and upserts:
  * kg.units      ON CONFLICT (uid) DO UPDATE   (unit_type='recommendation', uid '<SRC>:<pid>:recommendation:prose-v3-...')
  * kg.unit_links ON CONFLICT (link_uid) DO UPDATE (link_uid 'L:<from_uid>><to_uid>:<link_type>')
  * kg.thresholds delete+insert restricted to this loader's own rows (prose units, mention_id IS NULL, run_id IS NULL)
Stale prose units of a reloaded pathway are set active=false (never deleted); stale prose links of a reloaded pathway are removed.
Touches no other rows. Requires kg-schema-v1.2 (additive columns on kg.units).
Usage: ingest_prose_kg.py [--dir full_out] [--batch 400] [--verify-only]
"""
import argparse, json, os, re, sys, glob, datetime
sys.path.insert(0, '/workspace/clinical-pathways')
from db import rows, q

VERSION = '1.0.0'
PROSE_UID = '%:recommendation:prose-%'
NODE_CLASSES = {'clinical', 'generic_structural', 'administrative', 'navigation', 'unknown'}
NUM = re.compile(r'^-?\d+(\.\d+)?$')

def num(v):
    if v is None: return None
    s = str(v).strip().replace(',', '')
    return s if NUM.match(s) else None

def load_files(d):
    out = []
    for f in sorted(glob.glob(os.path.join(d, '*.kg.json')), key=lambda x: int(os.path.basename(x).split('.')[0])):
        j = json.load(open(f)); out.append((int(os.path.basename(f).split('.')[0]), j))
    return out

def unit_row(u, ingest_id):
    e = u.get('extra') or {}
    nc = u.get('node_class') if u.get('node_class') in NODE_CLASSES else 'unknown'
    return {'uid': u['uid'], 'source_id': u['source_id'], 'pathway_id': u['pathway_id'], 'page_no': u.get('page_no'),
            'json_path': u.get('json_path'), 'text_span': u.get('text_span'), 'r2_key': u.get('r2_key'),
            'text': (u.get('text') or '')[:2000], 'details': u.get('details'), 'kind': u.get('kind'), 'node_class': nc,
            'attrs': e, 'content_hash': u.get('content_hash'), 'ingest_id': ingest_id,
            'recommendation_strength': e.get('strength'), 'strength_raw': e.get('strength_raw'),
            'evidence_level': (str(e['evidence']) if e.get('evidence') is not None else None),
            'section_heading': e.get('section_heading'), 'rec_id': e.get('rec_id')}

UNIT_SQL = """
insert into kg.units (uid, unit_type, source_id, pathway_id, page_no, json_path, text_span, r2_key, text, details, kind, node_class,
                      attrs, content_hash, ingest_id, active, recommendation_strength, strength_raw, evidence_level, section_heading, rec_id)
select r.uid, 'recommendation', r.source_id, r.pathway_id, r.page_no, r.json_path, r.text_span::int4range, r.r2_key, r.text, r.details, r.kind,
       r.node_class, r.attrs, r.content_hash, r.ingest_id, true, r.recommendation_strength, r.strength_raw, r.evidence_level, r.section_heading, r.rec_id
from jsonb_to_recordset($1::jsonb) as r(uid text, source_id int, pathway_id int, page_no int, json_path text, text_span text, r2_key text,
       text text, details text, kind text, node_class text, attrs jsonb, content_hash text, ingest_id int,
       recommendation_strength text, strength_raw text, evidence_level text, section_heading text, rec_id text)
on conflict (uid) do update set source_id=excluded.source_id, pathway_id=excluded.pathway_id, page_no=excluded.page_no,
       json_path=excluded.json_path, text_span=excluded.text_span, r2_key=excluded.r2_key, text=excluded.text, details=excluded.details,
       kind=excluded.kind, node_class=excluded.node_class, attrs=excluded.attrs, content_hash=excluded.content_hash,
       ingest_id=excluded.ingest_id, active=true, recommendation_strength=excluded.recommendation_strength,
       strength_raw=excluded.strength_raw, evidence_level=excluded.evidence_level, section_heading=excluded.section_heading, rec_id=excluded.rec_id
where kg.units.unit_type='recommendation' and kg.units.uid like '""" + PROSE_UID + """'
"""
LINK_SQL = """
insert into kg.unit_links (link_uid, from_unit, to_unit, link_type, condition_text, extra, ingest_id)
select r.link_uid, fu.unit_id, tu.unit_id, r.link_type, r.condition_text, r.extra, r.ingest_id
from jsonb_to_recordset($1::jsonb) as r(link_uid text, from_uid text, to_uid text, link_type text, condition_text text, extra jsonb, ingest_id int)
join kg.units fu on fu.uid=r.from_uid join kg.units tu on tu.uid=r.to_uid
on conflict (link_uid) do update set from_unit=excluded.from_unit, to_unit=excluded.to_unit, link_type=excluded.link_type,
       condition_text=excluded.condition_text, extra=excluded.extra, ingest_id=excluded.ingest_id
"""
THR_SQL = """
with del as (
  delete from kg.thresholds t using kg.units u
  where t.unit_id=u.unit_id and u.pathway_id = any($2::int[]) and u.unit_type='recommendation' and u.uid like '""" + PROSE_UID + """'
    and t.mention_id is null and t.run_id is null returning t.threshold_id)
insert into kg.thresholds (unit_id, raw_text, operator, value_low, value_high, unit, stage_text)
select u.unit_id, r.raw_text, r.operator, r.value_low, r.value_high, r.unit, r.stage_text
from jsonb_to_recordset($1::jsonb) as r(unit_uid text, raw_text text, operator text, value_low numeric, value_high numeric, unit text, stage_text text)
join kg.units u on u.uid=r.unit_uid
"""

def chunks(xs, n):
    for i in range(0, len(xs), n): yield xs[i:i + n]

def verify(pids, expected):
    by = rows("""select u.source_id, count(*) filter (where u.active) units_active, count(*) units_all
                 from kg.units u where u.unit_type='recommendation' and u.uid like '""" + PROSE_UID + """' and u.pathway_id = any($1::int[])
                 group by 1 order by 1""", [pids])
    lk = rows("""select fu.source_id, count(*) n from kg.unit_links l join kg.units fu on fu.unit_id=l.from_unit
                 where fu.uid like '""" + PROSE_UID + """' and fu.pathway_id = any($1::int[]) group by 1 order by 1""", [pids])
    th = rows("""select u.source_id, count(*) n from kg.thresholds t join kg.units u on u.unit_id=t.unit_id
                 where u.uid like '""" + PROSE_UID + """' and u.pathway_id = any($1::int[]) and t.mention_id is null and t.run_id is null group by 1 order by 1""", [pids])
    orph = rows("""select count(*) n from kg.unit_links l left join kg.units a on a.unit_id=l.from_unit left join kg.units b on b.unit_id=l.to_unit
                   where a.unit_id is null or b.unit_id is null""")[0]['n']
    cross = rows("""select count(*) n from kg.unit_links l join kg.units a on a.unit_id=l.from_unit join kg.units b on b.unit_id=l.to_unit
                    where a.uid like '""" + PROSE_UID + """' and (b.pathway_id is distinct from a.pathway_id or not b.active)""")[0]['n']
    db = {}
    for r in by: db.setdefault(int(r['source_id']), {})['units'] = int(r['units_active'])
    for r in lk: db.setdefault(int(r['source_id']), {})['links'] = int(r['n'])
    for r in th: db.setdefault(int(r['source_id']), {})['thresholds'] = int(r['n'])
    ok = True; table = []
    for s in sorted(set(db) | set(expected)):
        e = expected.get(s, {}); g = db.get(s, {})
        row = {'source_id': s}
        for k in ('units', 'links', 'thresholds'):
            row[k + '_expected'] = e.get(k, 0); row[k + '_db'] = g.get(k, 0); ok &= e.get(k, 0) == g.get(k, 0)
        table.append(row)
    return {'by_source': table, 'orphan_links_all_kg': int(orph), 'prose_links_to_other_pathway_or_inactive': int(cross),
            'exact_match': bool(ok and int(orph) == 0)}

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--dir', default='full_out'); ap.add_argument('--batch', type=int, default=400)
    ap.add_argument('--verify-only', action='store_true'); ap.add_argument('--out', default=None)
    a = ap.parse_args()
    files = load_files(a.dir); pids = [p for p, _ in files]
    expected = {}
    for pid, j in files:
        k = j['kg']; s = int(j['pathway']['source_id']) if 'source_id' in j['pathway'] else int(k['units'][0]['source_id']) if k['units'] else None
        if s is None: continue
        e = expected.setdefault(s, {'units': 0, 'links': 0, 'thresholds': 0})
        uids = {u['uid'] for u in k['units']}
        e['units'] += len(uids)
        e['links'] += len({'L:%s>%s:%s' % (l['from_unit'], l['to_unit'], l.get('link_type') or 'flow') for l in k['unit_links'] if l['from_unit'] in uids and l['to_unit'] in uids})
        e['thresholds'] += sum(1 for t in k['thresholds'] if t['unit_uid'] in uids)
    if a.verify_only:
        print(json.dumps(verify(pids, expected), indent=1)); return
    t0 = datetime.datetime.now()
    ing = rows("insert into kg.ingest_runs (started_at, script, script_version, notes) values (now(), 'prose-steps/ingest_prose_kg.py', $1, $2) returning ingest_id",
               [VERSION, 'prose-v3 recommendation units from %s (%d guidelines)' % (os.path.abspath(a.dir), len(files))])[0]['ingest_id']
    ing = int(ing)
    tot = {'units': 0, 'links': 0, 'thresholds': 0, 'deactivated_units': 0, 'removed_stale_links': 0}
    for grp in chunks(files, 25):
        gp = [p for p, _ in grp]
        U, L, T = [], [], []
        for pid, j in grp:
            k = j['kg']; uids = {u['uid'] for u in k['units']}
            U += [unit_row(u, ing) for u in k['units']]
            seen = set()
            for l in k['unit_links']:
                if l['from_unit'] not in uids or l['to_unit'] not in uids: continue
                lu = 'L:%s>%s:%s' % (l['from_unit'], l['to_unit'], l.get('link_type') or 'flow')
                if lu in seen: continue
                seen.add(lu)
                L.append({'link_uid': lu, 'from_uid': l['from_unit'], 'to_uid': l['to_unit'], 'link_type': l.get('link_type') or 'flow',
                          'condition_text': l.get('condition_text'), 'extra': l.get('extra') or {}, 'ingest_id': ing})
            for t in k['thresholds']:
                if t['unit_uid'] not in uids: continue
                T.append({'unit_uid': t['unit_uid'], 'raw_text': t.get('raw_text'), 'operator': t.get('operator'), 'value_low': num(t.get('value_low')),
                          'value_high': num(t.get('value_high')), 'unit': t.get('unit'), 'stage_text': t.get('stage_text')})
        for b in chunks(U, a.batch): q(UNIT_SQL, [json.dumps(b)]); tot['units'] += len(b)
        r = rows("""update kg.units set active=false where unit_type='recommendation' and uid like '""" + PROSE_UID + """'
                    and pathway_id = any($1::int[]) and ingest_id <> $2 and active returning unit_id""", [gp, ing]); tot['deactivated_units'] += len(r)
        for b in chunks(L, a.batch): q(LINK_SQL, [json.dumps(b)]); tot['links'] += len(b)
        r = rows("""delete from kg.unit_links l using kg.units u where l.from_unit=u.unit_id and u.uid like '""" + PROSE_UID + """'
                    and u.pathway_id = any($1::int[]) and l.ingest_id <> $2 returning l.link_id""", [gp, ing]); tot['removed_stale_links'] += len(r)
        q(THR_SQL, [json.dumps(T), gp]); tot['thresholds'] += len(T)
        print('loaded', gp[0], '..', gp[-1], tot, flush=True)
    v = verify(pids, expected)
    rows("update kg.ingest_runs set ended_at=now(), counts=$2 where ingest_id=$1", [ing, json.dumps({'guidelines': len(files), **tot, 'verify': v})])
    res = {'ingest_id': ing, 'guidelines': len(files), 'sent': tot, 'verify': v, 'secs': (datetime.datetime.now() - t0).total_seconds()}
    json.dump(res, open(a.out or os.path.join(a.dir, '_load_result.json'), 'w'), indent=1)
    print(json.dumps(res, indent=1))

if __name__ == '__main__':
    main()
