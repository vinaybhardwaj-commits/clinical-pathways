"""Apply ontology/schema_v1.sql to Neon clinical_pathways, one statement per call (Neon HTTP SQL).
Idempotent. Also seeds kg.source_precedence. Run with: .venv-ddl/bin/python apply_schema.py"""
import hashlib, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from db import q, rows
import pglast

VERSION = 'kg-schema-v1.1.1'
PRECEDENCE = [('EVEN', 1), ('ICMR', 2), ('ADA', 3), ('NICE', 4), ('SIGN', 5), ('WHO', 6), ('ESC', 7), ('NCCN', 8), ('ACR', 9)]
SOURCE_IDS = {'ICMR': 1, 'NCCN': 2, 'ACR': 4, 'SIGN': 5, 'ESC': 6, 'NICE': 7, 'WHO': 8, 'EVEN': 22, 'ADA': 24}
REGION = {'EVEN': 'India (Even Healthcare)', 'ICMR': 'India', 'NICE': 'UK', 'SIGN': 'UK (Scotland)',
          'WHO': 'Global', 'ESC': 'Europe', 'NCCN': 'USA', 'ACR': 'USA', 'ADA': 'USA (international use)'}

def main():
    path = os.path.join(HERE, 'schema_v1.sql')
    text = open(path).read()
    sha = hashlib.sha256(text.encode()).hexdigest()
    stmts = [s for s in pglast.split(text)]
    for i, s in enumerate(stmts, 1):
        q(s)
    print('applied', len(stmts), 'statements')
    src = SOURCE_IDS
    for code, prec in PRECEDENCE:
        q("""insert into kg.source_precedence (source_id, source_code, precedence, region, decided_by, decided_at)
             values ($1, $2, $3, $4, 'Vinay Bhardwaj', now())
             on conflict (source_id) do update set source_code = excluded.source_code,
               precedence = excluded.precedence, region = excluded.region""",
          [src[code], code, prec, REGION[code]])
    q("""insert into kg.schema_migrations (version, file_sha256, notes) values ($1, $2, $3)
         on conflict (version) do update set file_sha256 = excluded.file_sha256, applied_at = now()""",
      [VERSION, sha, 'Phase 2B: kg.mentions.mention_key, kg.binding_review_queue'])
    for r in rows('select source_code, precedence, source_id from kg.source_precedence order by precedence'):
        print(r)

if __name__ == '__main__':
    main()
