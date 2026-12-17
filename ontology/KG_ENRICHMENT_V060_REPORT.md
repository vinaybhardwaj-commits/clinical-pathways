# kg enrichment v0.6.0: drug re-bind, noise cleanup, pair triage, hierarchy

17 Dec 2026, about 19:50 to 20:30 IST. Neon `clinical_pathways`, schema `kg`. Terminology: `ontology/terminology.db` (SNOMED CT RF2 2025-12-01, LOINC 2.83, RxNorm 12_26).
Order run: Pass 2, then Pass 3 (3A, 3B), then Pass 1. Script: `ontology/kg_enrich_v060.py`. Numbers: `ontology/kg_enrichment_v060_stats.json`.

## Spend

| Step | Calls | USD |
| --- | ---: | ---: |
| Pass 2 Haiku picks | 286 | 2.7648 |
| Pass 3B judge (2,000 pairs) | 80 | 0.6809 |
| Pass 3B second check of promotions (896 pairs) | 36 | 0.1714 |
| **Total** | 402 | **3.6171** |

Budget cap USD 25 (stop-guard at 24); not reached. Model `global.anthropic.claude-haiku-4-5-20251001-v1:0`, temperature 0. The cache point is set on every system prompt, but the prompts are shorter than the model's minimum cacheable length, so no cache reads were billed.

## kg totals, before -> after

| Table / measure | Before | After |
| --- | ---: | ---: |
| concepts | 24,025 | 42,991 |
| - SNOMED | 19,790 | 36,423 |
| - RXNORM | 1,365 | 1,474 |
| - ATC (new system) | 0 | 2,224 |
| - LOINC / ICD10CM | 2,595 / 275 | 2,595 / 275 |
| concept_synonyms | 53,966 | 82,526 |
| concept_relations | 3,395 | 95,270 |
| mentions | 454,929 | 454,929 |
| mention_concepts | 364,363 | 365,554 |
| - accepted | 213,567 | 242,703 |
| - needs_review | 145,318 | 107,942 |
| - rejected | 5,478 | 14,909 |
| mentions with an accepted primary | 211,083 | 240,219 |
| mentions with a needs_review primary | 144,204 | 106,828 (107,009 best status) |
| mentions with only rejected bindings | 0 | 8,819 |
| unbound mentions | 99,642 | 98,882 |
| binding_runs | 4 | 7 |
| binding_status_log | 0 | 39,627 |
| accepted concepts | 12,617 | 13,094 |
| accepted concepts linking 2+ / 3+ / 4+ / 6+ / 8 sources | 4,941 / 2,545 / 1,339 / 267 / 25 | 5,342 / 2,875 / 1,535 / 309 / 26 |

Schema v1.3 (`ontology/schema_v1_3.sql`, additive, idempotent): `kg.binding_status_log` (one row per status change, with run, rule, old and new status and old concept), concept system `ATC`, migration `kg-schema-v1.3`.

## Pass 2: drug, drug class and regimen re-bind (run 5, `v060-pass2-drug-rebind`)

- Scope: 22,032 mentions of type drug, drug_class or regimen that had no accepted binding (unbound or needs_review); 4,343 distinct (query, type) pairs.
- Resolution: 71 pairs (393 mentions) copied from an accepted binding of the same query elsewhere (2/3 majority); 27 deterministic exact; 4,174 Haiku picks over RxNorm 12_26 + SNOMED candidates; 71 with no candidates.
- Guards before loading: drop ICD-10-CM and LOINC picks and SNOMED picks whose tag is not drug-like; accept only when the matched term equals the query (or its RxNorm tokens are a subset of it); drop short abbreviation collisions (GDP, ICE, VIP, PCC, MDA); drop umbrella fallbacks (Therapy, Therapeutic regimen, Receptor antagonist, "... review / monitoring" procedures).
- Load rule: unbound -> bound (accepted or needs_review); needs_review -> accepted only; accepted bindings never touched. A replaced needs_review primary stays as a non-primary `rejected` row.
- Result: 1,233 bindings written. 760 unbound mentions now bound (110 accepted, 650 needs_review). 473 needs_review mentions upgraded to accepted (431 to a better concept, 42 same concept). By rule: copy 393, deterministic 70, Haiku exact 120, Haiku fuzzy on unbound 650.
- Examples of upgrades: "beta-blocker" Beta-2 antagonist -> Beta adrenergic receptor antagonist; "chemotherapy" Chemotherapy care -> Chemotherapy; "morphine injection" -> morphine Injection.
- Re-run (dry): 0 actions.

## Pass 3A: Tier 1 programmatic noise (run 6, `v060-pass3a-noise`, USD 0)

- Rules (from the audit, recomputed on post-Pass-2 data): T1a 61 bare programmatic terms (training, supervision, storage, reporting, supply, policy, programme, staff ...); T1b staff/provider x train/supervise/mentor phrases; T1c "Functional training" bound to non-patient text; T1d references to guideline documents; T1e SNOMED foundation metadata and supplier concepts. "support" and "smoking" untouched.
- 2,343 Tier 1 mentions: 1,611 bindings rejected (841 accepted -> rejected, 770 needs_review -> rejected); 732 were already unbound (listed, nothing to change).
- By rule (rejected): T1a 828, T1b 230, T1c 319, T1d 201, T1e 33. By source: WHO 1,098, NICE 377, SIGN 80, ESC 44, ICMR 6, NCCN 6.
- Rejected bindings are set `is_primary = false`, so the mention has no main binding. List: `ontology/pass3a_rejected_noise.csv`. Re-run: 0 changes.

## Pass 3B: conservative needs_review pair triage (run 7, `v060-pass3b-pair-triage`)

- Input: 143,611 mentions with a needs_review primary in 36,429 (query, concept) pairs. Top 2,000 pairs by mention count cover 74,233 mentions (52%).
- Judge: Haiku, 25 pairs per call, two example snippets per pair; verdicts promote (true synonym / exact), reject (clearly different concept), keep_review (broader fallback, partial or unsure).
- Raw judge: promote 1,005, keep_review 615, reject 380. A spot check of the raw verdicts found promotions 21/25 correct but only 10 to 14 of 25 rejections clearly wrong concepts (many were broader head-noun fallbacks the brief says to keep). So three conservative overrides were added:
  1. second, stricter Haiku check of every promotion ("exact" vs "not_exact"); not confirmed -> keep_review (176 pairs);
  2. concept whose words are all in the query (broader head-noun fallback) is never promoted or rejected -> keep_review (141 rejects, 109 promotes), except uninformative umbrella concepts (Therapy, Disease, Therapeutic regimen ...), which stay rejected;
  3. a concept confirmed exact for another query is not rejected -> keep_review (12).
- Final: promote 720 pairs (29,394 mentions -> accepted), reject 227 pairs (7,389 mentions -> rejected, non-primary), keep_review 1,053 pairs (37,450 mentions unchanged).
- Spot check of the final verdicts (random 25 each, judged by hand): **promote 23/25 correct (92%)**; errors: "survival" -> Survival time, "oral liquid" -> Oral pure liquid. **Reject 22/25 correct (88%)**; errors: "hemoglobin in serum" -> Free hemoglobin in serum (arguably right), "person living with hiv" -> HIV infection (right), "three vessel coronary artery disease" -> Coronary arteriosclerosis (broader, should stay in review).
- Decisions: `ontology/pass3b_pair_triage_2000.csv` (judge verdict, final verdict, override reason, judge reason, example). Re-run: 0 changes.

## Pass 1: hierarchy and cross-terminology edges (no LLM)

- SNOMED ancestors: every ancestor of every kg SNOMED concept (including crosswalk bridges) inserted, 14,443 concepts (`concept_kind = 'hierarchy_ancestor'`, 25,182 synonyms). All were in the 2025-12-01 release.
- SNOMED is_a: 59,738 edges over the closed subgraph (56,352 new; 3,394 were already present from terminology.db), from = child, to = parent, source `snomed_rf2_20251201`.
- SNOMED defining attributes with both ends in kg: 29,393 edges, relation named from the attribute (finding_site 7,679, associated_morphology 4,429, interprets 3,798, method 3,535, procedure_site_direct 2,928, has_active_ingredient 1,887, causative_agent 957, laterality 796, has_interpretation 791, due_to 647, ...).
- RxNorm direction check (terminology.db `relations`): rows from RRF are stored as (RXCUI1, RXCUI2, REL) and read "RXCUI2 REL RXCUI1". Checked: (metformin, tradename_of, Glucophage) = Glucophage tradename_of metformin; (atorvastatin, has_ingredient, atorvastatin 20 MG) = atorvastatin 20 MG has_ingredient atorvastatin; (atorvastatin 20 MG, ingredient_of, atorvastatin); (metformin, form_of, metformin hydrochloride) = metformin hydrochloride form_of metformin; (metformin hydrochloride, has_precise_ingredient, Glucophage); (atorvastatin, tradename_of, Lipitor). Carried-over rows (Glucophage, has_ingredient, metformin) and (Lipitor, has_ingredient, atorvastatin) are already brand -> ingredient. Loaded with from = subject: 151 edges among kg RxNorm concepts (has_ingredient 74, form_of 70, tradename_of 5, isa 2); one direction per pair.
- ATC: 2,224 ATC concepts (`system = 'ATC'`, `concept_kind = 'atc_class'`): level 5 codes from RxNorm plus all parent prefixes (levels 1, 2, 3, 4). Names: level 5 and some level 4 from RxNorm, level 1 from the 14 anatomical main groups; 780 intermediate groups have no name in the source and are stored as "ATC group <code>". 1,428 `in_atc_class` edges (1,084 kg RxNorm ingredients) and 2,210 ATC `is_a` edges, source `rxnorm_bq_12_26`.
- RxNorm -> SNOMED CT US crosswalk: 2,342 `same_as` edges for 1,251 kg RxNorm concepts; 2,125 SNOMED targets not yet in kg inserted as `crosswalk_bridge` (3,572 synonyms); 27 US-extension targets are not in the International release and were skipped.
- Re-run: 0 new concepts, synonyms or edges.

### Roll-up checks (accepted primary mentions reachable from a class through is_a, in_atc_class, RxNorm and same_as edges)

| Class | kg concepts under it | Mentions | Sources |
| --- | ---: | ---: | --- |
| Diabetes mellitus (SNOMED 73211009) | 14 | 1,686 | 8: ESC 568, SIGN 409, NICE 328, WHO 269, ICMR 82, NCCN 12, EVEN 10, ACR 8 |
| Viral hepatitis (SNOMED 3738000) | 25 | 824 | 5: WHO 718, NICE 57, SIGN 27, ICMR 11, NCCN 11 |
| Beta-adrenergic receptor antagonist (SNOMED substance + product) + ATC C07 | 63 | 720 | 6: ESC 507, ICMR 72, SIGN 61, NICE 47, WHO 30, NCCN 3 |
| ATC C07 alone | 58 | 239 | 6: ESC 139, ICMR 37, NICE 27, SIGN 25, WHO 8, NCCN 3 |
| ATC C10AA statins alone | 31 | 112 | 5: WHO 44, SIGN 33, ICMR 16, ESC 10, NICE 9 |
| Statins: SNOMED HMG-CoA reductase inhibitor (substance + product) + ATC C10AA | 33 | 645 | 5: ESC 354, SIGN 103, NICE 90, WHO 68, ICMR 30 |

C07 reaches atenolol, bisoprolol, carvedilol, celiprolol, esmolol, labetalol, metoprolol, nebivolol, pindolol, propranolol and sotalol; C10AA reaches atorvastatin, fluvastatin, lovastatin, pitavastatin, pravastatin, rosuvastatin and simvastatin. Class-level mentions ("beta-blockers", "statins") bind to the SNOMED substance, so the combined seeds give the full roll-up. Script: `ontology/kg_v060_rollup.py`.

## Verification

- `ontology/kg_v060_integrity.py`: 0 orphan mention_concepts (mention or concept), 0 orphan relation endpoints, 0 orphan synonyms, 0 orphan status-log rows, 0 orphan mentions, 0 mentions with more than one primary binding, 0 rejected rows marked primary, 0 self-loop edges, 0 concepts with an unknown system.
- 2,484 mentions carry more than one accepted binding (one primary plus non-primary components, e.g. regimens); the same 2,484 existed before v0.6.0 and none was added.
- Idempotency: Pass 2 dry re-run 0 actions; Pass 3A and 3B re-runs 0 changes; Pass 1 re-run 0 inserts. kg row counts identical before and after the re-runs.
- Every status change is in `kg.binding_status_log` (39,627 rows: Pass 2 1,233, Pass 3A 1,611, Pass 3B 36,783).

### Cross-source linkage after v0.6.0 (primary bindings)

| Source | Mentions | Accepted | needs_review | Unbound | Accepted concepts | shared with another source |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| WHO | 192,149 | 96,091 | 44,380 | 51,678 | 6,500 | 3,745 |
| NICE | 81,051 | 43,794 | 19,278 | 17,979 | 5,300 | 3,845 |
| ESC | 68,608 | 37,727 | 15,116 | 15,765 | 2,828 | 1,989 |
| ICMR | 34,138 | 18,765 | 8,315 | 7,058 | 3,306 | 2,433 |
| NCCN | 28,158 | 12,067 | 8,942 | 7,149 | 2,087 | 1,346 |
| SIGN | 28,063 | 15,622 | 6,522 | 5,919 | 2,511 | 2,134 |
| ACR | 21,540 | 15,486 | 3,980 | 2,074 | 1,166 | 553 |
| EVEN | 1,222 | 667 | 295 | 260 | 280 | 230 |

(Mentions whose only binding is rejected are counted in none of the three status columns.)

## Open items

- 106,828 needs_review primaries remain (37,450 of them in triaged keep_review pairs); the 34,429 untriaged pairs below the top 2,000 are a long tail.
- 780 intermediate ATC groups carry code-only names.
- Tier 2 generic terms from the audit (bare "treatment", "therapy", "assessment" ...) were not touched in this pass.
- RAG / CDMSS integration (#4) not started; to be discussed first.

## Files

`ontology/kg_enrich_v060.py` (migrate, p2_prepare, p2_resolve, p2_load, p3a, p3b_prepare, p3b_judge, p3b_verify, p3b_apply, p1), `ontology/schema_v1_3.sql`, `ontology/kg_v060_snapshot.py`, `ontology/kg_v060_integrity.py`, `ontology/kg_v060_rollup.py`, `ontology/kg_enrich_v060/` (ledgers, results, before/after snapshots, integrity, roll-ups, judge verdicts), `ontology/pass3a_rejected_noise.csv`, `ontology/pass3b_pair_triage_2000.csv`, `ontology/kg_enrichment_v060_stats.json`.
