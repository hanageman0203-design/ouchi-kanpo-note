"""副作用の紐づけ 28件をまとめて追加するスクリプト。

2026-11-27 のくすりのしおり照合で「足りない」と分かった 28件
（精神神経系 13件・自律神経系 13件・消化器 2件）を、
missing_links_28.csv から読み込んで製品と副作用の関連に追加する。

- 追加するリンクはすべて「公式情報を確認済み」にする
  （根拠は各製品のツムラ くすりのしおり。出典URLも一緒に入れる）。
- 発現頻度は、すでにあるリンクと同じ「頻度不明」にする。
- すでにあるリンクは作り直さない。未確認のまま残っていたら確認済みにする。
- 何回実行しても同じ結果になる（2回目は新規 0件）。

使い方（プロジェクトのフォルダで、venv を入れたターミナルから）:
    python import_missing_links.py
"""

import csv
import os
import sys
from datetime import date

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from kampo.models import KampoProduct, ProductSideEffect, SideEffect  # noqa: E402

CSV_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "missing_links_28.csv")


def main():
    today = date.today()
    created = 0
    already = 0
    marked = 0
    missing_products = []
    missing_effects = []

    with open(CSV_PATH, encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))

    print(f"読み込んだ行: {len(rows)} 件")

    for row in rows:
        code = row["product_code"].strip()
        effect_name = row["side_effect_name"].strip()
        source_url = row["source_url"].strip()

        try:
            product = KampoProduct.objects.get(product_code=code)
        except KampoProduct.DoesNotExist:
            missing_products.append(code)
            continue

        try:
            effect = SideEffect.objects.get(name=effect_name)
        except SideEffect.DoesNotExist:
            missing_effects.append(effect_name)
            continue

        link, is_new = ProductSideEffect.objects.get_or_create(
            product=product,
            side_effect=effect,
            defaults={
                "frequency": "頻度不明",
                "source_url": source_url,
                "checked_at": today,
                "is_verified": True,
            },
        )
        if is_new:
            created += 1
        else:
            already += 1
            if not link.is_verified:
                link.is_verified = True
                link.checked_at = today
                link.source_url = source_url
                link.save()
                marked += 1

    print(f"新規リンク: {created} 件")
    print(f"すでにあったリンク: {already} 件")
    print(f"確認済みにしたリンク: {marked} 件")
    print(f"見つからなかった製品: {missing_products if missing_products else 'なし'}")
    print(f"見つからなかった副作用: {missing_effects if missing_effects else 'なし'}")
    print(f"関連の合計: {ProductSideEffect.objects.count()} 件")


if __name__ == "__main__":
    main()
