import csv

INPUT_FILE = "tsumura_page4_normal_products.csv"
OUTPUT_FILE = "tsumura_page4_registration_ready.csv"

with open(INPUT_FILE, encoding="utf-8-sig", newline="") as f:
    rows = list(csv.DictReader(f))

fieldnames = [
    "product_code",
    "formula_name",
    "product_name",
    "indications",
    "dosage",
    "precautions",
    "source_url",
]

new_rows = []

for row in rows:
    formula_name = row["product_name"]

    new_rows.append({
        "product_code": row["product_code"],
        "formula_name": formula_name,
        "product_name": f"ツムラ{formula_name}エキス顆粒（医療用）",
        "indications": row["indications"],
        "dosage": row["dosage"],
        "precautions": row["precautions"],
        "source_url": row["source_url"],
    })

with open(OUTPUT_FILE, "w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=fieldnames)
    writer.writeheader()
    writer.writerows(new_rows)

print("登録準備データ:", len(new_rows), "件")
print("作成ファイル:", OUTPUT_FILE)
print()
print("先頭5件の確認:")

for row in new_rows[:5]:
    print(
        row["product_code"],
        "| 処方名:", row["formula_name"],
        "| 製品名:", row["product_name"],
    )