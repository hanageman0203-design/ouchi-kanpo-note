import csv

INPUT_FILE = "tsumura_page4_prepared.csv"
OUTPUT_FILE = "tsumura_page4_with_names.csv"

# 製品番号と処方名
product_names = {
    "TJ-109": "小柴胡湯加桔梗石膏",
    "TJ-110": "立効散",
    "TJ-111": "清心蓮子飲",
    "TJ-112": "猪苓湯合四物湯",
    "TJ-113": "三黄瀉心湯",
    "TJ-114": "柴苓湯",
    "TJ-115": "胃苓湯",
    "TJ-116": "茯苓飲合半夏厚朴湯",
    "TJ-117": "茵蔯五苓散",
    "TJ-118": "苓姜朮甘湯",
    "TJ-119": "苓甘姜味辛夏仁湯",
    "TJ-120": "黄連湯",
    "TJ-121": "三物黄芩湯",
    "TJ-122": "排膿散及湯",
    "TJ-123": "当帰建中湯",
    "TJ-124": "川芎茶調散",
    "TJ-125": "桂枝茯苓丸加薏苡仁",
    "TJ-126": "麻子仁丸",
    "TJ-127": "麻黄附子細辛湯",
    "TJ-128": "啓脾湯",
    "TJ-133": "大承気湯",
    "TJ-134": "桂枝加芍薬大黄湯",
    "TJ-135": "茵蔯蒿湯",
    "TJ-136": "清暑益気湯",
    "TJ-137": "加味帰脾湯",
    "TJ-138": "桔梗湯",
    "TJ-3020": "ツムラの生薬コウジン末（調剤用）",
    "TJ-3023": "日本薬局方 ブシ末／ブシ末（調剤用）「ツムラ」",
    "TJ-501": "紫雲膏",
}

with open(INPUT_FILE, encoding="utf-8-sig", newline="") as f:
    reader = csv.DictReader(f)
    rows = list(reader)
    fieldnames = ["product_code", "product_name"] + [
        name for name in reader.fieldnames if name != "product_code"
    ]

for row in rows:
    row["product_name"] = product_names.get(row["product_code"], "")

with open(OUTPUT_FILE, "w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=fieldnames)
    writer.writeheader()
    writer.writerows(rows)

print("製品数:", len(rows))
print("製品名を設定した数:", sum(bool(r["product_name"]) for r in rows))
print("製品名が未設定の番号:")
for row in rows:
    if not row["product_name"]:
        print(row["product_code"])

print("作成ファイル:", OUTPUT_FILE)