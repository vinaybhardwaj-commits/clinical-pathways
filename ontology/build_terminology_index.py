"""Build the local terminology index ontology/terminology_v2.db (SQLite + FTS5), v2.

v2 (17 Dec 2026) uses the official releases:
  raw/snomed_rf2_20251201/*.txt.gz   SNOMED CT International RF2 Snapshot 2025-12-01
  raw/loinc_2.83/Loinc_2.83.zip      LOINC v2.83 (2026-08-19)
and carries RxNorm, ICD-10-CM, abbreviations and curated aliases forward from the previous index
(--carry-from, default ontology/terminology_v1_backup.db if present, else ontology/terminology.db).

The build writes terminology_v2.db only; it never overwrites the live terminology.db. Swap it in manually
after verification (keep the previous file as terminology_v1_backup.db).
The v1 builder (SNOMED via EBI OLS4, LOINC via NLM Clinical Tables) is kept as build_terminology_index_v1.py.

Run: python3 ontology/build_terminology_index.py [--out ...] [--carry-from ...]
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_terminology_index_v2 as v2

if __name__ == '__main__':
    if '--carry-from' not in sys.argv:
        bak = os.path.join(HERE, 'terminology_v1_backup.db')
        if os.path.exists(bak):
            sys.argv += ['--carry-from', bak]
    v2.main()
