# Legacy Visual FoxPro (DBF) to Excel and SQL Migration: Demo Project

A small, fully reproducible example of how I migrate legacy Visual FoxPro data to
modern formats **without losing or silently changing any business data**.

> All data in this repository is **synthetic**. It was generated to reproduce the
> problems found in real legacy systems. No client data is included.

## The problem

Many companies still run on FoxPro/Clipper applications that nobody maintains any
more. Moving the data out is rarely a simple "export to Excel", because legacy
tables usually contain:

| Typical problem | How it shows up | How this project handles it |
|---|---|---|
| MEMO fields in a separate `.FPT` file | Notes are missing or truncated after export | Memo files are read together with the table; line breaks preserved |
| Accents and "enye" in Windows-1252 | Names appear as `PeÃ±a` | Explicit `cp1252` decoding; automated check for garbled text |
| Empty dates | Become `1899-12-30` or `1900-01-01` | Converted to real `NULL`, counts verified |
| Padding spaces in text fields | Joins and lookups fail | Safe trimming only |
| Duplicate customers | Reports show the same client twice | Kept and **flagged** (`DUPLICATE_CUSTOMER`), never auto-deleted |
| Invoices pointing to missing customers | Foreign keys cannot be created | Kept and **flagged** (`ORPHAN_CUSTOMER`), exposed in a SQL view |
| Zero prices, missing values | Silent errors in reports | Flagged for the client to review |

## What the project does

```
source_dbf/        Original FoxPro-style tables (DBF + FPT memo file)
      |
scripts/migrate.py  read -> safe cleaning -> quality flags -> write outputs
      |
output/migrated_data.xlsx   Excel workbook (one sheet per table + data-quality sheets)
output/migrated.sqlite      SQL database created from sql/schema.sql
      |
scripts/validate.py  independent re-check against the ORIGINAL files
      |
output/validation_report.md
```

Dataset: 3 tables (`customers` 203 rows, `products` 60 rows, `invoices` 1,000 rows).

## Validation results

`validate.py` re-reads the original DBF files and compares them with both outputs.
**14 of 14 checks pass**, including:

- Row counts identical in DBF, Excel and SQL
- Control totals identical (invoice total of 4,708,765.34; product stock of 158,770)
- Empty dates remain empty (11 in customers, 18 in invoices)
- 164 memo notes migrated, 118 of them with line breaks intact
- 202 names with accents preserved, 0 garbled characters

Full table: [`output/validation_report.md`](output/validation_report.md)

## Data-quality findings (reported, not hidden)

| Table | Finding | Records |
|---|---|---:|
| customers | Duplicate customer | 3 |
| customers | Missing "since" date | 11 |
| invoices | Orphan customer | 5 |
| invoices | Missing invoice date | 18 |
| products | Zero price | 2 |

Nothing was deleted. Each record carries a `dq_flag` column so the client can decide
what to correct. Orphan invoices can be listed with `SELECT * FROM v_orphan_invoices;`.

## How to run it

```bash
pip install -r requirements.txt
python scripts/generate_sample_data.py source_dbf   # create the sample FoxPro tables
python scripts/migrate.py source_dbf output         # migrate to Excel + SQL
python scripts/validate.py source_dbf output        # verify the result
```

## Adapting it to a real client project

- **Target database:** the demo loads SQLite so it runs anywhere. The same pipeline
  can load SQL Server, MySQL or PostgreSQL; the schema in `sql/schema.sql` uses
  portable types and only needs small adjustments.
- **Code page:** change `ENCODING` if the source uses another code page.
- **Larger systems:** the approach starts with an audit of tables, indexes and
  relationships, then a migration plan, a test migration with validation, and a
  final cutover.

## Tools

Python, pandas, dbfread, openpyxl, SQL. FoxPro-side knowledge (DBF/CDX/FPT formats,
code pages, indexes) comes from more than 15 years of maintaining production
FoxPro and Clipper systems.
