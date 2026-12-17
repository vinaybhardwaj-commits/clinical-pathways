# Phase 2B cleanup + prose binding pilot (TOP-15)

Date: 17 Dec 2026. Terminology: ontology/terminology.db as built 17 Dec 2026 09:48 IST (pre-TOP-14 upgrade).

## A. Curated ACR procedure map (ontology/acr_map.py, ontology/acr_procedure_map_v1.json)
- 1,071 distinct ACR procedures. Parser builds LOINC/RSNA Radiology Playbook names (modality, region, contrast phase); 258 deterministic exact maps, 629 Haiku picks with guardrails (contrast phase must agree; SNOMED picks must be procedure/regime; compound, qualifier-dropping and modality-less strings demoted to needs_review), 184 unmapped.
- Map status (procedures): 522 accepted, 365 needs_review, 184 unmapped. By rating units: 12,525 / 16,546 accepted.
- Neon (run 2, tag acr-procedure-map-v1): ACR rating mentions with an accepted primary binding 4,946 / 16,601 (29.8%) -> 12,689 / 16,601 (76.4%); needs_review 5,804 -> 3,142; unbound 5,851 -> 770. Idempotent re-apply verified.
- Replaced Phase 2B ACR bindings are kept with status rejected (5,478 rows); contrast-consistent old SNOMED picks kept as accepted rank 2.
- Spot check (25 random accepted, acr_map/spotcheck25.json): 21 correct, 3 partial, 1 wrong (before the final cone-beam/qualifier guard).
- Spend: $1.03 (two builds).

## B. Gated flow nodes (ontology/recover_gated.py, ontology/gated_recovery/)
- 6,012 gated nodes: 491 dropped by rules (page codes, navigation, yes/no), 5,521 re-triaged by Haiku: 3,237 clinical, 1,707 generic_structural, 1,063 administrative (incl. rules).
- 3,237 re-bound with the Phase 2B pipeline (gate off): 2,376 units got mentions (the extractor still judged ~861 non-clinical).
- Neon (run 3, tag phase2b-recovery-v1): 4,670 mentions, 3,311 bindings (1,340 accepted), 2,376 units: exact match with files; idempotent reload verified.
- Clinical flow nodes with mentions 19,417 -> 21,793 of 25,435; with an accepted binding 12,145 -> 13,006.
- Spend: $6.58 (triage $1.36 + binding $5.22).

## Neon kg after cleanup
concepts 10,468; concept_synonyms 22,488; mentions 92,312; mention_concepts 82,605 (47,304 accepted, 29,823 needs_review, 5,478 rejected); binding_runs 3; units 270,011; unit_links 196,659; thresholds 43,133. Orphans: 0 on every check; 0 mentions with 2+ primary bindings. 27 of the 300 review-queue rows now point at rejected ACR bindings. Full numbers: ontology/cleanup_verify.json.

## Prose binding pipeline (ontology/prose_binding.py) and 500-text pilot
- Corpus: 197,973 recommendation units -> 183,585 distinct normalized texts (case/whitespace-normalized; 183,596 with case kept), avg 54.6 chars.
- Pilot (prose_binding/pilot/): 500 texts, 84/84/83/83/83/83 WHO/NICE/ESC/SIGN/ICMR/NCCN, 523 units. 914 mentions (1.83/text), 472 texts with mentions.
- Pairs: 763 unique (query, type); 284 resolved deterministically, 478 by Haiku pick, 1 without candidates. Step 3 cache hit rate 17.4% at pilot scale.
- Status of mentions: 417 accepted (45.6%), 330 needs_review, 167 unbound (81.7% bound).
- Spot check (prose_binding/pilot/spotcheck_40.json): accepted 22 correct, 2 partial, 1 wrong (a duration mention); needs_review 7 correct, 6 partial, 2 wrong.
- Spend $0.53: 50 calls; tokens in 183,236, out 40,107, cache write 101,934, cache read 181,216.
- Projection for 183,585 texts: extraction $56.96 (warm prompt cache); picks $27.27 using Phase 2B Heaps exponent (beta 0.79, ~81k unique pairs) up to $94.33 with no extra reuse. Total $84 (expected) to $151 (upper), under the $180-$240 estimate. Stop-guard $280.
- After the pilot: added a no-durations/units extraction rule, a non-clinical-tag filter (qualifier value, attribute, unit) on picks, and cache warm-up before parallel extraction.
- The full run refuses to start without --confirm-terminology (waits for the TOP-14 terminology.db).
