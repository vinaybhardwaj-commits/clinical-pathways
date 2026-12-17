-- kg-schema-v1.2 (additive only): prose recommendation fields
ALTER TABLE kg.units ADD COLUMN IF NOT EXISTS recommendation_strength text;
ALTER TABLE kg.units ADD COLUMN IF NOT EXISTS strength_raw text;
ALTER TABLE kg.units ADD COLUMN IF NOT EXISTS evidence_level text;
ALTER TABLE kg.units ADD COLUMN IF NOT EXISTS section_heading text;
ALTER TABLE kg.units ADD COLUMN IF NOT EXISTS rec_id text;
