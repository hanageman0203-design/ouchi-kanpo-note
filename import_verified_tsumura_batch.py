import os
import csv
import argparse
import django
from datetime import date
from django.db import transaction

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from kampo.models import KampoProduct, SideEffect, ProductSideEffect

PRODUCT_CSV = "tsumura_verified_products.csv"
SIDE_EFFECT_CSV = "tsumura_verified_side_effects.csv"


def create_templates():
    with open(PRODUCT_CSV, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([
            "product_code", "indications", "dosage",
            "precautions", "source_url", "checked_at"
        ])

    with open(SIDE_EFFECT_CSV, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([
            "product_code", "side_effect_name",
            "frequency", "source_url", "checked_at"
        ])

    print("一括登録用CSVのひな形を作成しました。")
    print(PRODUCT_CSV)
    print(SIDE_EFFECT_CSV)


def read_csv(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--template", action="store_true")
    parser.add_argument("--commit", action="store_true")
    args = parser.parse_args()

    if args.template:
        create_templates()
        return

    if not os.path.exists(PRODUCT_CSV) or not os.path.exists(SIDE_EFFECT_CSV):
        print("CSVがありません。先に --template を実行してください。")
        return

    products = read_csv(PRODUCT_CSV)
    effects = read_csv(SIDE_EFFECT_CSV)

    if not products:
        raise ValueError("製品CSVにデータがありません。")

    product_codes = [r["product_code"].strip() for r in products]
    if len(product_codes) != len(set(product_codes)):
        raise ValueError("製品CSVに重複した製品コードがあります。")

    product_map = {}
    for row in products:
        code = row["product_code"].strip()
        product = KampoProduct.objects.filter(product_code=code).first()

        if product is None:
            raise ValueError(f"{code}: データベースに製品がありません。")
        if product.is_verified:
            raise ValueError(f"{code}: 既に確認済みです。安全のため処理を中止します。")

        for field in ("indications", "dosage", "precautions", "source_url", "checked_at"):
            if not row.get(field, "").strip():
                raise ValueError(f"{code}: {field} が空欄です。")

        if "pmda.go.jp" not in row["source_url"]:
            raise ValueError(f"{code}: PMDAの製品別URLを確認してください。")

        date.fromisoformat(row["checked_at"].strip())
        product_map[code] = product

    seen_effects = set()
    for row in effects:
        code = row["product_code"].strip()
        name = row["side_effect_name"].strip()
        key = (code, name)

        if code not in product_map:
            raise ValueError(f"{code}: 製品CSVにない製品コードです。")
        if not name:
            raise ValueError(f"{code}: 副作用名が空欄です。")
        if key in seen_effects:
            raise ValueError(f"{code}: 副作用 {name} が重複しています。")
        seen_effects.add(key)

        if not row.get("source_url", "").strip():
            raise ValueError(f"{code} / {name}: 出典URLが空欄です。")
        if "pmda.go.jp" not in row["source_url"]:
            raise ValueError(f"{code} / {name}: PMDAの出典URLを確認してください。")

        date.fromisoformat(row["checked_at"].strip())

        if not SideEffect.objects.filter(name=name).exists():
            raise ValueError(f"副作用マスターに「{name}」がありません。")

    print("===== 一括登録の確認結果 =====")
    print("製品情報:", len(products), "件")
    print("副作用情報:", len(effects), "件")
    print("対象製品:", ", ".join(product_codes))
    print("既存の確認済み製品は変更しません。")

    if not args.commit:
        print("\n【確認モード】データベースは変更していません。")
        print("内容を確認後、--commit を付けると登録します。")
        return

    updated_products = 0
    updated_effects = 0

    with transaction.atomic():
        for row in products:
            code = row["product_code"].strip()
            product = product_map[code]

            product.indications = row["indications"].strip()
            product.dosage = row["dosage"].strip()
            product.precautions = row["precautions"].strip()
            product.source_url = row["source_url"].strip()
            product.checked_at = date.fromisoformat(row["checked_at"].strip())
            product.is_verified = True
            product.save(update_fields=[
                "indications", "dosage", "precautions",
                "source_url", "checked_at", "is_verified"
            ])
            updated_products += 1

        for row in effects:
            product = product_map[row["product_code"].strip()]
            side_effect = SideEffect.objects.get(
                name=row["side_effect_name"].strip()
            )
            link, created = ProductSideEffect.objects.get_or_create(
                product=product,
                side_effect=side_effect,
                defaults={
                    "frequency": row["frequency"].strip(),
                    "source_url": row["source_url"].strip(),
                    "checked_at": date.fromisoformat(row["checked_at"].strip()),
                    "is_verified": True,
                },
            )

            if created:
                updated_effects += 1
            elif not link.is_verified:
                link.frequency = row["frequency"].strip()
                link.source_url = row["source_url"].strip()
                link.checked_at = date.fromisoformat(row["checked_at"].strip())
                link.is_verified = True
                link.save(update_fields=[
                    "frequency", "source_url", "checked_at", "is_verified"
                ])
                updated_effects += 1

    print("\n===== 登録結果 =====")
    print("確認済みに更新した製品:", updated_products, "件")
    print("確認済みにした副作用情報:", updated_effects, "件")


if __name__ == "__main__":
    main()
