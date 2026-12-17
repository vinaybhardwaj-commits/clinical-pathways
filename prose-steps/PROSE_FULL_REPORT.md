# Prose guideline extraction, full run (TOP-13, Phase 3)

Date: 17 Dec 2026 (IST). Prompt version: prose-v3. Model: Bedrock Claude Haiku 4.5 (`global.anthropic.claude-haiku-4-5-20251001-v1:0`).
Repo version: 0.4.1. Neon kg schema: v1.2.

## 1. Summary

- **Scope:** 737 guidelines (`audit/full_run_scope.json`): Tier A prose-only 547, backfilled-text 62, Tier B ESC/WHO/SIGN with flowcharts 128.
- **Output written:** 737 of 737 `full_out/<id>.kg.json` files. 733 of them have at least one unit. 4 NICE guidelines produced 0 units (see caveats).
- **History:** the first full run stopped at its USD 244 budget stop with 734 output files. 3 WHO guidelines (959, 1400, 878) were left. At that point earlier status notes said "736 of 737, 1 left", but the files showed 734 outputs and 3 unfinished. On 17 Dec 2026 Vinay approved finishing the 3, and a resumed run (12:44 to 12:47 IST, 32 workers, USD 25 cap) completed them.
- **Extracted and loaded:** 197,973 recommendation units, 155,659 links (unique `link_uid`; 156,109 raw links in the files, 450 duplicates collapsed), 43,133 thresholds.
- **Schema pass rate:** 97.61% of chunks passed validation on the first model answer (18,696 of 19,154). 99.81% were valid after retries or salvage (19,117 of 19,154). 0 chunks failed.
- **Spend:** full run USD 244.51 plus resumed run USD 7.40 = USD 251.91 for extraction. Pilot and v3 re-checks about USD 10.8. Total about USD 262.7 (section 5).
- **Neon:** loaded by `ingest_prose_kg.py` (ingest run 5 for 734 files, ingest run 7 for the 3 new files). Counts match the files exactly for every source. Orphan links: 0. Orphan thresholds: 0. Idempotency checked on a 10-guideline reload (section 4).

## 2. Guidelines by source

| Source | In scope | Output files | With units | Units | Links (unique) | Thresholds |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| NICE | 339 | 339 | 335 | 46,474 | 37,116 | 7,884 |
| WHO | 268 | 268 | 268 | 101,857 | 78,919 | 23,012 |
| SIGN | 73 | 73 | 73 | 14,980 | 11,594 | 3,217 |
| ESC | 31 | 31 | 31 | 32,140 | 25,698 | 8,437 |
| ICMR | 25 | 25 | 25 | 2,073 | 1,865 | 546 |
| NCCN | 1 | 1 | 1 | 449 | 467 | 37 |
| **Total** | **737** | **737** | **733** | **197,973** | **155,659** | **43,133** |

### The 3 resumed WHO guidelines

All three are Tier A WHO documents and were the last three in the run order (`audit/full_run_order.json`, positions 735 to 737 of 737). The first run's budget stop fired at "spent 244.01 projected 256.80 budget 244.00".

| id | Guideline | Chunks | Units | Links (unique) | Thresholds | Cost USD (incl. earlier chunks) |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 959 | WHO consolidated guidelines on tuberculosis: module 4: treatment and care | 275 (55 reused from the first run) | 903 | 644 | 351 | 2.206 |
| 1400 | WHO consolidated guidelines on tuberculosis: module 4: treatment and care, 2nd edition | 316 | 1,058 | 816 | 417 | 2.603 |
| 878 | WHO guidelines for malaria | 442 | 1,684 | 1,429 | 496 | 3.227 |
| **Total** | | **1,033** | **3,645** | **2,889** | **1,264** | **8.036** |

The resumed run spent USD 7.404 of new money. The other USD 0.632 was spent in the first run on the 55 saved chunks of 959, which the resumed run reused from `full_out/_chunks/`.

Run note: the first launch of the resumed run used the system `python3`, which has no `boto3`, so every Bedrock call failed and no chunk was processed or charged. It was stopped after about 5 minutes, and the saved 959 chunks were checked unchanged against a backup. The run was relaunched with `/home/box/shared/cdmss-cohort-runner/.venv/bin/python` and finished in 180 s.

## 3. Extraction quality signals (from `full_out/*.kg.json` stats, all 737)

- Chunks: 19,154.
- Quote grounding: 149,672 exact, 43,774 partial, 4,527 not found.
- Units with numbers not grounded in the source text: 742.
- Isolated units (no link): 27,000.
- Graded units (strength or evidence recorded): 41,238.
- Unit kinds: action 110,639; condition 32,523; test 27,215; decision 19,166; symptom 4,673; outcome 3,757.
- Node class: clinical 175,971; administrative 22,002.
- Recommendation strength: not_stated 156,723; strong 24,969; conditional 13,816; against 2,453; null 12.
- Link types in files: flow 140,739; alternative 14,111; exception 1,259. In Neon after dedupe: flow 140,406; alternative 13,994; exception 1,259.
- NICE numbered recommendations found in text: 17,364.

## 4. Neon kg load and verification

Schema v1.2 (`kg_schema_v1_2.sql`, additive) adds five columns to `kg.units`: `recommendation_strength`, `strength_raw`, `evidence_level`, `section_heading`, `rec_id`. Prose units use `unit_type='recommendation'` and uid `<SRC>:<pathway_id>:recommendation:prose-v3-...`.

Load history:
- Ingest run 3: load test of 40 guidelines (3,335 prose units). `ended_at` is null.
- Ingest run 4: first full load, stopped before the end (`ingest_run0_interrupted.log`, `ended_at` null).
- Ingest run 5: full load of 734 files, 12:00 to 12:23 IST, 1,381 s. `audit/load_result_run1.json`: `exact_match: true`, 0 orphans, 0 deactivated units, 0 stale links removed.
- Ingest run 6: idempotency reload of 10 guidelines.
- Ingest run 7: load of only the 3 new guidelines (959, 1400, 878) from `audit/resume3_subset/`, 37 s, exit 0. Sent 3,645 units, 2,889 links, 1,264 thresholds; 0 deactivated units, 0 stale links removed (`audit/load_result_resume3.json`).

Counts before the first full load, after it (v0.4.0), and after the 3 resumed guidelines (v0.4.1):

| kg table | Before full load | After 734 (v0.4.0) | After 737 (v0.4.1) |
| --- | ---: | ---: | ---: |
| kg.units | 75,373 (72,038 existing + 3,335 prose from the load test) | 266,366 (72,038 existing + 194,328 prose) | 270,011 (72,038 existing + 197,973 prose) |
| kg.unit_links | 42,680 (41,000 existing + 1,680 from prose units) | 193,770 (41,000 existing + 152,770 prose) | 196,659 (41,000 existing + 155,659 prose) |
| kg.thresholds | 429 (prose, load test) | 41,869 (all prose) | 43,133 (all prose) |
| kg.concepts | 9,655 | 9,655 | 9,655 |
| kg.concept_synonyms | 20,405 | 20,405 | 20,405 |
| kg.concept_relations | 3,395 | 3,395 | 3,395 |
| kg.mentions | 87,642 | 87,642 | 87,642 |
| kg.mention_concepts | 65,137 (35,737 accepted, 29,400 needs_review) | 65,137 | 65,137 (35,737 accepted, 29,400 needs_review) |
| kg.binding_review_queue | 300 | 300 | 300 |
| kg.ingest_runs | 3 | 6 | 7 |

Checks after the 3-guideline load:
- `ingest_prose_kg.py --dir full_out --verify-only` over all 737 files: per-source units, links and thresholds in Neon equal the file counts for all 6 sources. `exact_match: true` (`audit/verify_after_resume3.json`).
- Orphan links in all of kg: 0. Orphan thresholds: 0. Prose links to another pathway or an inactive unit: 0.
- Output files: 737, equal to the 737 ids in scope. Prose pathways in Neon: 733 (the 4 zero-unit guidelines add no rows).
- Prior data untouched: content fingerprints of the 72,038 non-prose units and 41,000 non-prose links are identical before and after, and all of them still carry `ingest_id = 1`. The 194,328 prose units, 152,770 prose links and 41,869 thresholds loaded earlier have identical fingerprints too (`audit/fingerprint_before_resume3.json`, `audit/fingerprint_prev_prose_after_resume3.json`). Concepts, synonyms, relations, mentions, mention_concepts and the review queue are identical. The Phase 2B status split is unchanged.
- Prose units by ingest run: run 5: 193,756; run 6: 572; run 7: 3,645.

Idempotency (checked at v0.4.0): re-loaded a 10-guideline subset (`audit/idem_subset/`: 10, 620, 925, 1004, 1081, 1109, 1138, 1146, 1286, 1375; 572 units, 417 links, 175 thresholds) as ingest run 6, exit 0, 16 s.
- Row counts were identical before and after, except `kg.ingest_runs` 5 to 6 (the new run record).
- Content fingerprints (md5 over all rows) were identical before and after for non-prose units, non-prose links, prose units, prose links, thresholds, concepts, concept synonyms, concept relations, mentions, mention_concepts and binding_review_queue (`audit/fingerprint_before_idem.json`, `audit/fingerprint_after_idem.json`). The prose fingerprints leave out `ingest_id`, which the reload updates.

## 5. Spend

| Item | USD |
| --- | ---: |
| Pilot (prose-v1, prose-v2, re-runs, test calls), from `PROSE_PILOT_REPORT.md` | about 5.5 |
| prose-v3 re-check on 12 guidelines (`pilot_out_v3`) | 2.754 |
| prose-v3 re-check repeat (`pilot_out_v3b`) | 2.525 |
| Full run, 734 outputs (`audit/full_run_progress_734.json`, 51,452,956 input and 38,611,550 output tokens) | 244.511 |
| Resumed run, 3 WHO guidelines (`resume3_run.log`, 2,410,926 input and 998,585 output tokens) | 7.404 |
| **Total** | **about 262.7** |

The full-run figure includes about USD 0.63 for the 55 partial chunks of guideline 959. The failed first launch of the resumed run made no successful Bedrock calls.

## 6. Caveats

- 4 NICE guidelines have output files with 0 units: 1375 (DG47, terminated assessment; its whole 1,074-char text was skipped as references), 767 (CG111), 777 (CG126) and 1109 (NG244). They are worth a look if their recommendations matter.
- Most prose units have strength `not_stated` (156,723 of 197,973).
- 27,000 units are isolated, and 4,527 quotes were not found verbatim in the source chunk.
- Prose units are not yet bound to concepts. Phase 2B binding covered the earlier 28,192 units only.
- Ingest runs 3 and 4 have no `ended_at`; later runs superseded them.

## Files

- `extract_prose_steps.py` (prose-v3 extractor), `extract_prose_steps_v2.py` (pilot version), `fetch_full_texts.py`, `revalidate.py`.
- `ingest_prose_kg.py` (idempotent Neon loader, `--verify-only`), `kg_counts.py`, `kg_schema_v1_2.sql`.
- `audit/`: scope and order files, kg counts before and after each load, load results, verify output, idempotency subset and fingerprints, resumed-run records.
- Raw outputs (`full_out/`, `full_texts/`, `backfill_texts/`) stay on the box and are not in Git.
