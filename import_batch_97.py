"""ツムラPDF 484.pdf の残り97製品を一括で登録するスクリプト。

使い方（Mac / VS Code のターミナルで、プロジェクトのフォルダで実行）:
    source .venv/bin/activate
    python import_batch_97.py

- tsumura_batch_import_97.csv（同じフォルダに置く）から97製品を登録する。
- すでに登録済みの製品番号はスキップするので、何回実行しても大丈夫。
- 登録される製品はすべて is_verified=False（未確認）。利用者には表示されない
  （公開制御 FR-11）。確認が終わったものから、管理画面で「公式情報を確認済み」
  にチェックして公開する。
- 副作用は tsumura_side_effects_2024.csv の対応表から一括で紐づける。
  こちらも is_verified=False で登録する。
- 処方（KampoFormula）がまだないものは、名前だけ作る（読み方・概要は空欄）。
"""
import csv
import os
import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from django.db import transaction
from kampo.models import KampoProduct, KampoFormula, Manufacturer, SideEffect, ProductSideEffect

PDF_URL = "https://medical.tsumura.co.jp/sites/default/files/resources/pdf/products/index/484.pdf"
PRODUCT_CSV = "tsumura_batch_import_97.csv"
SIDE_EFFECT_CSV = "tsumura_side_effects_2024.csv"


def main():
    manufacturer, _ = Manufacturer.objects.get_or_create(name="株式会社ツムラ")

    created_products = 0
    skipped_products = 0
    created_formulas = 0
    with open(PRODUCT_CSV, encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            code = row["product_code"].strip()
            if KampoProduct.objects.filter(product_code=code).exists():
                skipped_products += 1
                continue
            formula, f_created = KampoFormula.objects.get_or_create(
                name=row["formula_name"].strip()
            )
            if f_created:
                created_formulas += 1
            KampoProduct.objects.create(
                formula=formula,
                manufacturer=manufacturer,
                product_name=row["product_name"].strip(),
                product_code=code,
                product_type=row.get("product_type", "kampo").strip() or "kampo",
                indications=row.get("indications", "").strip(),
                dosage=row.get("dosage", "").strip(),
                precautions=row.get("precautions", "").strip(),
                source_url=row.get("source_url", PDF_URL).strip() or PDF_URL,
                checked_at=None,
                is_verified=False,
            )
            created_products += 1

    created_links = 0
    skipped_links = 0
    unmatched_effects = []
    if os.path.exists(SIDE_EFFECT_CSV):
        with open(SIDE_EFFECT_CSV, encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                try:
                    effect = SideEffect.objects.get(name=row["name"].strip())
                except SideEffect.DoesNotExist:
                    unmatched_effects.append(row["name"])
                    continue
                for code in row["product_codes"].split(";"):
                    code = code.strip()
                    if not code:
                        continue
                    try:
                        product = KampoProduct.objects.get(product_code=code)
                    except KampoProduct.DoesNotExist:
                        continue
                    _, created = ProductSideEffect.objects.get_or_create(
                        product=product,
                        side_effect=effect,
                        defaults={
                            "frequency": row.get("frequency", "").strip(),
                            "source_url": row.get("source_url", PDF_URL).strip() or PDF_URL,
                            "is_verified": False,
                        },
                    )
                    if created:
                        created_links += 1
                    else:
                        skipped_links += 1

    print("=== 結果 ===")
    print(f"製品： 新規 {created_products} 件 / スキップ {skipped_products} 件")
    print(f"処方： 新規 {created_formulas} 件")
    print(f"副作用の紐づけ： 新規 {created_links} 件 / すでにある {skipped_links} 件")
    if unmatched_effects:
        print("マスターにない副作用名:", unmatched_effects)
    print(f"製品の合計： {KampoProduct.objects.count()} 件")
    print(f"未確認の製品： {KampoProduct.objects.filter(is_verified=False).count()} 件")
    print("※ 新しく入れた製品は未確認なので、利用者にはまだ表示されません。")


if __name__ == "__main__":
    with transaction.atomic():
        main()
