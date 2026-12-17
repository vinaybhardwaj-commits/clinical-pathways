# Changelog

## 0.3.0 (17 Dec 2026)

Added
- Phase 2B full concept binding (`ontology/full_binding.py`): 28,192 work items, USD 74.81 on Bedrock Claude Haiku 4.5. Resumable shards, spend ledger and a USD 130 stop.
- Neon load (`ontology/load_bindings.py`): kg.concepts 9,655; kg.concept_synonyms 20,405; kg.concept_relations 3,395; kg.mentions 87,642; kg.mention_concepts 65,137 (35,737 accepted, 29,400 needs_review); kg.binding_runs 1; kg.binding_review_queue 300.
- Curated aliases (`ontology/curated_aliases_v1.json`, alias-v1) for chronic coronary syndrome, CEUS, CT colonography, severe pancreatitis, stereotactic biopsy and reirradiation. They are in terminology.db and kg.abbreviation_overrides.
- `kg.binding_review_queue` and `ontology/review_sample_300.csv` (stratified clinician review sample).
- `ontology/PHASE2B_BINDING_REPORT.md`, `ontology/kg_binding_verify.json`, `ontology/full_binding/ledger.json`.

Changed
- kg schema v1.1.1: `kg.mentions.mention_key` (unique) replaces the text-based unique index, because split mentions share one text.
- `terminology.py`: curated aliases come first (alias_exact, alias_approx).
- `build_abbreviations.py`: CEUS added; curated aliases go to kg.abbreviation_overrides.
- README: Phase 2B counts, overlap and layout.

Not changed
- `kg.units` and `kg.unit_links` (72,038 and 41,000 rows) and all raw tables.

## 0.2.0 (17 Dec 2026)

Added
- `kg` schema v1.1 on Neon: `kg.units`, `kg.unit_links`, `kg.concepts`, `kg.concept_synonyms`, `kg.concept_relations`, `kg.mentions`, `kg.mention_concepts`, `kg.source_precedence`, `kg.abbreviation_overrides`, `kg.ingest_runs`, `kg.binding_runs`, `kg.schema_migrations`, `kg.thresholds`, `kg.binding_reviews` and 4 views. The schema file is idempotent.
- `kg.source_precedence`: Even 1, ICMR 2, NICE 3, SIGN 4, WHO 5, ESC 6, NCCN 7, ACR 8.
- `ontology/ingest_kg_units.py`: idempotent load of 72,038 units and 41,000 links with stable ids (Run 7 default graph, ACR scenarios and ratings, Even standards).
- Local terminology index builder (SNOMED CT, RxNorm, LOINC, ICD-10-CM) and lookup module.
- Corpus abbreviation dictionary abbr-v1 (2,486 entries), in `ontology/abbreviations_v1.json` and `kg.abbreviation_overrides`.
- Phase 1 pilot and Phase 2A re-pilot scripts, outputs, gold and manual judgements. Reports: `ontology/PHASE1_REPORT.md`, `ontology/PHASE2A_REPILOT.md`.
- Flowchart extraction code (Run 7) in `flowcharts/`.
- `VERSION`, `CHANGELOG.md`, `BUILD_LOG.md`.

Changed
- README: Run 7 counts, kg layer, terminology index, repo layout.

Not changed
- Raw tables (`sources`, `pathways`, `pages`, `flow_nodes`, `flow_edges`, `extraction_runs`, `page_reviews`).

## 0.1.0 (16 Dec 2026)

- First backup: scripts, item lists, schema, full data export of `sources` and `pathways`, R2 manifest.
