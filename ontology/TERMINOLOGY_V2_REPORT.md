# Terminology index v2 report (TOP-14)

Built 17 Dec 2026, 16:37 IST. Live file: `ontology/terminology.db` (v2). Previous index kept as `ontology/terminology_v1_backup.db`.

## Sources
- SNOMED CT International RF2 Snapshot 2025-12-01: `ontology/raw/snomed_rf2_20251201/` (concept, description, language, relationship, textdef).
- LOINC 2.83 (2026-08-19), `Loinc_2.83.zip`, MD5 `057ddf203164705d5a4c3604257060a4`.
- RxNorm, ICD-10-CM FY2027, abbreviations (2,486) and curated aliases (13): carried forward verbatim from the v1 index.

## R2 archive (verified with rclone ls / check / md5sum)
- `box:tailnet-box/projects/clinical-pathways/terminology/snomed_rf2_20251201/`: 5 files, rclone check found 0 differences.
- `box:tailnet-box/projects/clinical-pathways/terminology/loinc_2.83/Loinc_2.83.zip`: 92,815,327 bytes, MD5 matches.

## Before / after

| Item | v1 | v2 |
|---|---:|---:|
| SNOMED concepts | 376,452 | 378,612 (378,290 active + 322 inactive codes kept from v1, marked active=0) |
| SNOMED terms | 624,420 | 659,915 (preferred 378,607; GB preferred 24,280; FSN 67,013; synonym 190,015) |
| SNOMED IS-A edges | 509,519 | 627,451 |
| SNOMED defining attribute relationships | – | 533,389 (16 attribute types incl. finding site, associated morphology, procedure site direct, active ingredient, method) |
| SNOMED text definitions | – | 12,522 |
| LOINC concepts | 112,405 | 112,405 (status: ACTIVE 99,737; TRIAL 5,436; DEPRECATED 5,008; DISCOURAGED 2,224) |
| LOINC terms | 314,500 | 641,653 (preferred 112,405; short 96,463; display 69,412; consumer 69,234; component 105,661; related 188,478) |
| LOINC panels rows / distinct panels | – | 98,519 / 5,213 |
| LOINC RSNA radiology playbook rows / codes | – | 49,621 / 7,016 |
| LOINC MapTo rows | – | 4,667 |
| RxNorm concepts / terms | 27,403 / 27,403 | 27,403 / 27,403 (identical) |
| RxNorm brand-to-ingredient links | 8,587 | 8,587 (identical) |
| ICD-10-CM concepts / terms | 98,403 / 153,933 | 98,403 / 153,933 (identical) |
| All terms | 1,120,256 | 1,482,904 |
| DB size | 420.4 MB | 684.4 MB |

## Build notes
- Builder: `build_terminology_index_v2.py`; `build_terminology_index.py` now calls it and writes `terminology_v2.db` only (never the live DB). The v1 builder is kept as `build_terminology_index_v1.py`.
- SNOMED preferred term = US English preferred synonym, else GB preferred, else FSN without semantic tag. All active synonyms kept; terms are de-duplicated on the literal string, so US and GB spellings (anaemia/anemia, oesophagus/esophagus, ...) are both stored.
- v1 tables, columns and indexes are unchanged. v1 SNOMED IS-A edges are also written to `relations` (rel='is_a'). New tables: `snomed_definitions`, `snomed_isa`, `snomed_relationships`, `loinc_details`, `loinc_panels`, `loinc_radiology_playbook`, `loinc_map_to`.
- LOINC consumer names come from `AccessoryFiles/ConsumerName/ConsumerName.csv` (the CONSUMER_NAME column of Loinc.csv is empty in 2.83). Panels come from `AccessoryFiles/PanelsAndForms/PanelsAndForms.csv`.
- LOINC RELATEDNAMES2 tokens are indexed only if they occur on 50 or fewer codes, are longer than 4 characters, and are not a known abbreviation (also compared after plural stemming, e.g. CBCS). Without this filter, "CBC" matched LOINC "Short blood count panel" and CBCS survey items as exact hits.
- LOINC `concepts.active` stays 1 for every row, as in v1; STATUS is in `loinc_details`. LOINC `concepts.tag` stays NULL, as in v1.
- 322 SNOMED codes that v1 had but that are inactive in the 2025-12-01 release are kept with active=0, so stored codes still resolve.
- Every v1 RxNorm, ICD-10-CM and LOINC lookup key (norm or compact) is still present in v2. Of v1 SNOMED term keys, 24,509 are absent: 24,236 are OLS preferred terms that carried the semantic tag (e.g. "Anemia (disorder)"), and the untagged form is present; 273 are synonyms or terms that differ in the official release.

## Verification (no LLM calls, $0 spend)
- `pragma quick_check`: ok.
- 20 clinical queries (US and GB spellings, labs, radiology, disorders, drugs): top candidate identical to v1 for 18/20. Differences: "haematuria" now has an exact SNOMED hit (34436003 Blood in urine) ahead of ICD-10-CM R31; "HbA1c" now has an exact hit on LOINC 86910-7 (consumer name "HbA1c", Hemoglobin A1c/Hemoglobin.total goal), with the v1 hits right behind. Candidate lookup median 1.7 ms (v1 1.6 ms).
- SNOMED hierarchy: Type 2 diabetes mellitus (44054006) -> Diabetes mellitus (73211009) -> Disorder of glucose metabolism (126877002). Diabetes mellitus has 13 children and 123 descendants.
- Spelling pairs stored on the same concept: anaemia/anemia, oesophagus/esophagus, haemoglobin/hemoglobin, oedema/edema, tumour/tumor.
- LOINC panels: CBC panel 58410-2 has 11 members; CBC with auto differential 57021-8 has 2 (CBC panel, auto differential panel); lipid panel 24331-1 has 7; CMP 24323-8 has 23.
- RSNA playbook: XR Chest 2 Views 36643-5 (RPID2503) = Chest / XR / Views 2; CT Head WO contrast 30799-1 (RPID22) = Head / CT / Contrast / WO.
- MapTo: 1009-0 (DEPRECATED) -> 1007-4.
- `prose_binding.py` lookup-only test on 50 pilot texts (88 mentions): 0 errors, all 88 mentions get candidates in v1 and v2; deterministic resolutions 36 (v1) vs 37 (v2); all 36 v1 deterministic picks unchanged; top candidate identical for 80/88.
- `acr_map.Rad` loads 6,712 LOINC radiology concepts; `prose_binding.glossary()` returns 340 entries.
- `terminology.py`: all v1 methods unchanged (diff shows only additions). New helpers: `concept`, `snomed_parents`, `snomed_children`, `snomed_ancestors`, `snomed_descendants`, `snomed_is_a`, `snomed_definition`, `snomed_attributes`, `loinc_details`, `loinc_panel_members`, `loinc_panels_containing`, `loinc_radiology_parts`, `loinc_replacement`.

Verification script: `ontology/verify_terminology_v2.py`; raw results in `/workspace/top14/verify_v2.json`.

## Files kept
- `terminology_v1_backup.db` (v1), `terminology_v2_build1.db` and `terminology_v2_build2.db` (earlier v2 builds before the RELATEDNAMES2 filter was tightened).

## RxNorm upgrade from BigQuery (17 Dec 2026, 19:42 IST)

Source: Google Cloud public dataset `bigquery-public-data.nlm_rxnorm`, monthly release tables `*_12_26` (December 2026; last modified 5 Dec 2026). The tables were read with the read-only `tabledata.list` API, because the box service account cannot create BigQuery query jobs.

Row counts read: `rxnconso_12_26` 1,216,010; `rxnrel_12_26` 7,519,620; `rxnsat_12_26` 7,780,832; `rxnsty_12_26` 493,109.

R2 archive: `box:tailnet-box/projects/clinical-pathways/terminology/rxnorm_bq_12_26/` holds `rxnconso_12_26.tsv.gz`, `rxnrel_12_26.tsv.gz`, `rxnsat_12_26.tsv.gz`, `rxnsty_12_26.tsv.gz`, `SHA256SUMS` and `download_manifest.txt`. All four exports were downloaded back from R2 and matched their SHA-256 checksums. Note: `rxnconso` columns are `rxcui, ispref, rxaui, sab, tty, code, str, suppress`.

| Item | Before | After |
|---|---:|---:|
| RxNorm concepts | 27,403 | 93,554 (all active) |
| RxNorm terms | 27,403 | 141,750 (preferred 88,430; synonym 26,518; prescribable name 21,678; brand 5,124) |
| RxNorm relations | 8,587 | 343,613 |
| ATC / SNOMED CT US cross-references (`rxnorm_xref`) | – | 37,966 (ATC 3,773; SNOMEDCT_US 34,193) |
| Semantic types (`rxnorm_sty`) | – | 114,256 |
| All terms | 1,482,904 | 1,597,251 |
| All relations | 636,038 | 971,064 |
| DB size | 684.4 MB | 765.5 MB |

RxNorm concepts by TTY: SCD 17,669; IN 14,732; SCDC 14,459; SBD 9,710; SBDC 8,556; SCDF 7,978; SBDF 6,125; BN 5,124; MIN 3,849; PIN 3,698; BPCK 783; GPCK 701; DF 126; DFG 44.

RxNorm relations by RELA: ingredient_of 50,467; has_ingredient 50,467; consists_of 46,983; has_dose_form 42,966; tradename_of 35,738; has_tradename 35,738; isa 27,563; inverse_isa 27,563; has_precise_ingredient 6,123; has_ingredients 4,022; has_form 3,698; form_of 3,698. There are also 8,587 brand-to-ingredient links (BN to IN/MIN/PIN, rel `has_ingredient`) carried over from the previous index. Rows are stored as (RXCUI1, RXCUI2, RELA) exactly as in RXNREL, where a row reads "RXCUI2 RELA RXCUI1". The carried-over brand links keep the previous direction (brand to ingredient).

Notes:
- Concepts are RXCUIs with an RXNORM atom of a concept TTY and SUPPRESS=N. Terms are the concept name plus RXNORM SY, PSN and TMSY atoms with SUPPRESS=N. TMSY tall-man spellings differ from the concept name only by case, so they add no separate lookup keys.
- Every RxNorm code in the previous index (27,403) and in Neon `kg.concepts` (1,365) is active in the 12_26 release, so no inactive codes needed to be kept.
- SNOMED (378,612 concepts), LOINC (112,405 concepts plus details, panels, RSNA playbook and MapTo), ICD-10-CM (98,403 concepts), abbreviations and aliases are identical to before the upgrade.
- `meta` records `rxnorm_bq_release_suffix` = 12_26 and `rxnorm_built_at`.
- Script: `ontology/upgrade_rxnorm_bq.py`. The build was staged in `/tmp`, verified, then swapped in. The previous DB is kept at `/tmp/terminology_before_rxnorm.db`.

Verification:
- `PRAGMA integrity_check`: ok.
- Neon `kg.concepts` RxNorm codes present: 1,365 / 1,365 (100%).
- Drug queries: metformin, Glucophage, amoxicillin-clavulanate, Augmentin, insulin glargine, Lantus, paracetamol, acetaminophen, aspirin, adrenaline and salbutamol all return the expected RxNorm concept first. "atorvastatin 20 mg" now returns RXNORM 597966 atorvastatin 20 MG first (previously a SNOMED fuzzy match). "amoxicillin 500 MG Oral Capsule" now returns RXNORM 308191 first.
- Candidate latency over these 13 drug queries: median 2.25 ms (before 0.9 ms). "paracetamol" takes 10.4 ms and "acetaminophen" 6.3 ms, above the 5 ms target, because FTS ranking scans about 3,200 matching terms. "amoxicillin 500 MG Oral Capsule" dropped from 45 ms to 4 ms because it is now an exact match and skips the OR fallback.
- `prose_binding.py` lookup-only test on 50 pilot texts (88 mentions, 21 drug mentions): all mentions get candidates, 37 deterministic resolutions before and after, and the top candidate is identical for all 88.
