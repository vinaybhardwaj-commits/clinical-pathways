# Changelog

## 0.5.0 (17 Dec 2026)

Added
- Terminology index v2 (`ontology/build_terminology_index_v2.py`, `ontology/verify_terminology_v2.py`): official SNOMED CT International RF2 Snapshot 2025-12-01 (378,612 concepts, 659,915 terms, 627,451 IS-A edges, 533,389 defining relationships, 12,522 text definitions) and LOINC 2.83 (112,405 concepts, 641,653 terms, 98,519 panel rows, 49,621 RSNA Playbook rows). RxNorm and ICD-10-CM carried forward. Raw releases archived in R2. `ontology/TERMINOLOGY_V2_REPORT.md`.
- Curated ACR procedure map (`ontology/acr_map.py`, `ontology/acr_procedure_map_v1.json`, binding run acr-procedure-map-v1): accepted ACR procedure mentions 29.8% -> 76.4%. USD 1.03.
- Gated flow-node recovery (`ontology/recover_gated.py`, binding run phase2b-recovery-v1): 4,670 mentions, 3,311 bindings, 2,376 units. USD 6.58.
- Prose concept binding (`ontology/prose_binding.py`, binding run prose-binding-v1): 183,585 distinct texts from 197,973 recommendation units; 68,201 unique pairs (11,174 deterministic, 56,608 Haiku pick, 419 no candidates). 362,617 mentions, 281,758 bindings (166,263 accepted, 115,495 needs_review), 18,945 concepts, 191,355 units. Pilot USD 0.53; full run USD 83.54 (extraction 53.79, picks 29.75).
- Verification: exact match with local output, idempotent second load, 0 orphans, 0 mentions with 2+ primary bindings. Spot check of accepted prose bindings 21/25. `ontology/prose_review_sample_100.csv`.
- Reports: `ontology/TOP15_CLEANUP_AND_PROSE_PILOT.md`, `ontology/PROSE_BINDING_REPORT.md`.

Changed
- `ontology/terminology.py` and `ontology/build_terminology_index.py` for the v2 index; `ontology/terminology_index_stats.json`.
- kg totals: concepts 24,025; concept_synonyms 53,966; mentions 454,929; mention_concepts 364,363 (213,567 accepted, 145,318 needs_review, 5,478 rejected); binding_runs 4.
- Cross-source overlap (accepted): 12,562 concepts; 4,935 link 2+ sources, 2,541 3+, 1,338 4+, 267 6+.

## 0.4.1 (17 Dec 2026)

Added
- Finished the last 3 WHO Tier A guidelines (959, 1400, 878) with a resumed `prose-steps/extract_prose_steps.py` run (32 workers, USD 25 cap, 55 saved chunks of 959 reused). Added 3,645 units, 2,889 links, 1,264 thresholds. Resumed-run spend USD 7.40.
- Output now written for all 737 of 737 guidelines (733 with units). Totals: 197,973 recommendation units, 155,659 links, 43,133 thresholds. WHO: 268 guidelines, 101,857 units.
- Neon load of only the 3 new guidelines (ingest run 7). `--verify-only` over all 737 files: exact match per source, 0 orphan links, 0 orphan thresholds. Earlier units, links, thresholds and Phase 2B binding tables unchanged (content fingerprints identical).
- Spend: extraction USD 251.91; pilot and prose-v3 re-checks about USD 10.8; total about USD 262.7.

Changed
- kg totals: kg.units 270,011 (72,038 existing + 197,973 recommendation); kg.unit_links 196,659 (41,000 existing + 155,659 prose); kg.thresholds 43,133.
- `prose-steps/PROSE_FULL_REPORT.md`, README.

## 0.4.0 (17 Dec 2026)

Added
- Phase 3 prose guideline extraction (`prose-steps/extract_prose_steps.py`, prompt prose-v3, Bedrock Claude Haiku 4.5). Scope 737 guidelines. Output written for 734 (730 with units). 3 WHO guidelines (959, 1400, 878) were not finished at the USD 244 budget stop.
- Extracted: 194,328 recommendation units, 152,770 links, 41,869 thresholds. By source (guidelines / units): NICE 339 / 46,474; WHO 265 / 98,212; SIGN 73 / 14,980; ESC 31 / 32,140; ICMR 25 / 2,073; NCCN 1 / 449.
- Spend: full run USD 244.51; pilot and prose-v3 re-checks about USD 10.8; total about USD 255.3.
- Neon load (`prose-steps/ingest_prose_kg.py`, ingest run 5): counts match the files for every source, 0 orphan links. A 10-guideline reload (ingest run 6) left all row counts and content fingerprints unchanged.
- `prose-steps/PROSE_PILOT_REPORT.md`, `prose-steps/PROSE_FULL_REPORT.md`, `prose-steps/fetch_full_texts.py`, `prose-steps/kg_counts.py`, `prose-steps/kg_schema_v1_2.sql`.

Changed
- kg schema v1.2 (additive): `kg.units` gains `recommendation_strength`, `strength_raw`, `evidence_level`, `section_heading`, `rec_id`.
- kg totals: kg.units 266,366 (72,038 existing + 194,328 recommendation); kg.unit_links 193,770 (41,000 existing + 152,770 prose); kg.thresholds 41,869.
- README: Phase 3 section, kg counts, layout.

Not changed
- The 72,038 existing units, 41,000 existing links, and all Phase 2B binding tables (9,655 concepts, 87,642 mentions, 65,137 bindings, 300 review queue rows).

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
