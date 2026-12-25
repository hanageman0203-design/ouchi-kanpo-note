import csv

INPUT_FILE = "tsumura_page4_with_names.csv"

NORMAL_FILE = "tsumura_page4_normal_products.csv"
EXTERNAL_FILE = "tsumura_page4_external_products.csv"
COMPOUND_FILE = "tsumura_page4_compounding_products.csv"

external_codes = {"TJ-501"}
compounding_codes = {"TJ-3020", "TJ-3023"}

with open(INPUT_FILE, encoding="utf-8-sig", newline="") as f:
    rows = list(csv.DictReader(f))

normal = []
external = []
compounding = []

for row in rows:
    code = row["product_code"]

    if code in external_codes:
        external.append(row)
    elif code in compounding_codes:
        compounding.append(row)
    else:
        normal.append(row)

fieldnames = [
    "product_code",
    "product_name",
    "indications",
    "dosage",
    "precautions",
    "source_url",
]

def write_csv(filename, data):
    with open(filename, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(data)

write_csv(NORMAL_FILE, normal)
write_csv(EXTERNAL_FILE, external)
write_csv(COMPOUND_FILE, compounding)

print("全製品数:", len(rows))
print("通常の漢方エキス製品:", len(normal))
print("外用薬:", len(external))
print("調剤用製品:", len(compounding))

print("通常製品CSV:", NORMAL_FILE)
print("外用薬CSV:", EXTERNAL_FILE)
print("調剤用CSV:", COMPOUND_FILE)