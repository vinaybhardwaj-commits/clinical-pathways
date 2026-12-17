# Build log

All times are IST (UTC+5:30).

## 16 Dec 2026, 17:33 to 17 Dec 2026, 06:51: Run 7 flowchart extraction

- Two vision models ran on all candidate pages: ft/26b-r7 (extraction run 5) and e4b (run 6). Prompt: flow-v2.
- merge-v1 (run 7) matched nodes across models by label similarity of 0.6 or more. It stored the union with provenance and agreement.
- Default view: `pages.run_id = 7` and `in_default = true`.
- Result: 7,019 pages classified, 2,269 flowchart pages, 2,268 flowcharts with default content in 413 pathways, 30,726 default nodes, 22,768 default edges.
- Follow-up: the ICMR pages where ft said "not a flowchart" use the e4b graph as base (`flowcharts/followup/icmr_flip.py`).

## 17 Dec 2026, about 08:00 to 08:55: Phase 1 (discovery, schema design, 100-node pilot)

- Read-only audit of Neon. Profile of the default nodes: atomic 46%, compound 36%, administrative 10%, generic 7%.
- Terminology endpoints tested from the box. OLS4 search had poor recall on synonyms. Snowstorm, BioPortal and UTS were not usable.
- 100-node stratified pilot (`pilot_sample_100.json`). Best method E (LLM mentions + API candidates + LLM pick): 29.6% fully correct, 42.0% correct or partial, 82.1% strict mention precision.
- Report: `ontology/PHASE1_REPORT.md`.

## 17 Dec 2026, 09:09 to 09:21: Phase 2A kg ingestion

- 09:09: `ontology/apply_schema.py` applied `ontology/schema_v1.sql` (kg-schema-v1.1, 34 statements). It seeded `kg.source_precedence`.
- 09:11 to 09:12: `ontology/ingest_kg_units.py` (ingest run 1) loaded 72,038 units and 41,000 links. All checks passed. Orphan links: 0.
- 09:20: ingest run 2 checked idempotency. Counts did not change.

## 17 Dec 2026, 09:05 to 09:38: Phase 2A terminology index and re-pilot

- 09:05 to 09:30: SNOMED CT harvest from EBI OLS4 v2 (7,531 pages, 376,452 concepts, 0 failures). LOINC from NLM Clinical Tables (112,405 items). RxNorm from RxNav (27,403 concepts, 5,124 brand links). ICD-10-CM FY2027 from CDC NCHS (98,403 codes).
- 09:12 to 09:35: abbreviation dictionary abbr-v1 (2,486 entries) built and loaded into `kg.abbreviation_overrides`.
- 09:35: `ontology/terminology.db` built (401 MB, 1,120,256 terms). It is not in Git.
- 09:36: re-pilot E2 on the same 100 nodes (Bedrock Claude Haiku 4.5, about USD 0.34). Result: 46.9% fully correct, 76.5% correct or partial, 72.4% strict and 92.9% lenient mention precision (exact path: 94% strict).
- Report: `ontology/PHASE2A_REPILOT.md`.
- The full binding run waited for approval. Vinay approved it before Phase 2B.

## 17 Dec 2026, 09:46 to 10:32: Phase 2B full concept binding

- 09:47 to 09:49: curated aliases (alias-v1, 13 rows) added to terminology.db and kg.abbreviation_overrides. Index rebuilt (420 MB).
- 09:49: export of 28,192 work items (25,435 clinical flow nodes, 1,382 ACR scenarios, 1,071 ACR procedures, 304 Even criteria).
- 09:50 to 09:51: test shard 0 (500 items, USD 1.80).
- 09:51: schema v1.1.1 applied (`kg.mentions.mention_key`, `kg.binding_review_queue`).
- 09:52 to 10:25: two workers ran shards 1 to 56. 10:25: repair shard 9000 extracted the 6 failed items.
- Totals: 33,027,508 input tokens, 8,356,480 output tokens, 10,031 calls, USD 74.81. The projected spend stayed below USD 110.
- 10:26 to 10:30: `ontology/load_bindings.py` loaded Neon. A second load gave the same counts. Orphans: 0.
- Result: 9,655 concepts, 87,642 mentions, 65,137 bindings (35,737 accepted, 29,400 needs_review). 1,225 accepted concepts link 2 or more sources.
- 10:30: review sample of 300 bindings written to `ontology/review_sample_300.csv` and `kg.binding_review_queue`.
- Report: `ontology/PHASE2B_BINDING_REPORT.md`.

## Open items


- `db/export/` holds the 16 Dec export of `sources` and `pathways` only. The flowchart tables and `kg` are not in the export yet.
