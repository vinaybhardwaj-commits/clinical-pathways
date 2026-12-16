#!/usr/bin/env bash
# Restore the clinical_pathways tables into an empty Postgres database (version 12 or later).
# Usage: DATABASE_URL='<your target connection string>' ./db/restore.sh
# Needs psql and gunzip.
set -eo pipefail
if [ -z "$DATABASE_URL" ]; then echo "Set DATABASE_URL to the target database" >&2; exit 1; fi
cd "$(dirname "$0")"
psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f schema.sql
psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -c "drop table if exists _import; create unlogged table _import (tbl text, doc jsonb);"
for f in export/sources.part*.jsonl.gz export/pathways.part*.jsonl.gz; do
  t=$(basename "$f" | cut -d. -f1)
  echo "loading $f"
  # CSV mode with control-character quote and delimiter keeps each JSON line intact.
  gunzip -c "$f" | psql "$DATABASE_URL" -v ON_ERROR_STOP=1 \
    -c "\copy _import(doc) from stdin with (format csv, quote e'\x01', delimiter e'\x02')"
  psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -c "update _import set tbl='$t' where tbl is null;"
done
psql "$DATABASE_URL" -v ON_ERROR_STOP=1 <<'SQL'
begin;
insert into sources select r.* from _import, jsonb_populate_record(null::sources, doc) r where tbl = 'sources';
insert into pathways (id, source_id, title, specialty, condition, document_type, version_or_date, url, pdf_url, r2_key,
                      summary, full_text, diagnostic_steps, extra, retrieved_at, content_hash)
select r.id, r.source_id, r.title, r.specialty, r.condition, r.document_type, r.version_or_date, r.url, r.pdf_url, r.r2_key,
       r.summary, r.full_text, r.diagnostic_steps, r.extra, r.retrieved_at, r.content_hash
from _import, jsonb_populate_record(null::pathways, doc) r where tbl = 'pathways';
select setval('sources_id_seq', (select coalesce(max(id), 1) from sources));
select setval('pathways_id_seq', (select coalesce(max(id), 1) from pathways));
drop table _import;
commit;
select (select count(*) from sources) as sources, (select count(*) from pathways) as pathways;
SQL
