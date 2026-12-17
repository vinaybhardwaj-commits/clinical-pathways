# Prose guideline extraction, full run (TOP-13, Phase 3)

Date: 17 Dec 2026 (IST). Prompt version: prose-v3. Model: Bedrock Claude Haiku 4.5 (`global.anthropic.claude-haiku-4-5-20251001-v1:0`).
Repo version: 0.4.0. Neon kg schema: v1.2.

## 1. Summary

- **Scope:** 737 guidelines (`audit/full_run_scope.json`): Tier A prose-only 547, backfilled-text 62, Tier B ESC/WHO/SIGN with flowcharts 128.
- **Output written:** 734 `full_out/<id>.kg.json` files. 730 of them have at least one unit. 4 NICE guidelines produced 0 units (see caveats).
- **Not finished:** 3 WHO guidelines were not completed when the run hit its USD 244 budget stop (details in section 2). Earlier status notes said "736 of 737, 1 left". The files on disk show 734 outputs and 3 unfinished.
- **Extracted and loaded:** 194,328 recommendation units, 152,770 links (unique `link_uid`; 153,217 raw links in the files, 447 duplicates collapsed), 41,869 thresholds.
- **Schema pass rate:** 97.54% of chunks passed validation on the first model answer. 99.80% were valid after retries or salvage (18,085 of 18,121 chunks). 0 chunks failed.
- **Spend:** full run USD 244.51. Pilot and v3 re-checks about USD 10.8. Total about USD 255.3 (section 5).
- **Neon:** loaded by `ingest_prose_kg.py` (ingest run 5). Counts match the files exactly for every source. Orphan links: 0. Idempotency checked on a 10-guideline reload (section 4).

## 2. Guidelines by source

| Source | In scope | Output files | With units | Units | Links (unique) | Thresholds |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| NICE | 339 | 339 | 335 | 46,474 | 37,116 | 7,884 |
| WHO | 268 | 265 | 265 | 98,212 | 76,030 | 21,748 |
| SIGN | 73 | 73 | 73 | 14,980 | 11,594 | 3,217 |
| ESC | 31 | 31 | 31 | 32,140 | 25,698 | 8,437 |
| ICMR | 25 | 25 | 25 | 2,073 | 1,865 | 546 |
| NCCN | 1 | 1 | 1 | 449 | 467 | 37 |
| **Total** | **737** | **734** | **730** | **194,328** | **152,770** | **41,869** |

Unfinished guidelines. All three are Tier A WHO documents and the last three in the run order (`audit/full_run_order.json`, positions 735 to 737 of 737):

| id | Guideline | Full text (chars) | State at budget stop |
| --- | --- | ---: | --- |
| 959 | WHO consolidated guidelines on tuberculosis: module 4: treatment and care | 2,000,640 | Partly extracted: 55 chunk results saved in `full_out/_chunks/` (about USD 0.63), no `.kg.json` assembled |
| 1400 | WHO consolidated guidelines on tuberculosis: module 4: treatment and care, 2nd edition | 2,353,740 | Not started |
| 878 | WHO guidelines for malaria | 2,777,526 | Not started |

The budget stop fired at "spent 244.01 projected 256.80 budget 244.00". The three documents hold about 7.1M chars together. Finishing them needs a raised budget and a resume of the run; this was not done here.

## 3. Extraction quality signals (from `full_out/*.kg.json` stats)

- Chunks: 18,121 in the 734 output files (18,176 chunk files including the 55 partial 959 chunks).
- Quote grounding: 146,538 exact, 43,368 partial, 4,422 not found.
- Units with numbers not grounded in the source text: 725.
- Isolated units (no link): 26,425.
- Graded units (strength or evidence recorded): 40,582.
- Unit kinds: action 108,741; condition 31,850; test 26,802; decision 18,709; symptom 4,657; outcome 3,569.
- Node class: clinical 172,547; administrative 21,781.
- Recommendation strength: not_stated 153,734; strong 24,692; conditional 13,475; against 2,415; null 12.
- Link types in files: flow 138,222; alternative 13,818; exception 1,177. In Neon after dedupe: flow 137,892; alternative 13,701; exception 1,177.
- NICE numbered recommendations found in text: 17,347.

## 4. Neon kg load and verification

Schema v1.2 (`kg_schema_v1_2.sql`, additive) adds five columns to `kg.units`: `recommendation_strength`, `strength_raw`, `evidence_level`, `section_heading`, `rec_id`. Prose units use `unit_type='recommendation'` and uid `<SRC>:<pathway_id>:recommendation:prose-v3-...`.

Load history:
- Ingest run 3: load test of 40 guidelines (3,335 prose units). `ended_at` is null.
- Ingest run 4: first full load, stopped before the end (`ingest_run0_interrupted.log`, `ended_at` null).
- Ingest run 5: full load of 734 files, 12:00 to 12:23 IST, 1,381 s. `audit/load_result_run1.json`: `exact_match: true`, 0 orphans, 0 deactivated units, 0 stale links removed. The log has no errors and ends with the result JSON.

Counts before the full load (`audit/kg_counts_before.json`, 11:50 IST) and after (`audit/kg_counts_after.json`):

| kg table | Before | After |
| --- | ---: | ---: |
| kg.units | 75,373 (72,038 existing + 3,335 prose from the load test) | 266,366 (72,038 existing + 194,328 prose) |
| kg.unit_links | 42,680 (41,000 existing + 1,680 from prose units) | 193,770 (41,000 existing + 152,770 prose) |
| kg.thresholds | 429 (prose, load test) | 41,869 (all prose) |
| kg.concepts | 9,655 | 9,655 |
| kg.concept_synonyms | 20,405 | 20,405 |
| kg.concept_relations | 3,395 | 3,395 |
| kg.mentions | 87,642 | 87,642 |
| kg.mention_concepts | 65,137 (35,737 accepted, 29,400 needs_review) | 65,137 (35,737 accepted, 29,400 needs_review) |
| kg.binding_review_queue | 300 | 300 |
| kg.ingest_runs | 3 | 5 (6 after the idempotency reload) |

Checks after the load:
- `ingest_prose_kg.py --verify-only`: per-source units, links and thresholds in Neon equal the file counts for all 6 sources. `exact_match: true`.
- Orphan links in all of kg: 0. Prose links to another pathway or an inactive unit: 0. Orphan thresholds: 0. Mentions without a unit: 0. mention_concepts without mention or concept: 0.
- Existing rows: all 72,038 non-prose units and 41,000 non-prose links still carry `ingest_id = 1`. The Phase 2B tables kept their counts and status split. Prose units carry `ingest_id = 5`. No mentions point at prose units yet.
- Prose pathways in Neon: 730 (the 4 zero-unit guidelines add no rows).

Idempotency: re-loaded a 10-guideline subset (`audit/idem_subset/`: 10, 620, 925, 1004, 1081, 1109, 1138, 1146, 1286, 1375; 572 units, 417 links, 175 thresholds) as ingest run 6, exit 0, 16 s.
- Row counts were identical before and after, except `kg.ingest_runs` 5 to 6 (the new run record).
- Content fingerprints (md5 over all rows) were identical before and after for non-prose units, non-prose links, prose units, prose links, thresholds, concepts, concept synonyms, concept relations, mentions, mention_concepts and binding_review_queue (`audit/fingerprint_before_idem.json`, `audit/fingerprint_after_idem.json`). The prose fingerprints leave out `ingest_id`, which the reload updates.

## 5. Spend

| Item | USD |
| --- | ---: |
| Pilot (prose-v1, prose-v2, re-runs, test calls), from `PROSE_PILOT_REPORT.md` | about 5.5 |
| prose-v3 re-check on 12 guidelines (`pilot_out_v3`) | 2.754 |
| prose-v3 re-check repeat (`pilot_out_v3b`) | 2.525 |
| Full run (`full_out/_progress.json`, 51,452,956 input and 38,611,550 output tokens) | 244.511 |
| **Total** | **about 255.3** |

The full-run figure includes about USD 0.63 for the 55 partial chunks of guideline 959.

## 6. Caveats

- 3 WHO guidelines (959, 1400, 878) are not extracted. They need a resumed run with a higher budget.
- 4 NICE guidelines have output files with 0 units: 1375 (DG47, terminated assessment; its whole 1,074-char text was skipped as references), 767 (CG111), 777 (CG126) and 1109 (NG244). They are worth a look if their recommendations matter.
- Most prose units have strength `not_stated` (153,734 of 194,328).
- 26,425 units are isolated, and 4,422 quotes were not found verbatim in the source chunk.
- Prose units are not yet bound to concepts. Phase 2B binding covered the earlier 28,192 units only.
- Ingest runs 3 and 4 have no `ended_at`; run 5 superseded them.

## Files

- `extract_prose_steps.py` (prose-v3 extractor), `extract_prose_steps_v2.py` (pilot version), `fetch_full_texts.py`, `revalidate.py`.
- `ingest_prose_kg.py` (idempotent Neon loader, `--verify-only`), `kg_counts.py`, `kg_schema_v1_2.sql`.
- `audit/`: scope and order files, `kg_counts_before.json`, `kg_counts_after.json`, `load_result_run1.json`, `verify_after_run1.json`, idempotency subset and fingerprints.
- Raw outputs (`full_out/`, `full_texts/`, `backfill_texts/`) stay on the box and are not in Git.
