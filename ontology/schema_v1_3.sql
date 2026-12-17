-- kg-schema-v1.3 (additive): binding status audit trail and ATC code system for v0.6.0 enrichment
CREATE TABLE IF NOT EXISTS kg.binding_status_log (
  log_id          bigserial PRIMARY KEY,
  run_id          integer NOT NULL REFERENCES kg.binding_runs(run_id),
  mention_id      bigint NOT NULL REFERENCES kg.mentions(mention_id) ON DELETE CASCADE,
  concept_id      bigint REFERENCES kg.concepts(concept_id),
  old_concept_id  bigint REFERENCES kg.concepts(concept_id),
  old_status      text,
  new_status      text NOT NULL,
  rule            text NOT NULL,
  note            text,
  created_at      timestamptz DEFAULT now(),
  UNIQUE (run_id, mention_id, concept_id)
);
CREATE INDEX IF NOT EXISTS binding_status_log_mention ON kg.binding_status_log (mention_id);
INSERT INTO kg.concept_systems (system, name, version, source_note)
VALUES ('ATC', 'Anatomical Therapeutic Chemical classification', NULL, 'via RxNorm 12_26 (bigquery-public-data.nlm_rxnorm)')
ON CONFLICT (system) DO NOTHING;
INSERT INTO kg.schema_migrations (version, file_sha256, notes)
VALUES ('kg-schema-v1.3', NULL, 'v0.6.0: kg.binding_status_log audit trail, ATC concept system')
ON CONFLICT DO NOTHING;
