import re
import csv

INPUT_FILE = "tsumura_page4_confirmed.txt"
OUTPUT_FILE = "tsumura_page4_prepared.csv"

SOURCE_URL = (
    "https://medical.tsumura.co.jp/sites/default/files/"
    "resources/pdf/products/index/484.pdf"
)

products = []
current = None
section = None

with open(INPUT_FILE, encoding="utf-8") as f:
    lines = f.read().splitlines()

for raw_line in lines:
    line = raw_line.strip()

    if not line or line.startswith("--") or line.startswith("==="):
        continue

    match = re.fullmatch(r"〔(TJ-\d+)〕", line)
    if match:
        if current:
            products.append(current)

        current = {
            "product_code": match.group(1),
            "indications": [],
            "dosage": [],
            "precautions": [],
        }
        section = None
        continue

    if current is None:
        continue

    if line.startswith("効能又は効果"):
        section = "indications"
        continue

    if line.startswith("用量") or line.startswith("用法及び用量"):
        section = "dosage"
        if line.startswith("用量"):
            current["dosage"].append(line)
        continue

    if line.startswith("【禁忌】") or line.startswith("【警告】"):
        section = "precautions"
        current["precautions"].append(line)
        continue

    if line == "エキス顆粒（医療用）":
        continue

    if section:
        current[section].append(line)

if current:
    products.append(current)

with open(OUTPUT_FILE, "w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(
        f,
        fieldnames=[
            "product_code",
            "indications",
            "dosage",
            "precautions",
            "source_url",
        ],
    )
    writer.writeheader()

    for product in products:
        writer.writerow({
            "product_code": product["product_code"],
            "indications": "\n".join(product["indications"]),
            "dosage": "\n".join(product["dosage"]),
            "precautions": "\n".join(product["precautions"]),
            "source_url": SOURCE_URL,
        })

codes = [p["product_code"] for p in products]

print("読み取った製品数:", len(products))
print("重複番号:", sorted({c for c in codes if codes.count(c) > 1}))
print("製品番号:", ", ".join(codes))
print("作成ファイル:", OUTPUT_FILE)
