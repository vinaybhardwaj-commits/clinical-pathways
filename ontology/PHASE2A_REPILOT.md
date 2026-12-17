# Phase 2A: kg layer, local terminology index and 100-node re-pilot

Date: 17 Dec 2026 (IST). Author: Vinay Bhardwaj (prepared by Topol).

## 1. Summary

- The kg schema (v1.1) is live on Neon clinical_pathways. The raw tables did not change.
- kg.units holds 72,038 units. kg.unit_links holds 41,000 links. No link is an orphan.
- A local terminology index (SQLite + FTS5, 401 MB) covers SNOMED CT, RxNorm, LOINC and ICD-10-CM.
- A corpus abbreviation dictionary has 2,486 entries. It is in kg.abbreviation_overrides and in abbreviations_v1.json.
- On the same 100-node sample, fully correct clinical nodes went from 29.6% to 46.9%. Correct-or-partial nodes went from 42.0% to 76.5%.
- The re-pilot cost about USD 0.34. The full 30,726-node run did not start. It needs Vinay's approval.

## 2. kg layer on Neon

Script: ontology/apply_schema.py applies ontology/schema_v1.sql one statement at a time. Script: ontology/ingest_kg_units.py loads the units. Both scripts are idempotent. A second run gave the same counts.

| unit_type | Source | Rows |
| --- | --- | ---: |
| flow_node | NCCN 14,858; ICMR 9,251; WHO 3,146; ESC 2,710; SIGN 741; NICE 20 | 30,726 |
| flow_edge | NCCN 13,712; ICMR 3,769; WHO 2,632; ESC 2,073; SIGN 564; NICE 18 | 22,768 |
| acr_scenario | ACR | 1,382 |
| acr_procedure_rating | ACR | 16,546 |
| pathway | ACR 280; Even 32 (31 structured + 1 metadata-only) | 312 |
| even_criterion | Even (31 structured standards) | 304 |
| **Total** | | **72,038** |

| link_type | Meaning | Rows |
| --- | --- | ---: |
| flow | Run 7 default edge, node unit to node unit | 22,768 |
| scenario_recommends | ACR scenario to rated procedure (rating, category, SOE) | 16,546 |
| contains | ACR topic to scenario (1,382); Even standard to criterion (304) | 1,686 |
| **Total** | | **41,000** |

Checks: orphan links 0; flow_edge units without a flow link 0.

Heuristic node_class on flow nodes: clinical 25,435; administrative 3,030; generic_structural 2,245; unknown 16.

kg.source_precedence: Even 1, ICMR 2, NICE 3, SIGN 4, WHO 5, ESC 6, NCCN 7, ACR 8.

## 3. Local terminology index

File: ontology/terminology.db (401 MB, rebuilt by ontology/build_terminology_index.py in about 1 minute). The file is not in Git.

| System | Concepts | Source |
| --- | ---: | --- |
| SNOMED CT International (2025-10-17) | 376,452 | EBI OLS4 v2 API, full harvest with synonyms and parents (ontology/harvest_snomed_ols.py) |
| RxNorm (IN, PIN, MIN, BN) | 27,403 | RxNav allconcepts; 5,124 brand-to-ingredient links (harvest_rxnorm_bn.py) |
| LOINC | 112,405 | NLM Clinical Tables loinc_items (harvest_loinc_ct.py) |
| ICD-10-CM FY2027 | 98,403 | CDC NCHS order file |

- 1,120,256 search terms; 518,106 relations (SNOMED is_a, RxNorm has_ingredient).
- Keys: a normalised key (US spelling, ae/oe forms, paracetamol to acetaminophen) and a compact key without spaces or plural endings.
- Lookup order: exact, abbreviation-expanded exact, sub-phrase exact, FTS5 AND, FTS5 OR.
- Raw downloads: ontology/terminology_src (316 MB). Disk free after the build: 5.8 GB.

Target terms now resolve directly:

| Term | Result |
| --- | --- |
| hypotension | SNOMED 45007003 Low blood pressure (synonym Hypotension); ICD-10-CM I95 |
| skin biopsy | SNOMED 240977001 Biopsy of skin |
| snakebite | SNOMED 238456006 Snake bite (compact key) |
| dysentery | SNOMED 46799006 (synonym Dysentery) |
| systemic therapy | SNOMED 61371000210101 Systemic anti cancer therapy regimen (FTS, then LLM pick) |

## 4. Abbreviation dictionary

- Script: ontology/build_abbreviations.py. Corpus: pathways.full_text (all 8 sources, 146 M characters) plus Run 7 node labels and details.
- Method: Schwartz-Hearst "long form (SF)" pairs, with a first-letter match first (proton pump inhibitor = PPI).
- Page and section codes (EMZLG-6, BINV-1) are excluded.
- 2,486 entries: 2,370 from the corpus and 116 curated. 860 corpus entries have a second expansion and carry ambiguous = true.

## 5. Re-pilot (method E2)

Same 100 nodes (pilot_sample_100.json), same gold (gold_mentions.py), same model (Bedrock Claude Haiku 4.5).

- Step 1: Haiku extracts mentions with prompt v2. The prompt splits coordinated mentions and gets abbreviation hints from the dictionary.
- Step 2: the local index gives up to 20 candidates per mention. No external API call is made.
- Step 3: Haiku picks one candidate or none.

Script: ontology/repilot_phase2a.py. Output: pilot_repilot_e2.json. Manual judgement: manual_judgement_e2.txt and .json.

### Node level (81 clinical nodes, manual)

| Method | Fully correct | Correct or partial | c / p / w / n |
| --- | ---: | ---: | --- |
| Phase 1 E (OLS/NLM APIs + Haiku pick) | 29.6% | 42.0% | 24 / 10 / 3 / 44 |
| **Phase 2A E2 (local index + abbreviations + Haiku pick)** | **46.9%** | **76.5%** | **38 / 24 / 4 / 15** |

- Nodes with no binding fell from 44 to 15.
- 13 nodes moved from n to c, and 13 moved from n to p.
- 6 nodes moved down (5 c to p, 1 c to n). In 5 of the 6, E2 bound more mentions, and I marked a missing second concept as partial. The scoring rule was the same or stricter.

### Mention level (manual)

| Method | Picks | Correct | Partial | Wrong | Strict precision | Lenient precision |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Phase 1 E | 173 | 142 | 16 | 15 | 82.1% | 91.3% |
| Phase 2A E2 | 254 | 184 | 52 | 18 | 72.4% | 92.9% |

E2 precision by match path:

| Path | Picks | Wrong | Partial |
| --- | ---: | ---: | ---: |
| exact or abbreviation exact | 157 | 3 | 6 |
| FTS AND | 44 | 7 | 15 |
| sub-phrase exact | 29 | 5 | 15 |
| FTS OR | 24 | 3 | 16 |

The exact path is 94% strict and 98% lenient. Most partials come from the fuzzy paths, where the LLM picks a broader concept (Excision for subtotal resection, Evaluation procedure for reassessment).

### Auto metrics (regex gold, same scorer for both)

| Method | Gold recall | Label-scope recall | Clinical nodes with at least 1 correct |
| --- | ---: | ---: | ---: |
| Phase 1 E | 0.475 | 0.450 | 53.1% |
| Phase 2A E2 | 0.576 | 0.560 | 60.5% |

The regex gold lists only one or two terms per mention, so auto precision is too low for both methods. Use the manual numbers.

### Cost and time

- Tokens: extraction 14,080 in, 21,634 out; picks 154,179 in, 13,031 out. Cost: about USD 0.34 for 100 nodes.
- Wall time: 58 s (extract 18 s, candidates 26 s, picks 14 s).
- Linear estimate for all 30,726 default nodes: about USD 105, on the Haiku list price.

## 6. Remaining gaps

1. Some concepts have no exact term: severe pancreatitis, chronic coronary syndrome, CEUS, CT colonography, stereotactic biopsy, reirradiation. These need curated aliases (kg.abbreviation_overrides or a new alias list) or SNOMED post-coordination.
2. The fuzzy paths give most of the partials. The full run must store fuzzy picks as needs_review, not accepted.
3. Haiku also extracts mentions from the details field. The full run must store these with origin = details.
4. Generic boxes (Treat, Positive) sometimes get a binding. A node_class gate must stop the binding when node_class is not clinical.

## 7. Next step

The full 30,726-node binding run did not start. It needs Vinay's approval (about USD 105).
