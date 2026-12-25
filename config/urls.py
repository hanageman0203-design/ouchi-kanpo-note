from django.contrib import admin
from django.urls import path
from django.contrib.auth import views as auth_views
from kampo import views

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", views.home, name="home"),
    path("symptoms/", views.symptom_list, name="symptom_list"),
    path("symptoms/<int:pk>/", views.symptom_results, name="symptom_results"),
    path("products/<int:pk>/", views.product_detail, name="product_detail"),
    path("ingredients/<int:pk>/", views.ingredient_products, name="ingredient_products"),
    path("products/<int:pk>/favorite/", views.toggle_favorite, name="toggle_favorite"),
    path("products/<int:pk>/ai-explanation/", views.ai_product_explanation, name="ai_product_explanation"),
    path("search/", views.keyword_search, name="keyword_search"),
    path("history/", views.search_history, name="search_history"),
    path("favorites/", views.favorite_list, name="favorite_list"),
    path("regular-medicines/", views.regular_medicine_list, name="regular_medicine_list"),
    path("regular-medicines/add/<int:product_id>/", views.regular_medicine_add, name="regular_medicine_add"),
    path("regular-medicines/remove/<int:pk>/", views.regular_medicine_remove, name="regular_medicine_remove"),
    path("memos/", views.memo_list, name="memo_list"),
    path("memos/new/<int:product_id>/", views.memo_create, name="memo_create"),
    path("memos/<int:pk>/edit/", views.memo_edit, name="memo_edit"),
    path("memos/<int:pk>/delete/", views.memo_delete, name="memo_delete"),
    path("accounts/register/", views.register, name="register"),
    path(
        "accounts/login/",
        auth_views.LoginView.as_view(template_name="kampo/login.html"),
        name="login",
    ),
    path(
        "accounts/logout/",
        auth_views.LogoutView.as_view(next_page="home"),
        name="logout",
    ),
]
