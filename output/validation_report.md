# Migration validation report

**Result: 14 of 14 checks passed.**

| Check | Source (DBF) | Excel | SQL | Status |
|---|---:|---:|---:|:---:|
| Row count - customers | 203 | 203 | 203 | PASS |
| Row count - products | 60 | 60 | 60 | PASS |
| Row count - invoices | 1000 | 1000 | 1000 | PASS |
| Sum of invoices.total | 4708765.34 | 4708765.34 | 4708765.34 | PASS |
| Sum of products.price | 1304.66 | 1304.66 | 1304.66 | PASS |
| Sum of products.stock | 158770 | 158770 | 158770 | PASS |
| NULL dates - customers.since | 11 | 11 | 11 | PASS |
| NULL dates - invoices.inv_date | 18 | 18 | 18 | PASS |
| Non-empty memo notes | 164 | 164 | 164 | PASS |
| Memo notes with line breaks | 118 | 118 | 118 | PASS |
| Names with accents / enye | 202 | 202 | 202 | PASS |
| Garbled characters (mojibake) in names | 0 | 0 | 0 | PASS |
| Customer IDs missing in target | 0 | 0 | 0 | PASS |
| Orphan invoices (preserved + flagged) | 5 | 5 | 5 | PASS |

Source values are read straight from the original DBF/FPT files. Excel and SQL values are read back from the generated outputs.
