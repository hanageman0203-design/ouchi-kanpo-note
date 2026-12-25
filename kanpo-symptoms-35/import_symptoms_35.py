# -*- coding: utf-8 -*-
"""
症状35個と、その処方への紐づけ312件を登録するスクリプト。

使い方（Mac、プロジェクトのフォルダで）:
    python import_symptoms_35.py

- symptoms_35.csv / symptom_links.csv と同じフォルダに置いて実行する。
- 実行前に、0009 マイグレーションを適用しておくこと:
    python manage.py migrate
- 2回目以降の実行も安全（同じものは作り直さない）。
- 新しい紐づけは「確認済み」にする。根拠は basis_note に書いてある
  （効能・効果の文にその症状が書いてあること）。
- 古い症状「発熱、頭痛、悪寒、肩こりなど」は消す。
  （発熱・頭痛・悪寒・肩こりの4つに分けたので、いらなくなったため）
"""
import csv
import os
import sys
import django

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE_DIR)
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from datetime import date
from kampo.models import Symptom, KampoFormula, SymptomFormula

TODAY = date(2026, 11, 27)
OLD_COMPOUND = "発熱、頭痛、悪寒、肩こりなど"


def main():
    # ---- 1. 症状の登録・更新 ----
    created_sym, updated_sym = 0, 0
    with open(os.path.join(BASE_DIR, "symptoms_35.csv"), encoding="utf-8") as f:
        for row in csv.DictReader(f):
            obj, created = Symptom.objects.update_or_create(
                name=row["name"],
                defaults={
                    "category": row["category"],
                    "sort_order": int(row["sort_order"]),
                    "description": row["description"],
                },
            )
            if created:
                created_sym += 1
            else:
                updated_sym += 1

    # ---- 2. 古い複合症状を消す ----
    deleted = Symptom.objects.filter(name=OLD_COMPOUND).delete()
    deleted_count = deleted[0] if deleted else 0

    # ---- 3. 紐づけの登録・更新 ----
    created_link, updated_link, missing = 0, 0, []
    with open(os.path.join(BASE_DIR, "symptom_links.csv"), encoding="utf-8") as f:
        for row in csv.DictReader(f):
            try:
                symptom = Symptom.objects.get(name=row["symptom_name"])
                formula = KampoFormula.objects.get(name=row["formula_name"])
            except (Symptom.DoesNotExist, KampoFormula.DoesNotExist) as e:
                missing.append((row["symptom_name"], row["formula_name"], str(e)))
                continue
            _, created = SymptomFormula.objects.update_or_create(
                symptom=symptom,
                formula=formula,
                defaults={
                    "is_verified": True,
                    "checked_at": TODAY,
                    "basis_note": row["basis_note"],
                    "source_url": row["source_url"] or "",
                },
            )
            if created:
                created_link += 1
            else:
                updated_link += 1

    print(f"症状: 新規 {created_sym} 件、更新 {updated_sym} 件")
    print(f"古い複合症状「{OLD_COMPOUND}」: 削除 {deleted_count} 件")
    print(f"紐づけ: 新規 {created_link} 件、更新 {updated_link} 件")
    print(f"合計: 症状 {Symptom.objects.count()} 件、紐づけ {SymptomFormula.objects.count()} 件")
    if missing:
        print("見つからなかった紐づけ:")
        for m in missing:
            print("  ", m)
    else:
        print("見つからなかった紐づけ: なし")


if __name__ == "__main__":
    main()
