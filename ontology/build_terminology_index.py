"""Build the local terminology index ontology/terminology.db (SQLite + FTS5).

Inputs (ontology/terminology_src/):
  snomed_pages/*.jsonl   SNOMED CT International via EBI OLS4 v2 (FSN, preferred term, synonyms, parents)
  rxnorm_allconcepts.json + rxnorm_bn_in.json   RxNorm IN/PIN/MIN/BN via RxNav, brand -> ingredient links
  loinc_items.jsonl      LOINC via NLM Clinical Tables (long common name, short name, component, consumer name)
  icd10cm_2027/*/icd10cm-order-2027.txt   ICD-10-CM FY2027 (CDC NCHS), all codes incl. categories
  ../abbreviations_v1.json   corpus + curated abbreviation dictionary
Run: python3 ontology/build_terminology_index.py
"""
import glob, json, os, sqlite3, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from termnorm import norm, compact, strip_tag
SRC = os.path.join(HERE, 'terminology_src')
DB = os.path.join(HERE, 'terminology.db')

DDL = """
create table concepts (cid integer primary key, system text not null, code text not null, pt text not null, fsn text,
  tag text, tty text, active integer not null default 1, unique(system, code));
create table terms (cid integer not null, term text not null, norm text not null, compact text not null, kind text not null);
create table relations (src integer not null, dst integer not null, rel text not null);
create table abbreviations (abbr_norm text primary key, abbr text, expansion text, origin text, n integer, ambiguous integer, alternates text);
create table meta (k text primary key, v text);
create table aliases (norm text not null, compact text not null, cid integer not null, exactness text not null, alias text, note text);
"""

def main():
    t0 = time.time()
    tmp = DB + '.building'
    if os.path.exists(tmp):
        os.remove(tmp)
    con = sqlite3.connect(tmp); cur = con.cursor()
    cur.executescript('pragma journal_mode=off; pragma synchronous=off;' + DDL)
    cid = [0]; ids = {}
    def add_concept(system, code, pt, fsn=None, tag=None, tty=None, active=1):
        cid[0] += 1; ids[(system, code)] = cid[0]
        cur.execute('insert into concepts values (?,?,?,?,?,?,?,?)', (cid[0], system, code, pt, fsn, tag, tty, active))
        return cid[0]
    seen_terms = set()
    def add_term(c, term, kind):
        if not term:
            return
        n = norm(term)
        if not n or (c, n) in seen_terms:
            return
        seen_terms.add((c, n))
        cur.execute('insert into terms values (?,?,?,?,?)', (c, term, n, compact(term), kind))
    stats = {}
    # SNOMED CT
    parents = []; n = 0
    for fn in sorted(glob.glob(os.path.join(SRC, 'snomed_pages', '*.jsonl'))):
        for line in open(fn):
            r = json.loads(line)
            if not r.get('c') or ('SNOMED', r['c']) in ids:
                continue
            base, tag = strip_tag(r.get('f') or '')
            c = add_concept('SNOMED', r['c'], r.get('p') or base, r.get('f'), tag, None, 0 if r.get('o') else 1)
            add_term(c, r.get('p'), 'preferred'); add_term(c, base, 'fsn')
            for s in r.get('s') or []:
                add_term(c, s, 'synonym')
            parents += [(r['c'], p) for p in r.get('pa') or []]
            n += 1
    for a, b in parents:
        if ('SNOMED', b) in ids:
            cur.execute('insert into relations values (?,?,?)', (ids[('SNOMED', a)], ids[('SNOMED', b)], 'is_a'))
    stats['SNOMED'] = n
    # RxNorm
    m = json.load(open(os.path.join(SRC, 'rxnorm_allconcepts.json')))['minConceptGroup']['minConcept']
    for r in m:
        if ('RXNORM', r['rxcui']) in ids:
            continue
        c = add_concept('RXNORM', r['rxcui'], r['name'], None, {'IN': 'ingredient', 'PIN': 'precise ingredient', 'MIN': 'multiple ingredients', 'BN': 'brand name'}[r['tty']], r['tty'])
        add_term(c, r['name'], 'brand' if r['tty'] == 'BN' else 'preferred')
    bnp = os.path.join(SRC, 'rxnorm_bn_in.json')
    if os.path.exists(bnp):
        for bn, ins in json.load(open(bnp)).items():
            for i in ins or []:
                if ('RXNORM', bn) in ids and ('RXNORM', i) in ids:
                    cur.execute('insert into relations values (?,?,?)', (ids[('RXNORM', bn)], ids[('RXNORM', i)], 'has_ingredient'))
    stats['RXNORM'] = len(m)
    # LOINC
    n = 0
    for line in open(os.path.join(SRC, 'loinc_items.jsonl')):
        r = json.loads(line)
        if ('LOINC', r['code']) in ids:
            continue
        c = add_concept('LOINC', r['code'], r.get('LONG_COMMON_NAME') or r.get('SHORTNAME') or r['code'], None, r.get('CLASS'),
                        None, 0 if (r.get('STATUS') or 'ACTIVE') not in ('ACTIVE', 'TRIAL') else 1)
        add_term(c, r.get('LONG_COMMON_NAME'), 'preferred'); add_term(c, r.get('SHORTNAME'), 'short')
        add_term(c, r.get('CONSUMER_NAME'), 'consumer')
        comp = r.get('COMPONENT')
        if comp:
            add_term(c, comp, 'component')
        n += 1
    stats['LOINC'] = n
    # ICD-10-CM
    n = 0
    for fn in glob.glob(os.path.join(SRC, 'icd10cm_2027', '*', 'icd10cm-order-2027.txt')):
        for line in open(fn, encoding='latin-1'):
            code = line[6:13].strip(); bill = line[14:15]; long_ = line[77:].strip()
            if not code:
                continue
            dotted = code if len(code) <= 3 else code[:3] + '.' + code[3:]
            c = add_concept('ICD10CM', dotted, long_, None, 'billable' if bill == '1' else 'category')
            add_term(c, long_, 'preferred'); add_term(c, line[16:76].strip(), 'short')
            n += 1
    stats['ICD10CM'] = n
    # Abbreviations
    ab = json.load(open(os.path.join(HERE, 'abbreviations_v1.json')))['entries']
    for k, v in ab.items():
        cur.execute('insert into abbreviations values (?,?,?,?,?,?,?)', (k, v['abbr'], v['expansion'], v['origin'], v['n_occurrences'],
                    int(v['ambiguous']), json.dumps(v['alternates'])))
    al = json.load(open(os.path.join(HERE, 'curated_aliases_v1.json')))['aliases']
    for a in al:
        c = ids.get((a['system'], a['code']))
        if c is None:
            raise SystemExit('alias concept missing: %s %s' % (a['system'], a['code']))
        cur.execute('insert into aliases values (?,?,?,?,?,?)', (norm(a['alias']), compact(a['alias']), c, a['exactness'], a['alias'], a['note']))
    stats['aliases'] = len(al)
    cur.executescript("""
      create index aliases_norm on aliases(norm); create index aliases_compact on aliases(compact);
      create index terms_norm on terms(norm); create index terms_compact on terms(compact); create index terms_cid on terms(cid);
      create index rel_src on relations(src, rel); create index rel_dst on relations(dst, rel);
      create virtual table terms_fts using fts5(norm, content='terms', content_rowid='rowid', tokenize='unicode61');
      insert into terms_fts(rowid, norm) select rowid, norm from terms;
      insert into terms_fts(terms_fts) values('optimize');
    """)
    stats['terms'] = cur.execute('select count(*) from terms').fetchone()[0]
    stats['relations'] = cur.execute('select count(*) from relations').fetchone()[0]
    stats['abbreviations'] = len(ab)
    stats['built_at'] = time.strftime('%Y-%m-%d %H:%M %Z')
    cur.executemany('insert into meta values (?,?)', [(k, str(v)) for k, v in stats.items()])
    con.commit(); cur.execute('vacuum'); con.close()
    os.replace(tmp, DB)
    stats['size_mb'] = round(os.path.getsize(DB) / 1e6, 1); stats['seconds'] = round(time.time() - t0)
    print(json.dumps(stats))
    json.dump(stats, open(os.path.join(HERE, 'terminology_index_stats.json'), 'w'), indent=1)

if __name__ == '__main__':
    main()
