# Phase 1: discovery, schema design and 100-node concept-binding pilot
Date: 17 Dec 2026. Neon `clinical_pathways` was read only. No DDL ran on Neon.

## 1. Neon audit
| Table | Rows | Role |
|---|---|---|
| sources | 8 | ICMR 192, NCCN 92, ACR 280, SIGN 75, ESC 31, NICE 397, WHO 272, Even 32 pathways (1,371 total) |
| pathways | 1,371 | one row per guideline; full_text, r2_key, diagnostic_steps (ACR 280, Even 31) |
| extraction_runs | 6 | 1/3/4 pilot; 5 = ft/26b-r7 full; 6 = e4b full; 7 = merge full |
| pages | 21,237 | run 7: 7,019 pages (flowchart 2,269, not_flowchart 4,734, null 16); unique (run_id, pathway_id, page_no) |
| flow_nodes | 165,380 | run 7: 73,652, of which in_default = 30,726 |
| flow_edges | 144,341 | run 7: 59,213, of which in_default = 22,768 (7,552 with a condition label) |
| page_reviews | 40 | pilot hand checks |

Links: sources.id <- pathways.source_id <- pages.pathway_id <- flow_nodes.page_id / flow_edges.page_id; flow_edges.from_node/to_node -> flow_nodes.id.
ACR: pathways.diagnostic_steps is an array of 1,382 variants {variant, description, procedures[]}; 16,546 procedure rating rows, 1,071 distinct procedure names.
Even: 32 standards with full_text; 31 have diagnostic_steps (criteria tables, form fields).
Default nodes sit on 2,267 run-7 pages in 413 pathways. Agreement: ft single 12,649; both agree 11,124; kind_conflict 4,791; e4b single 1,625; ICMR e4b-base override 537.

## 2. Default node profile
- By source: NCCN 14,858; ICMR 9,251; WHO 3,146; ESC 2,710; SIGN 741; NICE 20.
- By kind: action 15,859; decision 5,599; test 5,217; outcome 2,221; symptom 1,554; other 276.
- Label length: median 29 chars / 4 words; p90 98 chars / 14 words; mean 43.7 chars.
- Distinct labels: 17,773 raw; 17,253 lowercased; 16,852 normalised.
- Cross-source overlap: 145 normalised labels occur in 2+ sources (1,702 nodes), mostly generic (yes, no, treatment, follow-up). 4,618 labels repeat within the corpus (18,091 nodes).
- Heuristic classes: atomic 14,262 (46%); compound 11,173 (36%); admin/navigation 3,030 (10%); generic/structural 2,245 (7%); empty 16.
- details is non-empty for 21,289 nodes and often holds the drugs or criteria.

## 3. Terminology endpoints (from the box)
| Endpoint | Status | Median latency | Note |
|---|---|---|---|
| SNOMED Snowstorm (browser.ihtsdotools.org, snowstorm.ihtsdotools.org) | 302 -> denied page | - | not usable |
| OLS4 SNOMED | 200 | ~2.1 s | synonyms in term detail, but search misses concepts whose synonym matches (hypotension, dysentery); ranks longer terms first |
| OLS4 MONDO / HP / NCIT / DOID | 200 | ~2 s | exact=true finds base terms; weak SNOMED crosswalk |
| NLM Clinical Tables conditions | 200 | ~0.08 s | name + ICD-10-CM code + synonyms |
| NLM Clinical Tables procedures | 200 | ~0.08 s | 0 hits for ECG, colonoscopy; not useful |
| RxNav rxcui / approximateTerm (option=1) | 200 | ~0.09 s | good for drugs; default approx mixes non-RxNorm sources |
| NLM Clinical Tables LOINC | 200 | ~0.08 s | good; ranks panels and PhenX items high |
| NLM Clinical Tables ICD-10-CM | 200 | ~0.08 s | good; handles STEMI, ECG |
Local: no SNOMED/LOINC/RxNorm release on the box. even-ddi has resolver alias tables keyed by internal molecule ids (dr_aliases.tsv, dr_combinations.tsv), useful for Indian brand names only.

## 4. Pilot (100 nodes, deterministic stratified sample)
Sample: NCCN 43, ICMR 28, WHO 11, ESC 10, SIGN 5, NICE 3. Gold: 81 clinical nodes, 19 non-clinical, 118 gold mentions.
OpenRouter returned 402 (credit balance used up), so mention extraction and candidate selection used Bedrock Claude Haiku 4.5. Input was public guideline text only.

Manual node-level result on the 81 clinical nodes:
| Method | Fully correct | Partial | Wrong only | None | Correct | Correct+partial |
|---|---|---|---|---|---|---|
| A rules split + lexical | 9 | 8 | 7 | 57 | 11% | 21% |
| B LLM mentions + lexical exact | 20 | 6 | 0 | 55 | 25% | 32% |
| C LLM mentions + lexical exact/close | 21 | 8 | 4 | 48 | 26% | 36% |
| E LLM mentions + LLM candidate pick | 24 | 10 | 3 | 44 | 30% | 42% |

Mention-level precision of E picks: 173 picks, 142 correct, 16 partial, 15 wrong -> 82% strict, 91% lenient.
Lexical exact matches (B) were almost all correct on inspection.

Failure modes:
1. Candidate retrieval: OLS4 SNOMED does not return base concepts matched only by synonym or not ranked (hypotension, dysentery, skin biopsy, systemic therapy, severe pancreatitis, observation, snakebite).
2. Fuzzy matching is unsafe: small cell lung cancer -> non-small cell lung cancer; radiation therapy -> radiation therapist; FNAB -> CT guided FNAB.
3. Abbreviations: hs-cTn, DAPT, CBC need a dictionary; LLM expansion fails for page codes (EMZLG-6) and rare ones (ILND -> "inguinolymph").
4. LLM mention extraction merges slash pairs ("ventricular arrhythmias/tachycardia") and misses combinations ("systemic therapy/RT").
5. LLM pulls many concepts from details; useful, but must be tagged origin=details.
6. Qualifier and generic nodes (Positive, Intermediate, Preferred) bind to qualifier concepts in the rules method.
7. Drug classes and grouped products map to brand products.

Recommendation: LLM mention extraction is needed (rules recall 21% vs LLM 32-42%). Add a local terminology index for candidate generation, keep lexical exact as the high-precision path, and use an LLM only to pick among candidates, with a review queue.

## 5. Schema and plan
See schema_v1.sql (new schema kg; parses with pglast, 32 statements). Not executed.
