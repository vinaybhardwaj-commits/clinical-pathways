"""Build terminology.db v2 from the official SNOMED CT International RF2 Snapshot (2025-12-01)
and the official LOINC v2.83 release (2026-08-19), carrying RxNorm, ICD-10-CM, abbreviations and
curated aliases forward verbatim from the previous index.

Inputs:
  raw/snomed_rf2_20251201/{concept,description,language,relationship,textdef}.txt.gz
  raw/loinc_2.83/Loinc_2.83.zip   (or /home/box/Downloads/Loinc_2.83.zip)
  --carry-from <db>               previous terminology.db (RxNorm, ICD-10-CM, abbreviations, aliases,
                                  and SNOMED codes that v1 had but that are inactive in this RF2 release)
Output: terminology_v2.db (default). The live terminology.db is never written by this script.

Schema: all v1 tables/columns/indexes are unchanged (concepts, terms, relations, abbreviations, aliases,
meta, terms_fts). Added tables: snomed_definitions, snomed_isa, snomed_relationships, loinc_details,
loinc_panels, loinc_radiology_playbook, loinc_map_to.

Run: python3 ontology/build_terminology_index_v2.py [--out ontology/terminology_v2.db] [--carry-from ontology/terminology.db]
"""
import argparse, csv, gzip, io, json, os, re, sqlite3, sys, time, zipfile
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from termnorm import norm, compact, strip_tag

RF2 = os.path.join(HERE, 'raw', 'snomed_rf2_20251201')
LOINC_ZIPS = [os.path.join(HERE, 'raw', 'loinc_2.83', 'Loinc_2.83.zip'), '/home/box/Downloads/Loinc_2.83.zip']

FSN, SYN = '900000000000003001', '900000000000013009'
US, GB, PREFERRED = '900000000000509007', '900000000000508004', '900000000000548007'
ISA = '116680003'
ATTRS = {'363698007': 'Finding site', '116676008': 'Associated morphology', '405813007': 'Procedure site - Direct',
         '127489000': 'Has active ingredient', '260686004': 'Method', '363714003': 'Interprets',
         '370135005': 'Pathological process', '272741003': 'Laterality', '246454002': 'Occurrence',
         '363713009': 'Has interpretation', '42752001': 'Due to', '246075003': 'Causative agent',
         '411116001': 'Has dose form', '405814001': 'Procedure site - Indirect', '363699004': 'Direct device',
         '263502005': 'Clinical course'}
RELATED_MAX_CODES = 50   # LOINC RELATEDNAMES2 tokens attached to more codes than this are axis words (Random, Serum, ...)

V1_DDL = """
create table concepts (cid integer primary key, system text not null, code text not null, pt text not null, fsn text,
  tag text, tty text, active integer not null default 1, unique(system, code));
create table terms (cid integer not null, term text not null, norm text not null, compact text not null, kind text not null);
create table relations (src integer not null, dst integer not null, rel text not null);
create table abbreviations (abbr_norm text primary key, abbr text, expansion text, origin text, n integer, ambiguous integer, alternates text);
create table meta (k text primary key, v text);
create table aliases (norm text not null, compact text not null, cid integer not null, exactness text not null, alias text, note text);
"""
V2_DDL = """
create table snomed_definitions (code text not null, definition text not null);
create table snomed_isa (child_code text not null, parent_code text not null, primary key (child_code, parent_code)) without rowid;
create table snomed_relationships (source_code text not null, type_id text not null, destination_code text not null,
  relationship_group integer not null, primary key (source_code, type_id, destination_code, relationship_group)) without rowid;
create table loinc_details (loinc text primary key, status text, long_common_name text, shortname text, display_name text,
  consumer_name text, component text, property text, time_aspct text, system text, scale_typ text, method_typ text,
  class text, classtype text, relatednames2 text, common_test_rank integer, common_order_rank integer,
  order_obs text, panel_type text, version_last_changed text);
create table loinc_panels (parent_loinc text, parent_name text, loinc text, loinc_name text, sequence text,
  parent_id text, id text, observation_required text, entry_type text);
create table loinc_radiology_playbook (loinc text, long_common_name text, part_number text, part_type_name text,
  part_name text, part_sequence_order text, rid text, preferred_name text, rpid text, long_name text);
create table loinc_map_to (loinc text not null, map_to text not null, comment text);
"""

def rf2(name):
    with gzip.open(os.path.join(RF2, name), 'rt', encoding='utf-8', newline='') as f:
        header = f.readline().rstrip('\r\n').split('\t')
        for line in f:
            yield dict(zip(header, line.rstrip('\r\n').split('\t')))

def loinc_zip():
    for p in LOINC_ZIPS:
        if os.path.exists(p):
            return zipfile.ZipFile(p), p
    raise SystemExit('Loinc_2.83.zip not found')

def lcsv(z, name):
    return csv.DictReader(io.TextIOWrapper(z.open(name), encoding='utf-8-sig', newline=''))

def to_int(s):
    try:
        return int(s)
    except (TypeError, ValueError):
        return None

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=os.path.join(HERE, 'terminology_v2.db'))
    ap.add_argument('--carry-from', default=os.path.join(HERE, 'terminology.db'))
    a = ap.parse_args()
    t0 = time.time()
    tmp = a.out + '.building'
    if os.path.exists(tmp):
        os.remove(tmp)          # only our own partial build artefact
    con = sqlite3.connect(tmp); cur = con.cursor()
    cur.executescript('pragma journal_mode=off; pragma synchronous=off; pragma temp_store=memory; pragma cache_size=-400000;' + V1_DDL + V2_DDL)
    old = sqlite3.connect('file:%s?mode=ro' % os.path.abspath(a.carry_from), uri=True)
    stats = {}
    cid = [0]; ids = {}

    def add_concept(system, code, pt, fsn=None, tag=None, tty=None, active=1):
        cid[0] += 1; ids[(system, code)] = cid[0]
        cur.execute('insert into concepts values (?,?,?,?,?,?,?,?)', (cid[0], system, code, pt, fsn, tag, tty, active))
        return cid[0]

    seen_terms = set()
    def add_term(c, term, kind):
        """Dedupe on the literal term (case-insensitive), so US and GB spellings that share a norm key are both kept."""
        if not term:
            return 0
        term = term.strip()
        n = norm(term)
        key = (c, term.lower())
        if not n or key in seen_terms:
            return 0
        seen_terms.add(key)
        cur.execute('insert into terms values (?,?,?,?,?)', (c, term, n, compact(term), kind))
        return 1

    # ------------------------------------------------------------------ SNOMED CT RF2
    active_concepts, inactive_concepts = set(), set()
    for r in rf2('concept.txt.gz'):
        (active_concepts if r['active'] == '1' else inactive_concepts).add(r['id'])
    v1_snomed = {r[0] for r in old.execute("select code from concepts where system = 'SNOMED'")}
    retained_inactive = inactive_concepts & v1_snomed
    keep = active_concepts | retained_inactive

    # language refset: description id -> (us acceptability, gb acceptability); 'P' preferred, 'A' acceptable
    lang = {}
    for r in rf2('language.txt.gz'):
        if r['active'] != '1' or r['refsetId'] not in (US, GB):
            continue
        u, g = lang.get(r['referencedComponentId'], (None, None))
        acc = 'P' if r['acceptabilityId'] == PREFERRED else 'A'
        if r['refsetId'] == US:
            u = acc
        else:
            g = acc
        lang[r['referencedComponentId']] = (u, g)

    fsn = {}; syns = {}
    for r in rf2('description.txt.gz'):
        c = r['conceptId']
        if c not in keep or r['languageCode'] != 'en':
            continue
        if r['active'] != '1' and c not in retained_inactive:
            continue
        if r['typeId'] == FSN:
            # prefer an active FSN
            if c not in fsn or r['active'] == '1':
                fsn[c] = r['term']
        elif r['typeId'] == SYN:
            u, g = lang.get(r['id'], (None, None))
            syns.setdefault(c, []).append((r['term'], u, g, r['active']))

    n_terms_sn = 0; n_sn = 0
    for code in sorted(keep, key=int):
        f = fsn.get(code)
        base, tag = strip_tag(f or '')
        ss = syns.get(code, [])
        us_pref = next((t for t, u, g, ac in ss if u == 'P' and ac == '1'), None)
        gb_pref = next((t for t, u, g, ac in ss if g == 'P' and ac == '1'), None)
        pt = us_pref or gb_pref or base or code
        c = add_concept('SNOMED', code, pt, f, tag, None, 1 if code in active_concepts else 0)
        n_sn += 1
        n_terms_sn += add_term(c, pt, 'preferred')
        if us_pref and gb_pref and gb_pref != us_pref:
            n_terms_sn += add_term(c, gb_pref, 'preferred_gb')
        n_terms_sn += add_term(c, base, 'fsn')
        for t, u, g, ac in ss:
            n_terms_sn += add_term(c, t, 'synonym')
    stats['SNOMED'] = n_sn
    stats['SNOMED_active'] = len(active_concepts)
    stats['SNOMED_inactive_retained_from_v1'] = len(retained_inactive)

    defs = [(r['conceptId'], r['term']) for r in rf2('textdef.txt.gz') if r['active'] == '1' and r['conceptId'] in active_concepts]
    cur.executemany('insert into snomed_definitions values (?,?)', defs)
    stats['snomed_definitions'] = len(defs)

    isa = set(); attrs = set()
    for r in rf2('relationship.txt.gz'):
        if r['active'] != '1':
            continue
        s, d, t = r['sourceId'], r['destinationId'], r['typeId']
        if s not in active_concepts or d not in active_concepts:
            continue
        if t == ISA:
            isa.add((s, d))
        elif t in ATTRS:
            attrs.add((s, t, d, int(r['relationshipGroup'] or 0)))
    cur.executemany('insert or ignore into snomed_isa values (?,?)', sorted(isa))
    cur.executemany('insert or ignore into snomed_relationships values (?,?,?,?)', sorted(attrs))
    cur.executemany('insert into relations values (?,?,?)',
                    [(ids[('SNOMED', s)], ids[('SNOMED', d)], 'is_a') for s, d in sorted(isa)])
    stats['snomed_isa'] = len(isa)
    stats['snomed_relationships'] = len(attrs)
    print('snomed done', round(time.time() - t0), 's', flush=True)

    # ------------------------------------------------------------------ RxNorm (verbatim from previous index)
    rx_map = {}
    for ocid, system, code, pt, f, tag, tty, act in old.execute("select * from concepts where system = 'RXNORM' order by cid"):
        rx_map[ocid] = add_concept(system, code, pt, f, tag, tty, act)
    n = 0
    for ocid, term, kind in old.execute("select t.cid, t.term, t.kind from terms t join concepts c using(cid) where c.system = 'RXNORM' order by t.rowid"):
        cur.execute('insert into terms values (?,?,?,?,?)', (rx_map[ocid], term, norm(term), compact(term), kind)); n += 1
    stats['RXNORM'] = len(rx_map); stats['RXNORM_terms'] = n
    for s, d, rel in old.execute("select r.src, r.dst, r.rel from relations r join concepts c on c.cid = r.src where c.system = 'RXNORM'"):
        if s in rx_map and d in rx_map:
            cur.execute('insert into relations values (?,?,?)', (rx_map[s], rx_map[d], rel))

    # ------------------------------------------------------------------ LOINC v2.83
    z, zpath = loinc_zip()
    consumer = {r['LoincNumber']: r['ConsumerName'].strip() for r in lcsv(z, 'AccessoryFiles/ConsumerName/ConsumerName.csv')}
    abbr_keys = {r[0] for r in old.execute('select abbr_norm from abbreviations')}
    abbr_compact = {compact(k) for k in abbr_keys}
    lrows = list(lcsv(z, 'LoincTable/Loinc.csv'))
    rel_cnt = {}
    for r in lrows:
        for t in {x.strip() for x in r['RELATEDNAMES2'].split(';') if x.strip()}:
            rel_cnt[t.lower()] = rel_cnt.get(t.lower(), 0) + 1
    n_rel_terms = 0; n_loinc = 0; status_cnt = {}
    details = []
    for r in lrows:
        code = r['LOINC_NUM']
        if ('LOINC', code) in ids:
            continue
        lcn = r['LONG_COMMON_NAME'].strip()
        # v1 kept every LOINC row active = 1; STATUS is preserved in loinc_details so behaviour is unchanged.
        c = add_concept('LOINC', code, lcn or r['SHORTNAME'] or code, None, None, None, 1)
        n_loinc += 1
        status_cnt[r['STATUS']] = status_cnt.get(r['STATUS'], 0) + 1
        add_term(c, lcn, 'preferred'); add_term(c, r['SHORTNAME'], 'short')
        add_term(c, r['DisplayName'], 'display')
        add_term(c, consumer.get(code) or r['CONSUMER_NAME'], 'consumer')
        add_term(c, r['COMPONENT'], 'component')
        for t in dict.fromkeys(x.strip() for x in r['RELATEDNAMES2'].split(';') if x.strip()):
            nt = norm(t)
            # Skip short tokens (<= 4 chars, incl. plural-stem collisions like CBCS -> cbc) and tokens that are known abbreviations (CBC, MAP, ...): as exact keys they
            # would shadow the abbreviation expansion (e.g. LOINC lists 'CBC' on 'Short blood count panel').
            if rel_cnt.get(t.lower(), 0) <= RELATED_MAX_CODES and len(nt.replace(' ', '')) > 4 and nt not in abbr_keys and compact(t) not in abbr_compact:
                n_rel_terms += add_term(c, t, 'related')
        details.append((code, r['STATUS'], lcn, r['SHORTNAME'], r['DisplayName'], consumer.get(code) or r['CONSUMER_NAME'],
                        r['COMPONENT'], r['PROPERTY'], r['TIME_ASPCT'], r['SYSTEM'], r['SCALE_TYP'], r['METHOD_TYP'],
                        r['CLASS'], r['CLASSTYPE'], r['RELATEDNAMES2'], to_int(r['COMMON_TEST_RANK']), to_int(r['COMMON_ORDER_RANK']),
                        r['ORDER_OBS'], r['PanelType'], r['VersionLastChanged']))
    cur.executemany('insert into loinc_details values (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)', details)
    stats['LOINC'] = n_loinc; stats['LOINC_status'] = status_cnt; stats['LOINC_related_terms_added'] = n_rel_terms

    panels = [(r['ParentLoinc'], r['ParentName'], r['Loinc'], r['LoincName'], r['SEQUENCE'], r['ParentId'], r['ID'],
               r['ObservationRequiredInPanel'], r['EntryType']) for r in lcsv(z, 'AccessoryFiles/PanelsAndForms/PanelsAndForms.csv')]
    cur.executemany('insert into loinc_panels values (?,?,?,?,?,?,?,?,?)', panels)
    stats['loinc_panels_rows'] = len(panels)
    stats['loinc_panels_distinct'] = len({p[0] for p in panels})
    rad = [(r['LoincNumber'], r['LongCommonName'], r['PartNumber'], r['PartTypeName'], r['PartName'], r['PartSequenceOrder'],
            r['RID'], r['PreferredName'], r['RPID'], r['LongName']) for r in lcsv(z, 'AccessoryFiles/LoincRsnaRadiologyPlaybook/LoincRsnaRadiologyPlaybook.csv')]
    cur.executemany('insert into loinc_radiology_playbook values (?,?,?,?,?,?,?,?,?,?)', rad)
    stats['loinc_radiology_playbook_rows'] = len(rad)
    stats['loinc_radiology_playbook_codes'] = len({x[0] for x in rad})
    mt = [(r['LOINC'], r['MAP_TO'], r['COMMENT']) for r in lcsv(z, 'LoincTable/MapTo.csv')]
    cur.executemany('insert into loinc_map_to values (?,?,?)', mt)
    stats['loinc_map_to'] = len(mt)
    print('loinc done', round(time.time() - t0), 's', flush=True)

    # ------------------------------------------------------------------ ICD-10-CM (verbatim from previous index)
    icd_map = {}
    for ocid, system, code, pt, f, tag, tty, act in old.execute("select * from concepts where system = 'ICD10CM' order by cid"):
        icd_map[ocid] = add_concept(system, code, pt, f, tag, tty, act)
    n = 0
    for ocid, term, kind in old.execute("select t.cid, t.term, t.kind from terms t join concepts c using(cid) where c.system = 'ICD10CM' order by t.rowid"):
        cur.execute('insert into terms values (?,?,?,?,?)', (icd_map[ocid], term, norm(term), compact(term), kind)); n += 1
    stats['ICD10CM'] = len(icd_map); stats['ICD10CM_terms'] = n
    for s, d, rel in old.execute("select r.src, r.dst, r.rel from relations r join concepts c on c.cid = r.src where c.system = 'ICD10CM'"):
        if s in icd_map and d in icd_map:
            cur.execute('insert into relations values (?,?,?)', (icd_map[s], icd_map[d], rel))

    # ------------------------------------------------------------------ abbreviations + curated aliases (verbatim, cid remapped by system+code)
    ab = old.execute('select * from abbreviations').fetchall()
    cur.executemany('insert into abbreviations values (?,?,?,?,?,?,?)', ab)
    stats['abbreviations'] = len(ab)
    al = old.execute('select a.norm, a.compact, c.system, c.code, a.exactness, a.alias, a.note from aliases a join concepts c using(cid)').fetchall()
    missing = []
    for nrm, cmp_, system, code, ex, alias, note in al:
        c = ids.get((system, code))
        if c is None:
            missing.append((system, code, alias)); continue
        cur.execute('insert into aliases values (?,?,?,?,?,?)', (nrm, cmp_, c, ex, alias, note))
    stats['aliases'] = len(al) - len(missing); stats['aliases_missing'] = missing

    cur.executescript("""
      create index aliases_norm on aliases(norm); create index aliases_compact on aliases(compact);
      create index terms_norm on terms(norm); create index terms_compact on terms(compact); create index terms_cid on terms(cid);
      create index rel_src on relations(src, rel); create index rel_dst on relations(dst, rel);
      create index concepts_system on concepts(system, active);
      create index snomed_isa_parent on snomed_isa(parent_code);
      create index snomed_rel_type on snomed_relationships(type_id, source_code);
      create index snomed_rel_dst on snomed_relationships(destination_code, type_id);
      create index snomed_def_code on snomed_definitions(code);
      create index loinc_panels_parent on loinc_panels(parent_loinc);
      create index loinc_panels_child on loinc_panels(loinc);
      create index loinc_rad_loinc on loinc_radiology_playbook(loinc);
      create index loinc_rad_rpid on loinc_radiology_playbook(rpid);
      create index loinc_map_to_loinc on loinc_map_to(loinc);
      create virtual table terms_fts using fts5(norm, content='terms', content_rowid='rowid', tokenize='unicode61');
      insert into terms_fts(rowid, norm) select rowid, norm from terms;
      insert into terms_fts(terms_fts) values('optimize');
    """)
    for s in ('SNOMED', 'RXNORM', 'LOINC', 'ICD10CM'):
        stats[s + '_terms'] = cur.execute('select count(*) from terms t join concepts c using(cid) where c.system = ?', (s,)).fetchone()[0]
    stats['terms'] = cur.execute('select count(*) from terms').fetchone()[0]
    stats['relations'] = cur.execute('select count(*) from relations').fetchone()[0]
    stats['index_version'] = 'v2'
    stats['snomed_release'] = 'SNOMED CT International RF2 Snapshot 2025-12-01'
    stats['loinc_release'] = 'LOINC 2.83 (2026-08-19)'
    stats['rxnorm_source'] = 'carried forward from v1 index (RxNav)'
    stats['icd10cm_source'] = 'carried forward from v1 index (ICD-10-CM FY2027)'
    stats['built_at'] = time.strftime('%Y-%m-%d %H:%M %Z')
    cur.executemany('insert into meta values (?,?)', [(k, json.dumps(v) if isinstance(v, (dict, list)) else str(v)) for k, v in stats.items()])
    con.commit(); cur.execute('analyze'); con.commit(); cur.execute('vacuum'); con.close()
    os.replace(tmp, a.out)
    stats['size_mb'] = round(os.path.getsize(a.out) / 1e6, 1); stats['seconds'] = round(time.time() - t0)
    print(json.dumps(stats, indent=1))
    json.dump(stats, open(a.out + '.stats.json', 'w'), indent=1)

if __name__ == '__main__':
    main()
