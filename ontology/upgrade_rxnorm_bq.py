"""Upgrade the RxNorm portion of terminology.db from the Google Cloud public BigQuery dataset
bigquery-public-data.nlm_rxnorm, monthly release tables *_12_26 (read via tabledata.list, archived to R2 at
projects/clinical-pathways/terminology/rxnorm_bq_12_26/).

Keeps SNOMED, LOINC, ICD-10-CM, abbreviations and aliases untouched. Replaces RXNORM concepts, terms and
relations. RxNorm codes already in the input DB or in Neon kg.concepts (system='RXNORM') that are not active in
this release are retained with active=0.

Usage: python3 upgrade_rxnorm_bq.py --src terminology.db --out /tmp/rxnorm_12_26/terminology_rx.db --rxdir /tmp/rxnorm_12_26 [--kg-codes kg_rxnorm_codes.json]
"""
import argparse, collections, gzip, json, os, shutil, sqlite3, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from termnorm import norm, compact

RELEASE = '12_26'
CONCEPT_TTYS = ['IN', 'PIN', 'MIN', 'BN', 'SCD', 'SBD', 'SCDC', 'SCDF', 'SBDC', 'SBDF', 'DF', 'DFG', 'GPCK', 'BPCK']
SYN_TTYS = {'SY': 'synonym', 'PSN': 'prescribable_name', 'TMSY': 'tall_man_synonym'}
TAG = {'IN': 'ingredient', 'PIN': 'precise ingredient', 'MIN': 'multiple ingredients', 'BN': 'brand name',
       'SCD': 'clinical drug', 'SBD': 'branded drug', 'SCDC': 'clinical drug component', 'SCDF': 'clinical drug form',
       'SBDC': 'branded drug component', 'SBDF': 'branded drug form', 'DF': 'dose form', 'DFG': 'dose form group',
       'GPCK': 'generic pack', 'BPCK': 'brand pack'}
RELAS = {'tradename_of', 'has_tradename', 'has_ingredient', 'ingredient_of', 'has_ingredients', 'has_precise_ingredient',
         'form_of', 'has_form', 'consists_of', 'has_dose_form', 'isa', 'inverse_isa'}

def load(fn):
    with gzip.open(fn, 'rt', encoding='utf-8') as f:
        h = f.readline().rstrip('\n').split('\t')
        for line in f:
            yield dict(zip(h, line.rstrip('\n').split('\t')))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', required=True); ap.add_argument('--out', required=True); ap.add_argument('--rxdir', required=True)
    ap.add_argument('--kg-codes', default=None)
    a = ap.parse_args()
    t0 = time.time()
    if os.path.exists(a.out):
        os.remove(a.out)          # our own staging file only
    shutil.copyfile(a.src, a.out)
    con = sqlite3.connect(a.out); cur = con.cursor()
    cur.executescript('pragma journal_mode=off; pragma synchronous=off; pragma temp_store=memory;')

    conso = [r for r in load(os.path.join(a.rxdir, 'rxnconso_%s.tsv.gz' % RELEASE))]
    by = collections.defaultdict(list)
    for r in conso:
        if r['sab'] == 'RXNORM':
            by[r['rxcui']].append(r)
    ctype = {}
    for cui, rs in by.items():
        ts = [r for r in rs if r['tty'] in CONCEPT_TTYS and r['suppress'] == 'N']
        if ts:
            # prefer the ISPREF atom if flagged, else the first concept-TTY atom
            ts.sort(key=lambda r: (r['ispref'] != 'Y', CONCEPT_TTYS.index(r['tty'])))
            ctype[cui] = ts[0]

    old_rx = {r[0]: r[1:] for r in cur.execute("select code, pt, fsn, tag, tty, active from concepts where system = 'RXNORM'")}
    kg = set(json.load(open(a.kg_codes))) if a.kg_codes else set()
    retained = (set(old_rx) | kg) - set(ctype)

    rx_cids = [r[0] for r in cur.execute("select cid from concepts where system = 'RXNORM'")]
    cur.execute("create temp table rxold (cid integer primary key)")
    cur.executemany('insert into rxold values (?)', [(c,) for c in rx_cids])
    cur.execute('delete from terms where cid in (select cid from rxold)')
    cur.execute("delete from relations where src in (select cid from rxold) or dst in (select cid from rxold)")
    cur.execute("delete from concepts where system = 'RXNORM'")

    ids = {}; seen = set(); n_terms = collections.Counter(); tty_of = {}
    def add_term(c, term, kind):
        term = (term or '').strip(); n = norm(term)
        if not n or (c, term.lower()) in seen:
            return
        seen.add((c, term.lower()))
        cur.execute('insert into terms values (?,?,?,?,?)', (c, term, n, compact(term), kind))
        n_terms[kind] += 1

    def next_cid():
        return (cur.execute('select max(cid) from concepts').fetchone()[0] or 0) + 1

    cid = next_cid()
    for cui in sorted(ctype, key=int):
        r = ctype[cui]; tty = r['tty']
        cur.execute('insert into concepts values (?,?,?,?,?,?,?,?)', (cid, 'RXNORM', cui, r['str'], None, TAG[tty], tty, 1))
        ids[cui] = cid; cid += 1; tty_of[cui] = tty
        add_term(ids[cui], r['str'], 'brand' if tty == 'BN' else 'preferred')
        for s in by[cui]:
            if s['suppress'] == 'N' and s['tty'] in CONCEPT_TTYS and s['str'] != r['str']:
                add_term(ids[cui], s['str'], 'preferred')
        for s in by[cui]:
            if s['suppress'] == 'N' and s['tty'] in SYN_TTYS:
                add_term(ids[cui], s['str'], SYN_TTYS[s['tty']])
    retained_info = {}
    for cui in sorted(retained, key=lambda x: int(x) if x.isdigit() else 0):
        rs = by.get(cui, [])
        cand = [r for r in rs if r['tty'] in CONCEPT_TTYS] or rs
        if cand:
            r = cand[0]; tty = r['tty'] if r['tty'] in CONCEPT_TTYS else (old_rx.get(cui, (None, None, None, None))[3])
            pt = r['str']
        elif cui in old_rx:
            pt, _, tag0, tty, _ = old_rx[cui]
        else:
            continue
        cur.execute('insert into concepts values (?,?,?,?,?,?,?,?)', (cid, 'RXNORM', cui, pt, None, TAG.get(tty, tty), tty, 0))
        ids[cui] = cid; cid += 1
        add_term(ids[cui], pt, 'brand' if tty == 'BN' else 'preferred')
        retained_info[cui] = pt

    rels = set()
    for r in load(os.path.join(a.rxdir, 'rxnrel_%s.tsv.gz' % RELEASE)):
        if r['sab'] != 'RXNORM' or r['stype1'] != 'CUI' or r['rela'] not in RELAS or r['suppress'] not in ('N', ''):
            continue
        s, d = r['rxcui1'], r['rxcui2']
        if s in ids and d in ids and s != d:
            rels.add((ids[s], ids[d], r['rela']))
    # relations rows are stored as (RXCUI1, RXCUI2, RELA) exactly as in RXNREL, where the row reads "RXCUI2 RELA RXCUI1".
    cur.executemany('insert into relations values (?,?,?)', sorted(rels))
    # v1 compatibility: brand -> ingredient links (rel='has_ingredient', BN -> IN) as in the previous index.
    v1 = set()
    for r in load(os.path.join(a.rxdir, 'rxnrel_%s.tsv.gz' % RELEASE)):
        if r['sab'] == 'RXNORM' and r['stype1'] == 'CUI' and r['rela'] == 'has_tradename' and r['suppress'] in ('N', ''):
            bn, i = r['rxcui1'], r['rxcui2']
            if bn in ids and i in ids and tty_of.get(bn) == 'BN' and tty_of.get(i) in ('IN', 'MIN', 'PIN'):
                v1.add((ids[bn], ids[i], 'has_ingredient'))
    # plus every brand -> ingredient link from the previous index whose codes are still present
    src_con = sqlite3.connect('file:%s?mode=ro' % os.path.abspath(a.src), uri=True)
    for bn, i in src_con.execute("""select s.code, d.code from relations r join concepts s on s.cid = r.src join concepts d on d.cid = r.dst
            where r.rel = 'has_ingredient' and s.system = 'RXNORM' and d.system = 'RXNORM'"""):
        if bn in ids and i in ids:
            v1.add((ids[bn], ids[i], 'has_ingredient'))
    src_con.close()
    v1 -= rels
    cur.executemany('insert into relations values (?,?,?)', sorted(v1))
    stats_v1_links = len(v1)

    cur.execute('drop table if exists rxnorm_xref')
    cur.execute("""create table rxnorm_xref (rxcui text not null, sab text not null, code text not null, tty text, str text,
                   primary key (rxcui, sab, code, tty)) without rowid""")
    xr = set()
    for r in conso:
        if r['sab'] in ('ATC', 'SNOMEDCT_US') and r['suppress'] == 'N' and r['rxcui'] in ids and r['code']:
            xr.add((r['rxcui'], r['sab'], r['code'], r['tty'], r['str']))
    cur.executemany('insert or ignore into rxnorm_xref values (?,?,?,?,?)', sorted(xr))
    cur.execute('create index if not exists rxnorm_xref_code on rxnorm_xref(sab, code)')

    cur.execute('drop table if exists rxnorm_sty')
    cur.execute('create table rxnorm_sty (rxcui text not null, tui text not null, sty text, primary key (rxcui, tui)) without rowid')
    sty = {(r['rxcui'], r['tui'], r['sty']) for r in load(os.path.join(a.rxdir, 'rxnsty_%s.tsv.gz' % RELEASE)) if r['rxcui'] in ids}
    cur.executemany('insert or ignore into rxnorm_sty values (?,?,?)', sorted(sty))

    # rebuild FTS
    cur.executescript("""
      drop table if exists terms_fts;
      create virtual table terms_fts using fts5(norm, content='terms', content_rowid='rowid', tokenize='unicode61');
      insert into terms_fts(rowid, norm) select rowid, norm from terms;
      insert into terms_fts(terms_fts) values('optimize');
    """)

    stats = {}
    stats['RXNORM'] = cur.execute("select count(*) from concepts where system='RXNORM'").fetchone()[0]
    stats['RXNORM_active'] = cur.execute("select count(*) from concepts where system='RXNORM' and active=1").fetchone()[0]
    stats['RXNORM_retained_inactive'] = len(retained_info)
    stats['RXNORM_by_tty'] = dict(cur.execute("select tty, count(*) from concepts where system='RXNORM' group by 1 order by 2 desc").fetchall())
    stats['RXNORM_terms'] = cur.execute("select count(*) from terms t join concepts c using(cid) where c.system='RXNORM'").fetchone()[0]
    stats['RXNORM_terms_by_kind'] = dict(n_terms)
    stats['RXNORM_v1_brand_ingredient_links'] = stats_v1_links
    stats['RXNORM_relations'] = cur.execute("select count(*) from relations r join concepts c on c.cid=r.src where c.system='RXNORM'").fetchone()[0]
    stats['RXNORM_relations_by_rela'] = dict(cur.execute("select r.rel, count(*) from relations r join concepts c on c.cid=r.src where c.system='RXNORM' group by 1 order by 2 desc").fetchall())
    stats['rxnorm_xref'] = cur.execute('select count(*) from rxnorm_xref').fetchone()[0]
    stats['rxnorm_xref_by_sab'] = dict(cur.execute('select sab, count(*) from rxnorm_xref group by 1').fetchall())
    stats['rxnorm_sty'] = cur.execute('select count(*) from rxnorm_sty').fetchone()[0]
    for s in ('SNOMED', 'LOINC', 'ICD10CM'):
        stats[s] = cur.execute('select count(*) from concepts where system=?', (s,)).fetchone()[0]
    stats['terms'] = cur.execute('select count(*) from terms').fetchone()[0]
    stats['relations'] = cur.execute('select count(*) from relations').fetchone()[0]
    stats['rxnorm_source'] = 'bigquery-public-data.nlm_rxnorm monthly release tables *_%s (rxnconso, rxnrel, rxnsty, rxnsat archived)' % RELEASE
    stats['rxnorm_release'] = RELEASE
    stats['rxnorm_built_at'] = time.strftime('%Y-%m-%d %H:%M %Z')
    for k, v in stats.items():
        cur.execute('insert or replace into meta values (?,?)', (k, json.dumps(v) if isinstance(v, (dict, list)) else str(v)))
    cur.execute("insert or replace into meta values ('rxnorm_bq_release_suffix', ?)", (RELEASE,))
    con.commit(); cur.execute('analyze'); con.commit(); cur.execute('vacuum'); con.close()
    stats['size_mb'] = round(os.path.getsize(a.out) / 1e6, 1); stats['seconds'] = round(time.time() - t0)
    stats['retained_codes'] = retained_info
    print(json.dumps(stats, indent=1))
    json.dump(stats, open(a.out + '.stats.json', 'w'), indent=1)

if __name__ == '__main__':
    main()
