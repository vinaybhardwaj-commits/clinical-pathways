# ADA Standards of Care 2027, Section 9

Loader and extraction for one guideline source in the clinical-pathways knowledge graph.

- **Source:** American Diabetes Association, *Standards of Care in Diabetes 2027*, Section 9 "Pharmacologic Approaches to Glycemic Treatment".
- **Citation:** Diabetes Care 2027;50(Suppl 1):S209-S246. DOI 10.2337/dc27-S009. 38 PDF pages (journal pages S209 to S246).
- **Permission:** Even holds ADA's permission to use the Standards of Care (stated by V, 19 Dec 2026). The full text is therefore loaded.
- **PDF:** not in git (`*.pdf` is ignored). It is in R2 at `projects/clinical-pathways/ada/ada-soc-2027-s9.pdf` (1,822,856 bytes, MD5 960982fd6d3c697192dbb75569ba75e4) and listed in `r2/manifest.csv`.

## Files

| File | What it does |
| --- | --- |
| `extract_ada_s9.py` | Reads the PDF with poppler (`pdftohtml -xml`, `pdftotext -bbox`) and writes `ada_s9_items.json`. Stdlib only, deterministic. |
| `s9_figures.json` | Hand transcription of Figures 9.1 to 9.6 (71 nodes, 4 flow lists). The figures are graphics, so no text layer gives their order. |
| `ada_s9_items.json` | The loaded snapshot: 246 items and the hyphen-join log. |
| `load_ada_s9.py` | Registers source 24, renumbers `kg.source_precedence`, upserts the pathway row, writes the units and `contains` links. Idempotent. |
| `bind_ada_lexicon.py`, `bind_ada_alias.py`, `bind_ada_rxnorm.py` | Code tagging, adapted from `even/protocols/`. |

## Items

| Kind | Count | Unit type |
| --- | ---: | --- |
| `ada_recommendation` | 48 | `recommendation` (`rec_id`, grade string in `evidence_level`, strength `not_stated`) |
| `ada_prose` | 92 | `section` |
| `ada_preface` | 1 | `section` |
| `ada_table_row` | 18 | `section` (Table 9.1: 6, Table 9.2: 8, Table 9.3: 4) |
| `ada_table_caption` / `ada_table_note` | 3 / 3 | `section` |
| `ada_figure_caption` | 6 | `section` |
| `ada_figure_node` / `ada_figure_flow` | 71 / 4 | `section` |

`page_no` is the PDF page. The reference list is not loaded.

## Notes on the text

- A recommendation can carry several grades (one per clause). Each is kept inline in `text_with_grades` as `⟦X⟧` and the grade string is stored in `evidence_level`. Recommendation 9.12 has no final grade in the PDF.
- Table 9.3, row 2 keeps the PDF's own unmatched bracket "mmol/L)".
- Line-end hyphens are joined by vocabulary, with explicit soft and hard override lists in the extractor. The decisions are logged in `hyphen_joins`.
- The extraction was checked against the earlier `lemma-ada` recommendation list (48 ids match) and against a raw `pdftotext` word-coverage scan.

## Run order

From this folder, with poppler installed and a connection string in `DATABASE_URL`:

```bash
python3 -I extract_ada_s9.py <path-to-pdf> ada_s9_items.json   # optional; the snapshot is committed
python3 -I load_ada_s9.py
python3 -I bind_ada_lexicon.py
python3 -I bind_ada_alias.py
python3 -I bind_ada_rxnorm.py     # needs .scratch/rxnorm_bq_12_26 and .scratch/snomed_rf2_20251201 (from R2)
```

Every step can run twice; the second run changes nothing.

## Result (19 Dec 2026)

Pathway id 1634, ingest run 10. Binding runs 12 (lexicon and alias) and 13 (RxNorm drug re-bind), no LLM, USD 0. Primary bindings: 2,354 accepted, 306 needs_review, on 232 of the 246 lines.
