# Prose-to-steps pilot: closing the prose-only guideline gap

Date: 17 Dec 2026 (IST). Prompt version: prose-v2. Model: Bedrock Claude Haiku 4.5 (`global.anthropic.claude-haiku-4-5-20251001-v1:0`, temperature 0), using the GCP service account to Bedrock setup already used by `ontology/llm_mentions_bedrock.py`. Only public guideline text was sent.
Neon (`clinical_pathways`) was read-only. Nothing was written to Neon or to `/workspace/clinical-pathways-repo`.

## 1. Prose-gap audit (all 1,371 pathways, 8 sources)

Definitions. *Run 7 nodes* means `flow_nodes.in_default` on `pages.run_id = 7`, which totals 30,726 nodes.
Note: `in_default` across all runs is 31,480 because it also counts 754 nodes from the run-4 pilot. That is the difference in Architect's count.
*Prose gap (Tier A)* means a pathway with 0 Run 7 nodes and at least 2,000 chars of `full_text`, or 1 to 4 nodes and more than 5,000 chars. Tokens are estimated as chars / 4.

| Source | Pathways | With full_text | 0 Run 7 nodes (of which ≥2k chars text) | 1–4 nodes and >5k chars | Tier A prose gap | Gap chars | Est. tokens | full_text cut at 400k chars |
|---|---|---|---|---|---|---|---|---|
| ICMR | 192 | 160 | 5 (4) | 20 | 24 | 363,689 | ~0.09M | 0 |
| NCCN | 92 | 92 | 1 (1) | 0 | 1 | 369,972 | ~0.09M | 70 |
| ACR | 280 | 280 | 280 (280) | 0 | 0* | (4,106,693) | – | 0 |
| SIGN | 75 | 70 | 47 (42) | 1 | 43 | 5,567,297 | ~1.39M | 9 |
| ESC | 31 | 31 | 1 (1) | 0 | 1 | 86,827 | ~0.02M | 28 |
| NICE | 397 | 291 | 395 (287) | 0 | 287 | 13,939,226 | ~3.48M | 0 |
| WHO | 272 | 262 | 197 (187) | 4 | 191 | 46,557,243 | ~11.6M | 77 |
| Even | 32 | 32 | 32 (11) | 0 | 0* | (64,436) | – | 0 |
| **Total** | **1,371** | **1,218** | **958** | **25** | **547** | **66,884,254** | **~16.7M** | **184** |

\* ACR (all 280) and Even (31 of 32) already have structured `diagnostic_steps`, so they are not in the prose gap.

More findings:
- **No text to extract from:** 106 NICE, 10 WHO, 5 SIGN and 1 ICMR pathways have no `full_text` at all. They need their text fetched before any extraction can run.
- **Truncated text:** 184 `full_text` values are cut at exactly 400,000 chars: 70 NCCN, 77 WHO, 28 ESC and 9 SIGN. Extracting from the end of those documents needs the full PDF text from R2. The cost projection below counts only the stored text, so it is low for these documents.
- **Tier B, flowcharts that miss the prose:** 357 more guidelines have flowcharts, but their prose recommendations are not captured: 30 ESC, 71 WHO, 27 SIGN, 91 NCCN, 136 ICMR and 2 NICE. For example, ESC averages about 2 nodes per 10k chars, and none of its Class/Level recommendation tables are extracted.
- **Skip filter:** the chunker drops references, tables of contents, acknowledgements, declarations of interest, "Terms used" and similar sections. That leaves 58.97M of the 66.88M Tier A chars.

Files: `audit/pathways_audit.json` (one row per pathway), `audit/gap_ids.json` (Tier A and Tier B ids), `audit/dry_run_all.json` (chunk counts per guideline).

## 2. Output format (maps 1-to-1 onto schema_v1.sql)

Each guideline produces `pilot_final/<pathway_id>.kg.json` with three arrays:
- **`kg.units`**:
  - `unit_type='recommendation'`, with the step type in `kind`: `symptom | condition | decision | test | action | outcome`.
  - `node_class`: `clinical` or `administrative`.
  - `text` (label) and `details`.
  - `uid` = `<SRC>:<pathway_id>:recommendation:prose-v2-c<chunk>-<key>`.
  - Provenance: `pathway_id`, `source_id`, `page_no` (PDF sources), `json_path` (heading path), `text_span` (char range in `full_text` when the quote is verbatim), `r2_key`.
- **`kg.unit_links`**: `from_unit`, `to_unit` (as uids), `link_type` (`flow`, `alternative` or `exception`) and `condition_text` (branch label).
- **`kg.thresholds`**: `raw_text`, `operator`, `value_low`, `value_high` and `unit`, keyed by unit uid.

**Schema v1.1 changes this needs:**
1. Add `kg.units.extra jsonb`, or real columns, to hold `strength` (strong/conditional/against/not_stated), `strength_raw` (for example "Class IIa, Level B" or "Strong recommendation, low-certainty evidence"), `evidence`, `rec_id`, `population`, `quote`, `quote_match`, `prompt_version` and `model`. In the pilot output they sit under `extra`.
2. Add an extraction-run id on `kg.units`. Today the uid carries the prompt version.
3. Write down the allowed `link_type` values: `flow`, `alternative` and `exception` from prose; `flow` from flowcharts.

Link type `flow` is shared with the flowchart edges, so `kg.v_concept_next_steps` works on prose steps without changes.

## 3. Script

`extract_prose_steps.py`:
- **Chunking:** NICE markdown is split by heading. PDF text (WHO/SIGN/ESC/ICMR/NCCN) is split by page, using form feeds, with a heading hint per page. Chunks hold up to 9,000 chars, and oversized sections are split at blank lines.
- **Extraction:** strict JSON prompt. On truncated output (max_tokens), the chunk is split in half automatically; this happened 0 times in the pilot.
- **Validation and retry:** schema validation, then one retry that feeds the errors back. If it still fails, only the bad links are dropped.
- **Grounding checks:**
  - Every quote is checked as verbatim, partial (3-gram match, which survives two-column PDF layouts) or not found.
  - Every number in a label, its details or its thresholds is checked against the source chunk. The checker normalises "1,000", "11 444", "0·5" and "10^9".
- **NICE completeness loop (v2):** numbered recommendations (`##### 1.x.y`) that got no unit are asked for again in a second call.
- **Other modes and scripts:**
  - `--dry-run` gives chunk and token stats without calling the LLM.
  - `revalidate.py` re-scores saved output with the current validator.

Run: `/home/box/shared/cdmss-cohort-runner/.venv/bin/python extract_prose_steps.py --ids 1172,1081 --workers 12 --out <dir>`

## 4. Pilot (12 guidelines: 5 NICE, 3 WHO, 2 SIGN, 2 ESC; short, medium and long)

| id | Src | Guideline | Chars | Chunks | Units | Links | Thresholds | Quote verbatim | Quote not found | Isolated units | Cost $ |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1172 | NICE | Sinusitis (acute): antimicrobial prescribing (NG79) | 12,436 | 2 | 62 | 62 | 124 | 90% | 0 | 3 | 0.096 |
| 1081 | NICE | Urinary tract infection in under 16s: diagnosis and man | 28,006 | 4 | 135 | 72 | 34 | 97% | 0 | 40 | 0.156 |
| 948 | NICE | Rheumatoid arthritis in adults: management (NG100) | 42,448 | 6 | 153 | 155 | 17 | 95% | 1 | 4 | 0.149 |
| 1108 | NICE | Adrenal insufficiency: identification and management (N | 59,684 | 7 | 305 | 216 | 94 | 97% | 1 | 67 | 0.392 |
| 1102 | NICE | Meningitis (bacterial) and meningococcal disease: recog | 97,878 | 13 | 369 | 325 | 66 | 98% | 0 | 21 | 0.335 |
| 1395 | WHO | WHO recommendations on newborn health: guidelines appro | 54,725 | 8 | 303 | 225 | 163 | 89% | 21 | 13 | 0.348 |
| 1016 | WHO | Guidelines for HIV post-exposure prophylaxis | 120,622 | 15 | 140 | 139 | 27 | 46% | 1 | 1 | 0.151 |
| 1504 | WHO | WHO recommendations for prevention and treatment of pre | 204,187 | 32 | 180 | 149 | 45 | 25% | 5 | 14 | 0.238 |
| 746 | SIGN | SIGN 155: Pharmacological management of migraine (Quick | 13,092 | 2 | 80 | 71 | 40 | 99% | 0 | 2 | 0.077 |
| 633 | SIGN | SIGN 245: Asthma: diagnosis, monitoring and chronic ast | 102,288 | 13 | 299 | 224 | 71 | 94% | 1 | 33 | 0.300 |
| 651 | ESC | 2002 Guidelines for the management of Neonatal Electroc | 86,827 | 11 | 157 | 122 | 60 | 16% | 3 | 19 | 0.199 |
| 620 | ESC | 2025 Focused Update of the 2019 ESC/EAS Guidelines for  | 202,788 | 22 | 204 | 121 | 110 | 48% | 28 | 31 | 0.256 |

**Totals.**
- **Volume:** 135 chunks gave 2,387 units, 1,881 links and 851 thresholds. That averages about 199 units and 157 links per guideline, or about 40 units per 10k chars for NICE and 10 to 20 for long WHO and ESC PDFs.
- **Units by kind:** action 1,196, condition 476, test 275, decision 252, symptom 121, outcome 67. Administrative units: 43.
- **Schema pass:**
  - 128 of 135 chunks (94.8%) were valid on the first call.
  - 133 of 135 (98.5%) were valid after one automatic retry.
  - The other 2 were repaired by dropping self-loop links, so no chunk was lost.
  - No chunk hit the output limit.
- **Quote grounding:** 1,851 verbatim (77.5%), 475 partial (19.9%) and 61 not found (2.6%). Verbatim quotes run 90 to 99% for markdown and clean PDFs, and 16 to 48% for two-column ESC and WHO PDFs, where the column layout breaks exact matching. `text_span` was found for 1,086 of 2,387 units.
- **Numbers:** 12 of 2,387 units (0.5%) hold a number not found in their chunk (see the findings below).
- **NICE recommendation coverage:** v1 (no completeness loop) covered 288 of 354 numbered recommendations (81%). Its misses were runs of recommendations at the end of chunks, for example NG224 1.1.19–1.2.6, including the dipstick interpretation rules, and NG243 1.8.x. v2 covered **354 of 354 (100%)** for +17% cost ($0.96 to $1.13 for the 5 NICE).
- **Tokens and cost:**
  - Final dataset: 377,993 input and 463,621 output tokens, **$2.70** at $1 per M input and $5 per M output.
  - All Bedrock spend for this pilot, including v1, the v2 re-runs and test calls: about **$5.5**.
- **Wall time:** 82 s for the 5 NICE guidelines (10 workers) and 107 s for the other 7 (12 workers), about 1 chunk per second.

### Manual review

What I read against the source text:
- About 90 units and 30 links across all four sources.
- The full 30-cell ESC 2025 LDL-C intervention matrix (Table 4).
- The core recommendations of WHO PEP, pre-eclampsia and newborn, SIGN migraine and asthma, and ESC dyslipidaemia.

**What is good:**
- Drug, dose and duration were copied faithfully, for example the sinusitis antibiotic table, WHO PEP backbone/DTG regimens, and SIGN migraine doses.
- Grading was captured: ESC Class/Level, WHO strength plus certainty, NICE offer/consider/do-not.
- The ESC Table 4 matrix was rebuilt correctly (all 30 risk-by-LDL cells and their actions) from messy column text.
- PDF glyph damage was decoded correctly: "QTc d500 ms" became ≥500 ms.
- Decision branches with conditions look clinically sensible: dipstick LE/nitrite branches, cortisol cut-offs, the WHO PEP DVR timing branches.

**Failure modes, roughly in order of impact:**
1. **Study results turned into steps (WHO and ESC):** evidence-summary sentences became `outcome` or `decision` units, for example "Reduction in eclampsia risk by 59%… 11,444 women", "HIV seroconversion prevented" and "Is Lp(a) >47 mg/dL?". The last comes from a cohort result, while the recommended Lp(a) threshold is >50 mg/dL. This is the main clinical-fidelity risk. Fix in v3: tag every unit `is_recommendation` and forbid RR, CI and trial-count text.
2. **Duplicates across chunks:** WHO and SIGN repeat recommendations in the executive summary, the body and the summary tables. For example, "Do not use diuretics…" appears 3 times. There are 121 exact duplicate labels, and more near-duplicates. Fix: a per-guideline merge step by rec_id and normalised label, keeping all provenance.
3. **Over-applied strength:** ungraded prose ("should", "may") is mapped to strong or conditional (ESC 2002 neonatal ECG: 64 such units). SIGN "R" lines are mapped by verb. Fix: set `strength` only when an explicit grading scheme is present, and otherwise keep the wording in `strength_raw`.
4. **Inferred values:** one confirmed case, "severe pre-eclampsia at term (≥37 weeks)", where the text says only "at term". The other 11 number flags were checker false positives: "four" written as a word, PDF glyphs, lost superscripts.
5. **Isolated follow-up units:** units added by the NICE completeness loop are not linked to the first-pass graph. 248 of 2,387 units (10%) are isolated, mostly NG224 and NG243. Fix: pass the first-pass unit list into the follow-up call so it can link to existing units.
6. **Granularity:** a few context fragments became units, for example "After birth (postpartum period)" marked strong, and `alternative` was sometimes used on a decision→condition edge. Minor; tighten the prompt.
7. **Source text quality:** some faults are in the source text, not the extraction. Two-column PDFs interleave text. Glyphs are damaged (≥ prints as "d"). The WHO newborn bilirubin table prints "mmol/L" where µmol/L is meant, and the model copied it faithfully. A unit sanity check (bilirubin in µmol/L, and similar) should flag these.

**Verdict:** structure, recall (NICE 100% with v2) and dose/threshold fidelity are good enough to scale. Before a full run, apply fixes 1, 2, 3 and 5 as prose-v3 and re-check them on these same 12 guidelines (about $3).

## 5. Projection (Haiku 4.5, prose-v2 rates measured in the pilot)

Measured rates:
- **NICE markdown:** 0.55 input and 0.86 output tokens per char, about $4.84 per M chars.
- **PDF text:** 0.38 input and 0.40 output tokens per char, about $2.36 per M chars.

| Scope | Guidelines | Chars after skip filter | Chunks | Input tok | Output tok | Est. cost | Runtime at 12 workers / at 32 workers* |
|---|---|---|---|---|---|---|---|
| Tier A: NICE 287 | 287 | 13.29M | 1,741 | 6.8M | 9.9M | $56 | |
| Tier A: WHO 191 | 191 | 40.78M | 5,976 | 15.3M | 16.2M | $96 | |
| Tier A: SIGN 43, ICMR 24, NCCN 1, ESC 1 | 69 | 4.90M | 719 | 1.9M | 2.0M | $12 | |
| **Tier A total (prose-only)** | **547** | **58.97M** | **8,436** | **23.9M** | **28.1M** | **≈ $165 (range $130–215)** | **~2.3 h / ~1 h** |
| Tier B: ESC 30, WHO 71, SIGN 27 (recommended) | 128 | 34.8M | 5,084 | | | ≈ $82 | ~1.2 h / ~0.5 h |
| Tier B: NCCN 91, ICMR 136, NICE 2 (low value: already flowchart-dense) | 229 | 31.6M | 4,964 | | | ≈ $75 | ~1.2 h / ~0.5 h |

\* The 32-worker figure assumes the Bedrock Haiku quota allows it; the pilot only ran up to 12.

Notes:
- 48 Tier A and 136 Tier B documents are truncated at 400k chars, so their cost is understated until the full PDF text is loaded.
- 122 pathways need their text fetched first.
- **WHO is 58% of the Tier A cost**, and most WHO text is evidence and GRADE tables. A cheap page triage that sends only pages containing recommendation language could plausibly cut WHO by half. That figure is an estimate and has not been tested.
- Haiku 4.5 is about $1/M input and $5/M output. Output tokens are about 85% of the cost.

**Recommended run:** prose-v3 fixes, then a re-check on these same 12 guidelines (about $3), then Tier A (about $165, about 1–2 h), then Tier B ESC/WHO/SIGN (about $82). Load results into `kg.units` and `kg.unit_links` only after the schema v1.1 change.

## Files (all under /workspace/clinical-pathways/prose-steps/)
- `extract_prose_steps.py`: extractor (prose-v2); `revalidate.py`: re-scores saved output.
- `pilot_final/`: the 12 final `<id>.kg.json` files and `pilot_metrics.json`.
- `pilot_out/`: v1 run, kept for the v1-vs-v2 comparison.
- `pilot_out_v2/` and `pilot_out_v2_b/`: v2 runs.
- `pilot_input/`: cached pathway text (read-only copies from Neon).
- `audit/`: audit files and dry-run statistics.
- Logs: `pilot_run*.log`.
