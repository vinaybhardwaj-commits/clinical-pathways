# Clinical pathways database

This repo is the backup of the clinical pathways database. It keeps the scripts that built the database, the item lists they used, the database schema, a full data export, and a list of every PDF in R2. You can rebuild the whole database from this repo alone. The PDFs themselves stay in R2. This repo lists them in `r2/manifest.csv` with their sizes and MD5 hashes.

## What is in the database

The database holds diagnostic and treatment pathways and guidelines from 8 sources: one row per document in the `pathways` table, with one row per source in the `sources` table. Each row has a title, specialty, condition, document type, version or date, web link, PDF link, summary, and the extracted full text. Some rows also hold structured steps (`diagnostic_steps`, JSON). A full-text search index (`search`) covers title, condition, specialty and text.

Counts on 16 Dec 2026 (8 sources, 1,371 rows):

| Source | Rows | With full text | With PDF in R2 | With structured steps |
| --- | ---: | ---: | ---: | ---: |
| NICE guidance | 397 | 291 | 291 | 0 |
| ACR Appropriateness Criteria | 280 | 280 | 0 | 280 |
| WHO guidelines | 272 | 262 | 263 | 0 |
| ICMR Standard Treatment Workflows | 192 | 160 | 192 | 0 |
| NCCN Guidelines | 92 | 92 | 92 | 0 |
| SIGN (Scottish Intercollegiate Guidelines Network) | 75 | 70 | 70 | 0 |
| Even Healthcare care standards (internal) | 32 | 32 | 32 | 31 |
| ESC Clinical Practice Guidelines | 31 | 31 | 31 | 0 |

Notes:
- ACR rows come from the ACR web pages as text and structured variants, so they have no PDF.
- The Even rows come from two internal Markdown files (`even/standards.md` and `even/governance.md`). Their `url` is a stable key of the form `even://standards/<slug>`.
- `full_text` holds at most 400,000 characters. When a document is longer, `extra.full_text_truncated` is true, and the full document is the PDF in R2.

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
| **Total** | | **928** | **1.5 GiB** |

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
| `data/items/` | Item lists that the crawlers made and the loaders used |
| `data/logs/` | Small run logs |
| `data/pathways-nccn-list.csv` | NCCN guideline list |

No secrets are in this repo. Never add connection strings, tokens or rclone keys.
