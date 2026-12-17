-- =============================================================================
-- Clinical knowledge graph: kg schema v1.1 (Phase 2A)
-- Target: Neon database clinical_pathways.
-- Idempotent: safe to run again. Creates objects only in schema kg.
-- It never alters or drops the raw ingestion tables in public
-- (sources, pathways, extraction_runs, pages, flow_nodes, flow_edges, page_reviews).
-- =============================================================================

CREATE SCHEMA IF NOT EXISTS kg;
CREATE EXTENSION IF NOT EXISTS pg_trgm;

CREATE TABLE IF NOT EXISTS kg.schema_migrations (
  version         text PRIMARY KEY,
  applied_at      timestamptz NOT NULL DEFAULT now(),
  file_sha256     text,
  notes           text
);

-- 1. Terminology ---------------------------------------------------------------
CREATE TABLE IF NOT EXISTS kg.concept_systems (
  system          text PRIMARY KEY,          -- SNOMED | RXNORM | LOINC | ICD10CM
  name            text NOT NULL,
  version         text,
  source_note     text
);

CREATE TABLE IF NOT EXISTS kg.concepts (
  concept_id      bigserial PRIMARY KEY,
  system          text NOT NULL REFERENCES kg.concept_systems(system),
  code            text NOT NULL,
  preferred_term  text NOT NULL,
  fsn             text,
  semantic_tag    text,
  tty             text,
  concept_kind    text,
  active          boolean NOT NULL DEFAULT true,
  replaced_by     bigint REFERENCES kg.concepts(concept_id),
  extra           jsonb,
  UNIQUE (system, code)
);
CREATE INDEX IF NOT EXISTS concepts_pref_trgm ON kg.concepts USING gin (preferred_term gin_trgm_ops);
CREATE INDEX IF NOT EXISTS concepts_kind ON kg.concepts (concept_kind);

CREATE TABLE IF NOT EXISTS kg.concept_synonyms (
  concept_id      bigint NOT NULL REFERENCES kg.concepts(concept_id) ON DELETE CASCADE,
  synonym         text NOT NULL,
  synonym_norm    text NOT NULL,
  kind            text NOT NULL DEFAULT 'synonym',  -- preferred | fsn | synonym | abbreviation | brand
  lang            text DEFAULT 'en',
  PRIMARY KEY (concept_id, synonym_norm, kind)
);
CREATE INDEX IF NOT EXISTS concept_synonyms_norm ON kg.concept_synonyms (synonym_norm);

CREATE TABLE IF NOT EXISTS kg.concept_relations (
  from_concept    bigint NOT NULL REFERENCES kg.concepts(concept_id) ON DELETE CASCADE,
  to_concept      bigint NOT NULL REFERENCES kg.concepts(concept_id) ON DELETE CASCADE,
  relation        text NOT NULL,             -- is_a | mapped_to | ingredient_of | same_as
  source          text,
  PRIMARY KEY (from_concept, to_concept, relation)
);
CREATE INDEX IF NOT EXISTS concept_relations_to ON kg.concept_relations (to_concept, relation);

-- Corpus-derived and curated guideline abbreviations (hs-cTn, DAPT, ATT, FNAB, ILND, ...).
CREATE TABLE IF NOT EXISTS kg.abbreviation_overrides (
  abbr            text NOT NULL,
  abbr_norm       text NOT NULL,
  expansion       text NOT NULL,
  concept_id      bigint REFERENCES kg.concepts(concept_id),
  origin          text NOT NULL,             -- corpus | curated
  n_occurrences   integer,
  n_sources       integer,
  source_counts   jsonb,                     -- {"NCCN": 12, "ICMR": 3}
  alternates      jsonb,                     -- other expansions seen, with counts
  ambiguous       boolean NOT NULL DEFAULT false,
  context_source  text,                      -- set when an expansion holds for one source only
  dict_version    text NOT NULL,
  created_at      timestamptz DEFAULT now(),
  PRIMARY KEY (abbr_norm, expansion)
);

-- 2. Runs ----------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS kg.ingest_runs (
  ingest_id       serial PRIMARY KEY,
  started_at      timestamptz DEFAULT now(),
  ended_at        timestamptz,
  script          text NOT NULL,
  script_version  text NOT NULL,
  source_run_id   integer REFERENCES public.extraction_runs(id),
  counts          jsonb,
  notes           text
);

CREATE TABLE IF NOT EXISTS kg.binding_runs (
  run_id          serial PRIMARY KEY,
  started_at      timestamptz DEFAULT now(),
  ended_at        timestamptz,
  source_run_id   integer REFERENCES public.extraction_runs(id),
  mention_model   text,
  linker          text,
  terminology     jsonb,
  params          jsonb,
  cost_usd        numeric,
  notes           text
);

-- 3. Unified knowledge units across all 8 sources ------------------------------
CREATE TABLE IF NOT EXISTS kg.source_precedence (
  source_id       integer PRIMARY KEY REFERENCES public.sources(id),
  source_code     text UNIQUE NOT NULL,
  precedence      integer NOT NULL UNIQUE,   -- 1 = highest priority
  region          text,
  decided_by      text,
  decided_at      timestamptz
);

CREATE TABLE IF NOT EXISTS kg.units (
  unit_id         bigserial PRIMARY KEY,
  uid             text UNIQUE NOT NULL,      -- stable id, see README
  unit_type       text NOT NULL CHECK (unit_type IN
                    ('flow_node','flow_edge','acr_scenario','acr_procedure_rating','even_criterion',
                     'recommendation','section','pathway')),
  source_id       integer NOT NULL REFERENCES public.sources(id),
  pathway_id      bigint  NOT NULL REFERENCES public.pathways(id),
  page_id         bigint REFERENCES public.pages(id),
  page_no         integer,
  extraction_run_id integer REFERENCES public.extraction_runs(id),
  flow_node_id    bigint UNIQUE REFERENCES public.flow_nodes(id),
  flow_edge_id    bigint UNIQUE REFERENCES public.flow_edges(id),
  acr_variant     integer,
  json_path       text,
  text_span       int4range,
  r2_key          text,
  text            text NOT NULL,
  details         text,
  kind            text,
  node_class      text CHECK (node_class IN ('clinical','generic_structural','administrative','navigation','unknown')),
  attrs           jsonb,                     -- unit-specific fields (ACR rating, RRL, SOE; agreement; ...)
  content_hash    text,
  ingest_id       integer REFERENCES kg.ingest_runs(ingest_id),
  active          boolean NOT NULL DEFAULT true,
  created_at      timestamptz DEFAULT now()
);
CREATE INDEX IF NOT EXISTS units_pathway ON kg.units (pathway_id, unit_type);
CREATE INDEX IF NOT EXISTS units_source ON kg.units (source_id, unit_type);
CREATE INDEX IF NOT EXISTS units_text_trgm ON kg.units USING gin (text gin_trgm_ops);

CREATE TABLE IF NOT EXISTS kg.unit_links (
  link_id         bigserial PRIMARY KEY,
  link_uid        text UNIQUE NOT NULL,
  from_unit       bigint NOT NULL REFERENCES kg.units(unit_id) ON DELETE CASCADE,
  to_unit         bigint NOT NULL REFERENCES kg.units(unit_id) ON DELETE CASCADE,
  link_type       text NOT NULL,             -- flow | scenario_recommends | contains
  condition_text  text,
  rating          numeric,
  category        text,
  flow_edge_id    bigint REFERENCES public.flow_edges(id),
  extra           jsonb,
  ingest_id       integer REFERENCES kg.ingest_runs(ingest_id)
);
CREATE INDEX IF NOT EXISTS unit_links_from ON kg.unit_links (from_unit);
CREATE INDEX IF NOT EXISTS unit_links_to ON kg.unit_links (to_unit);

-- 4. Mentions and many-to-many concept bindings --------------------------------
CREATE TABLE IF NOT EXISTS kg.mentions (
  mention_id      bigserial PRIMARY KEY,
  run_id          integer NOT NULL REFERENCES kg.binding_runs(run_id),
  unit_id         bigint NOT NULL REFERENCES kg.units(unit_id) ON DELETE CASCADE,
  origin          text NOT NULL DEFAULT 'label' CHECK (origin IN ('label','details','edge_condition','scenario','procedure','text')),
  mention_text    text NOT NULL,
  query_text      text,
  span_start      integer,
  span_end        integer,
  mention_type    text,
  role            text,
  assertion       text DEFAULT 'present' CHECK (assertion IN ('present','negated','conditional','historical','suspected','risk_of','planned')),
  extractor       text,
  confidence      numeric
);
-- v1.1.1 (Phase 2B): a stable mention_key replaces the text-based unique index, because split mentions
-- ('CT/MRI' -> CT, MRI) share one mention text.
ALTER TABLE kg.mentions ADD COLUMN IF NOT EXISTS mention_key text;
DROP INDEX IF EXISTS kg.mentions_uniq;
CREATE UNIQUE INDEX IF NOT EXISTS mentions_key_uniq ON kg.mentions (mention_key);
CREATE INDEX IF NOT EXISTS mentions_unit ON kg.mentions (unit_id);

CREATE TABLE IF NOT EXISTS kg.mention_concepts (
  mention_id      bigint NOT NULL REFERENCES kg.mentions(mention_id) ON DELETE CASCADE,
  concept_id      bigint NOT NULL REFERENCES kg.concepts(concept_id),
  rank            integer NOT NULL DEFAULT 1,
  match_method    text NOT NULL,
  match_score     numeric,
  llm_confidence  numeric,
  status          text NOT NULL DEFAULT 'candidate' CHECK (status IN ('candidate','accepted','rejected','needs_review')),
  is_primary      boolean NOT NULL DEFAULT false,
  PRIMARY KEY (mention_id, concept_id)
);
CREATE INDEX IF NOT EXISTS mention_concepts_concept ON kg.mention_concepts (concept_id, status);

CREATE TABLE IF NOT EXISTS kg.thresholds (
  threshold_id    bigserial PRIMARY KEY,
  unit_id         bigint NOT NULL REFERENCES kg.units(unit_id) ON DELETE CASCADE,
  mention_id      bigint REFERENCES kg.mentions(mention_id) ON DELETE CASCADE,
  run_id          integer REFERENCES kg.binding_runs(run_id),
  raw_text        text NOT NULL,
  operator        text,
  value_low       numeric,
  value_high      numeric,
  unit            text,
  stage_text      text
);

CREATE TABLE IF NOT EXISTS kg.binding_reviews (
  review_id       bigserial PRIMARY KEY,
  mention_id      bigint NOT NULL REFERENCES kg.mentions(mention_id) ON DELETE CASCADE,
  concept_id      bigint REFERENCES kg.concepts(concept_id),
  verdict         text NOT NULL CHECK (verdict IN ('correct','partial','wrong','missing')),
  corrected_concept_id bigint REFERENCES kg.concepts(concept_id),
  reviewer        text,
  notes           text,
  created_at      timestamptz DEFAULT now()
);

-- Clinician review queue (v1.1.1). Verdicts go to kg.binding_reviews.
CREATE TABLE IF NOT EXISTS kg.binding_review_queue (
  sample_id       text PRIMARY KEY,          -- e.g. rs300-001
  sample_name     text NOT NULL,             -- e.g. review_sample_300
  mention_id      bigint NOT NULL REFERENCES kg.mentions(mention_id) ON DELETE CASCADE,
  concept_id      bigint NOT NULL REFERENCES kg.concepts(concept_id),
  stratum         text,
  queue_status    text NOT NULL DEFAULT 'pending' CHECK (queue_status IN ('pending','reviewed','skipped')),
  created_at      timestamptz DEFAULT now()
);

-- 5. Views ---------------------------------------------------------------------
CREATE OR REPLACE VIEW kg.v_unit_concepts AS
SELECT u.unit_id, u.uid, u.unit_type, sp.source_code, sp.precedence, u.pathway_id, u.page_no,
       u.flow_node_id, u.text AS unit_text,
       m.mention_id, m.mention_text, m.mention_type, m.role, m.assertion, m.origin,
       c.system, c.code, c.preferred_term, c.semantic_tag,
       mc.match_method, mc.match_score, mc.llm_confidence, mc.is_primary, m.run_id
FROM kg.units u
JOIN kg.source_precedence sp ON sp.source_id = u.source_id
JOIN kg.mentions m ON m.unit_id = u.unit_id
JOIN kg.mention_concepts mc ON mc.mention_id = m.mention_id AND mc.status = 'accepted'
JOIN kg.concepts c ON c.concept_id = mc.concept_id;

CREATE OR REPLACE VIEW kg.v_concept_pathways AS
SELECT system, code, preferred_term, source_code, precedence, pathway_id,
       count(DISTINCT unit_id) AS n_units, array_agg(DISTINCT page_no) AS pages
FROM kg.v_unit_concepts
GROUP BY system, code, preferred_term, source_code, precedence, pathway_id;

CREATE OR REPLACE VIEW kg.v_concept_next_steps AS
SELECT vc.system, vc.code, vc.unit_id AS from_unit, l.to_unit, l.condition_text, tu.text AS next_step_text
FROM kg.v_unit_concepts vc
JOIN kg.unit_links l ON l.from_unit = vc.unit_id AND l.link_type = 'flow'
JOIN kg.units tu ON tu.unit_id = l.to_unit;

CREATE OR REPLACE VIEW kg.v_units_by_precedence AS
SELECT u.*, sp.source_code, sp.precedence
FROM kg.units u JOIN kg.source_precedence sp ON sp.source_id = u.source_id;

-- 6. Seed rows (idempotent) ----------------------------------------------------
INSERT INTO kg.concept_systems (system, name) VALUES
  ('SNOMED','SNOMED CT International'),('RXNORM','RxNorm'),('LOINC','LOINC'),('ICD10CM','ICD-10-CM')
ON CONFLICT (system) DO NOTHING;
