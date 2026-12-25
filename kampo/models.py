from django.db import models
from django.utils import timezone


class Symptom(models.Model):
    name = models.CharField("症状名", max_length=100, unique=True)
    category = models.CharField("カテゴリ", max_length=100, blank=True)
    description = models.TextField("説明", blank=True)
    sort_order = models.IntegerField("並び順", default=0)

    class Meta:
        verbose_name = "症状"
        verbose_name_plural = "症状"
        ordering = ["sort_order", "name"]

    def __str__(self):
        return self.name


class KampoFormula(models.Model):
    name = models.CharField("処方名", max_length=100, unique=True)
    kana = models.CharField("読み方", max_length=100, blank=True)
    overview = models.TextField("処方の概要（出典確認後に入力）", blank=True)

    class Meta:
        verbose_name = "漢方処方"
        verbose_name_plural = "漢方処方"
        ordering = ["kana", "name"]

    def __str__(self):
        return self.name


class Manufacturer(models.Model):
    name = models.CharField("メーカー名", max_length=100, unique=True)
    official_url = models.URLField("公式サイト", blank=True)

    class Meta:
        verbose_name = "メーカー"
        verbose_name_plural = "メーカー"
        ordering = ["name"]

    def __str__(self):
        return self.name


class KampoProduct(models.Model):
    formula = models.ForeignKey(
        KampoFormula,
        on_delete=models.PROTECT,
        related_name="products",
        verbose_name="漢方処方",
        null=True,
        blank=True,
    )
    product_type = models.CharField(
        "製品分類",
        max_length=20,
        choices=[
            ("kampo", "医療用漢方エキス製剤"),
            ("external", "外用製品"),
            ("crude_drug", "調剤用生薬"),
        ],
        default="kampo",
    )

    manufacturer = models.ForeignKey(
        Manufacturer, on_delete=models.PROTECT,
        related_name="products", verbose_name="メーカー"
    )
    product_name = models.CharField("製品名", max_length=150)
    product_code = models.CharField("製品番号", max_length=20, blank=True)
    granule_color = models.CharField("顆粒の色調", max_length=50, blank=True)
    identification_code = models.CharField("識別コード", max_length=50, blank=True)
    package_design = models.TextField("分包の色・デザイン", blank=True)
    dosage_form = models.CharField("剤形", max_length=100, blank=True)
    indications = models.TextField("効能・効果（公式情報を確認して入力）", blank=True)
    dosage = models.TextField("用法・用量（公式情報を確認して入力）", blank=True)
    precautions = models.TextField("使用上の注意（公式情報を確認して入力）", blank=True)
    source_url = models.URLField("製品情報の出典URL", blank=True)
    checked_at = models.DateField("情報確認日", null=True, blank=True)
    is_verified = models.BooleanField("公式情報を確認済み", default=False)

    class Meta:
        verbose_name = "漢方薬製品"
        verbose_name_plural = "漢方薬製品"
        ordering = ["formula__kana", "product_name"]

    def __str__(self):
        return f"{self.product_name}（{self.manufacturer.name}）"


class SymptomFormula(models.Model):
    symptom = models.ForeignKey(
        Symptom, on_delete=models.CASCADE,
        related_name="formula_links", verbose_name="症状"
    )
    formula = models.ForeignKey(
        KampoFormula, on_delete=models.CASCADE,
        related_name="symptom_links", verbose_name="漢方処方"
    )
    basis_note = models.TextField("関連付けの根拠・補足", blank=True)
    source_url = models.URLField("根拠資料URL", blank=True)
    checked_at = models.DateField("根拠確認日", null=True, blank=True)
    is_verified = models.BooleanField("根拠を確認済み", default=False)

    class Meta:
        verbose_name = "症状と処方の関連"
        verbose_name_plural = "症状と処方の関連"
        constraints = [
            models.UniqueConstraint(fields=["symptom", "formula"], name="unique_symptom_formula")
        ]

    def __str__(self):
        return f"{self.symptom} - {self.formula}"
class KampoSideEffect(models.Model):
    product = models.ForeignKey(
        KampoProduct,
        on_delete=models.PROTECT,
        related_name="side_effects",
        verbose_name="対象製品"
    )

    name = models.CharField("副作用名", max_length=150)

    category = models.CharField(
        "分類",
        max_length=100,
        blank=True
    )

    description = models.TextField(
        "副作用の説明",
        blank=True
    )

    frequency = models.CharField(
        "発現頻度",
        max_length=100,
        blank=True
    )

    source_url = models.URLField(
        "情報の出典URL",
        blank=True
    )

    checked_at = models.DateField(
        "情報確認日",
        null=True,
        blank=True
    )

    is_verified = models.BooleanField(
        "公式情報を確認済み",
        default=False
    )

    class Meta:
        verbose_name = "漢方薬の副作用情報"
        verbose_name_plural = "漢方薬の副作用情報"
        ordering = ["product", "name"]

    def __str__(self):
        return f"{self.product.product_code} - {self.name}"


class SideEffect(models.Model):
    name = models.CharField("副作用名", max_length=150, unique=True)
    category = models.CharField("分類", max_length=100, blank=True)
    description = models.TextField("副作用の説明", blank=True)

    class Meta:
        verbose_name = "副作用マスター"
        verbose_name_plural = "副作用マスター"
        ordering = ["category", "name"]

    def __str__(self):
        return self.name


class ProductSideEffect(models.Model):
    product = models.ForeignKey(
        KampoProduct,
        on_delete=models.PROTECT,
        related_name="product_side_effects",
        verbose_name="対象製品"
    )
    side_effect = models.ForeignKey(
        SideEffect,
        on_delete=models.PROTECT,
        related_name="product_links",
        verbose_name="副作用"
    )
    frequency = models.CharField("発現頻度", max_length=100, blank=True)
    source_url = models.URLField("情報の出典URL", blank=True)
    checked_at = models.DateField("情報確認日", null=True, blank=True)
    is_verified = models.BooleanField("公式情報を確認済み", default=False)

    class Meta:
        verbose_name = "製品と副作用の関連"
        verbose_name_plural = "製品と副作用の関連"
        constraints = [
            models.UniqueConstraint(
                fields=["product", "side_effect"],
                name="unique_product_side_effect"
            )
        ]

    def __str__(self):
        return f"{self.product.product_code} - {self.side_effect.name}"


class Ingredient(models.Model):
    """飲み合わせ注意の生薬（甘草・麻黄・大黄・附子など）。

    添文の「組成」欄に載っている生薬のうち、ほかの薬との重なりで
    副作用が出やすくなるものを登録する。注意文は添文の
    「相互作用（併用注意）」に基づく。
    """

    name = models.CharField("生薬名", max_length=50, unique=True)
    kana_name = models.CharField("添文での表記", max_length=50, blank=True)
    warning_text = models.TextField("飲み合わせの注意文（添文に基づく）", blank=True)
    source_url = models.URLField("注意文の出典URL", blank=True)

    class Meta:
        verbose_name = "飲み合わせ注意の生薬"
        verbose_name_plural = "飲み合わせ注意の生薬"
        ordering = ["name"]

    def __str__(self):
        return self.name


class ProductIngredient(models.Model):
    """製品にその生薬が含まれている、という関連付け。

    根拠は各製品の電子添文の「組成」欄。is_verified=True のものだけ
    製品ページの「飲み合わせの注意」に表示する。
    """

    product = models.ForeignKey(
        KampoProduct,
        on_delete=models.PROTECT,
        related_name="product_ingredients",
        verbose_name="対象製品",
    )
    ingredient = models.ForeignKey(
        Ingredient,
        on_delete=models.PROTECT,
        related_name="product_links",
        verbose_name="生薬",
    )
    source_url = models.URLField("情報の出典URL（添文）", blank=True)
    checked_at = models.DateField("情報確認日", null=True, blank=True)
    is_verified = models.BooleanField("公式情報を確認済み", default=False)

    class Meta:
        verbose_name = "製品と生薬の関連"
        verbose_name_plural = "製品と生薬の関連"
        constraints = [
            models.UniqueConstraint(
                fields=["product", "ingredient"],
                name="unique_product_ingredient",
            )
        ]

    def __str__(self):
        return f"{self.product.product_code} - {self.ingredient.name}"


class SearchHistory(models.Model):
    SEARCH_TYPES = [
        ("symptom", "症状検索"),
        ("keyword", "キーワード検索"),
    ]

    user = models.ForeignKey(
        "auth.User",
        on_delete=models.CASCADE,
        related_name="search_histories",
        verbose_name="会員",
    )
    search_type = models.CharField(
        "検索種類",
        max_length=20,
        choices=SEARCH_TYPES,
    )
    query = models.CharField(
        "検索内容",
        max_length=200,
    )
    created_at = models.DateTimeField(
        "検索日時",
        auto_now_add=True,
    )

    class Meta:
        verbose_name = "会員の検索履歴"
        verbose_name_plural = "会員の検索履歴"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.user.username}：{self.query}"

    
class Favorite(models.Model):
    user = models.ForeignKey(
        "auth.User",
        on_delete=models.CASCADE,
        related_name="favorites",
        verbose_name="会員",
    )
    product = models.ForeignKey(
        KampoProduct,
        on_delete=models.CASCADE,
        related_name="favorited_by",
        verbose_name="お気に入り製品",
    )
    created_at = models.DateTimeField(
        "登録日時",
        auto_now_add=True,
    )

    class Meta:
        verbose_name = "お気に入り"
        verbose_name_plural = "お気に入り"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "product"],
                name="unique_user_favorite_product",
            )
        ]

    def __str__(self):
        return f"{self.user.username}：{self.product.product_name}"


class MemberProfile(models.Model):
    PLAN_CHOICES = [
        ("free", "無料会員"),
        ("premium", "有料会員"),
    ]

    user = models.OneToOneField(
        "auth.User",
        on_delete=models.CASCADE,
        related_name="member_profile",
        verbose_name="会員",
    )
    plan = models.CharField(
        "会員プラン",
        max_length=20,
        choices=PLAN_CHOICES,
        default="free",
    )

    class Meta:
        verbose_name = "会員プラン"
        verbose_name_plural = "会員プラン"

    def __str__(self):
        return f"{self.user.username}：{self.get_plan_display()}"


class Memo(models.Model):
    """飲んだ漢方薬のメモ。試した薬と、そのときの効き目を記録する。

    宮野先生の指摘で追加した機能：かぜやのどの痛みでAIのおすすめを
    試しても効き目がよくなかったとき、次に探すときに何を試したか
    思い出せるようにする。
    """

    EFFECTIVENESS_CHOICES = [
        ("good", "よかった"),
        ("normal", "ふつう"),
        ("bad", "いまいち"),
    ]

    user = models.ForeignKey(
        "auth.User",
        on_delete=models.CASCADE,
        related_name="memos",
        verbose_name="会員",
    )
    product = models.ForeignKey(
        KampoProduct,
        on_delete=models.CASCADE,
        related_name="memos",
        verbose_name="漢方薬製品",
    )
    note = models.TextField("メモ")
    effectiveness = models.CharField(
        "効き目",
        max_length=10,
        choices=EFFECTIVENESS_CHOICES,
        default="normal",
    )
    taken_date = models.DateField(
        "飲んだ日",
        blank=True,
        null=True,
        default=timezone.localdate,
    )
    created_at = models.DateTimeField("作成日時", auto_now_add=True)
    updated_at = models.DateTimeField("更新日時", auto_now=True)

    class Meta:
        verbose_name = "メモ"
        verbose_name_plural = "メモ"
        ordering = ["-taken_date", "-created_at"]

    def __str__(self):
        return f"{self.user.username} - {self.product} ({self.taken_date})"


class RegularMedicine(models.Model):
    """常備薬。ふだん飲んでいる漢方薬を登録しておく。

    青木先生の指摘で追加した機能：ログインしたときに自分の常備薬が
    分かり、別の漢方薬を見たときに常備薬と同じ生薬が入っていたら
    飲み合わせの注意を出せるようにする。件数に上限はない（メモと同じ）。
    """

    user = models.ForeignKey(
        "auth.User",
        on_delete=models.CASCADE,
        related_name="regular_medicines",
        verbose_name="会員",
    )
    product = models.ForeignKey(
        KampoProduct,
        on_delete=models.CASCADE,
        related_name="regular_medicine_users",
        verbose_name="常備薬の製品",
    )
    created_at = models.DateTimeField(
        "登録日時",
        auto_now_add=True,
    )

    class Meta:
        verbose_name = "常備薬"
        verbose_name_plural = "常備薬"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "product"],
                name="unique_user_regular_medicine_product",
            )
        ]

    def __str__(self):
        return f"{self.user.username}：{self.product.product_name}"


    
