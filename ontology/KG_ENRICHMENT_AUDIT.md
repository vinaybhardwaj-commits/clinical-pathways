# KG enrichment audit — Neon clinical_pathways, schema kg

Read-only audit run 17 Dec 2026, about 19:30–19:50 IST, through `/workspace/clinical-pathways/db.py`. Nothing in Neon or `terminology.db` was changed. During the audit the other worker finished the RxNorm `_12_26` upgrade: `terminology.db` was rewritten at 19:41 IST (`meta.rxnorm_release = 12_26`, 93,554 RxNorm concepts). The Pass 1 numbers below were read from that upgraded file, opened read-only.

Scratch inputs are in `ontology/audit/`: `mention_bindings.csv.gz` (one row per mention × binding, unbound mentions included), `top_freq.txt`, `nr_samples.txt`, `nr_top_pairs.txt`, `judge_sample.txt`, `noise_rule_counts.json`, the `T*_terms.csv` files, `pass2_sizing.json` and `pass2_drug_rebind_scope.csv`.

## 0. Baseline

| kg table | rows |
|---|---|
| units | 270,011 |
| unit_links | 196,659 |
| thresholds | 43,133 |
| mentions | 454,929 |
| mention_concepts | 364,363 |
| concepts | 24,025 |
| concept_synonyms | 53,966 |
| concept_relations | 3,395 |
| binding_review_queue | 300 (all pending) |
| binding_reviews | 0 |

**Binding rows by status:** 213,567 accepted, 145,318 needs_review, 5,478 rejected.

**Mentions by best status:** 211,083 accepted, 144,204 needs_review, 99,642 unbound. No mention is rejected-only. Every rejected row is a secondary candidate sitting next to an accepted primary (5,478 accepted+rejected pairs, all ACR). 9,076 mentions have 2 binding rows. 1,114 of the needs_review rows are secondary (`is_primary = false`), and 1,094 of those sit next to another needs_review primary, usually the SNOMED twin of a LOINC imaging concept.

**Concepts by system:** SNOMED 19,790, LOINC 2,595, RXNORM 1,365 (IN 1,217, PIN 103, MIN 37, BN 8), ICD10CM 275. All are active. 12,617 concepts have at least one accepted binding.

## 1. Schema notes that matter for triage

- `kg.mentions` columns: mention_id, run_id, unit_id, origin, mention_text, query_text, span_start, span_end, mention_type, role, assertion, extractor, confidence, mention_key. There is no `entity_type` or `source` column. **`mention_type` is the entity type.** Source comes from `kg.units.source_id` joined to `public.sources`. `confidence` is NULL on all 454,929 mentions.
- `kg.mention_concepts` columns: mention_id, concept_id, rank, match_method, match_score, llm_confidence, status, is_primary. `match_score` is NULL on every row.
- `llm_confidence` is filled only for runs 1 and 3 (the Phase 2B flow-node bindings). It is NULL on every prose-run-4 row, which is 118,005 of the 144,204 primary needs_review mentions. **Score buckets therefore cannot triage the prose majority.** Binding method is the usable axis.
- `mention_type` has 24 values: action, anatomy, condition, contraindication, device, drug, drug_class, finding, historical, history, imaging, lab, organism, other, outcome, population, procedure, qualifier, regimen, risk_of, sign, substance, symptom, test.
- run_id: 1 = Phase 2B full binding, 3 = gated flow-node recovery, 4 = prose recommendation binding. ACR-map bindings are stored under run 1.

## 2. Pass 3A: noise and generic stop-list candidates

The top-100 lists are in `audit/top_freq.txt`. Most high-frequency accepted mentions are real clinical terms (pregnancy, children, TB, HIV, fever, drugs, CT protocols). The suspicious ones are listed below.

**Accepted bindings that look like noise, with context checked:**
- `training` 266 accepted → SNOMED *Functional training*. Context is staff training, e.g. "Provide training to all staff working with people who self-harm" and "Standardise training and governance for peer support delivery".
- `reporting` 15 accepted → *Informing*. Context is programme reporting, e.g. "Consolidate and prioritize indicators for consistent reporting".
- `storage` 12 accepted → *Storage*. Context is supply chain, e.g. "Manage procurement, storage and disposal of unused opioids".
- `supervisory visits` 1 accepted → *Supervision*. Context: "Train providers on responding to supervisory visits".
- `support` 84 accepted → *Support* (70) or *Counseling* (11). This one is mixed: some are patient support ("Offer support irrespective of intention to quit"), so it belongs in Tier 2, not Tier 1.
- `smoking` 59 accepted → *Smoker*. Context is patient smoking status, so it is **not** noise.
- `monitoring` and `monitor` are mostly unbound (233 and 173 unbound), so they add little noise to accepted bindings.

### Candidate rule set (counts are mentions; a mention has at most one row here)

**Tier 1: programmatic or non-clinical. Safe to reject or exclude from the concept index.**

| rule | mentions | distinct texts | accepted | needs_review | unbound |
|---|---|---|---|---|---|
| T1a bare programmatic exact match (61 terms: training, train, staff, supervision, supervisory visits, storage, reporting, report, documentation, data collection, audit, quality assurance, procurement, supply chain, funding, policy, stakeholders, logistics, advocacy, services, …) | 1,084 | 61 | 462 | 366 | 256 |
| T1b staff/provider training or supervision phrases ("trained lay providers", "manager training", "hcw training") | 310 | 136 | 63 | 167 | 80 |
| T1c bound to SNOMED *Functional training*, excluding patient exercise (pelvic floor, balance, strength, gait, …) | 724 | 286 | 528 | 196 | 0 |
| T1d guideline/guidance document references ("nice guideline", "national guidelines"), excluding ultrasound/imaging guidance and "guideline-directed therapy" | 599 | 351 | 82 | 121 | 396 |
| T1e bound to a SNOMED metadata or supplier concept (Supplier, Acceptability, Image, Substrate, Template, URI) | 33 | 21 | 22 | 11 | 0 |
| **Tier 1 union** | **2,343** | **800** | **839** | **772** | **732** |

Tier 1 by source: WHO 1,559, NICE 567, SIGN 102, ESC 82, NCCN 19, ICMR 13, Even 1.

Largest T1a terms (mentions: accepted/needs_review/unbound): training 285: 266/16/3; staff 67: 26/41/0; quality assurance 55: 0/55/0; audit 41: 3/38/0; supervision 37: 32/5/0; health worker training 28: 2/26/0; staff training 27: 6/21/0; reporting 19: 15/4/0; advocacy 18: 18/0/0; storage 18: 12/6/0.

**Tier 2: generic. Keep, but down-weight or flag. Do not auto-reject.**

| rule | mentions | accepted | needs_review | unbound |
|---|---|---|---|---|
| T2a bare generic exact match (monitoring, monitor, follow-up, observation, information, education, assessment, testing, support, community, communication, management, review, negative, positive, …) | 1,996 | 521 | 587 | 888 |
| T2b bare "treatment / intervention(s) / care / therapy / treatments" | 825 | 207 | 453 | 165 |
| T2c mention_type = other | 31,457 | 7,726 | 9,308 | 14,423 |
| T2d bound to an umbrella concept (Therapy 591 accepted, Evaluation procedure 459, Preventive procedure 275, Support 240) | 5,460 | 1,565 | 3,895 | 0 |
| T2e bound to occupation, environment, social concept, record artifact or geographic location (health workers, hospital, key populations → Population, care plan) | 8,161 | 4,187 | 3,974 | 0 |

T2d is a good target for re-binding to a more specific concept rather than deletion. For example, "tb treatment" (301 accepted) → *Therapy*, and "best supportive care" (143) → *Support*.

## 3. Pass 3B: needs_review triage profile

The 145,318 needs_review rows are 144,204 primary plus 1,114 secondary. The breakdowns below use the primary rows.

**By source:** WHO 61,926; NICE 25,941; ESC 21,486; NCCN 10,763; ICMR 10,216; SIGN 8,662; ACR 4,884; Even 326.

**By match_method:**

| method | primary NR | run 1 | run 3 | run 4 (prose) |
|---|---|---|---|---|
| fts | 70,841 | 11,206 | 879 | 58,756 |
| sub_exact | 44,797 | 7,598 | 673 | 36,526 |
| fts_or | 25,811 | 5,181 | 418 | 20,212 |
| acr_map_v1:llm | 2,730 | 2,730 | 0 | 0 |
| alias_approx | 25 | 23 | 1 | 1 |

The 72 `exact` needs_review rows are all secondary ACR rows.

**By system:** SNOMED 130,284; LOINC 11,231; RxNorm 1,790; ICD-10-CM 899.

**By mention_type:** action 23,920; procedure 20,626; condition 19,458; symptom 19,300; lab 10,910; test 10,472; other 9,308; population 6,949; imaging 6,679; drug_class 4,957; drug 3,703; device 3,343; regimen 3,339; anatomy 892; organism 182; finding 140; others ≤13.

**By llm_confidence (primary rows):** none 118,005; ≥0.95 8,431; 0.90–0.94 6,320; 0.85–0.89 6,346; 0.70–0.84 3,762; <0.70 1,340.

**Lexical-overlap buckets** (mention/query tokens vs preferred-term tokens, a rough signal only): partial overlap 64,276; preferred term is a subset of the mention 40,419; mention is a subset of the preferred term 24,222; no overlap 12,271; identical tokens 3,016.

**Concentration:** the primary needs_review rows reduce to 35,001 distinct query strings and 36,820 distinct (query, concept) pairs. The top 500 pairs cover 47,409 mentions, the top 2,000 cover 74,249 and the top 5,000 cover 94,760. **Pair-level decisions are the efficient unit for review and for rules.**

### What the samples show (my reading of 20 random mentions plus the top 15 pairs per method; not clinician verdicts)

- **fts: best candidate for promotion, after pair-level checks.** About 11 of 20 random samples were right, 4 broader but usable, and 5 wrong. Good top pairs: hiv test → HIV antibody test (1,914); antiretroviral therapy → HAART (1,249); corticosteroid → Corticosteroid (444); cd4 count → Absolute CD4 count procedure (416); informed consent → Informed consent for procedure (315); cognitive behavioral therapy → CBT (313). Wrong or narrowed top pairs: screening → **HIV screening** (417), which is context leakage from the extractor query; hand hygiene → Education about hand hygiene (386); systemic therapy → Systemic anti cancer therapy (522); follow-up → Follow-up visit (489). Identical-token fts matches (2,996) are mostly right but include oddities such as safety → Safety finding.
- **sub_exact: mostly a generalisation to the head noun. Default to keep in review or reject, not promote.** Samples: coronary imaging → Imaging; bowel motility → Motility; consent form → Form; respiratory support → Support; thyroid-like eye disease → Disease. Top pairs: ART → Antiretroviral substance (855); key population → Population (412); TB preventive treatment → Preventive procedure (182); best supportive care → Support (146); non-cardiac surgery → Surgical procedure (281). Some are fine synonyms (acute ischemic stroke → Ischemic stroke; chronic hepatitis B → Type B viral hepatitis).
- **fts_or: lowest precision, with systematic errors.** Samples and top pairs: drug susceptibility test → **E test** (594); service delivery → Delivery care; transplant candidates → Candidate donor; HRZE regimen → Therapeutic regimen (92); fluoroquinolone or antimicrobial resistance → Drug resistance. Also some acceptable ones: pregnant woman → Pregnancy (328), genetic testing → Genetic test (213), cardiac CT (140). Reject the known bad pairs by rule and send the rest to review.
- **acr_map_v1:llm (ACR imaging):** mostly close LOINC RadLex matches, but there are contrast and site errors: "MRI cervical and thoracic spine without IV contrast" → MR … WO **and W** contrast; fetal echocardiography → US Doppler umbilical artery; CDT/PMT → an RFA dialysis-fistula code. Review by its 331 pairs.
- **Alias/exact small buckets:** alias_approx (25) is mixed (reirradiation → Radiotherapy; stereotactic biopsy → Stereotactic biopsy of brain).

Suggested triage order: (1) apply the Tier 1 noise rules; (2) reject known bad pairs (DST → E test, screening → HIV screening, and similar) by a curated pair list; (3) auto-promote fts pairs whose mention tokens are contained in, or identical to, the preferred term, after a spot-check of the top ~500 pairs; (4) leave sub_exact and fts_or for clinician review or an LLM re-judge, working at pair level.

## 4. Pass 2: targeted drug re-bind scope

Status is per mention. Drug-related mention types are `drug`, `drug_class` and `regimen`. There is also one unbound mention typed `substance`.

| mention_type | status | mentions | distinct mention texts | distinct query texts |
|---|---|---|---|---|
| drug | unbound | 2,560 | 1,197 | 732 |
| drug | needs_review | 3,703 | 1,677 | 1,039 |
| drug_class | unbound | 4,286 | 1,340 | 662 |
| drug_class | needs_review | 4,957 | 1,218 | 424 |
| regimen | unbound | 3,187 | 1,282 | 1,060 |
| regimen | needs_review | 3,339 | 1,080 | 692 |
| **all three** | **unbound** | **10,033** | **3,649** | **2,317** |
| **all three** | **needs_review** | **11,999** | **3,784** | **2,034** |
| **all three** | **unbound + needs_review** | **22,032** | **6,960** | **4,142** |
| drug + drug_class only | unbound + needs_review | 15,506 | 4,964 | 2,583 |

- By source (unbound + needs_review): WHO 10,166; ESC 2,989; NCCN 2,840; NICE 2,568; ICMR 1,764; SIGN 1,603; ACR 90; Even 12.
- By run: run 4 (prose) 16,558; run 1 5,301; run 3 173.
- 698 target mentions (108 query strings) already have an accepted binding for the same query elsewhere, so they can be copied deterministically.
- Because the binding pipeline caches by (mention, query) pair, the LLM cost scales with roughly 4,100 distinct query strings, not 22,032 mentions. For reference, the full prose run spent $29.75 on candidate picks.
- Frequent targets: drug_class "antiretroviral therapy" (644), corticosteroid (403), antipsychotic (296), vitamin K antagonist (267), NSAID (253); regimen "antiretroviral therapy" (339), systemic therapy (268), HRZE (92), BPaL (90), DAPT (101). Drug classes mostly bind to SNOMED substances, and regimens to SNOMED regimes. The RxNorm upgrade helps `drug` mentions most, especially combinations, brands and dose forms.
- The full row list is in `audit/pass2_drug_rebind_scope.csv`.

## 5. Pass 1: hierarchy roll-up prep

**DDL** (`ontology/schema_v1.sql`):
```sql
CREATE TABLE IF NOT EXISTS kg.concept_relations (
  from_concept    bigint NOT NULL REFERENCES kg.concepts(concept_id) ON DELETE CASCADE,
  to_concept      bigint NOT NULL REFERENCES kg.concepts(concept_id) ON DELETE CASCADE,
  relation        text NOT NULL,   -- is_a | mapped_to | ingredient_of | same_as
  source          text,
  PRIMARY KEY (from_concept, to_concept, relation)
);
CREATE INDEX IF NOT EXISTS concept_relations_to ON kg.concept_relations (to_concept, relation);
```
For `is_a`, `from_concept` is the child and `to_concept` is the parent.

**Existing 3,395 rows:** `is_a` 3,394 and `has_ingredient` 1 (Pyridium → its ingredient), all with source `terminology.db`. The loader (`ontology/load_bindings.py`) copied terminology relations only when both endpoints were already in kg at Phase 2B load time, and it was never re-run after the prose pass added concepts.

**What terminology.db holds now (after `_12_26`, read-only):**
- SNOMED `is_a` edges with both endpoints in kg: **13,102**, against 3,394 in Neon. So about 9,700 direct edges are missing and a plain reload fixes them.
- SNOMED ancestors of kg concepts: 19,461 distinct, of which **13,897 are not in kg**. These include useful grouping nodes. Loading them means adding ancestor concepts to `kg.concepts`.
- SNOMED attribute relationships with both endpoints in kg: 11,086 (finding site 3,148, interprets 1,817, associated morphology 1,680, procedure site 1,315, method 1,123, …). These are optional.
- RxNorm relations with both endpoints in kg: only 149 (form_of/has_form 67+67, tradename 5+5, has_ingredient 5). kg holds only ingredient-level RxNorm concepts, so almost every drug hierarchy edge points outside kg: kg ingredient → brand (BN) about 3,950; ingredient → clinical drug components/forms (SCDC/SCDF) about 12,800; PIN → IN 1,076.
- `rxnorm_xref`: 1,081 of the 1,365 kg RxNorm concepts have ATC codes (1,425 distinct ATC codes). 1,243 have a SNOMED CT US crosswalk, and for 175 of those the SNOMED code is already in kg.

**Loader design implications:**
1. Reload direct SNOMED `is_a` between existing kg concepts with `INSERT … ON CONFLICT DO NOTHING`. The primary key makes this idempotent.
2. Decide whether to add ancestor concepts. Options: all 13,897 missing ancestors, or only ancestors with at least N accepted descendants. For roll-up queries like "beta-blockers" or "viral hepatitis", the ancestors are what make it work. Add a flag or source tag so they can be told apart from bound concepts.
3. For drugs, add RxNorm brand, SCDC/SCDF and PIN nodes, or add ATC class nodes, as parents. ATC codes would be a new `system = 'ATC'` in `kg.concepts` plus `mapped_to` or `is_a` edges. Also consider `mapped_to` edges from RxNorm to SNOMED through the crosswalk.
4. Keep `source` values distinct, e.g. `snomed-isa`, `rxnorm-12_26`, `rxnorm-atc`, so each slice can be reloaded independently.

## 6. Caveats
- The lexical buckets and the sample judgements are heuristics from me, not clinician verdicts. `kg.binding_reviews` is still empty, and the 300-row queue and `prose_review_sample_100.csv` are still unreviewed.
- Rule counts overlap between rules. The union figures are de-duplicated.
