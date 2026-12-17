# Phase 2B: full concept binding

Date: 17 Dec 2026 (IST). Author: Vinay Bhardwaj (prepared by Topol). Approved by Vinay before the run.

## 1. Summary

- 28,192 work items were bound with Bedrock Claude Haiku 4.5. The model read public guideline text only.
- Spend: USD 74.81 (33,027,508 input tokens, 8,356,480 output tokens, 10,031 calls). This is below the approved USD 105.
- Run time: 35 min for the binding (09:50 to 10:25 IST), then 5 min for the Neon load.
- Neon kg now holds 9,655 concepts, 87,642 mentions and 65,137 mention-to-concept bindings. No row is an orphan.
- 35,737 bindings are `accepted` (exact, abbreviation-exact or equivalent curated alias). 29,400 bindings are `needs_review` (fuzzy paths).
- 1,225 concepts with accepted bindings link 2 or more guideline sources. 141 concepts link 4 or more sources.
- A stratified 300-binding clinician review sample is ready (`review_sample_300.csv` and `kg.binding_review_queue`).

## 2. Guardrails applied

| Guardrail | Implementation | Effect |
| --- | --- | --- |
| Curated aliases | `curated_aliases_v1.json` (13 aliases for the 6 Phase 2A gaps) in `terminology.db` (table `aliases`) and `kg.abbreviation_overrides` (origin `curated_alias`) | 13 alias_exact picks accepted; 23 alias_approx picks sent to review |
| Fuzzy picks to review | `status = 'accepted'` only for `exact`, `abbr_exact`, `alias_exact`; `fts`, `fts_or`, `sub_exact`, `alias_approx` get `needs_review` | 35,737 accepted; 29,400 needs_review |
| Non-clinical gate | Only `kg.units.node_class = 'clinical'` flow nodes enter. Units that Haiku marks `administrative` or `generic_structural` get no binding | 6,012 of 25,435 clinical flow nodes gated (23.6%) |
| Origin tags | `kg.mentions.origin`: `label` or `details` for flow nodes (checked against the text), `scenario`, `procedure`, `text` for ACR and Even | See table 4 |

Curated aliases:

| Alias | Concept | Exactness |
| --- | --- | --- |
| chronic coronary syndrome(s) | SNOMED 413838009 Chronic ischemic heart disease; ICD-10-CM I25 | equivalent |
| CEUS, contrast-enhanced ultrasonography/ultrasound | SNOMED 443631006 Ultrasonography with contrast | equivalent |
| CT colonography | SNOMED 418714002 Virtual CT colonoscopy | equivalent |
| severe (acute) pancreatitis | SNOMED 197456007 Acute pancreatitis | approximate |
| stereotactic biopsy | SNOMED 171491002 Stereotactic biopsy of brain | approximate |
| reirradiation | SNOMED 1287742003 Radiotherapy | approximate |

## 3. Scope and method

| Work item | Count | Unit fan-out |
| --- | ---: | --- |
| Clinical Run 7 flow nodes | 25,435 | 1 unit each |
| ACR scenarios | 1,382 | 1 unit each |
| Distinct ACR procedures | 1,071 | bound once, then written to all 16,546 rating units |
| Even criteria | 304 | 1 unit each |
| **Total** | **28,192** | |

- Script: `ontology/full_binding.py`. It checkpoints each 500-item shard to `ontology/full_binding/shard_NNNN.json` and skips finished shards on restart.
- Step 1: Haiku extracts mentions (abbreviation hints from abbr-v1).
- Step 2: the local index gives up to 14 candidates per mention.
- Step 3: Haiku picks one candidate or none.
- The script tracks tokens and USD after each shard (`full_binding/ledger.json`). It stops when the projected spend is more than USD 130. The projection stayed between USD 75 and 110.
- Two workers ran in parallel. 6 items failed extraction in the main pass. The repair pass (`shard_9000`) extracted all 6.
- Loader: `ontology/load_bindings.py` (idempotent; a second load gave the same counts). It writes no `kg.units` column.

## 4. Neon counts (17 Dec 2026, 10:30 IST)

| Table | Rows |
| --- | ---: |
| kg.binding_runs | 1 (run_id 1, tag phase2b-full-v1) |
| kg.concepts | 9,655 (SNOMED 8,213; LOINC 592; RxNorm 742; ICD-10-CM 108) |
| kg.concept_synonyms | 20,405 |
| kg.concept_relations | 3,395 (is_a and has_ingredient among bound concepts) |
| kg.mentions | 87,642 |
| kg.mention_concepts | 65,137 |
| kg.binding_review_queue | 300 |
| kg.units / kg.unit_links | 72,038 / 41,000 (unchanged) |

Orphans: mentions without unit 0; bindings without mention 0; bindings without concept 0; unused concepts 0.

Bindings by method:

| Method | Status | Bindings |
| --- | --- | ---: |
| exact | accepted | 35,685 |
| abbr_exact | accepted | 39 |
| alias_exact | accepted | 13 |
| fts | needs_review | 12,944 |
| sub_exact | needs_review | 8,463 |
| fts_or | needs_review | 7,970 |
| alias_approx | needs_review | 23 |

Bindings by system:

| System | Accepted | Needs review |
| --- | ---: | ---: |
| SNOMED CT | 29,346 | 27,337 |
| RxNorm | 5,289 | 645 |
| LOINC | 963 | 1,265 |
| ICD-10-CM | 139 | 153 |

Mentions by origin:

| Origin | Mentions | Bound | Accepted |
| --- | ---: | ---: | ---: |
| label | 31,374 | 23,200 | 11,770 |
| details | 33,506 | 26,351 | 16,253 |
| scenario (ACR) | 4,939 | 3,873 | 2,131 |
| procedure (ACR, fanned out to rating units) | 16,601 | 10,750 | 4,946 |
| text (Even) | 1,222 | 963 | 637 |

## 5. Coverage by source

| Source | Unit type | Units | With mentions | With any binding | With accepted binding |
| --- | --- | ---: | ---: | ---: | ---: |
| ICMR | flow_node | 8,101 | 6,636 | 6,246 | 5,186 (64%) |
| NCCN | flow_node | 11,250 | 8,495 | 7,440 | 4,792 (43%) |
| WHO | flow_node | 2,835 | 1,881 | 1,506 | 783 (28%) |
| ESC | flow_node | 2,558 | 1,900 | 1,622 | 1,068 (42%) |
| SIGN | flow_node | 671 | 494 | 429 | 308 (46%) |
| NICE | flow_node | 20 | 11 | 11 | 8 |
| ACR | acr_scenario | 1,382 | 1,382 | 1,348 | 1,097 (79%) |
| ACR | acr_procedure_rating | 16,546 | 16,546 | 10,717 | 4,925 (30%) |
| Even | even_criterion | 304 | 267 | 245 | 203 (67%) |

Clinical flow nodes overall: 25,435 units; 19,417 with mentions; 17,254 with a binding; 12,145 (48%) with an accepted binding. Most flow nodes without mentions are the 6,012 gated boxes.

ACR procedures often get a broader concept (CT chest without and with IV contrast goes to CT of chest), so many go to review. A curated ACR procedure map would move most of them to accepted.

## 6. Cross-source concept overlap

Concepts linked to units from 2 or more of the 8 sources:

| System | Concepts (accepted) | 2+ sources | 3+ | 4+ | Max |
| --- | ---: | ---: | ---: | ---: | ---: |
| SNOMED CT | 4,199 | 1,025 | 344 | 132 | 7 |
| RxNorm | 672 | 154 | 31 | 3 | 4 |
| LOINC | 172 | 40 | 16 | 6 | 7 |
| ICD-10-CM | 54 | 6 | 1 | 0 | 3 |
| **All** | **5,097** | **1,225** | **392** | **141** | 7 |

All statuses (accepted and needs_review): 9,655 concepts; 2,126 link 2+ sources; 666 link 3+; 244 link 4+.

Concepts in 7 sources (accepted): Fever, Dyspnea, Vomiting, Diabetes mellitus, Low blood pressure (hypotension), Tachycardia, Edema, Creatinine in blood (LOINC 38483-4).

Shared accepted concepts by source pair (top 10): ICMR-NCCN 532; ACR-ICMR 294; ICMR-WHO 264; ESC-ICMR 249; ACR-NCCN 185; Even-ICMR 157; NCCN-WHO 136; ICMR-SIGN 130; ESC-NCCN 128; NCCN-SIGN 83.

Full numbers: `ontology/kg_binding_verify.json`.

## 7. Clinician review sample

- `ontology/review_sample_300.csv`: 150 accepted and 150 needs_review bindings. Each source has at least 8 per status (NICE has only 4 accepted). The rest follow source volume.
- The same 300 rows are in `kg.binding_review_queue` (`queue_status = 'pending'`). Reviewers write verdicts to `kg.binding_reviews` (`correct`, `partial`, `wrong`, `missing`).
- Columns: unit text, mention, query, concept, match method, status, blank verdict, corrected code, reviewer, notes.
- A spot check of 25 accepted rows found no wrong binding. Needs_review rows are mixed, as intended (for example MUAC goes to "mm").

## 8. Next steps

1. Clinicians review the 300-row sample. Use the result to confirm accepted precision (Phase 2A estimate: 94% strict, 98% lenient).
2. Add a curated map for the 1,071 ACR procedures. Most of them have an exact SNOMED CT procedure.
3. Check a sample of the 6,012 gated boxes. Some ICMR boxes with clinical details were gated.
4. Add bindings for flow edge conditions (`origin = edge_condition`) and for prose recommendations after the v1.2 prose units land.
