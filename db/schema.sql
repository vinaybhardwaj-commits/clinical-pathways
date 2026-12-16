-- Schema for the clinical_pathways database (Neon work project neon-amethyst-river).
-- Taken from the live catalogue on 16 Dec 2026.
create table if not exists sources (
  id serial primary key,
  name text not null unique,
  base_url text not null,
  licence_summary text,
  licence_url text,
  notes text
);

create table if not exists pathways (
  id bigserial primary key,
  source_id int not null references sources(id),
  title text not null,
  specialty text,
  condition text,
  document_type text,
  version_or_date text,
  url text not null unique,
  pdf_url text,
  r2_key text,
  summary text,
  full_text text,
  diagnostic_steps jsonb,
  extra jsonb,
  retrieved_at timestamptz default now(),
  content_hash text,
  search tsvector generated always as (
    setweight(to_tsvector('english', coalesce(title, '')), 'A') ||
    setweight(to_tsvector('english', coalesce(condition, '') || ' ' || coalesce(specialty, '')), 'B') ||
    setweight(to_tsvector('english', left(coalesce(full_text, ''), 900000)), 'C')
  ) stored,
  constraint pathways_document_type_check check (document_type in (
    'workflow', 'guideline', 'algorithm', 'appropriateness criteria', 'quick reference',
    'compendium', 'diagnostics guidance', 'care standard', 'policy', 'template'))
);

create index if not exists pathways_search_gin on pathways using gin (search);
create index if not exists pathways_source on pathways (source_id);
create index if not exists pathways_specialty on pathways (lower(specialty));
