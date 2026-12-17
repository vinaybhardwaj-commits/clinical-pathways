# Prose recommendation concept binding report (TOP-15)

Date: 17 Dec 2026 (IST). Script: `ontology/prose_binding.py`. Model: Bedrock Claude Haiku 4.5 (`global.anthropic.claude-haiku-4-5-20251001-v1:0`). Terminology: `ontology/terminology.db` v2 (SNOMED CT RF2 2025-12-01, LOINC 2.83, RxNorm and ICD-10-CM carried forward; see `TERMINOLOGY_V2_REPORT.md`). Neon binding run tag `prose-binding-v1` (kg.binding_runs run 4).

## 1. Pipeline
1. Export: 197,973 recommendation units -> 183,585 distinct normalized texts (`prose_binding/texts.jsonl`, `prose_binding/export_stats.json`).
2. Extraction: Haiku extracts clinical mentions (mention, normalized query, type, assertion) for 28 texts per call; 132 shards of 1,400 texts, resumable (`prose_binding/full/extract_*.json`, kept on the box).
3. Resolution: one global cache per (normalized query, type) pair. FTS5 + exact candidates from terminology.db (4 processes); a pair is resolved deterministically when exactly one preferred-system exact/abbreviation-exact concept fits; otherwise Haiku picks among up to 14 candidates (15 pairs per call). Picks that are not exact matches are `needs_review`.
4. Load: text-level bindings fan out to every unit with that text; idempotent on `mention_key`.

## 2. Run
- Extraction: shards 0-22 16:40-16:55 IST (first session), shards 23-131 to 17:41 IST after a stall fix (socket timeouts). 183,584 of 183,585 texts extracted (1 text failed after retries and has no mentions).
- Unique pairs: 68,201 (projection was ~81,005). Candidate retrieval 17:42-18:02 IST; Haiku picks 18:02-18:08 IST.
- Pair resolution: 11,174 deterministic, 56,608 Haiku pick, 419 with no candidates. 34 picks missing from model answers were re-asked in a resume run (3 calls, USD 0.0175); all 68,201 pairs are cached (`prose_binding/full/pair_cache.jsonl`).
- Pair status: 13,405 accepted, 28,619 needs_review, 26,177 unbound.

## 3. Spend
| Item | USD |
| --- | ---: |
| Phase 2B cleanup: ACR procedure map | 1.03 |
| Phase 2B cleanup: gated flow-node recovery (triage 1.36 + binding 5.22) | 6.58 |
| Prose pilot (500 texts) | 0.53 |
| Full prose run: extraction (132 shards) | 53.79 |
| Full prose run: candidate picks (incl. 34-pair resume) | 29.75 |
| **Full prose run total** | **83.54** |
| **TOP-15 total** | **91.68** |

Stop-guard USD 280 never triggered. Projection was USD 84 expected / 151 upper.

Tokens (shards 23-131 and all picks; shards 0-22 cost USD 10.28 in the earlier session and are counted in spend only):
| Step | Calls | Input | Output | Cache write | Cache read | Cache-read share of prompt |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Extract | 5,441 | 2,438,361 | 7,591,142 | 5,703 | 31,024,320 | 92.7% |
| Pick | 3,791 | 21,097,992 | 1,256,256 | 182,496 | 21,437,577 | 50.2% |
| All | 9,232 | 23,536,353 | 8,847,398 | 188,199 | 52,461,897 | 68.9% |

Errors retried by the client: 32 extract, 16 pick. Ledgers: `prose_binding/full/ledger_main_run.json`, `ledger.json` (resume), `ledger_combined.json`.

## 4. Results (Neon kg, run prose-binding-v1)
362,617 mentions in 191,355 units; 281,758 bindings (77.7% of mentions bound); 166,263 accepted (45.9%), 115,495 needs_review (31.9%), 80,859 unbound (22.3%); 18,945 distinct concepts.

| Source | Units | Units with mentions | Mentions | Bindings | Accepted | Needs review | Unbound | Bound % | Accepted % |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| WHO | 101,857 | 98,675 | 187,257 | 142,192 | 81,990 | 60,202 | 45,065 | 75.9 | 43.8 |
| NICE | 46,474 | 43,690 | 81,008 | 64,413 | 38,482 | 25,931 | 16,595 | 79.5 | 47.5 |
| ESC | 32,140 | 31,875 | 63,353 | 50,183 | 30,472 | 19,711 | 13,170 | 79.2 | 48.1 |
| SIGN | 14,980 | 14,619 | 26,628 | 21,451 | 13,237 | 8,214 | 5,177 | 80.6 | 49.7 |
| ICMR | 2,073 | 2,047 | 3,470 | 2,802 | 1,709 | 1,093 | 668 | 80.7 | 49.3 |
| NCCN | 449 | 449 | 901 | 717 | 373 | 344 | 184 | 79.6 | 41.4 |
| **All** | **197,973** | **191,355** | **362,617** | **281,758** | **166,263** | **115,495** | **80,859** | **77.7** | **45.9** |

Pilot comparison (500 texts): 81.7% bound, 45.6% accepted.

## 5. Verification
- `load --dry-run` expected counts = Neon counts for the run (mentions, bindings, accepted, needs_review, units with mentions, concepts): exact match.
- Second load: every count, status total, orphan check and linkage number unchanged (idempotent).
- Orphans: 0 mentions without unit, 0 without run, 0 bindings without mention, 0 without concept, 0 synonyms without concept, 0 unused concepts; 0 mentions with 2+ primary bindings.
- Output: `ontology/prose_binding_verify.json`, `prose_binding/full/verify_after_load1.json`, `load_expected.json`.

## 6. Spot check (25 random accepted rows from the review sample)
21 of 25 correct (84%). Wrong: "supervisory visits" -> Supervision (programme sense), "support" -> Support (too generic), "smoking" (ban in storage areas) -> Smoker (wrong sense), "supportive care" -> Support (should be a supportive-care concept). Two broader but acceptable: transient new-onset AF -> Atrial fibrillation; PWH -> HIV infection. The errors are generic non-clinical words; a stop-list for generic action/regime terms (support, supervision, education used administratively) is the obvious next fix. Details: `prose_binding/full/spotcheck_25.json`. Pilot spot checks were 22/25 and earlier Phase 2B 21/25.

Clinician review sample: `ontology/prose_review_sample_100.csv` (50 accepted, 50 needs_review, stratified by source: WHO 18+18, NICE 11+11, ESC 9+9, ICMR/NCCN/SIGN 4+4 each), with blank verdict columns.

## 7. Cross-source concept linkage (all binding runs, primary bindings)
| | Concepts | 2+ sources | 3+ | 4+ | 6+ | Max |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Accepted, before (Phase 2B) | 5,097 | 1,225 | 392 | 141 | - | 7 |
| Accepted, now | 12,562 | 4,935 | 2,541 | 1,338 | 267 | 8 |
| Accepted + needs_review, before | 9,655 | 2,126 | 666 | 244 | - | - |
| Accepted + needs_review, now | 23,885 | 8,668 | 4,261 | 2,175 | 456 | 8 |

Top concepts present in all 8 sources (Even, ICMR, NICE, SIGN, WHO, ESC, NCCN, ACR), by accepted bindings: HIV infection (3,436), Surgical procedure (854), Diabetes mellitus (809), Ultrasonography (756), Fever (740), Pain (494), Imaging (456), Computed tomography (387), MRI (358), Infectious disease (355), Coronary arteriosclerosis (346), Dyspnea (302), Vomiting (291), Bleeding (272), Syncope (264), Low blood pressure (183), Acute kidney injury (177), Chest pain (159), Headache (155), Tachycardia (125).

Accepted bindings by system (all runs): SNOMED CT 165,833 (10,148 concepts), RxNorm 26,772 (1,267), LOINC 20,185 (1,101), ICD-10-CM 777 (101).

## 8. Neon kg totals after this run
| Table | Rows |
| --- | ---: |
| kg.concepts | 24,025 (SNOMED CT 19,790; LOINC 2,595; RxNorm 1,365; ICD-10-CM 275) |
| kg.concept_synonyms | 53,966 |
| kg.concept_relations | 3,395 |
| kg.mentions | 454,929 (text 363,839 = 362,617 prose + 1,222 Even; details 35,217; label 34,333; ACR procedure 16,601; ACR scenario 4,939) |
| kg.mention_concepts | 364,363 (213,567 accepted; 145,318 needs_review; 5,478 rejected) |
| kg.binding_runs | 4 (Phase 2B; acr-procedure-map-v1; phase2b-recovery-v1; prose-binding-v1) |
| kg.binding_review_queue | 300 |
| kg.units | 270,011 |
| kg.unit_links | 196,659 |
| kg.thresholds | 43,133 |
