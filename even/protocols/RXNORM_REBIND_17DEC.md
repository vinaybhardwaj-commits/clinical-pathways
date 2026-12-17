# Even OPD protocols: drug re-bind against RxNorm 12_26 (17 Dec 2026)

Script: `even/protocols/bind_even_rxnorm.py`. Binding run 10 (`even-drug-rebind-17dec`) on Neon `clinical_pathways`, schema `kg`. No LLM was used. A final repeat run made 0 changes.

## Counts on EVEN units (mention types drug, drug_class, regimen)

| Binding status (rows) | Before | After |
|---|---|---|
| accepted | 1,142 | 2,066 (2,055 primaries) |
| needs_review | 1,036 | 279 |
| rejected | 2 | 24 |
| mentions with no binding | 8 | 8 |

- Existing needs_review to accepted: 757 (735 same concept, 22 replaced a SNOMED substance with the RxNorm concept; the old row stays as non-primary `rejected`).
- New mentions: 156, carrying 167 accepted bindings (brands with several ingredients have one row per ingredient, the first primary).
- New concepts: 208 (RxNorm IN 73, BN 29, PIN 1; SNOMED substance 1, voglibose; ATC 104).
- New relations: 230 (`in_atc_class` 89, ATC `is_a` 104, `tradename_of` 37).
- Accepted bindings that existed before were not changed.

## Drugs named in the order

| Drug | Result |
|---|---|
| olmesartan | accepted RxNorm 321064 on 2 lines; ATC C09CA08 (from olmesartan medoxomil) |
| indapamide | accepted RxNorm 5764 on 1 line; ATC C03BA11 |
| alprazolam | accepted RxNorm 596 on 2 lines; ATC N05BA12 |
| etoricoxib | accepted RxNorm 307296 on 2 lines; ATC M01AH05 |
| glibenclamide | **nothing**: neither "glibenclamide" nor "glyburide" occurs in any Even unit text |
| cilnidipine | **nothing**: not in any Even unit text |
| teneligliptin | **nothing**: not in any Even unit text |
| aceclofenac | **nothing**: not in any Even unit text. It occurs in `even_protocol_items.json` (a prescribing-metrics passage) but in no `kg.units` row |

The order expected glibenclamide to get a binding. It cannot until a unit mentions it. If these four should be in the graph, the gap is in the unit load, not in the binding. Cilnidipine and teneligliptin have no RxNorm-source atom; the script would bind them to SNOMED 1177123004 and 1172794002.

## Rules applied beyond the order

- **Lab analytes and body substances** (calcium, glucose, iron, potassium, vitamin B12, uric acid and similar) are accepted only where a dose, route or supplement wording is next to the name and no lab wording is. 246 existing rows stay needs_review for this reason. No new mention is created for them without that wording. This is a text heuristic.
- **ATC inheritance:** an ingredient with no ATC atom takes the codes of its salt or ester (`form_of`). v0.6.0 Pass 1 did not do this; here it applies only to concepts bound on EVEN units.
- **New-mention filters:** an English stop list; brand names need a capital letter and must not be a dictionary word; a name followed by "oxidase", "inhibitor", "antagonist", "receptor" and similar is skipped; "Crocin" is skipped (an Indian paracetamol brand, not RxNorm's saffron compound).
- **SNOMED fallback:** only for drugs with no RxNorm-source atom, through RxNorm's SNOMEDCT_US cross-reference, checked active in RF2 2025-12-01.

## Limits

- 33 needs_review rows have no exact drug name: "discharge" (19), "antibiotics", "exudate", "cream", "liquid" and similar. Most are not drugs.
- New mentions include substances named in diet or interaction context (aspartame, theobromine, sorbitol, tacrine). They are coded as drug mentions; they do not mean the protocol recommends them. Assertion is `present` unless a negation precedes the name.
- Brands are US RxNorm brands. An Indian product with the same name could have other ingredients; the 29 brand names matched here are listed in the script's dry-run output.
- 33 accepted RxNorm concepts on EVEN units still have no ATC class (RxNorm carries none for them, for example calcium, iron, vitamin D).
- Indian brand names (for example Galvus Met, Orofer XT, Supracal) are not in RxNorm and were not bound as brands.

## Re-run

```
box get projects/clinical-pathways/terminology/rxnorm_bq_12_26/ .scratch/
box get projects/clinical-pathways/terminology/snomed_rf2_20251201/ .scratch/
python3 -I even/protocols/bind_even_rxnorm.py --dry-run
python3 -I even/protocols/bind_even_rxnorm.py
```
