# Clinical pathways database

This repo is the backup of the clinical pathways database (version 0.7.4, see `VERSION`, `CHANGELOG.md` and `BUILD_LOG.md`). It keeps the scripts that built the database, the item lists they used, the database schema, a full data export, and a list of every PDF in R2. You can rebuild the whole database from this repo alone. The PDFs themselves stay in R2. This repo lists them in `r2/manifest.csv` with their sizes and MD5 hashes.

## What is in the database

The database holds diagnostic and treatment pathways and guidelines from 9 sources: one row per document in the `pathways` table, with one row per source in the `sources` table. Each row has a title, specialty, condition, document type, version or date, web link, PDF link, summary, and the extracted full text. Some rows also hold structured steps (`diagnostic_steps`, JSON). A full-text search index (`search`) covers title, condition, specialty and text.

Counts on 19 Dec 2026 (9 sources, 1,414 rows):

| Source | Rows | With full text | With PDF in R2 | With structured steps |
| --- | ---: | ---: | ---: | ---: |
| NICE guidance | 397 | 291 | 291 | 0 |
| ACR Appropriateness Criteria | 280 | 280 | 0 | 280 |
| WHO guidelines | 272 | 262 | 263 | 0 |
| ICMR Standard Treatment Workflows | 192 | 160 | 192 | 0 |
| NCCN Guidelines | 92 | 92 | 92 | 0 |
| SIGN (Scottish Intercollegiate Guidelines Network) | 75 | 70 | 70 | 0 |
| Even Healthcare care standards (internal) | 74 | 74 | 32 | 73 |
| ESC Clinical Practice Guidelines | 31 | 31 | 31 | 0 |
| ADA Standards of Care in Diabetes (Section 9, 2027) | 1 | 0 | 1 | 0 |

Notes:
- ACR rows come from the ACR web pages as text and structured variants, so they have no PDF.
- 32 Even rows come from two internal Markdown files (`even/standards.md` and `even/governance.md`), with `url` keys `even://standards/<slug>`. Since v0.7.0, 42 more come from Even's OPD protocols and governance metrics (Google Docs), with keys `even://protocols/<slug>` and `even://governance/clinical-gov-metrics-monitoring`. Those 42 have no PDF in R2; `extra.google_doc_id` names the source doc. See "Even OPD protocols and governance metrics" below.
- `full_text` holds at most 400,000 characters. When a document is longer, `extra.full_text_truncated` is true, and the full document is the PDF in R2.

## Flowchart graph (Run 7)

The flowchart pages of the guideline PDFs are extracted into a graph. The raw tables are `extraction_runs`, `pages`, `flow_nodes`, `flow_edges` and `page_reviews`.

- Run 7 (16–17 Dec 2026) merges two vision models (ft/26b-r7 and e4b) with merge-v1. Each node and edge has `provenance` (ft, e4b or both), `agreement` and `in_default`.
- The default graph is `pages.run_id = 7` and `in_default = true`.
- Run 7 counts: 2,268 flowcharts (2,267 pages with default nodes, in 413 pathways), 30,726 default nodes, 22,768 default edges.
- Default nodes by source: NCCN 14,858; ICMR 9,251; WHO 3,146; ESC 2,710; SIGN 741; NICE 20.
- The extraction and merge code is in `flowcharts/` (pilot, full run, follow-up fixes and the Modal driver).

## Knowledge graph layer (kg schema)

The `kg` schema is the single canonical layer over the raw tables. Applications must read clinical content from `kg`, not from the raw tables. The raw tables stay unchanged. `kg` refers to them by id.

| Table | What it holds |
| --- | --- |
| `kg.units` | One row per knowledge unit from any source: flow node, flow edge, ACR scenario, ACR procedure rating, Even criterion, pathway, prose recommendation. Each unit has a stable `uid`, its source, pathway, page, raw-row id, R2 key and text. |
| `kg.unit_links` | Directed links between units: `flow` (flowchart edge), `scenario_recommends` (ACR scenario to rated procedure), `contains` (document to part). Each link has a stable `link_uid`. |
| `kg.concepts` | Terminology concepts (SNOMED CT, RxNorm, LOINC, ICD-10-CM), with `kg.concept_synonyms` and `kg.concept_relations`. |
| `kg.mentions` | Clinical mentions in a unit, with role, assertion (present, negated, conditional, ...) and origin (label, details, ...). |
| `kg.mention_concepts` | Many-to-many links from a mention to concepts, with match method, score and review status. |
| `kg.source_precedence` | Source order when sources disagree: Even 1, ICMR 2, ADA 3, NICE 4, SIGN 5, WHO 6, ESC 7, NCCN 8, ACR 9 (ADA added in v0.7.5; NICE to ACR moved down by one). |
| `kg.abbreviation_overrides` | Corpus-derived and curated abbreviations (abbr-v1) and curated term-to-concept aliases (alias-v1). |
| `kg.binding_review_queue` | Clinician review queue; verdicts go to `kg.binding_reviews`. |
| `kg.ingest_runs`, `kg.binding_runs`, `kg.schema_migrations` | Provenance of each load, binding run and schema change. |

Views: `kg.v_unit_concepts`, `kg.v_concept_pathways`, `kg.v_concept_next_steps`, `kg.v_units_by_precedence`.

Stable unit ids:

| unit_type | uid pattern |
| --- | --- |
| flow_node | `<SRC>:<pathway_id>:<page_no>:node:<node_key>` |
| flow_edge | `<SRC>:<pathway_id>:<page_no>:edge:<from_key>><to_key>` (`~2`, `~3` for repeat pairs) |
| acr_scenario | `ACR:<pathway_id>:v<variant>` |
| acr_procedure_rating | `ACR:<pathway_id>:v<variant>:proc:<ordinal>` |
| even_criterion | `EVEN:<pathway_id>:<json key>[<index>]` |
| pathway | `ACR:<pathway_id>:pathway`, `EVEN:<pathway_id>:pathway` |

Counts on 17 Dec 2026 after v0.7.0 (kg schema v1.3; the v0.6.0 enrichment plus the Even protocol load):

| kg table | Rows |
| --- | ---: |
| kg.units | 274,678 (197,973 recommendation from prose guidelines; 30,726 flow_node; 22,768 flow_edge; 1,382 acr_scenario; 16,546 acr_procedure_rating; 354 pathway; 4,929 even_criterion) |
| kg.unit_links | 201,284 (163,174 flow: 22,768 flowchart + 140,406 prose; 16,546 scenario_recommends; 13,994 alternative; 6,311 contains; 1,259 exception); 0 orphans |
| kg.thresholds | 43,133 (numeric thresholds and doses from prose units) |
| kg.source_precedence | 9 |
| kg.abbreviation_overrides | 2,500 (2,369 corpus, 118 curated abbreviations, 13 curated aliases) |
| kg.concepts | 24,025 (SNOMED CT 19,790; LOINC 2,595; RxNorm 1,365; ICD-10-CM 275), with 53,966 synonyms and 3,395 relations |
| kg.mentions | 465,379 (prose text 362,617; Even text 11,672, of which 10,450 from the v0.7.0 protocol tagging; details 35,217; label 34,333; ACR procedure 16,601; ACR scenario 4,939) |
| kg.mention_concepts | 376,004 (251,551 accepted; 109,544 needs_review; 14,909 rejected); 0 orphans; 0 mentions with 2+ primary bindings |
| kg.binding_runs | 8 (Phase 2B USD 74.81; acr-procedure-map-v1 USD 1.03; phase2b-recovery-v1 USD 6.58; prose-binding-v1 USD 83.54; v0.6.0 runs 5 to 7; run 9 Even lexicon and alias tagging, USD 0) |
| kg.binding_review_queue | 300 (clinician review sample) |

Rebuild the kg layer. All three scripts are idempotent.

```bash
python3 ontology/apply_schema.py        # needs pglast; applies ontology/schema_v1.sql and seeds kg.source_precedence
python3 ontology/ingest_kg_units.py     # loads kg.units and kg.unit_links, then verifies counts and orphans
python3 ontology/build_abbreviations.py # rebuilds abbreviations_v1.json and kg.abbreviation_overrides
```

## Terminology index and concept binding

- `ontology/terminology.db` is a local SQLite + FTS5 index (v2, 765.5 MB after the v0.6.0 RxNorm upgrade, about 1.6M search terms). It is not in Git. v2 is built by `ontology/build_terminology_index_v2.py` from the official SNOMED CT International RF2 Snapshot (2025-12-01: 378,612 concepts, IS-A hierarchy, US/GB synonyms, text definitions) and LOINC 2.83 (112,405 concepts, panels, RSNA Radiology Playbook), with ICD-10-CM FY2027 carried forward from v1 and RxNorm 12_26 (December 2026) from BigQuery since v0.6.0. The raw releases are archived in R2 under `projects/clinical-pathways/terminology/`. `ontology/verify_terminology_v2.py` checks it. Report: `ontology/TERMINOLOGY_V2_REPORT.md`. The v1 build is `ontology/build_terminology_index_v1.py`.
- `ontology/terminology.py` gives exact, abbreviation-expanded and full-text candidates.
- Pilot results are in `ontology/PHASE1_REPORT.md` and `ontology/PHASE2A_REPILOT.md`. On the 100-node pilot, fully correct clinical nodes rose from 29.6% to 46.9%. Correct-or-partial nodes rose from 42.0% to 76.5%.


### Phase 2B: full concept binding (17 Dec 2026)

- `ontology/full_binding.py` bound 28,192 work items with Bedrock Claude Haiku 4.5: 25,435 clinical flow nodes, 1,382 ACR scenarios, 1,071 distinct ACR procedures (written to 16,546 rating units) and 304 Even criteria. Spend: USD 74.81.
- Status rule: `accepted` only for exact, abbreviation-exact and equivalent curated-alias matches (35,737). Fuzzy matches are `needs_review` (29,400).
- Gate: 6,012 flow nodes that the model marked administrative or generic structural got no binding.
- `kg.mentions.origin` tells label mentions from details mentions.
- Cross-source overlap (accepted): 1,225 concepts link 2 or more sources, 392 link 3 or more, 141 link 4 or more.
- `ontology/load_bindings.py` loads the shards into Neon (idempotent). `ontology/review_sample_300.csv` is the clinician review sample.
- Report: `ontology/PHASE2B_BINDING_REPORT.md`.

### TOP-15: Phase 2B cleanup and prose concept binding (17 Dec 2026)

- Curated ACR procedure map (`ontology/acr_map.py`, `ontology/acr_procedure_map_v1.json`): ACR procedure-rating mentions with an accepted binding rose from 29.8% to 76.4% (12,689 of 16,601). Replaced bindings are kept as `rejected` (5,478).
- Gated flow-node recovery (`ontology/recover_gated.py`): 3,237 of the 6,012 gated nodes re-triaged as clinical and re-bound; 2,376 more units have mentions (clinical flow nodes with mentions 19,417 -> 21,793 of 25,435).
- Prose binding (`ontology/prose_binding.py`): 197,973 recommendation units (183,585 distinct texts), 68,201 unique (query, type) pairs. 362,617 mentions in 191,355 units; 281,758 bindings (77.7% bound): 166,263 accepted (45.9%), 115,495 needs_review. Spot check of accepted: 21/25.
- Cross-source overlap (accepted): 12,562 concepts; 4,935 link 2+ sources, 2,541 link 3+, 1,338 link 4+, 267 link 6+; max 8.
- Spend: cleanup USD 7.61, pilot USD 0.53, full prose run USD 83.54 (total USD 91.68).
- `python ontology/prose_binding.py load` is idempotent; `verify` checks counts, orphans and linkage; `sample` writes `ontology/prose_review_sample_100.csv`.
- Reports: `ontology/TOP15_CLEANUP_AND_PROSE_PILOT.md`, `ontology/PROSE_BINDING_REPORT.md`.

### v0.6.0: RxNorm 12_26, drug re-bind, noise cleanup, pair triage and hierarchy (17 Dec 2026)

- terminology.db now carries RxNorm 12_26 from BigQuery (93,554 concepts, 343,613 relations, ATC and SNOMED CT US cross-references); `ontology/upgrade_rxnorm_bq.py`.
- `ontology/kg_enrich_v060.py` (schema v1.3 adds `kg.binding_status_log` and the `ATC` system):
  - Pass 2 re-bound drug, drug class and regimen mentions: 760 newly bound, 473 needs_review upgraded to accepted.
  - Pass 3A rejected 1,611 programmatic-noise bindings (training, supervision, supply, guideline references ...).
  - Pass 3B triaged the top 2,000 needs_review pairs: 29,394 mentions promoted, 7,389 rejected (spot check 23/25 and 22/25).
  - Pass 1 loaded the SNOMED hierarchy (14,443 ancestors, 59,738 is_a, 29,393 attribute edges), RxNorm edges, ATC classes (`in_atc_class`) and RxNorm -> SNOMED `same_as` edges.
- Roll-up example: everything under Diabetes mellitus reaches 1,686 mentions in all 8 sources; ATC C07 reaches 11 beta-blockers.
- kg: 42,991 concepts, 95,270 relations, 365,554 bindings (242,703 accepted); 240,219 mentions with an accepted primary. Spend USD 3.62.
- Report: `ontology/KG_ENRICHMENT_V060_REPORT.md`.

### Phase 3: prose guideline extraction (17 Dec 2026)

- `prose-steps/extract_prose_steps.py` (prompt prose-v3) reads guideline text (full R2 PDF text from `prose-steps/fetch_full_texts.py` where `full_text` was cut at 400k chars), chunks it, and asks Bedrock Claude Haiku 4.5 for structured steps, links and thresholds.
- Scope: 737 guidelines. Output written for all 737 (NICE 339, WHO 268, SIGN 73, ESC 31, ICMR 25, NCCN 1); 733 have units. The first run stopped at its USD 244 budget with WHO 959, 1400 and 878 unfinished; a resumed run (USD 7.40) finished them.
- Result: 197,973 recommendation units, 155,659 links, 43,133 thresholds. Spend: extraction USD 251.91 (full run USD 244.51 + resumed run USD 7.40), about USD 262.7 including the pilot and re-checks.
- `prose-steps/ingest_prose_kg.py` loads the output into `kg.units` (`unit_type='recommendation'`, uid `<SRC>:<pathway_id>:recommendation:prose-v3-...`), `kg.unit_links` and `kg.thresholds`. It is idempotent and touches no other rows. `--verify-only` checks counts and orphans.
- Reports: `prose-steps/PROSE_PILOT_REPORT.md`, `prose-steps/PROSE_FULL_REPORT.md`.

## Even OPD protocols and governance metrics (v0.7.0, 17 Dec 2026)

Loaded so that the Lemma nudge rules (Even's live consult copilot) can cite the exact Even line each rule enforces, ahead of ICMR, NICE and the other sources.

- **Sources** (Google Docs, read 17 Dec 2026): *Clinical Protocols at EVEN -FINAL* (doc `1nCtTaFW74dqj_b7bTzdJmkwyGzRpr5zlFim-EeH5gG0`) and *Clinical Gov Metrics - Monitoring*, 13 Dec version (doc `1UDkRs5r958iy7KqbxqTAgEazIxc--kVCb7m1VtTtgL0`).
- **Rows:** 42 pathways (ids 1550 to 1591, source 22). One per protocol section (40 disease sections, telemedicine and teleconsult script, chronic programme templates), plus one for the governance doc. `document_type` is `care standard` (protocols) or `policy` (governance).
- **Citable lines (`even_criterion` units):** 4,625.
  - `protocol_lines[i]`: 3,195 paragraphs and table rows from the protocol text, each with its heading path.
  - `image_lines[i]`: 1,408 lines transcribed from 144 of the 152 images in the protocol doc (tables, flowcharts, charts), word for word, by four Sonnet 5.5 agents (`claude-sonnet-5-5`). Each line keeps its image number, kind and title. Not loaded: 2 drawings the Docs API gives no download for (images 82 and 99), 6 photos or logos with no clinical text. Images 3, 42, 51, 59, 75, 84, 85, 86, 91, 144, 145, 149 and 151 are cropped or low resolution in the source and carry `[illegible]` where unreadable.
  - Governance: `ipd_parameters` I1 to I6, `opd_parameters` O1 to O6, `zero_tolerance` Z1 to Z6, `red_flag_medicines` (4 classes).
- **Ingest runs:** 8 (text, 1.0.0) and 9 (text plus image lines, 1.1.0). `contains` links from each pathway unit to its lines: 4,625.
- **Medical codes (binding run 9, no LLM, USD 0):**
  - `even-lexicon-v1`: longest word-bounded exact match of `kg.concept_synonyms` (kinds preferred, synonym, short, display, consumer, preferred_gb, brand, prescribable_name). Hierarchy-ancestor concepts and non-clinical semantic tags (qualifier value, physical object, occupation and similar) are excluded, plus a stop list of generic words. Three-letter capitalised abbreviations match case-sensitively. One candidate concept = `accepted`; several = `needs_review`. 10,060 mentions: 8,458 accepted, 1,602 needs_review.
  - `even-alias-v1`: curated Even abbreviations on spans the lexicon left empty (HbA1c, DM, T2DM, HTN, CKD, ACEi, ARB, NSAID, statin, eGFR, UACR, TG, LDL, URTI, antibiotics, benzodiazepines, OHA). 390 mentions, all accepted.
  - 3,516 of the 4,625 lines carry at least one code; most of the rest are headings or administrative text. Drugs the graph does not hold (for example olmesartan, cilnidipine) get no code until the RxNorm members are added.
- **Rebuild** (from the repo root, `DATABASE_URL` set):
  ```bash
  cd even/protocols
  python3 -I parse_gdoc_json.py <documents.get JSON of the protocols doc>      # writes blocks.json
  python3 -I build_items.py <gov metrics Markdown export> even_protocol_items.json
  python3 -I merge_image_lines.py even_protocol_items.json                     # adds image_transcriptions/out*.jsonl
  python3 -I load_even_protocols.py                                            # pathways + kg units + contains links
  python3 -I bind_even_lexicon.py && RUN=<new run id> python3 -I bind_even_alias.py
  ```
  `even_protocol_items.json` is the loaded snapshot, so the last two steps can run from it directly. Image files are not in the repo; `image_transcriptions/img_manifest.json` maps each image number to its section and Docs object id.

## ADA Standards of Care, Section 9 (v0.7.5, 19 Dec 2026)

ADA *Standards of Care in Diabetes 2027*, Section 9 "Pharmacologic Approaches to Glycemic Treatment" (Diabetes Care 2027;50 Suppl 1:S209-S246, doi 10.2337/dc27-S009). Even holds ADA's permission to use the Standards of Care (stated by V, 19 Dec 2026), so the full text is loaded. The PDF is in R2 only (`projects/clinical-pathways/ada/ada-soc-2027-s9.pdf`), never in git.

- **Source:** `sources` id 24, "ADA Standards of Care in Diabetes". One pathway row (id 1634, `document_type` guideline, url `https://doi.org/10.2337/dc27-S009`). Ingest run 10.
- **Lines (246, plus 1 pathway unit and 246 `contains` links):** 48 recommendations (`recommendation` units with `rec_id`, grade in `evidence_level`), 92 prose paragraphs, 1 preface, 18 table rows (Tables 9.1, 9.2, 9.3), 3 table captions, 3 table notes, 6 figure captions, 71 figure nodes and 4 figure flows (Figures 9.1 to 9.6, hand-transcribed). All non-recommendation lines are `section` units.
- **Precedence:** `kg.source_precedence` is now Even 1, ICMR 2, ADA 3, NICE 4, SIGN 5, WHO 6, ESC 7, NCCN 8, ACR 9. `ontology/apply_schema.py` seeds the same numbers. Nothing else reads the numbers.
- **Codes (binding runs 12 and 13, no LLM, USD 0):** 2,354 accepted and 306 needs_review primary bindings on 232 of the 246 lines. `ada-lexicon-v1` 1,752 accepted and 306 needs_review, `ada-alias-v1` 595 accepted, `ada-rxnorm-v1` 7 accepted (RxNorm 12_26 drug re-bind).
- **Rebuild** (from `ada/`, PDF path and `DATABASE_URL` or the private connection file set; see `ada/README.md`):
  ```bash
  python3 -I extract_ada_s9.py <pdf> ada_s9_items.json
  python3 -I load_ada_s9.py
  python3 -I bind_ada_lexicon.py && python3 -I bind_ada_alias.py && python3 -I bind_ada_rxnorm.py
  ```

## Lemma rule sources

The executable rulebook (CQL v0.3.2, value sets, tests, ranker spec) is in `lemma/cql/`; start with `lemma/cql/README.md`.


`lemma/lemma_rule_sources.csv` maps each Lemma nudge rule to its threshold, the Even unit uids it cites first and the supporting guideline unit uids, with notes where Even and the guidelines differ. The full rulebook and its CQL version are Claude Docs: *Lemma: rulebook* and *Lemma: rulebook in CQL*. Clinical rulings recorded there (17 Dec 2026, Dr Vinay Bhardwaj): rule 3b (HbA1c interval) and rule 3g (diabetes screening) follow ICMR rather than Even's own protocol; rule 1j exempts sore throat with Centor 3 or more or FeverPAIN 2 or more.

## Where the live database is

- Neon work account, project **neon-amethyst-river**, database **clinical_pathways**.
- The connection string is not in this repo. Get it from the Neon console or from the owner.

## Where the PDFs are

- Storage: Cloudflare R2, bucket **tailnet-box**, served through the rclone remote that the tailnet-box setup calls `box`.
- Prefix: **`projects/clinical-pathways/<source>/`**, with one folder per source.

| R2 folder | Source | Files | Size |
| --- | --- | ---: | ---: |
| `projects/clinical-pathways/who/` | WHO guidelines | 250 | 580 MiB |
| `projects/clinical-pathways/icmr/` | ICMR Standard Treatment Workflows | 191 | 390 MiB |
| `projects/clinical-pathways/esc/` | ESC Clinical Practice Guidelines | 31 | 231 MiB |
| `projects/clinical-pathways/nccn/` | NCCN Guidelines | 92 | 171 MiB |
| `projects/clinical-pathways/sign/` | SIGN | 71 | 83 MiB |
| `projects/clinical-pathways/nice/` | NICE guidance | 291 | 74 MiB |
| `projects/clinical-pathways/even/` | Even Healthcare care standards (the 2 source Markdown files) | 2 | 0.4 MiB |
| `projects/clinical-pathways/ada/` | ADA Standards of Care 2027, Section 9 (PDF, not in git) | 1 | 1.7 MiB |
| **Total** | | **929** | **1.5 GiB** |

### How a row links to its PDF

- The `r2_key` column holds the full object key inside the bucket, for example `projects/clinical-pathways/nccn/all.pdf`.
- The `pdf_url` column holds the original public web address of the PDF, where there is one.
- Rows with no PDF have `r2_key` set to null.
- 927 distinct keys are in use, and every one is in R2. 14 keys are shared by more than one row (for example, WHO and ICMR documents that cover more than one topic). One SIGN file (`sign-116-management-of-diabetes-quick-reference-guide.pdf`) is in R2 but no row points to it.
- The 32 Even rows point to the 2 Even source files (30 rows to the standards file, 2 to the governance file). Each row holds its own part of the text.

### How to download the PDFs

You need rclone with a remote for the tailnet-box R2 bucket. The setup keeps its config in `~/.config/tailnet-box/rclone.conf`, where the remote is called `box`. This repo has no keys. Get access from the owner.

```bash
CONF=~/.config/tailnet-box/rclone.conf
# List one source folder
rclone --config $CONF ls box:tailnet-box/projects/clinical-pathways/nccn/
# Download one file, using a row's r2_key
rclone --config $CONF copyto box:tailnet-box/projects/clinical-pathways/nccn/all.pdf ./all.pdf
# Download everything (about 1.5 GiB)
rclone --config $CONF copy box:tailnet-box/projects/clinical-pathways/ ./clinical-pathways-pdfs/ --transfers 16
# Check a download against the manifest
rclone --config $CONF md5sum box:tailnet-box/projects/clinical-pathways/nccn/ | head
```

`r2/manifest.csv` lists every object with its key, size in bytes, MD5 and modified time.

## Restore the database

1. Create an empty Postgres database (version 12 or later).
2. Install `psql` and `gunzip`.
3. From the repo root, run:
   ```bash
   DATABASE_URL='<connection string of the new database>' ./db/restore.sh
   ```
4. The script creates the tables from `db/schema.sql` and loads every `db/export/*.jsonl.gz` file. It then resets the id sequences and prints the row counts. You should see 8 sources and 1,371 pathways.
5. The `search` column is a generated column, so Postgres rebuilds it during the load.

To refresh the export from the live database, run `python3 db/export.py db/export` on a machine that has the private connection file used by `scripts/db.py`. Then commit the result.

## Repo layout

| Path | What it holds |
| --- | --- |
| `db/schema.sql` | Tables, constraints and indexes, as in the live database |
| `db/export/` | Full data export, gzipped JSONL, one JSON object per row; each file is under 50 MB |
| `db/restore.sh` | Restore script (see above) |
| `db/export.py` | Script that makes the export |
| `r2/manifest.csv` | Every R2 object: key, size, MD5, modified time |
| `scripts/` | Loaders and crawlers (`db.py` is the HTTP SQL helper; it reads the connection string from a private file outside the repo) |
| `esc_ft/` | ESC full-text fetch scripts and candidate lists |
| `even/` | Even internal standards: source files, parser (`build.py`) and loader (`load.py`) |
| `even/protocols/` | v0.7.0 Even OPD protocols and governance metrics: Google Docs parsers, item builder, image transcriptions, loader, code tagging, loaded snapshot `even_protocol_items.json` |
| `ada/` | v0.7.5 ADA Standards of Care 2027 Section 9: extractor, hand-transcribed figures, loaded snapshot `ada_s9_items.json`, loader, three binders, README |
| `lemma/lemma_rule_sources.csv` | Lemma rule to Even and guideline citations |
| `data/items/` | Item lists that the crawlers made and the loaders used |
| `data/logs/` | Small run logs |
| `data/pathways-nccn-list.csv` | NCCN guideline list |
| `flowcharts/` | Flowchart extraction (pilot, full Run 7, merge, follow-up fixes, Modal driver) |
| `ontology/schema_v1.sql` | kg schema v1.1 (idempotent) |
| `ontology/apply_schema.py`, `ontology/ingest_kg_units.py` | Apply the kg schema; load kg.units and kg.unit_links |
| `ontology/build_abbreviations.py`, `ontology/abbreviations_v1.json` | Abbreviation dictionary builder and its output |
| `ontology/harvest_*.py`, `ontology/build_terminology_index.py`, `ontology/terminology.py`, `ontology/termnorm.py` | Terminology harvest, local index build and lookup |
| `ontology/*pilot*`, `ontology/gold_mentions.py`, `ontology/manual_*` | 100-node pilot: sample, scripts, outputs, gold and manual judgements |
| `ontology/full_binding.py`, `ontology/load_bindings.py`, `ontology/curated_aliases_v1.json` | Phase 2B binding run, Neon loader, curated aliases |
| `ontology/full_binding/ledger.json`, `ontology/kg_binding_verify.json`, `ontology/review_sample_300.csv` | Phase 2B spend ledger, verification output, review sample (shard files stay on the box) |
| `ontology/build_terminology_index_v2.py`, `ontology/verify_terminology_v2.py`, `ontology/terminology_v2.db.stats.json` | Terminology index v2 build (SNOMED CT RF2 + LOINC 2.83) and checks |
| `ontology/acr_map.py`, `ontology/acr_procedure_map_v1.json`, `ontology/acr_map/`, `ontology/recover_gated.py`, `ontology/gated_recovery/`, `ontology/cleanup_verify.json` | TOP-15 ACR procedure map and gated flow-node recovery |
| `ontology/prose_binding.py`, `ontology/prose_binding/`, `ontology/prose_binding_verify.json`, `ontology/prose_review_sample_100.csv` | Prose concept binding: script, ledgers, logs, verification, review sample (extract shards and pair cache stay on the box) |
| `ontology/kg_enrich_v060.py`, `ontology/schema_v1_3.sql`, `ontology/kg_v060_*.py`, `ontology/kg_enrich_v060/`, `ontology/pass3a_rejected_noise.csv`, `ontology/pass3b_pair_triage_2000.csv`, `ontology/audit/` | v0.6.0 kg enrichment (Passes 1 to 3), checks, outputs and audit files |
| `ontology/upgrade_rxnorm_bq.py` | RxNorm 12_26 upgrade of terminology.db |
| `ontology/PHASE1_REPORT.md`, `ontology/PHASE2A_REPILOT.md`, `ontology/PHASE2B_BINDING_REPORT.md` | Phase reports |
| `prose-steps/` | Phase 3 prose extraction and Neon loader scripts, kg schema v1.2, pilot and full-run reports, small audit files (raw outputs stay on the box) |
| `VERSION`, `CHANGELOG.md`, `BUILD_LOG.md` | Version, change history and dated build log |

No secrets are in this repo. Never add connection strings, tokens or rclone keys.
