import os
import csv
import django

from django.db import transaction

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from kampo.models import KampoProduct, SideEffect, ProductSideEffect

CSV_FILE = "tsumura_side_effects_2024.csv"

SOURCE_URL = (
    "https://medical.tsumura.co.jp/sites/default/files/"
    "resources/pdf/products/index/484.pdf"
)

created_master = 0
created_links = 0
skipped_codes = set()
unmatched_rows = []

with open(CSV_FILE, encoding="utf-8-sig", newline="") as f:
    rows = list(csv.DictReader(f))

with transaction.atomic():
    for row in rows:
        side_effect, created = SideEffect.objects.get_or_create(
            name=row["name"],
            defaults={
                "category": row["category"],
                "description": row["description"],
            },
        )

        if created:
            created_master += 1

        codes = [
            code.strip()
            for code in row["product_codes"].split(";")
            if code.strip()
        ]

        for code in codes:
            product = KampoProduct.objects.filter(
                product_code=code
            ).first()

            if product is None:
                skipped_codes.add(code)
                continue

            _, link_created = ProductSideEffect.objects.get_or_create(
                product=product,
                side_effect=side_effect,
                defaults={
                    "frequency": row["frequency"],
                    "source_url": row.get("source_url") or SOURCE_URL,
                    "checked_at": None,
                    "is_verified": False,
                },
            )

            if link_created:
                created_links += 1

print("一括登録が完了しました")
print("CSVの副作用項目:", len(rows), "件")
print("新規副作用マスター:", created_master, "件")
print("新規製品との関連:", created_links, "件")
print("該当製品が未登録だった製品番号:", len(skipped_codes), "種類")

if skipped_codes:
    print("未登録の製品番号:", ", ".join(sorted(skipped_codes)))
