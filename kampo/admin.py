from django.contrib import admin
from django.utils import timezone
from django.db.models import Count
from django.shortcuts import redirect
from django.urls import path
from django.template.response import TemplateResponse
from .models import (
    Symptom,
    KampoFormula,
    Manufacturer,
    KampoProduct,
    SymptomFormula,
    KampoSideEffect,
    SideEffect,
    ProductSideEffect,
    Ingredient,
    ProductIngredient,
    SearchHistory,
    Favorite,
    MemberProfile,
    Memo,
    RegularMedicine,
)


@admin.register(Symptom)
class SymptomAdmin(admin.ModelAdmin):
    list_display = ("sort_order", "name", "category")
    list_display_links = ("name",)
    list_editable = ("sort_order",)
    search_fields = ("name", "category")


@admin.register(KampoFormula)
class KampoFormulaAdmin(admin.ModelAdmin):
    list_display = ("name", "kana")
    search_fields = ("name", "kana")


@admin.register(Manufacturer)
class ManufacturerAdmin(admin.ModelAdmin):
    list_display = ("name", "official_url")
    search_fields = ("name",)



@admin.action(description="選択した製品を「確認済み」にする")
def mark_verified(modeladmin, request, queryset):
    updated = queryset.update(is_verified=True, checked_at=timezone.now().date())
    modeladmin.message_user(request, f"{updated} 件を確認済みにしました。")


@admin.action(description="選択した関連を「確認済み」にする")
def mark_link_verified(modeladmin, request, queryset):
    updated = queryset.update(is_verified=True, checked_at=timezone.now().date())
    modeladmin.message_user(request, f"{updated} 件を確認済みにしました。")


@admin.register(KampoProduct)
class KampoProductAdmin(admin.ModelAdmin):
    list_display = (
        "product_name",
        "product_code",
        "product_type",
        "formula",
        "manufacturer",
        "granule_color",
        "identification_code",
        "is_verified",
        "checked_at",
    )
    list_filter = ("product_type", "manufacturer", "is_verified")
    search_fields = (
        "product_name",
        "product_code",
        "formula__name",
        "manufacturer__name",
    )
    actions = [mark_verified]


@admin.register(SymptomFormula)
class SymptomFormulaAdmin(admin.ModelAdmin):
    list_display = ("symptom", "formula", "is_verified", "checked_at")
    list_filter = ("is_verified",)
    search_fields = ("symptom__name", "formula__name")
    actions = [mark_link_verified]


@admin.register(KampoSideEffect)
class KampoSideEffectAdmin(admin.ModelAdmin):
    list_display = (
        "product",
        "name",
        "category",
        "frequency",
        "is_verified",
        "checked_at",
    )
    list_filter = ("category", "is_verified")
    search_fields = (
        "product__product_name",
        "product__product_code",
        "name",
        "description",
    )


@admin.register(SideEffect)
class SideEffectAdmin(admin.ModelAdmin):
    list_display = ("name", "category")
    list_filter = ("category",)
    search_fields = ("name", "description")


@admin.register(ProductSideEffect)
class ProductSideEffectAdmin(admin.ModelAdmin):
    list_display = (
        "product",
        "side_effect",
        "frequency",
        "is_verified",
        "checked_at",
    )
    list_filter = ("is_verified",)
    search_fields = (
        "product__product_name",
        "product__product_code",
        "side_effect__name",
    )
    actions = [mark_link_verified]


@admin.register(Ingredient)
class IngredientAdmin(admin.ModelAdmin):
    list_display = ("name", "kana_name")
    search_fields = ("name", "kana_name")


@admin.register(ProductIngredient)
class ProductIngredientAdmin(admin.ModelAdmin):
    list_display = (
        "product",
        "ingredient",
        "is_verified",
        "checked_at",
    )
    list_filter = ("ingredient", "is_verified")
    search_fields = (
        "product__product_name",
        "product__product_code",
        "ingredient__name",
    )
    actions = [mark_link_verified]


@admin.register(SearchHistory)
class SearchHistoryAdmin(admin.ModelAdmin):
    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path(
                "summary/",
                self.admin_site.admin_view(self.summary_view),
                name="kampo_searchhistory_summary",
            ),
        ]
        return custom_urls + urls

    def changelist_view(self, request, extra_context=None):
        return redirect("admin:kampo_searchhistory_summary")

    def summary_view(self, request):
        queryset = SearchHistory.objects.all()

        symptom_data = (
            queryset.filter(search_type="symptom")
            .values("query")
            .annotate(total=Count("id"))
            .order_by("-total", "query")
        )

        keyword_data = (
            queryset.filter(search_type="keyword")
            .values("query")
            .annotate(total=Count("id"))
            .order_by("-total", "query")
        )

        context = {
            **self.admin_site.each_context(request),
            "opts": self.model._meta,
            "title": "検索データ集計",
            "total_searches": queryset.count(),
            "active_members": queryset.values("user_id").distinct().count(),
            "symptom_data": symptom_data,
            "keyword_data": keyword_data,
        }

        return TemplateResponse(
            request,
            "admin/kampo/searchhistory/summary.html",
            context,
        )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

@admin.register(Favorite)
class FavoriteAdmin(admin.ModelAdmin):
    list_display = ("user", "product", "created_at")
    list_filter = ("created_at",)
    search_fields = (
        "user__username",
        "product__product_name",
        "product__product_code",
    )
    readonly_fields = ("created_at",)

@admin.register(MemberProfile)
class MemberProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "plan")
    list_filter = ("plan",)
    search_fields = ("user__username", "user__email")


@admin.register(Memo)
class MemoAdmin(admin.ModelAdmin):
    list_display = ("user", "product", "effectiveness", "taken_date", "created_at")
    list_filter = ("effectiveness",)
    search_fields = ("note",)
    readonly_fields = ("created_at", "updated_at")


@admin.register(RegularMedicine)
class RegularMedicineAdmin(admin.ModelAdmin):
    list_display = ("user", "product", "created_at")
    list_filter = ("created_at",)
    search_fields = (
        "user__username",
        "product__product_name",
        "product__product_code",
    )
    readonly_fields = ("created_at",)
