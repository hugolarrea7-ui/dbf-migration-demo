"""
Migrate Visual FoxPro tables (DBF + FPT memo files) to Excel and to a SQL database.

Design rules:
  1. Never silently delete or alter business data. Problems are FLAGGED and REPORTED.
  2. Only safe cleaning is applied: trim padding spaces, normalise line breaks,
     convert empty dates to NULL.
  3. Output is validated separately by validate.py.

Usage:
    python migrate.py [source_dbf_folder] [output_folder]
"""
import os
import re
import sqlite3
import sys

import pandas as pd
from dbfread import DBF
from openpyxl.utils import get_column_letter

SRC = sys.argv[1] if len(sys.argv) > 1 else "source_dbf"
OUT = sys.argv[2] if len(sys.argv) > 2 else "output"
SCHEMA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "sql", "schema.sql")
ENCODING = "cp1252"  # Windows-1252, the usual code page for Spanish-language FoxPro data

os.makedirs(OUT, exist_ok=True)


def read_dbf(name: str) -> pd.DataFrame:
    """Read a DBF (memo fields are read automatically from the matching .FPT)."""
    table = DBF(os.path.join(SRC, f"{name}.dbf"), encoding=ENCODING, load=True)
    df = pd.DataFrame(list(table))
    df.columns = [c.lower() for c in df.columns]
    return df


def clean_text(value):
    """Trim xBase padding and normalise line breaks. Returns None for empty text."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    text = str(value).replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+\n", "\n", text).strip()
    return text if text else None


customers = read_dbf("customers")
products = read_dbf("products")
invoices = read_dbf("invoices")

# ----------------------------------------------------------------------- cleaning
for df, cols in ((customers, ["cust_id", "name", "city", "phone", "notes"]),
                 (products, ["code", "descr"]),
                 (invoices, ["inv_no", "cust_id"])):
    for c in cols:
        df[c] = df[c].map(clean_text)

# ------------------------------------------------------------------ quality flags
customers["dq_flag"] = None
products["dq_flag"] = None
invoices["dq_flag"] = None

dup_mask = customers.duplicated(subset=["name", "city"], keep="first")
customers.loc[dup_mask, "dq_flag"] = "DUPLICATE_CUSTOMER"
customers.loc[customers["since"].isna() & ~dup_mask, "dq_flag"] = "MISSING_SINCE_DATE"

products.loc[products["price"] == 0, "dq_flag"] = "ZERO_PRICE"

orphan_mask = ~invoices["cust_id"].isin(customers["cust_id"])
invoices.loc[orphan_mask, "dq_flag"] = "ORPHAN_CUSTOMER"
invoices.loc[invoices["inv_date"].isna() & ~orphan_mask, "dq_flag"] = "MISSING_INVOICE_DATE"

quality = pd.concat(
    [
        customers.loc[customers["dq_flag"].notna(), ["cust_id", "dq_flag"]]
        .rename(columns={"cust_id": "record_key"}).assign(table="customers"),
        products.loc[products["dq_flag"].notna(), ["code", "dq_flag"]]
        .rename(columns={"code": "record_key"}).assign(table="products"),
        invoices.loc[invoices["dq_flag"].notna(), ["inv_no", "dq_flag"]]
        .rename(columns={"inv_no": "record_key"}).assign(table="invoices"),
    ]
)[["table", "record_key", "dq_flag"]].reset_index(drop=True)

summary = (
    quality.groupby(["table", "dq_flag"]).size().reset_index(name="records")
)

# ------------------------------------------------------------------------ Excel
xlsx_path = os.path.join(OUT, "migrated_data.xlsx")
with pd.ExcelWriter(xlsx_path, engine="openpyxl", datetime_format="yyyy-mm-dd", date_format="yyyy-mm-dd") as xw:
    summary.to_excel(xw, sheet_name="Data_Quality_Summary", index=False)
    quality.to_excel(xw, sheet_name="Data_Quality_Detail", index=False)
    for name, df in (("customers", customers), ("products", products), ("invoices", invoices)):
        df.to_excel(xw, sheet_name=name, index=False)

    for ws in xw.book.worksheets:
        ws.freeze_panes = "A2"
        for cell in ws[1]:
            cell.font = cell.font.copy(bold=True)
        for idx, col in enumerate(ws.columns, start=1):
            longest = max((len(str(c.value)) for c in col if c.value is not None), default=8)
            ws.column_dimensions[get_column_letter(idx)].width = min(max(longest + 2, 10), 50)

# -------------------------------------------------------------------------- SQL
db_path = os.path.join(OUT, "migrated.sqlite")
if os.path.exists(db_path):
    os.remove(db_path)
con = sqlite3.connect(db_path)
with open(SCHEMA, encoding="utf-8") as fh:
    con.executescript(fh.read())


def to_sql_value(v):
    if v is None or (isinstance(v, float) and pd.isna(v)) or v is pd.NaT:
        return None
    if hasattr(v, "isoformat"):
        return v.isoformat()
    if isinstance(v, bool):
        return int(v)
    return v


def load(table, df):
    cols = list(df.columns)
    placeholders = ", ".join("?" for _ in cols)
    rows = [tuple(to_sql_value(v) for v in rec) for rec in df.itertuples(index=False, name=None)]
    con.executemany(f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({placeholders})", rows)


load("customers", customers[["cust_id", "name", "city", "phone", "since", "notes", "dq_flag"]])
load("products", products[["code", "descr", "price", "stock", "dq_flag"]])
load("invoices", invoices[["inv_no", "cust_id", "inv_date", "total", "paid", "dq_flag"]])
con.commit()
con.close()

print("Migration finished.")
print(f"  Excel : {xlsx_path}")
print(f"  SQL   : {db_path}")
print("\nData-quality findings (kept in the data and flagged):")
print(summary.to_string(index=False))
