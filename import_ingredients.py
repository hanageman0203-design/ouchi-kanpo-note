"""添文で調べた生薬データ（ingredients_131.csv）を取り込むスクリプト。

使い方（プロジェクトのフォルダで実行）:
    python import_ingredients.py ingredients_131.csv ingredients_meta.json

- ingredients_131.csv: product_code, has_kanzo, has_mao, has_daio,
  has_bushi, has_bosho, source_url, note（has_は yes / no / unknown）
- ingredients_meta.json: 生薬ごとの注意文（添文の「相互作用」に基づく文言）
  {"甘草": {"kana_name": "カンゾウ", "warning_text": "...", "source_url": "..."}, ...}

- "yes" のものだけ、製品と生薬の関連を作る。根拠は添文なので、
  is_verified=True・checked_at=実行日で取り込む（症状の紐づけと同じ流儀）。
- "unknown" は作らず、件名を出して知らせる。
- 何回実行しても同じ結果になる（update_or_create）。
"""

import csv
import json
import os
import sys
from datetime import date

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from kampo.models import Ingredient, KampoProduct, ProductIngredient

COLUMNS = {
    "has_kanzo": "甘草",
    "has_mao": "麻黄",
    "has_daio": "大黄",
    "has_bushi": "附子",
    "has_bosho": "芒硝",
}


def main(csv_path, meta_path):
    with open(meta_path, encoding="utf-8") as fh:
        meta = json.load(fh)

    ingredients = {}
    for name, data in meta.items():
        ingredient, _ = Ingredient.objects.update_or_create(
            name=name,
            defaults={
                "kana_name": data.get("kana_name", ""),
                "warning_text": data.get("warning_text", ""),
                "source_url": data.get("source_url", ""),
            },
        )
        ingredients[name] = ingredient

    today = date.today()
    made = skipped = unknown = 0
    with open(csv_path, encoding="utf-8-sig") as fh:
        for row in csv.DictReader(fh):
            code = (row.get("product_code") or "").strip()
            if not code:
                continue
            try:
                product = KampoProduct.objects.get(product_code=code)
            except KampoProduct.DoesNotExist:
                print(f"製品が見つからない: {code}")
                skipped += 1
                continue
            for col, name in COLUMNS.items():
                val = (row.get(col) or "").strip().lower()
                if val == "yes":
                    _, created = ProductIngredient.objects.update_or_create(
                        product=product,
                        ingredient=ingredients[name],
                        defaults={
                            "is_verified": True,
                            "checked_at": today,
                            "source_url": (row.get("source_url") or "").strip(),
                        },
                    )
                    if created:
                        made += 1
                elif val == "unknown":
                    unknown += 1
                    print(f"未確認: {code} {name}")
                # "no" は何もしない

    print(f"新規リンク: {made} 件")
    print(f"見つからなかった製品: {skipped} 件")
    print(f"未確認: {unknown} 件")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "ingredients_meta.json")
