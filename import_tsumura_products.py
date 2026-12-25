import csv
import argparse
import os
import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from django.db import transaction
from kampo.models import Manufacturer, KampoFormula, KampoProduct

CSV_FILE = "tsumura_page4_registration_ready.csv"
MANUFACTURER_NAME = "株式会社ツムラ"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--commit",
        action="store_true",
        help="実際にデータベースへ登録する"
    )
    args = parser.parse_args()

    with open(CSV_FILE, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))

    print("CSV読み込み:", len(rows), "件")

    manufacturer = Manufacturer.objects.get(
        name=MANUFACTURER_NAME
    )

    codes = [r["product_code"].strip() for r in rows]

    if any(not code for code in codes):
        raise ValueError("製品コードに空欄があります")

    if len(codes) != len(set(codes)):
        raise ValueError("CSV内に製品コードの重複があります")

    for r in rows:
        if not r["formula_name"].strip():
            raise ValueError("処方名が空欄です")
        if not r["product_name"].strip():
            raise ValueError("製品名が空欄です")

    existing_codes = set(
        KampoProduct.objects.filter(
            product_code__in=codes
        ).values_list("product_code", flat=True)
    )

    print("既存製品:", len(existing_codes), "件")
    print("新規登録予定:", len(rows) - len(existing_codes), "件")
    print()

    for r in rows:
        code = r["product_code"].strip()
        formula_name = r["formula_name"].strip()

        status = "登録済み・スキップ" if code in existing_codes else "新規登録予定"
        print(code, formula_name, status)

    if not args.commit:
        print()
        print("【確認モード】")
        print("データベースは変更していません。")
        print("内容を確認後、--commit を付けて本登録してください。")
        return

    created_products = 0
    skipped_products = 0
    created_formulas = 0

    with transaction.atomic():
        for r in rows:
            code = r["product_code"].strip()

            if KampoProduct.objects.filter(
                product_code=code
            ).exists():
                skipped_products += 1
                continue

            formula, formula_created = KampoFormula.objects.get_or_create(
                name=r["formula_name"].strip(),
                defaults={"kana": "", "overview": ""}
            )

            if formula_created:
                created_formulas += 1

            KampoProduct.objects.create(
                formula=formula,
                manufacturer=manufacturer,
                product_code=code,
                product_name=r["product_name"].strip(),
                indications=r["indications"].strip(),
                dosage=r["dosage"].strip(),
                precautions=r["precautions"].strip(),
                source_url=r["source_url"].strip(),
                is_verified=False,
            )

            created_products += 1

    print()
    print("【登録完了】")
    print("新規製品:", created_products, "件")
    print("新規処方:", created_formulas, "件")
    print("スキップ:", skipped_products, "件")
    print("新規製品はすべて未確認状態です。")


if __name__ == "__main__":
    main()
