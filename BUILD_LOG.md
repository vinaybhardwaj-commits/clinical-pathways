# Build log

All times are IST (UTC+5:30).

## 19 Dec 2026: v0.7.5 ADA Standards of Care 2027 Section 9

- Extracted the PDF with poppler (`pdftohtml -xml` for prose, headings and recommendations; `pdftotext -bbox` for the rotated tables). 48 recommendations match the recommendation list of the earlier lemma-ada pass by id. Figures 9.1 to 9.6 were transcribed by hand (`ada/s9_figures.json`).
- Loaded source 24, pathway 1634, ingest run 10: 246 lines. Precedence renumbered in one transaction (first try failed on a unique clash with a temporary value; rolled back; reran with 1000).
- Binding runs 12 (lexicon and alias) and 13 (RxNorm 12_26 drug re-bind). A rerun of the lexicon after the RxNorm pass made 7 duplicate mentions on spans the RxNorm pass already held; the 7 rows were deleted and the lexicon now skips spans already tagged. Reruns then changed nothing.
- PDF to R2 with the manifest line added. Not committed to git.

## 17 Dec 2026, 20:45 to 21:50: v0.7.0 Even OPD protocols, governance metrics and code tagging

- Read both Google Docs through the Drive and Docs connectors. The protocols doc is too large for Markdown export, so its structure came from the Docs API JSON (headings, bullets, table rows).
- Ingest run 8: 42 pathways and 3,217 text lines. Ingest run 9: re-load with 1,408 image lines (4,625 lines in total). Counts verified: 42 pathways, 4,625 criteria, 42 pathway units, 4,625 contains links.
- 150 of 152 images downloaded; four Sonnet 5.5 agents transcribed 38 each. 8 not loaded (2 not downloadable, 6 photos or logos).
- Binding run 9: lexicon dry runs and a 30-item spot check before writing; generic words added to the stop list. An empty first run (8) failed on the mentions origin check and was deleted before rerun.
- db/export refreshed after the load.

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

## 17 Dec 2026, 09:05 to 12:35: Phase 3 prose guideline extraction

- 09:05 to 09:25: prose-gap audit and pilot on 12 guidelines (prose-v1, prose-v2). Pilot spend about USD 5.5. Report: `prose-steps/PROSE_PILOT_REPORT.md`.
- 09:48 to 09:49: `prose-steps/fetch_full_texts.py` pulled full R2 PDF texts (no 400k cap) for truncated documents; missing texts were backfilled.
- 09:57 to 10:02: prose-v3 re-check on the same 12 guidelines (USD 2.754 and USD 2.525).
- 10:26: full run started with 32 workers and page triage for PDFs over 400k chars. 11:49: budget stop at USD 244.01 (projected USD 256.80). Full-run spend USD 244.51. Output written for 734 of 737 guidelines; WHO 959 (55 partial chunks), 1400 and 878 not finished.
- 10:34: kg schema v1.2 applied (additive columns on kg.units). 10:35: load test of 40 guidelines (ingest run 3).
- 11:50: first full load (ingest run 4) stopped before the end. 12:00 to 12:23: full load (ingest run 5) of 734 files: 194,328 units, 152,770 links, 41,869 thresholds. Verification: exact match per source, 0 orphan links.
- 12:27: idempotency reload of 10 guidelines (ingest run 6). Row counts and content fingerprints unchanged.
- kg totals: units 266,366; unit_links 193,770; thresholds 41,869. Phase 2B tables unchanged.
- Report: `prose-steps/PROSE_FULL_REPORT.md`. Version 0.4.0.

## 17 Dec 2026, 12:39 to 12:55: Phase 3 resumed run, final 3 WHO guidelines

- Vinay approved finishing WHO 959, 1400 and 878.
- 12:39: first launch with the system `python3` failed on every Bedrock call (`boto3` not installed there). No chunk processed or charged. Stopped; saved 959 chunks checked unchanged.
- 12:44 to 12:47: relaunched with the cdmss-cohort-runner venv Python, 32 workers, `--budget-usd 25`. 959 resumed from its 55 saved chunks. All 3 finished in 180 s. New spend USD 7.404.
- Added: 959: 903 units, 644 links, 351 thresholds; 1400: 1,058 units, 816 links, 417 thresholds; 878: 1,684 units, 1,429 links, 496 thresholds. Total 3,645 units, 2,889 links, 1,264 thresholds.
- Ingest run 7 loaded only the 3 new files (37 s). Verification over all 737 files: exact match per source, 0 orphan links, 0 orphan thresholds. Prior data fingerprints unchanged.
- Totals for 737 of 737: 197,973 units, 155,659 links, 43,133 thresholds. kg.units 270,011; kg.unit_links 196,659; kg.thresholds 43,133.
- Report: `prose-steps/PROSE_FULL_REPORT.md`. Version 0.4.1.

## 17 Dec 2026, about 13:00 to 18:40: TOP-14 terminology v2 and TOP-15 cleanup and prose concept binding

- TOP-15 cleanup: curated ACR procedure map loaded (run 2, USD 1.03); 6,012 gated flow nodes re-triaged and 3,237 re-bound (run 3, USD 6.58). Both idempotent; 0 orphans. kg after cleanup: 10,468 concepts, 92,312 mentions, 82,605 bindings.
- Prose binding pilot on 500 texts: 81.7% bound, 45.6% accepted, USD 0.53. Projection USD 84 expected.
- TOP-14: SNOMED CT RF2 2025-12-01 and LOINC 2.83 archived to R2; terminology.db v2 built 16:37 IST (684 MB) and verified.
- 16:40 to 17:41: full prose extraction, 132 shards, 183,584 of 183,585 texts, USD 53.79 (a stall at shard 23 was fixed with socket timeouts and resumed from saved shards).
- 17:42 to 18:08: 68,201 unique pairs; candidates (4 processes) then Haiku picks, USD 29.73. Then a resume for 34 missing picks, USD 0.02. Full run USD 83.54.
- `prose_binding.py load --dry-run`, load, verify; a second load and verify gave identical results (idempotent); 0 orphans. 362,617 mentions, 281,758 bindings (166,263 accepted, 115,495 needs_review).
- kg totals: concepts 24,025; concept_synonyms 53,966; mentions 454,929; mention_concepts 364,363; binding_runs 4. Accepted concepts linking 2+ sources: 4,935.
- Review sample `ontology/prose_review_sample_100.csv`; spot check 21/25 accepted correct. Report: `ontology/PROSE_BINDING_REPORT.md`. Version 0.5.0.

## 17 Dec 2026, about 19:00 to 20:35: RxNorm 12_26 upgrade and kg enrichment v0.6.0

- 19:00 to 19:47: read-only kg enrichment audit (`ontology/KG_ENRICHMENT_AUDIT.md`).
- 19:42: terminology.db rebuilt with RxNorm 12_26 from BigQuery (`ontology/upgrade_rxnorm_bq.py`; 93,554 RxNorm concepts, 765.5 MB).
- 19:50: schema v1.3 applied; before snapshot `ontology/kg_enrich_v060/before.json`.
- 19:55 to 20:10: Pass 2 candidates and Haiku picks (286 calls, USD 2.7648). A first launch with system `python3` returned no picks (`boto3` missing); rerun with the kx-ip venv site-packages. Precision guards added after sampling (abbreviation collisions such as GDP and ICE, ICD-10-CM poisoning codes, LOINC picks, umbrella fallbacks).
- 20:11: Pass 2 load (run 5): 1,233 bindings; dry re-run 0 actions.
- 20:13: Pass 3A (run 6): 1,611 noise bindings rejected; re-run 0 changes.
- 20:15 to 20:27: Pass 3B: 2,000 pairs judged (USD 0.6809); raw spot check showed rejects too aggressive, so a second exactness check (USD 0.1714) and conservative overrides were added; apply (run 7) promoted 29,394 and rejected 7,389 mentions; re-run 0 changes.
- 20:28 to 20:30: Pass 1 hierarchy load (about 70 s); re-run inserted nothing.
- 20:25 to 20:30: integrity checks (0 orphans, 0 mentions with 2+ primaries), roll-up checks, after snapshot.
- Total LLM spend USD 3.6171 (cap USD 25). Report: `ontology/KG_ENRICHMENT_V060_REPORT.md`. Version 0.6.0.

## Open items


- `db/export/` holds the 16 Dec export of `sources` and `pathways` only. The flowchart tables and `kg` are not in the export yet.
- Prose binding: 115,495 needs_review bindings and the 100-row prose review sample await clinician review. Tier 1 programmatic noise was rejected in v0.6.0.
- 106,828 needs_review primaries remain (37,450 in triaged keep_review pairs, the rest in 34,429 untriaged long-tail pairs). Tier 2 generic terms (bare treatment, therapy, assessment) not yet handled.
- 780 intermediate ATC groups have code-only names.

## 17 Dec 2026, 21:45-22:45 IST: v0.7.1
- Binding run 10: Even drug re-bind against RxNorm 12_26 (lane even-drug-rebind, claude-sonnet-5-5, Max). Commit 0868120.
- Binding run 11: Even code review applied (lane even-code-review, claude-fable-5-1, Max; decisions file reviewed by the orchestrator on a 30-row sample). Both scripts idempotent.
