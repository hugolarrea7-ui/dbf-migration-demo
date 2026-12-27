"""
Generate a small, synthetic Visual FoxPro style dataset (DBF + FPT memo files).

All data is fictitious. The tables intentionally include the problems that
usually make real legacy migrations difficult:

  * accented characters (a, e, i, o, u, n with tilde) stored in cp1252
  * MEMO fields (stored in a separate .FPT file) with line breaks
  * empty (NULL) dates
  * duplicate customers (same name and city, different ID)
  * orphan invoices (customer ID that does not exist)
  * products with price = 0
  * text fields padded with trailing spaces (classic xBase behaviour)

Usage:
    python generate_sample_data.py [output_folder]
"""
import datetime
import os
import random
import shutil
import sys

import dbf

random.seed(42)

out_dir = sys.argv[1] if len(sys.argv) > 1 else "source_dbf"
if os.path.isdir(out_dir):
    shutil.rmtree(out_dir)
os.makedirs(out_dir)

FIRST = ["José", "María", "Andrés", "Carolina", "Iván", "Lucía", "Nicolás", "Ángela",
         "Sebastián", "Paola", "Héctor", "Gabriela", "Fernando", "Verónica", "Raúl", "Mónica"]
LAST = ["Peña", "Muñoz", "Núñez", "Rodríguez", "Gómez", "Álvarez", "Vásquez", "Cárdenas",
        "Jiménez", "Ordóñez", "Benítez", "Zambrano", "Paredes", "Villacís", "Chávez"]
CITIES = ["Quito", "Guayaquil", "Cuenca", "Ambato", "Loja", "Manta", "Riobamba", "Ibarra"]
PRODUCTS = ["Niple galvanizado", "Niple negro", "Codo de acero", "Unión universal", "Tee roscada",
            "Válvula de bola", "Reductor bushing", "Tapón macho", "Cinta teflón", "Abrazadera"]
SIZES = ['1/2"', '3/4"', '1"', '1 1/4"', '1 1/2"', '2"']
NOTES = [
    "Cliente prefiere facturación a fin de mes.\nContacto: departamento de compras.",
    "Pedido grande en diciembre.\nSolicita descuento por volumen.",
    "Requiere entrega en bodega norte.",
    "Pago a 30 días.\nÚltima revisión de crédito: aprobada.",
    "",
]


def pad(text):
    """Mimic xBase behaviour: occasionally leave stray spaces."""
    return text + (" " * random.choice([0, 0, 0, 1, 2]))


# --------------------------------------------------------------------- customers
customers = dbf.Table(
    os.path.join(out_dir, "customers.dbf"),
    "cust_id C(6); name C(40); city C(20); phone C(15); since D; notes M",
    dbf_type="vfp",
    codepage="cp1252",
)
customers.open(dbf.READ_WRITE)
cust_ids = []
rows = []
for i in range(1, 201):
    cid = f"C{i:05d}"
    cust_ids.append(cid)
    name = f"{random.choice(FIRST)} {random.choice(LAST)} {random.choice(LAST)}"
    city = random.choice(CITIES)
    phone = f"09{random.randint(10000000, 99999999)}"
    since = None if i % 17 == 0 else datetime.date(2005, 1, 1) + datetime.timedelta(days=random.randint(0, 7000))
    rows.append([cid, pad(name), pad(city), phone, since, random.choice(NOTES)])

# Duplicates: same person registered twice under different IDs
for k, src in enumerate([3, 40, 77], start=201):
    cid = f"C{k:05d}"
    cust_ids.append(cid)
    base = rows[src]
    rows.append([cid, base[1], base[2], base[3], base[4], "Registro duplicado."])

for r in rows:
    customers.append(tuple(r))
customers.close()

# ---------------------------------------------------------------------- products
products = dbf.Table(
    os.path.join(out_dir, "products.dbf"),
    "code C(8); descr C(40); price N(10,2); stock N(6,0)",
    dbf_type="vfp",
    codepage="cp1252",
)
products.open(dbf.READ_WRITE)
codes = []
n = 0
for p in PRODUCTS:
    for s in SIZES:
        n += 1
        code = f"P{n:04d}"
        codes.append(code)
        price = 0.0 if n in (7, 31) else round(random.uniform(0.8, 45.0), 2)
        products.append((code, pad(f"{p} {s}"), price, random.randint(0, 5000)))
products.close()

# ---------------------------------------------------------------------- invoices
invoices = dbf.Table(
    os.path.join(out_dir, "invoices.dbf"),
    "inv_no C(8); cust_id C(6); inv_date D; total N(12,2); paid L",
    dbf_type="vfp",
    codepage="cp1252",
)
invoices.open(dbf.READ_WRITE)
for i in range(1, 1001):
    cid = random.choice(cust_ids)
    if i in (100, 250, 500, 750, 900):
        cid = f"C9{i:04d}"  # orphan: customer does not exist
    d = None if i % 53 == 0 else datetime.date(2018, 1, 1) + datetime.timedelta(days=random.randint(0, 2900))
    total = round(random.uniform(15, 9500), 2)
    invoices.append((f"F{i:07d}", cid, d, total, random.random() > 0.25))
invoices.close()

print(f"Sample DBF files written to: {out_dir}")
for f in sorted(os.listdir(out_dir)):
    print("  ", f, os.path.getsize(os.path.join(out_dir, f)), "bytes")
