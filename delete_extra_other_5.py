"""重複する「その他」5件を削除するスクリプト。

2026-11-28 の正式な添文チェック（副作用添文チェック結果.pdf）の結果、
「その他」5件は 28件の追加と中身がぜんぶ重なるため、追加のあとで消してよい。

- 消す 5件：TJ-7・TJ-18・TJ-30・TJ-97・TJ-107 の「その他」
- 消さない：肝臓 9件、TJ-1 の多形紅斑、TJ-114 の「その他」（添文にあって重複なし）

安全のための決まり（1つでも合わなければ、1件も消さずに止まる）：
- その「その他」のリンクがあること
- 代わりの分類のリンクがすでにあること
  （TJ-7・TJ-97・TJ-107 は自律神経系、TJ-18・TJ-30 は自律神経系＋消化器）
- その「その他」のリンクが未確認であること（確認済みのものは消さない）

何回実行しても、消えるのは5件だけ（2回目は「もう消えています」で止まり、何も消さない）。

使い方（プロジェクトのフォルダで、venv を入れたターミナルから）。
サーバーは止めてから実行すること：
    python delete_extra_other_5.py

期待する表示：
    削除: 5 件
    関連の合計: 524 件（529件から5件減る。確認済みは 143件のまま）
"""
import os
import sys

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from kampo.models import KampoProduct, ProductSideEffect, SideEffect  # noqa: E402

# 製品コード → 代わりに残る分類（28件の追加で入ったもの）
TARGETS = {
    "TJ-7": ["自律神経系"],
    "TJ-18": ["自律神経系", "消化器"],
    "TJ-30": ["自律神経系", "消化器"],
    "TJ-97": ["自律神経系"],
    "TJ-107": ["自律神経系"],
}


def main():
    try:
        other = SideEffect.objects.get(name="その他")
    except SideEffect.DoesNotExist:
        print("「その他」が見つかりません。何もしていません。")
        return

    print(f"削除前の関連の合計: {ProductSideEffect.objects.count()} 件")
    print(f"削除前の確認済み: {ProductSideEffect.objects.filter(is_verified=True).count()} 件")

    # 1) 全部そろっているか先に確認する。だめならここで止まる。
    to_delete = []
    for code, replacements in TARGETS.items():
        try:
            product = KampoProduct.objects.get(product_code=code)
        except KampoProduct.DoesNotExist:
            print(f"{code} が見つかりません。何もしていません。")
            return

        try:
            link = ProductSideEffect.objects.get(product=product, side_effect=other)
        except ProductSideEffect.DoesNotExist:
            print(f"{code} の「その他」がありません（もう消えています）。何もしていません。")
            return

        if link.is_verified:
            print(f"{code} の「その他」は確認済みのため消しません。何もしていません。")
            return

        for name in replacements:
            try:
                effect = SideEffect.objects.get(name=name)
            except SideEffect.DoesNotExist:
                print(f"副作用「{name}」が見つかりません。何もしていません。")
                return
            if not ProductSideEffect.objects.filter(product=product, side_effect=effect).exists():
                print(f"{code} の「{name}」がまだありません。先に28件の追加をしてください。何もしていません。")
                return

        to_delete.append(link)

    # 2) 5件だけ消す。
    for link in to_delete:
        print(f"削除: {link.product.product_code} の「その他」")
        link.delete()

    print(f"削除: {len(to_delete)} 件")
    print(f"削除後の関連の合計: {ProductSideEffect.objects.count()} 件")
    print(f"削除後の確認済み: {ProductSideEffect.objects.filter(is_verified=True).count()} 件")


if __name__ == "__main__":
    main()
