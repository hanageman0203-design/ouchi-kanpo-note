"""おうち漢方ノート の単体テスト。

実行方法（作業コピー /tmp/kanpo-work にて）:
    /tmp/kanpo-work/.venv/bin/python manage.py test kampo

- Django のテストランナーが専用のテストDBを自動作成するため、
  実データ (db.sqlite3) には一切触れない。
- Gemini API は unittest.mock.patch でモックし、実際の API 呼び出しは
  決して行わない。ダミーの API キーもテスト内に書かない。
"""

from datetime import date
from unittest.mock import MagicMock, patch

from django.contrib.auth.models import User
from django.db import IntegrityError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .forms import MemoForm
from .models import (
    Favorite,
    Ingredient,
    KampoFormula,
    KampoProduct,
    Manufacturer,
    Memo,
    ProductIngredient,
    ProductSideEffect,
    RegularMedicine,
    SideEffect,
    Symptom,
    SymptomFormula,
)


def make_user(username, password="testpass123"):
    return User.objects.create_user(username=username, password=password)


def make_product(code, name, indications="", verified=True, formula=None):
    manufacturer, _ = Manufacturer.objects.get_or_create(name="ツムラ")
    return KampoProduct.objects.create(
        formula=formula,
        manufacturer=manufacturer,
        product_name=name,
        product_code=code,
        indications=indications,
        is_verified=verified,
    )


class MemoModelTests(TestCase):
    """Memo モデル：作成と自分のメモだけが見えること。"""

    def setUp(self):
        self.user = make_user("alice")
        self.other_user = make_user("bob")
        self.product = make_product("TJ-1", "葛根湯", indications="かぜのひきはじめ")

    def test_create_memo_with_defaults(self):
        """メモを作ると、効き目は「ふつう」、飲んだ日は今日になる。"""
        memo = Memo.objects.create(
            user=self.user,
            product=self.product,
            note="飲みやすかった。",
        )
        self.assertEqual(memo.effectiveness, "normal")
        self.assertEqual(memo.get_effectiveness_display(), "ふつう")
        self.assertEqual(memo.taken_date, timezone.localdate())
        self.assertEqual(str(memo.user), "alice")

    def test_create_memo_with_effectiveness_choices(self):
        """効き目の選択肢（よかった／いまいち）が保存できる。"""
        good = Memo.objects.create(
            user=self.user, product=self.product,
            note="熱が下がった。", effectiveness="good",
        )
        bad = Memo.objects.create(
            user=self.user, product=self.product,
            note="あまり効かなかった。", effectiveness="bad",
            taken_date=date(2026, 11, 29),
        )
        self.assertEqual(good.get_effectiveness_display(), "よかった")
        self.assertEqual(bad.get_effectiveness_display(), "いまいち")
        self.assertEqual(bad.taken_date, date(2026, 11, 29))

    def test_memo_ordering_newest_first(self):
        """メモは新しい飲んだ日順に並ぶ（Meta.ordering）。"""
        Memo.objects.create(user=self.user, product=self.product,
                            note="古いメモ", taken_date=date(2026, 11, 28))
        Memo.objects.create(user=self.user, product=self.product,
                            note="新しいメモ", taken_date=date(2026, 11, 30))
        notes = [m.note for m in Memo.objects.all()]
        self.assertEqual(notes, ["新しいメモ", "古いメモ"])

    def test_user_sees_only_own_memos(self):
        """自分のメモだけが user.memos に入る（他人のメモは見えない）。"""
        Memo.objects.create(user=self.user, product=self.product,
                            note="自分のメモ")
        Memo.objects.create(user=self.other_user, product=self.product,
                            note="他人のメモ")
        own_notes = [m.note for m in self.user.memos.all()]
        self.assertEqual(own_notes, ["自分のメモ"])
        self.assertEqual(self.other_user.memos.count(), 1)


class ProductSideEffectModelTests(TestCase):
    """ProductSideEffect の (product, side_effect) 一意制約。"""

    def setUp(self):
        self.product = make_product("TJ-1", "葛根湯")

    def test_unique_product_side_effect_constraint(self):
        """同じ製品×副作用の関連は2件作れない。"""
        effect = SideEffect.objects.create(name="肝機能障害", category="肝臓")
        ProductSideEffect.objects.create(
            product=self.product, side_effect=effect, is_verified=True)
        with self.assertRaises(IntegrityError):
            ProductSideEffect.objects.create(
                product=self.product, side_effect=effect, is_verified=False)

    def test_different_products_can_share_side_effect(self):
        """別の製品なら同じ副作用を関連付けできる。"""
        effect = SideEffect.objects.create(name="発疹", category="皮膚")
        other = make_product("TJ-2", "葛根湯加川芎辛夷")
        ProductSideEffect.objects.create(product=self.product, side_effect=effect)
        link = ProductSideEffect.objects.create(product=other, side_effect=effect)
        self.assertEqual(link.side_effect.name, "発疹")


class SymptomModelTests(TestCase):
    """Symptom の並び順（sort_order, name）。"""

    def test_ordering_by_sort_order(self):
        """sort_order の小さい順に並ぶ。"""
        Symptom.objects.create(name="頭痛", sort_order=2)
        Symptom.objects.create(name="かぜ", sort_order=0)
        Symptom.objects.create(name="発熱", sort_order=1)
        names = [s.name for s in Symptom.objects.all()]
        self.assertEqual(names, ["かぜ", "発熱", "頭痛"])

    def test_ordering_tie_break_by_name(self):
        """sort_order が同じなら名前順に並ぶ。"""
        Symptom.objects.create(name="のどの痛み", sort_order=1)
        Symptom.objects.create(name="せき", sort_order=1)
        names = [s.name for s in Symptom.objects.all()]
        self.assertEqual(names, ["せき", "のどの痛み"])


class HomeAndSymptomListViewTests(TestCase):
    """トップページと症状一覧。"""

    def test_home_returns_200(self):
        response = self.client.get(reverse("home"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "kampo/home.html")

    def test_symptom_list_contains_35_symptoms(self):
        """症状を35件作ると、一覧に35件すべて表示される。"""
        for i in range(35):
            Symptom.objects.create(name=f"症状{i:02d}", sort_order=i)
        response = self.client.get(reverse("symptom_list"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["symptoms"]), 35)
        self.assertContains(response, "症状00")
        self.assertContains(response, "症状34")

    def test_symptom_list_empty_message(self):
        """症状が0件のときも200で、登録なしの文言が出る。"""
        response = self.client.get(reverse("symptom_list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "現在、症状情報は登録されていません。")


class KeywordSearchViewTests(TestCase):
    """キーワード検索：スペース区切りの OR 検索。"""

    def setUp(self):
        self.p_headache = make_product(
            "TJ-1", "葛根湯", indications="かぜのひきはじめ、頭痛、発熱")
        self.p_fever = make_product(
            "TJ-54", "抑肝散", indications="発熱を伴うイライラ")
        self.p_other = make_product(
            "TJ-16", "半夏厚朴湯", indications="のどのつかえ感")

    def test_word_split_or_search(self):
        """「頭痛 発熱」では、どちらかの語を含む製品が両方出る。"""
        response = self.client.get(reverse("keyword_search"), {"q": "頭痛 発熱"})
        self.assertEqual(response.status_code, 200)
        products = list(response.context["products"])
        self.assertIn(self.p_headache, products)
        self.assertIn(self.p_fever, products)
        self.assertNotIn(self.p_other, products)

    def test_single_word_search(self):
        """1語の検索でも該当製品だけが出る。"""
        response = self.client.get(reverse("keyword_search"), {"q": "のどのつかえ感"})
        products = list(response.context["products"])
        self.assertEqual(products, [self.p_other])

    @patch("kampo.views._gemini_suggest_products", return_value=[])
    def test_nonsense_query_shows_no_results_page(self, mock_suggest):
        """意味のない1語では0件になり、見つからない文言のページが出る。

        0件時は AI 提案が呼ばれるためモックする（実 API は呼ばない）。
        """
        response = self.client.get(
            reverse("keyword_search"), {"q": "あいうえおかきくけこ"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context["products"]), [])
        self.assertContains(response, "該当する漢方薬は見つかりませんでした。")
        mock_suggest.assert_called_once()

    def test_exact_product_code_search(self):
        """製品番号の完全一致では、その製品だけが表示される。"""
        response = self.client.get(reverse("keyword_search"), {"q": "TJ-54"})
        self.assertEqual(list(response.context["products"]), [self.p_fever])

    def test_empty_query_returns_200_with_no_products(self):
        response = self.client.get(reverse("keyword_search"), {"q": ""})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context["products"]), [])


class SymptomResultsViewTests(TestCase):
    """症状から探す：確認済みの関連だけを表示する。"""

    def setUp(self):
        self.symptom = Symptom.objects.create(name="かぜ", sort_order=0)
        formula_ok = KampoFormula.objects.create(name="葛根湯", kana="かっこんとう")
        formula_ng = KampoFormula.objects.create(name="麻黄湯", kana="まおうとう")
        self.product_ok = make_product(
            "TJ-1", "葛根湯", indications="かぜ", formula=formula_ok)
        self.product_ng = make_product(
            "TJ-27", "麻黄湯", indications="かぜ", formula=formula_ng)
        SymptomFormula.objects.create(
            symptom=self.symptom, formula=formula_ok,
            is_verified=True, basis_note="効能・効果に「かぜ」とある")
        SymptomFormula.objects.create(
            symptom=self.symptom, formula=formula_ng,
            is_verified=False, basis_note="未確認の関連付け")

    def test_symptom_results_show_only_verified_links(self):
        """確認済みの関連の製品だけが表示され、未確認は出ない。"""
        response = self.client.get(
            reverse("symptom_results", args=[self.symptom.pk]))
        self.assertEqual(response.status_code, 200)
        products = list(response.context["products"])
        self.assertIn(self.product_ok, products)
        self.assertNotIn(self.product_ng, products)
        self.assertContains(response, "葛根湯")
        self.assertNotContains(response, "麻黄湯")

    def test_symptom_results_404_for_unknown_symptom(self):
        response = self.client.get(reverse("symptom_results", args=[9999]))
        self.assertEqual(response.status_code, 404)


class ProductDetailViewTests(TestCase):
    """製品詳細：飲み合わせの注意ボックスとメモ表示。"""

    def setUp(self):
        self.kanzo = Ingredient.objects.create(
            name="甘草", warning_text="偽アルドステロン症に注意。")
        self.p_tj1 = make_product(
            "TJ-1", "葛根湯", indications="かぜのひきはじめ、頭痛")
        self.p_tj2 = make_product(
            "TJ-2", "葛根湯加川芎辛夷", indications="かぜ")
        self.p_3020 = make_product(
            "TJ-3020", "コウジン末", indications="滋養強壮")
        ProductIngredient.objects.create(
            product=self.p_tj1, ingredient=self.kanzo, is_verified=True)
        ProductIngredient.objects.create(
            product=self.p_tj2, ingredient=self.kanzo, is_verified=True)

    def test_product_detail_returns_200(self):
        response = self.client.get(
            reverse("product_detail", args=[self.p_tj1.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["product"], self.p_tj1)

    def test_interaction_box_shown_for_kanzo_product(self):
        """甘草を含む TJ-1 では飲み合わせの注意が出る。"""
        response = self.client.get(
            reverse("product_detail", args=[self.p_tj1.pk]))
        groups = response.context["interaction_groups"]
        self.assertEqual(len(groups), 1)
        self.assertEqual(groups[0]["ingredient"], self.kanzo)
        self.assertEqual(groups[0]["count"], 1)
        self.assertEqual(groups[0]["shown"], [self.p_tj2])
        self.assertContains(response, "飲み合わせの注意")
        self.assertContains(response, "甘草が含まれています")

    def test_no_interaction_box_for_tj3020(self):
        """生薬の関連がない TJ-3020 では飲み合わせボックスが出ない。"""
        response = self.client.get(
            reverse("product_detail", args=[self.p_3020.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["interaction_groups"], [])
        self.assertNotContains(response, "飲み合わせの注意")

    def test_product_detail_shows_own_memos_only(self):
        """ログイン中の自分のメモだけが製品詳細に表示される。"""
        user = make_user("alice")
        other = make_user("bob")
        Memo.objects.create(user=user, product=self.p_tj1, note="自分のメモ")
        Memo.objects.create(user=other, product=self.p_tj1, note="他人のメモ")
        self.client.force_login(user)
        response = self.client.get(
            reverse("product_detail", args=[self.p_tj1.pk]))
        self.assertContains(response, "自分のメモ")
        self.assertNotContains(response, "他人のメモ")

    def test_product_detail_404_for_unverified_product(self):
        unverified = make_product("TJ-99", "未確認製品", verified=False)
        response = self.client.get(
            reverse("product_detail", args=[unverified.pk]))
        self.assertEqual(response.status_code, 404)


class LoginRequiredViewTests(TestCase):
    """ログイン必須ページ：未ログインはログイン画面へリダイレクト。"""

    def setUp(self):
        self.user = make_user("alice")
        self.product = make_product("TJ-1", "葛根湯")

    def test_search_history_requires_login(self):
        response = self.client.get(reverse("search_history"))
        self.assertRedirects(
            response, "/accounts/login/?next=/history/")

    def test_favorite_list_requires_login(self):
        response = self.client.get(reverse("favorite_list"))
        self.assertRedirects(
            response, "/accounts/login/?next=/favorites/")

    def test_memo_list_requires_login(self):
        response = self.client.get(reverse("memo_list"))
        self.assertRedirects(
            response, "/accounts/login/?next=/memos/")

    def test_search_history_returns_200_when_logged_in(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("search_history"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "kampo/history.html")

    def test_favorite_list_returns_200_when_logged_in(self):
        Favorite.objects.create(user=self.user, product=self.product)
        self.client.force_login(self.user)
        response = self.client.get(reverse("favorite_list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "葛根湯")


class MemoViewTests(TestCase):
    """メモの CRUD：ログイン必須・自分のメモだけ・空メモは却下。"""

    def setUp(self):
        self.user = make_user("alice")
        self.other_user = make_user("bob")
        self.product = make_product("TJ-1", "葛根湯")
        self.memo = Memo.objects.create(
            user=self.user, product=self.product, note="飲みやすかった。",
            effectiveness="good", taken_date=date(2026, 11, 30))

    # --- ログイン必須 ---
    def test_memo_create_requires_login(self):
        response = self.client.get(
            reverse("memo_create", args=[self.product.pk]))
        self.assertRedirects(
            response,
            f"/accounts/login/?next=/memos/new/{self.product.pk}/")

    def test_memo_edit_requires_login(self):
        response = self.client.get(
            reverse("memo_edit", args=[self.memo.pk]))
        self.assertRedirects(
            response,
            f"/accounts/login/?next=/memos/{self.memo.pk}/edit/")

    def test_memo_delete_requires_login(self):
        response = self.client.get(
            reverse("memo_delete", args=[self.memo.pk]))
        self.assertRedirects(
            response,
            f"/accounts/login/?next=/memos/{self.memo.pk}/delete/")

    # --- 一覧 ---
    def test_memo_list_shows_only_own_memos(self):
        Memo.objects.create(
            user=self.other_user, product=self.product, note="他人のメモ")
        self.client.force_login(self.user)
        response = self.client.get(reverse("memo_list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "飲みやすかった。")
        self.assertNotContains(response, "他人のメモ")
        self.assertEqual(list(response.context["memos"]), [self.memo])

    # --- 作成 ---
    def test_memo_create_success_redirects_to_product_detail(self):
        self.client.force_login(self.user)
        response = self.client.post(
            reverse("memo_create", args=[self.product.pk]),
            {"note": "熱が下がった。", "effectiveness": "good",
             "taken_date": "2026-11-30"})
        self.assertRedirects(
            response, reverse("product_detail", args=[self.product.pk]))
        created = Memo.objects.get(note="熱が下がった。")
        self.assertEqual(created.user, self.user)
        self.assertEqual(created.product, self.product)
        self.assertEqual(created.effectiveness, "good")

    def test_memo_create_without_taken_date_defaults_to_today(self):
        self.client.force_login(self.user)
        self.client.post(
            reverse("memo_create", args=[self.product.pk]),
            {"note": "日付なしメモ", "effectiveness": "normal"})
        created = Memo.objects.get(note="日付なしメモ")
        self.assertEqual(created.taken_date, timezone.localdate())

    def test_memo_form_rejects_empty_note(self):
        """空のメモはフォームで却下され、保存されない。"""
        form = MemoForm(data={"note": "", "effectiveness": "good"})
        self.assertFalse(form.is_valid())
        self.assertIn("note", form.errors)

        self.client.force_login(self.user)
        response = self.client.post(
            reverse("memo_create", args=[self.product.pk]),
            {"note": "", "effectiveness": "good"})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Memo.objects.filter(note="").exists())
        self.assertEqual(Memo.objects.filter(user=self.user).count(), 1)

    # --- 編集 ---
    def test_memo_edit_success(self):
        self.client.force_login(self.user)
        response = self.client.post(
            reverse("memo_edit", args=[self.memo.pk]),
            {"note": "書き直したメモ", "effectiveness": "bad",
             "taken_date": "2026-11-29"})
        self.assertRedirects(
            response, reverse("product_detail", args=[self.product.pk]))
        self.memo.refresh_from_db()
        self.assertEqual(self.memo.note, "書き直したメモ")
        self.assertEqual(self.memo.effectiveness, "bad")

    def test_memo_edit_other_users_memo_returns_404(self):
        """他人のメモの編集画面は 404 になる。"""
        self.client.force_login(self.other_user)
        response = self.client.get(
            reverse("memo_edit", args=[self.memo.pk]))
        self.assertEqual(response.status_code, 404)

    def test_memo_edit_other_users_memo_post_returns_404(self):
        self.client.force_login(self.other_user)
        response = self.client.post(
            reverse("memo_edit", args=[self.memo.pk]),
            {"note": "書き換えようとした", "effectiveness": "good"})
        self.assertEqual(response.status_code, 404)
        self.memo.refresh_from_db()
        self.assertEqual(self.memo.note, "飲みやすかった。")

    # --- 削除 ---
    def test_memo_delete_get_shows_confirm_page(self):
        self.client.force_login(self.user)
        response = self.client.get(
            reverse("memo_delete", args=[self.memo.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "kampo/memo_confirm_delete.html")

    def test_memo_delete_post_removes_and_redirects_to_list(self):
        self.client.force_login(self.user)
        response = self.client.post(
            reverse("memo_delete", args=[self.memo.pk]))
        self.assertRedirects(response, reverse("memo_list"))
        self.assertFalse(Memo.objects.filter(pk=self.memo.pk).exists())

    def test_memo_delete_other_users_memo_returns_404(self):
        """他人のメモは削除できない（POST でも 404）。"""
        self.client.force_login(self.other_user)
        response = self.client.post(
            reverse("memo_delete", args=[self.memo.pk]))
        self.assertEqual(response.status_code, 404)
        self.assertTrue(Memo.objects.filter(pk=self.memo.pk).exists())

    def test_memo_list_other_users_memo_returns_404(self):
        """他人のメモは一覧の URL からも見られない（編集画面で確認）。"""
        self.client.force_login(self.other_user)
        response = self.client.get(reverse("memo_list"))
        self.assertNotContains(response, "飲みやすかった。")


class RegisterViewTests(TestCase):
    """会員登録：画面表示とパスワード不一致の却下。"""

    def test_register_page_renders(self):
        response = self.client.get(reverse("register"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "kampo/register.html")
        self.assertContains(response, "メールアドレス")

    def test_register_rejects_mismatched_password(self):
        """パスワードが一致しないと登録されず、同じ画面に戻る。"""
        response = self.client.post(reverse("register"), {
            "username": "newuser",
            "email": "new@example.com",
            "password1": "testpass123",
            "password2": "differentpass",
        })
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username="newuser").exists())
        form = response.context["form"]
        self.assertIn("password2", form.errors)

    def test_register_rejects_duplicate_email(self):
        make_user("existing")
        User.objects.filter(username="existing").update(
            email="dup@example.com")
        response = self.client.post(reverse("register"), {
            "username": "another",
            "email": "dup@example.com",
            "password1": "testpass123",
            "password2": "testpass123",
        })
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username="another").exists())

    def test_register_success_redirects_to_login(self):
        response = self.client.post(reverse("register"), {
            "username": "newuser",
            "email": "new@example.com",
            "password1": "testpass123",
            "password2": "testpass123",
        })
        self.assertRedirects(response, reverse("login"))
        user = User.objects.get(username="newuser")
        self.assertEqual(user.member_profile.plan, "free")


class AiExplanationViewTests(TestCase):
    """AI説明ビュー：Gemini をモックして成功時と失敗時を確認する。

    views.py は `genai.Client(...).models.generate_content(...)` を呼ぶので、
    `kampo.views.genai.Client` を差し替える。実 API は呼ばない。
    """

    def setUp(self):
        self.product = make_product(
            "TJ-1", "葛根湯", indications="かぜのひきはじめ")
        self.url = reverse("ai_product_explanation", args=[self.product.pk])

    def _mock_client(self, text=None, side_effect=None):
        """generate_content が text を返す（または例外を投げる）モック。"""
        mock_response = MagicMock()
        mock_response.text = text
        mock_generate = MagicMock(
            return_value=mock_response, side_effect=side_effect)
        mock_client = MagicMock()
        mock_client.models.generate_content = mock_generate
        return mock_client

    @patch("kampo.views.genai.Client")
    def test_ai_explanation_success_renders_explanation(self, mock_client_cls):
        mock_client_cls.return_value = self._mock_client(
            text="### 葛根湯について\n\n- かぜのひきはじめに使われます。")
        response = self.client.post(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["ai_error"], "")
        self.assertIn("葛根湯について", response.context["ai_summary"])
        self.assertContains(response, "葛根湯について")
        mock_client_cls.assert_called_once()

    @patch("kampo.views.genai.Client")
    def test_ai_explanation_failure_returns_page_without_crashing(
            self, mock_client_cls):
        """API が失敗しても 500 にならず、エラーメッセージのページが出る。"""
        mock_client_cls.return_value = self._mock_client(
            side_effect=Exception("API error"))
        response = self.client.post(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["ai_summary"], "")
        self.assertContains(response, "AI説明を取得できませんでした。")

    def test_ai_explanation_requires_post(self):
        """GET では 405 になる（@require_POST）。"""
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 405)

    def test_ai_explanation_404_for_unverified_product(self):
        unverified = make_product("TJ-99", "未確認製品", verified=False)
        url = reverse("ai_product_explanation", args=[unverified.pk])
        response = self.client.post(url)
        self.assertEqual(response.status_code, 404)


class RegularMedicineModelTests(TestCase):
    """RegularMedicine モデル：作成・一意制約・自分のものだけ。"""

    def setUp(self):
        self.user = make_user("alice")
        self.other_user = make_user("bob")
        self.product = make_product("TJ-1", "葛根湯", indications="かぜのひきはじめ")
        self.other_product = make_product("TJ-2", "葛根湯加川芎辛夷")

    def test_create_regular_medicine(self):
        item = RegularMedicine.objects.create(
            user=self.user, product=self.product)
        self.assertEqual(str(item), "alice：葛根湯")

    def test_unique_user_product_constraint(self):
        RegularMedicine.objects.create(user=self.user, product=self.product)
        with self.assertRaises(IntegrityError):
            RegularMedicine.objects.create(user=self.user, product=self.product)

    def test_different_users_can_register_same_product(self):
        RegularMedicine.objects.create(user=self.user, product=self.product)
        RegularMedicine.objects.create(
            user=self.other_user, product=self.product)
        self.assertEqual(RegularMedicine.objects.count(), 2)

    def test_ordering_newest_first(self):
        RegularMedicine.objects.create(user=self.user, product=self.product)
        RegularMedicine.objects.create(
            user=self.user, product=self.other_product)
        products = [r.product for r in RegularMedicine.objects.all()]
        self.assertEqual(products, [self.other_product, self.product])

    def test_user_sees_only_own_regular_medicines(self):
        RegularMedicine.objects.create(user=self.user, product=self.product)
        RegularMedicine.objects.create(
            user=self.other_user, product=self.other_product)
        own = [r.product for r in self.user.regular_medicines.all()]
        self.assertEqual(own, [self.product])


class RegularMedicineViewTests(TestCase):
    """常備薬の画面：ログイン必須・自分のものだけ・重なり警告。"""

    def setUp(self):
        self.user = make_user("alice")
        self.other_user = make_user("bob")
        self.kanzo = Ingredient.objects.create(
            name="甘草", warning_text="偽アルドステロン症に注意。")
        self.mao = Ingredient.objects.create(
            name="麻黄", warning_text="交感神経刺激に注意。")
        self.p_tj1 = make_product("TJ-1", "葛根湯", indications="かぜ")
        self.p_tj2 = make_product(
            "TJ-2", "葛根湯加川芎辛夷", indications="かぜ")
        self.p_tj3 = make_product("TJ-3", "テスト薬", indications="テスト")
        self.p_3020 = make_product(
            "TJ-3020", "コウジン末", indications="滋養強壮")
        # TJ-1：甘草（確認済み）。TJ-2：甘草＋麻黄（確認済み）。
        # TJ-3：甘草＋麻黄（確認済み）。TJ-3020：甘草（未確認）。
        ProductIngredient.objects.create(
            product=self.p_tj1, ingredient=self.kanzo, is_verified=True)
        ProductIngredient.objects.create(
            product=self.p_tj2, ingredient=self.kanzo, is_verified=True)
        ProductIngredient.objects.create(
            product=self.p_tj2, ingredient=self.mao, is_verified=True)
        ProductIngredient.objects.create(
            product=self.p_tj3, ingredient=self.kanzo, is_verified=True)
        ProductIngredient.objects.create(
            product=self.p_tj3, ingredient=self.mao, is_verified=True)
        ProductIngredient.objects.create(
            product=self.p_3020, ingredient=self.kanzo, is_verified=False)

    # --- ログイン必須 ---
    def test_list_requires_login(self):
        response = self.client.get(reverse("regular_medicine_list"))
        self.assertRedirects(
            response, "/accounts/login/?next=/regular-medicines/")

    def test_add_requires_login(self):
        response = self.client.post(
            reverse("regular_medicine_add", args=[self.p_tj1.pk]))
        self.assertRedirects(
            response,
            f"/accounts/login/?next=/regular-medicines/add/{self.p_tj1.pk}/")

    def test_remove_requires_login(self):
        item = RegularMedicine.objects.create(
            user=self.user, product=self.p_tj1)
        response = self.client.post(
            reverse("regular_medicine_remove", args=[item.pk]))
        self.assertRedirects(
            response,
            f"/accounts/login/?next=/regular-medicines/remove/{item.pk}/")

    # --- 一覧 ---
    def test_list_shows_only_own_regular_medicines(self):
        RegularMedicine.objects.create(user=self.user, product=self.p_tj1)
        RegularMedicine.objects.create(
            user=self.other_user, product=self.p_tj2)
        self.client.force_login(self.user)
        response = self.client.get(reverse("regular_medicine_list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "葛根湯")
        self.assertNotContains(response, "葛根湯加川芎辛夷")

    # --- 追加 ---
    def test_add_success_redirects_to_product_detail(self):
        self.client.force_login(self.user)
        response = self.client.post(
            reverse("regular_medicine_add", args=[self.p_tj1.pk]))
        self.assertRedirects(
            response, reverse("product_detail", args=[self.p_tj1.pk]))
        self.assertTrue(
            RegularMedicine.objects.filter(
                user=self.user, product=self.p_tj1).exists())

    def test_add_twice_creates_only_one(self):
        self.client.force_login(self.user)
        url = reverse("regular_medicine_add", args=[self.p_tj1.pk])
        self.client.post(url)
        self.client.post(url)
        self.assertEqual(
            RegularMedicine.objects.filter(
                user=self.user, product=self.p_tj1).count(), 1)

    def test_add_requires_post(self):
        self.client.force_login(self.user)
        response = self.client.get(
            reverse("regular_medicine_add", args=[self.p_tj1.pk]))
        self.assertEqual(response.status_code, 405)

    def test_add_404_for_unverified_product(self):
        unverified = make_product("TJ-99", "未確認製品", verified=False)
        self.client.force_login(self.user)
        response = self.client.post(
            reverse("regular_medicine_add", args=[unverified.pk]))
        self.assertEqual(response.status_code, 404)

    # --- 削除 ---
    def test_remove_post_deletes_and_redirects_to_list(self):
        item = RegularMedicine.objects.create(
            user=self.user, product=self.p_tj1)
        self.client.force_login(self.user)
        response = self.client.post(
            reverse("regular_medicine_remove", args=[item.pk]))
        self.assertRedirects(response, reverse("regular_medicine_list"))
        self.assertFalse(
            RegularMedicine.objects.filter(pk=item.pk).exists())

    def test_remove_other_users_medicine_returns_404(self):
        item = RegularMedicine.objects.create(
            user=self.other_user, product=self.p_tj1)
        self.client.force_login(self.user)
        response = self.client.post(
            reverse("regular_medicine_remove", args=[item.pk]))
        self.assertEqual(response.status_code, 404)
        self.assertTrue(
            RegularMedicine.objects.filter(pk=item.pk).exists())

    def test_remove_requires_post(self):
        item = RegularMedicine.objects.create(
            user=self.user, product=self.p_tj1)
        self.client.force_login(self.user)
        response = self.client.get(
            reverse("regular_medicine_remove", args=[item.pk]))
        self.assertEqual(response.status_code, 405)
        self.assertTrue(
            RegularMedicine.objects.filter(pk=item.pk).exists())

    # --- トップページ ---
    def test_home_shows_own_regular_medicines(self):
        RegularMedicine.objects.create(user=self.user, product=self.p_tj1)
        RegularMedicine.objects.create(
            user=self.other_user, product=self.p_tj2)
        self.client.force_login(self.user)
        response = self.client.get(reverse("home"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "あなたの常備薬")
        self.assertContains(response, "葛根湯")
        self.assertNotContains(response, "葛根湯加川芎辛夷")

    def test_home_without_login_shows_no_regular_medicines(self):
        RegularMedicine.objects.create(user=self.user, product=self.p_tj1)
        response = self.client.get(reverse("home"))
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "あなたの常備薬")

    # --- 商品詳細の登録ボタン ---
    def test_detail_shows_register_button_when_not_registered(self):
        self.client.force_login(self.user)
        response = self.client.get(
            reverse("product_detail", args=[self.p_tj1.pk]))
        self.assertContains(response, "常備薬に登録する")

    def test_detail_shows_registered_message_when_registered(self):
        RegularMedicine.objects.create(user=self.user, product=self.p_tj1)
        self.client.force_login(self.user)
        response = self.client.get(
            reverse("product_detail", args=[self.p_tj1.pk]))
        self.assertContains(response, "常備薬に登録しています")
        self.assertNotContains(response, "常備薬に登録する")

    # --- 商品詳細の重なり警告 ---
    def test_detail_warning_shown_when_ingredient_overlaps(self):
        """常備薬 TJ-1（甘草）と、甘草を含む TJ-2 を見ると警告が出る。"""
        RegularMedicine.objects.create(user=self.user, product=self.p_tj1)
        self.client.force_login(self.user)
        response = self.client.get(
            reverse("product_detail", args=[self.p_tj2.pk]))
        warnings = response.context["regular_medicine_warnings"]
        self.assertEqual(len(warnings), 1)
        self.assertEqual(warnings[0]["regular_product"], self.p_tj1)
        self.assertEqual(warnings[0]["ingredient"], self.kanzo)
        self.assertContains(response, "あなたの常備薬との飲み合わせの注意")
        self.assertContains(response, "同じ生薬（甘草）が入っています")
        self.assertContains(response, "飲み合わせに注意してください")
        self.assertNotContains(response, "飲んではいけません")

    def test_detail_warning_lists_multiple_overlaps(self):
        """常備薬 TJ-1（甘草）と TJ-2（甘草・麻黄）があり、
        甘草・麻黄を含む TJ-3 を見ると 3 件の警告が出る。"""
        RegularMedicine.objects.create(user=self.user, product=self.p_tj1)
        RegularMedicine.objects.create(user=self.user, product=self.p_tj2)
        self.client.force_login(self.user)
        response = self.client.get(
            reverse("product_detail", args=[self.p_tj3.pk]))
        warnings = response.context["regular_medicine_warnings"]
        self.assertEqual(len(warnings), 3)
        ingredients = sorted(w["ingredient"].name for w in warnings)
        self.assertEqual(ingredients, ["甘草", "甘草", "麻黄"])
        self.assertContains(response, "甘草が重なっています")
        self.assertContains(response, "麻黄が重なっています")

    def test_detail_warning_ignores_unverified_links(self):
        """未確認の生薬リンクだけの重なりでは警告が出ない。"""
        RegularMedicine.objects.create(user=self.user, product=self.p_tj1)
        self.client.force_login(self.user)
        response = self.client.get(
            reverse("product_detail", args=[self.p_3020.pk]))
        self.assertEqual(response.context["regular_medicine_warnings"], [])
        self.assertNotContains(response, "あなたの常備薬との飲み合わせの注意")

    def test_detail_warning_excludes_the_product_itself(self):
        """今見ている製品そのものが常備薬でも、自分との重なりは出ない。"""
        RegularMedicine.objects.create(user=self.user, product=self.p_tj1)
        self.client.force_login(self.user)
        response = self.client.get(
            reverse("product_detail", args=[self.p_tj1.pk]))
        self.assertEqual(response.context["regular_medicine_warnings"], [])
        self.assertNotContains(response, "あなたの常備薬との飲み合わせの注意")

    def test_detail_warning_not_shown_when_logged_out(self):
        RegularMedicine.objects.create(user=self.user, product=self.p_tj1)
        response = self.client.get(
            reverse("product_detail", args=[self.p_tj2.pk]))
        self.assertEqual(response.context["regular_medicine_warnings"], [])
        self.assertNotContains(response, "あなたの常備薬との飲み合わせの注意")

    # --- AI説明のあとでも警告が消えない ---
    def _mock_client(self, text=None, side_effect=None):
        mock_response = MagicMock()
        mock_response.text = text
        mock_generate = MagicMock(
            return_value=mock_response, side_effect=side_effect)
        mock_client = MagicMock()
        mock_client.models.generate_content = mock_generate
        return mock_client

    @patch("kampo.views.genai.Client")
    def test_ai_explanation_keeps_regular_medicine_warning(
            self, mock_client_cls):
        """AI説明ボタンを押したあとのページでも常備薬の警告が残る。"""
        RegularMedicine.objects.create(user=self.user, product=self.p_tj1)
        self.client.force_login(self.user)
        mock_client_cls.return_value = self._mock_client(
            text="### テスト\n\n- やさしい説明です。")
        response = self.client.post(
            reverse("ai_product_explanation", args=[self.p_tj2.pk]))
        self.assertEqual(response.status_code, 200)
        warnings = response.context["regular_medicine_warnings"]
        self.assertEqual(len(warnings), 1)
        self.assertEqual(warnings[0]["ingredient"], self.kanzo)
        self.assertContains(response, "あなたの常備薬との飲み合わせの注意")


class AiLoadingIndicatorTests(TestCase):
    """AI説明ボタンの読み込み中表示：ダンスするおちゃと「検索中…」があること。

    ボタンの無効化そのものは JavaScript の動きなので、
    単体テストでは「無効化するための目印（id）と表示要素があること」
    を確認する。実際のクリックの動きは学校Macで目で確認する。
    """

    def setUp(self):
        self.product = make_product("TJ-1", "葛根湯", indications="かぜ")

    def test_detail_page_has_loading_elements(self):
        response = self.client.get(
            reverse("product_detail", args=[self.product.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'id="ai-explanation-form"')
        self.assertContains(response, 'id="ai-explanation-button"')
        self.assertContains(response, 'id="ai-loading"')
        self.assertContains(response, "検索中…")
        self.assertContains(response, "kampo/img/ocha-dance.gif")
        self.assertContains(response, "おちゃがダンスしています")
