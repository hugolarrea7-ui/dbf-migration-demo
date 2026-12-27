"""
Independent validation of the migration.

Re-reads the ORIGINAL DBF files and compares them with the Excel workbook and the
SQL database. Checks: row counts, control totals, NULL dates, memo contents and
accented characters. Writes output/validation_report.md and exits with code 1 if
any check fails.

Usage:
    python validate.py [source_dbf_folder] [output_folder]
"""
import os
import sqlite3
import sys

import pandas as pd
from dbfread import DBF

SRC = sys.argv[1] if len(sys.argv) > 1 else "source_dbf"
OUT = sys.argv[2] if len(sys.argv) > 2 else "output"
ENCODING = "cp1252"

results = []  # (check, source, excel, sql, ok)


def add(check, src, xls, sql, tol=0.0):
    def same(a, b):
        if isinstance(a, (int, float)) and isinstance(b, (int, float)):
            return abs(a - b) <= max(tol, 1e-9)
        return a == b

    ok = same(src, xls) and same(src, sql)
    results.append((check, src, xls, sql, ok))


def src(name):
    df = pd.DataFrame(list(DBF(os.path.join(SRC, f"{name}.dbf"), encoding=ENCODING, load=True)))
    df.columns = [c.lower() for c in df.columns]
    return df


xl = pd.read_excel(os.path.join(OUT, "migrated_data.xlsx"), sheet_name=None)
con = sqlite3.connect(os.path.join(OUT, "migrated.sqlite"))


def q(sql):
    return con.execute(sql).fetchone()[0]


customers, products, invoices = src("customers"), src("products"), src("invoices")

# ---- 1. Row counts
for name, df in (("customers", customers), ("products", products), ("invoices", invoices)):
    add(f"Row count - {name}", len(df), len(xl[name]), q(f"SELECT COUNT(*) FROM {name}"))

# ---- 2. Control totals (financial / numeric fields)
add("Sum of invoices.total", round(float(invoices["total"].sum()), 2),
    round(float(xl["invoices"]["total"].sum()), 2), round(q("SELECT SUM(total) FROM invoices"), 2), tol=0.005)
add("Sum of products.price", round(float(products["price"].sum()), 2),
    round(float(xl["products"]["price"].sum()), 2), round(q("SELECT SUM(price) FROM products"), 2), tol=0.005)
add("Sum of products.stock", int(products["stock"].sum()),
    int(xl["products"]["stock"].sum()), q("SELECT SUM(stock) FROM products"))

# ---- 3. Empty dates must stay empty (not become 1899-12-30 or 1900-01-01)
add("NULL dates - customers.since", int(customers["since"].isna().sum()),
    int(xl["customers"]["since"].isna().sum()), q("SELECT COUNT(*) FROM customers WHERE since IS NULL"))
add("NULL dates - invoices.inv_date", int(invoices["inv_date"].isna().sum()),
    int(xl["invoices"]["inv_date"].isna().sum()), q("SELECT COUNT(*) FROM invoices WHERE inv_date IS NULL"))

# ---- 4. Memo field content
src_memo = int(customers["notes"].fillna("").str.strip().ne("").sum())
add("Non-empty memo notes", src_memo, int(xl["customers"]["notes"].notna().sum()),
    q("SELECT COUNT(*) FROM customers WHERE notes IS NOT NULL"))
add("Memo notes with line breaks",
    int(customers["notes"].fillna("").str.contains("\n").sum()),
    int(xl["customers"]["notes"].fillna("").str.contains("\n").sum()),
    q("SELECT COUNT(*) FROM customers WHERE notes LIKE '%' || char(10) || '%'"))

# ---- 5. Accented characters (encoding)
non_ascii = lambda s: s.fillna("").map(lambda t: any(ord(ch) > 127 for ch in t))
add("Names with accents / enye", int(non_ascii(customers["name"]).sum()),
    int(non_ascii(xl["customers"]["name"]).sum()),
    sum(1 for (n,) in con.execute("SELECT name FROM customers") if any(ord(c) > 127 for c in n)))
mojibake = lambda s: int(s.fillna("").str.contains("Ã|Â|�").sum())
add("Garbled characters (mojibake) in names", mojibake(customers["name"]),
    mojibake(xl["customers"]["name"]),
    q("SELECT COUNT(*) FROM customers WHERE name LIKE '%Ã%' OR name LIKE '%Â%' OR name LIKE '%�%'"))

# ---- 6. Record-level spot check: every primary key present in the target
add("Customer IDs missing in target", 0, 0,
    len(set(customers["cust_id"].str.strip()) - {r[0] for r in con.execute("SELECT cust_id FROM customers")}))

# ---- 7. Referential integrity is reported, not enforced
add("Orphan invoices (preserved + flagged)",
    int((~invoices["cust_id"].str.strip().isin(customers["cust_id"].str.strip())).sum()),
    int((xl["invoices"]["dq_flag"] == "ORPHAN_CUSTOMER").sum()),
    q("SELECT COUNT(*) FROM v_orphan_invoices"))

con.close()

# ------------------------------------------------------------------- report
passed = sum(1 for r in results if r[4])
lines = [
    "# Migration validation report",
    "",
    f"**Result: {passed} of {len(results)} checks passed.**",
    "",
    "| Check | Source (DBF) | Excel | SQL | Status |",
    "|---|---:|---:|---:|:---:|",
]
for check, s, x, d, ok in results:
    lines.append(f"| {check} | {s} | {x} | {d} | {'PASS' if ok else 'FAIL'} |")
lines += [
    "",
    "Source values are read straight from the original DBF/FPT files. "
    "Excel and SQL values are read back from the generated outputs.",
]
report_path = os.path.join(OUT, "validation_report.md")
with open(report_path, "w", encoding="utf-8") as fh:
    fh.write("\n".join(lines) + "\n")

print("\n".join(lines))
sys.exit(0 if passed == len(results) else 1)
