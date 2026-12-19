# Changelog

## 0.7.6 (19 Dec 2026)

Added
- Lemma rulebook CQL v0.5.0: ADA Standards of Care 2027 Section 9 review with V's 19 Dec rulings. New rules RD1 (SGLT2i or GLP-1 RA in T2D with CVD or HF; suppressed by endocrinology or IM, not cardiology), RD2 (oral steroid in diabetes without glucose plan, T1), RD3a/b (pioglitazone T1, saxagliptin/alogliptin T2 with heart failure), RD4 (glibenclamide at 65+ or eGFR <60, T1), RD5 (metformin >1000 mg/day at eGFR 30-44), RD6 (shadow), RD8, RD9 (deintensification, shadow), RD10a/b (SGLT2i counselling; stop before surgery, T1), RD11 (glucagon line on 5d), RD12, RD15 (insulin start while metformin/SGLT2i/GLP-1 RA stopped). 482 definitions, 0 errors; 403/403 tests; probes v040, v041, v050, v050b pass, v042 38/39 (V3a pre-existing).

Changed
- 5d covered only by a stop without a same-drug re-draft, or a lower dose. C9 CKD confirmed by N18, UACR >=20, or two eGFR <60 at least 90 days apart with the latest <60. Planned Pregnancy Stated reads the answer value. New value sets (sulfonylurea, glibenclamide, glp1ra, dpp4i, dpp4i-hf-risk, pioglitazone, insulin, glucagon); NPH 1605101, voglibose 1163442006, local pulse-ingredient codes for remogliflozin and voglibose. Two Opus refute rounds.

## 0.7.5 (19 Dec 2026)

Added
- ADA Standards of Care in Diabetes 2027, Section 9 (Diabetes Care 2027;50 Suppl 1:S209-S246) as source id 24, with permission (Even holds ADA's permission, stated by V, 19 Dec 2026). Pathway 1634; 246 lines (48 recommendations, 92 prose, 18 table rows, 71 figure nodes, 4 flows, captions and notes); ingest run 10. `ada/`.
- Code tagging of the ADA lines (binding runs 12 and 13, no LLM): 2,354 accepted and 306 needs_review primary bindings. Second runs of the loader and all three binders: 0 changes.
- PDF uploaded to R2 (`projects/clinical-pathways/ada/`), added to `r2/manifest.csv`.

Changed
- `kg.source_precedence`: Even 1, ICMR 2, ADA 3, NICE 4, SIGN 5, WHO 6, ESC 7, NCCN 8, ACR 9 (NICE, SIGN, WHO, ESC, NCCN, ACR each one lower). `ontology/apply_schema.py` seeds the new numbers.

## 0.7.4 (19 Dec 2026)

Added
- Lemma rulebook CQL v0.4.2: first acute-care batch from V's 18 Dec rulings. New rules RA1-RA4, RA6 (steroid arm), RA8, RA9, RA16, RA17, RA21, RA24, RA25, RA30, RA31a/b, RA34, RA37; sinusitis and mild-diarrhoea arms of R1j; 1b fallback lists (unsafe in pregnancy, avoid under 18) unioned with even-ddi's lists. 392 definitions, 0 errors (translator 4.7.0), 264/264 tests, refuter probes v031/v040/v041 all pass, v042 38/39 (H1, flag only).
- Three refute rounds (Opus 5.5): v0.4.0 D1-D6 (positive hCG covered A37, stale LMP read as pregnancy, vitamin D nmol/L read as ng/mL, rabies on any open wound, platelet unit guessed, old dengue antibody as dengue today), v0.4.1 N1/N3/N5 (frequency-only lines lost change detection, old positive hCG beat a later negative or period, hCG cut-off ignored unit). All fixed in v0.4.2.

Changed
- C15 age above 55. viral-urti: 66 bacterial SNOMED codes and J20.0-J20.2 removed. fever-dx: R50.83 removed. animal-bite: no subsequent-encounter or sequela codes. "Freq" is daily-equivalent. Every condition read ignores refuted and entered-in-error. Value sets at 0.4.2.

## 0.7.3 (18 Dec 2026)

Changed
- Lemma rulebook CQL v0.3.2 with V's clinical rulings: cardiology visit in the last year suppresses C8, C11, C12, C14; post-MI beta blocker checked only with HFrEF; improving HbA1c no longer suppresses C9. Recompiled (0 errors), 74/74 tests pass.

## 0.7.2 (18 Dec 2026)

Added
- `lemma/cql/`: Lemma rulebook in CQL v0.3.1 with compiled ELM (translator 4.7.0, 0 errors), 69 FHIR R4 value sets (new: stroke-tia), the ranker and suppression spec, and a cql-execution test harness (70/70 pass) plus the refuter's 18 probes. Fixes review findings F1-F7 and refuter defects D1-D13; see `lemma/cql/README.md`.

## 0.7.1 (17 Dec 2026)

Added
- Drug re-bind of the Even lines against full RxNorm 12_26 (binding run 10, `even/protocols/bind_even_rxnorm.py`, report `RXNORM_REBIND_17DEC.md`; Sonnet 5.5 builder lane). Even drug bindings: accepted 1,142 -> 2,066, needs_review 1,036 -> 279. 156 new mentions, 208 new concepts, 230 new relations (ATC classes). Second run: 0 changes.
- Review of every remaining needs_review binding on Even lines (binding run 11, `even/protocols/apply_code_review.py`, decisions in `code_review_17dec.tsv`; Fable 5.1 reviewer lane, 30-row orchestrator spot check). 1,140 decisions: 739 accepted, 397 rejected, 4 left needs_review (PCS/MCS rows: the PROM instrument is never named). Second run: 0 changes.

Changed
- Even lines now: 11,178 accepted, 4 needs_review, 422 rejected bindings.
- kg.mentions 465,379 -> 465,535; kg.concepts 43,199; kg.concept_relations 95,500; kg.mention_concepts 376,004 -> 376,193 (253,214 accepted, 107,651 needs_review, 15,328 rejected).

Not covered
- Cilnidipine, teneligliptin and glibenclamide appear in no Even protocol line. Aceclofenac appears only in the governance doc's prescription-checker shadow report, which is not loaded as criteria.

## 0.7.0 (17 Dec 2026)

Added
- Even OPD protocols and governance metrics from Google Docs (*Clinical Protocols at EVEN -FINAL*; *Clinical Gov Metrics - Monitoring*, 13 Dec version): 42 pathways (ids 1550 to 1591, source 22), 4,625 even_criterion units (3,195 protocol lines, 1,408 image lines, 22 governance rows), 42 pathway units, 4,625 contains links. Ingest runs 8 and 9. `even/protocols/`.
- Image transcription of 144 of 152 protocol images by four Sonnet 5.5 agents, kept word for word with image number, kind and title (`even/protocols/image_transcriptions/`).
- Code tagging of the Even lines (binding run 9, no LLM): even-lexicon-v1 10,060 mentions (8,458 accepted, 1,602 needs_review) and even-alias-v1 390 mentions (accepted). 3,516 lines carry a code.
- `lemma/lemma_rule_sources.csv`: Lemma nudge rules mapped to Even and guideline citations.

Changed
- pathways 1,371 -> 1,413; kg.units 270,011 -> 274,678; kg.unit_links 196,659 -> 201,284; kg.mentions 454,929 -> 465,379; kg.mention_concepts 365,554 -> 376,004 (251,551 accepted, 109,544 needs_review, 14,909 rejected).
- `db/export/` refreshed on 17 Dec 2026 (8 sources, 1,413 pathways).

## 0.6.0 (17 Dec 2026)

Added
- RxNorm upgrade to the 12_26 monthly release from `bigquery-public-data.nlm_rxnorm` (`ontology/upgrade_rxnorm_bq.py`): 93,554 RxNorm concepts (was 27,403), 343,613 relations, ATC and SNOMED CT US cross-references (`rxnorm_xref`), semantic types. Raw exports archived in R2. `ontology/TERMINOLOGY_V2_REPORT.md`.
- kg schema v1.3 (`ontology/schema_v1_3.sql`, additive): `kg.binding_status_log` audit trail of every status change; concept system `ATC`.
- kg enrichment audit (`ontology/KG_ENRICHMENT_AUDIT.md`, `ontology/kg_enrichment_audit.json`, `ontology/audit/`).
- `ontology/kg_enrich_v060.py` with three passes, run in order Pass 2, Pass 3, Pass 1:
  - Pass 2 drug, drug class and regimen re-bind (binding run 5): 22,032 mentions in scope; 1,233 bindings written; 760 unbound mentions bound (110 accepted, 650 needs_review); 473 needs_review upgraded to accepted (431 to a better concept). Accepted bindings never touched. USD 2.76.
  - Pass 3A Tier 1 programmatic noise (run 6, no LLM): 1,611 bindings rejected (841 accepted, 770 needs_review); list in `ontology/pass3a_rejected_noise.csv`.
  - Pass 3B needs_review pair triage (run 7): top 2,000 (query, concept) pairs (74,233 mentions) judged by Haiku with a second exactness check and conservative overrides. 720 pairs promoted (29,394 mentions accepted), 227 rejected (7,389 mentions), 1,053 kept for review. Spot check: promote 23/25, reject 22/25. `ontology/pass3b_pair_triage_2000.csv`. USD 0.85.
  - Pass 1 hierarchy (no LLM): 14,443 SNOMED ancestor concepts, 59,738 SNOMED is_a edges and 29,393 defining-attribute edges (source `snomed_rf2_20251201`); 151 RxNorm edges (direction verified), 2,224 ATC concepts with 1,428 `in_atc_class` and 2,210 ATC is_a edges, 2,342 RxNorm -> SNOMED `same_as` edges with 2,125 bridged SNOMED concepts (source `rxnorm_bq_12_26`).
- Verification scripts `ontology/kg_v060_snapshot.py`, `ontology/kg_v060_integrity.py`, `ontology/kg_v060_rollup.py`; outputs in `ontology/kg_enrich_v060/`. Report `ontology/KG_ENRICHMENT_V060_REPORT.md`, numbers `ontology/kg_enrichment_v060_stats.json`.

Changed
- kg totals: concepts 24,025 -> 42,991 (ATC 2,224 new); concept_synonyms 53,966 -> 82,526; concept_relations 3,395 -> 95,270; mention_concepts 364,363 -> 365,554 (242,703 accepted, 107,942 needs_review, 14,909 rejected); mentions with an accepted primary 211,083 -> 240,219; unbound mentions 99,642 -> 98,882; binding_runs 7.
- Cross-source overlap (accepted): 13,094 concepts; 5,342 link 2+ sources, 2,875 3+, 1,535 4+, 309 6+, 26 all 8.
- Roll-ups now work through the hierarchy: Diabetes mellitus 1,686 mentions in 8 sources; Viral hepatitis 824 in 5; beta-blockers (SNOMED + ATC C07) 720 in 6; statins (SNOMED + ATC C10AA) 645 in 5.
- Verified: 0 orphans, 0 mentions with more than one primary binding, idempotent re-runs. Total LLM spend USD 3.62.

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
