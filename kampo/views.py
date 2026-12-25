from django.shortcuts import get_object_or_404, render, redirect
from django.conf import settings
from django.contrib import messages
from django.utils import timezone
from django.views.decorators.http import require_POST
from google import genai
import json
import re
import time
import html
import markdown
from django.db.models import Q
from .models import Symptom, KampoProduct, SymptomFormula, ProductSideEffect, SearchHistory, Favorite, MemberProfile, Ingredient, ProductIngredient, Memo, RegularMedicine
from .forms import MemberCreationForm, MemoForm


def _regular_medicine_warnings(user, product):
    """ログイン中のユーザーの常備薬と、今見ている製品のあいだで、
    確認済みの生薬リンクだけを使って重なりを調べる。

    返すのは {"regular_product": 常備薬の製品, "ingredient": 重なった生薬}
    のリスト。今見ている製品そのものが常備薬の場合は重なりから除く。
    漢方＋西洋薬の相互作用はこの機能の対象外。警告の文言はテンプレート側で
    「同じ生薬が入っている」という確認済みの事実だけを書く。
    """
    if user is None or not user.is_authenticated:
        return []

    product_ingredient_ids = set(
        ProductIngredient.objects.filter(
            product=product, is_verified=True,
        ).values_list("ingredient_id", flat=True)
    )
    if not product_ingredient_ids:
        return []

    regulars = (
        RegularMedicine.objects.filter(user=user)
        .exclude(product=product)
        .select_related("product")
    )
    warnings = []
    for regular in regulars:
        overlapping = (
            ProductIngredient.objects.filter(
                product=regular.product,
                ingredient_id__in=product_ingredient_ids,
                is_verified=True,
            )
            .select_related("ingredient")
            .order_by("ingredient__name")
        )
        for link in overlapping:
            warnings.append({
                "regular_product": regular.product,
                "ingredient": link.ingredient,
            })
    return warnings


def home(request):
    popular_symptoms = Symptom.objects.all()[:8]
    regular_medicines = []
    if request.user.is_authenticated:
        regular_medicines = (
            RegularMedicine.objects.filter(user=request.user)
            .select_related("product")
        )
    return render(request, "kampo/home.html", {
        "symptoms": popular_symptoms,
        "regular_medicines": regular_medicines,
    })


def symptom_list(request):
    symptoms = Symptom.objects.all()
    return render(request, "kampo/symptom_list.html", {"symptoms": symptoms})

def symptom_results(request, pk):
    symptom = get_object_or_404(Symptom, pk=pk)

    if request.user.is_authenticated:
        SearchHistory.objects.create(
            user=request.user,
            search_type="symptom",
            query=symptom.name,
        )

    links = SymptomFormula.objects.filter(
        symptom=symptom,
        is_verified=True
    ).select_related("formula")

    formula_ids = links.values_list("formula_id", flat=True)

    products = KampoProduct.objects.filter(
        formula_id__in=formula_ids,
        is_verified=True
    ).select_related("formula", "manufacturer").distinct()

    return render(request, "kampo/results.html", {
        "symptom": symptom,
        "products": products,
    })


def product_detail(request, pk):
    product = get_object_or_404(
        KampoProduct.objects.select_related("formula", "manufacturer"),
        pk=pk,
        is_verified=True
    )

    side_effects = list(
        ProductSideEffect.objects.filter(
            product=product
        ).select_related("side_effect").order_by(
            "side_effect__category",
            "side_effect__name"
        )
    )

    # 副作用情報がすべて確認済みか判定
    side_effects_verified = (
        len(side_effects) > 0
        and all(effect.is_verified for effect in side_effects)
    )

    # 飲み合わせの注意：この製品に含まれる生薬（確認済みのものだけ）と、
    # 同じ生薬を含むほかの製品。製品番号の数字順に並べる。
    def _code_number(p):
        m = re.search(r"(\d+)", p.product_code or "")
        return int(m.group(1)) if m else 99999

    interaction_groups = []
    ingredient_links = (
        ProductIngredient.objects.filter(product=product, is_verified=True)
        .select_related("ingredient")
        .order_by("ingredient__name")
    )
    for link in ingredient_links:
        others = list(
            KampoProduct.objects.filter(
                product_ingredients__ingredient=link.ingredient,
                product_ingredients__is_verified=True,
                is_verified=True,
            ).exclude(pk=product.pk)
        )
        others.sort(key=_code_number)
        interaction_groups.append({
            "ingredient": link.ingredient,
            "count": len(others),
            "shown": others[:10],
            "remaining": max(0, len(others) - 10),
        })

    is_favorite = False
    is_regular_medicine = False
    regular_medicine_warnings = []
    memos = []

    if request.user.is_authenticated:
        is_favorite = Favorite.objects.filter(
            user=request.user,
            product=product,
        ).exists()
        is_regular_medicine = RegularMedicine.objects.filter(
            user=request.user,
            product=product,
        ).exists()
        regular_medicine_warnings = _regular_medicine_warnings(
            request.user, product)
        memos = Memo.objects.filter(
            user=request.user,
            product=product,
        ).select_related("product")

    return render(request, "kampo/product_detail.html", {
        "product": product,
        "side_effects": side_effects,
        "side_effects_verified": side_effects_verified,
        "is_favorite": is_favorite,
        "is_regular_medicine": is_regular_medicine,
        "regular_medicine_warnings": regular_medicine_warnings,
        "interaction_groups": interaction_groups,
        "memos": memos,
    })


def ingredient_products(request, pk):
    """その生薬を含む製品の一覧（飲み合わせの注意からたどるページ）"""
    ingredient = get_object_or_404(Ingredient, pk=pk)
    products = list(
        KampoProduct.objects.filter(
            product_ingredients__ingredient=ingredient,
            product_ingredients__is_verified=True,
            is_verified=True,
        )
    )

    def _code_number(p):
        m = re.search(r"(\d+)", p.product_code or "")
        return int(m.group(1)) if m else 99999

    products.sort(key=_code_number)
    return render(request, "kampo/ingredient_products.html", {
        "ingredient": ingredient,
        "products": products,
    })



@require_POST
def ai_product_explanation(request, pk):
    product = get_object_or_404(
        KampoProduct.objects.select_related("formula", "manufacturer"),
        pk=pk,
        is_verified=True
    )

    side_effects = list(
        ProductSideEffect.objects.filter(
            product=product
        ).select_related("side_effect").order_by(
            "side_effect__category",
            "side_effect__name"
        )
    )

    side_effects_verified = (
        len(side_effects) > 0
        and all(effect.is_verified for effect in side_effects)
    )

    verified_effects = [
        effect for effect in side_effects if effect.is_verified
    ]

    ai_summary = ""
    ai_summary_html = ""
    ai_error = ""

    try:
        if not settings.GEMINI_API_KEY:
            raise ValueError("APIキーが設定されていません。")

        effect_text = "\n".join(
            f"- 分類：{effect.side_effect.category}／"
            f"副作用名：{effect.side_effect.name}／"
            f"頻度：{effect.frequency or '記載なし'}"
            for effect in verified_effects
        ) or "確認済みの副作用情報はありません。"

        prompt = f"""
あなたは漢方製品の公式情報を、一般の方に分かりやすく説明する補助役です。

以下に与えられた登録情報だけを使い、やさしい日本語で整理してください。
情報にない内容を推測したり、医学的な事実を付け加えたりしないでください。
記載がない項目は「登録情報に記載がありません」としてください。
診断、病名の判定、薬の選択・推奨、処方、服用量の変更指示はしないでください。
副作用を軽く見せたり、安全性を保証したりしないでください。
最後に、実際の使用については医師・薬剤師に相談するよう案内してください。

【製品名】
{product.product_name}

【製品番号】
{product.product_code}

【漢方処方】
{product.formula.name if product.formula else "該当なし"}

【メーカー】
{product.manufacturer.name}

【効能・効果】
{product.indications or "登録情報なし"}

【用法・用量】
{product.dosage or "登録情報なし"}

【使用上の注意】
{product.precautions or "登録情報なし"}

【確認済みの副作用情報】
{effect_text}

【公式情報の出典】
{product.source_url or "登録情報なし"}

見出しは ### を使ってください。
箇条書きは必ず - で始め、1項目につき1行にしてください。
箇条書きの項目と項目の間には空行を入れてください。
記号の前にバックスラッシュを付けないでください。
重要な項目名は **太字** にしてください。
これは登録情報の要約であり、診断や服薬の判断に使うものではありません。
"""

        client = genai.Client(api_key=settings.GEMINI_API_KEY)

        for attempt in range(3):
            try:
                response = client.models.generate_content(
                    model="gemini-3.8-flash",
                    contents=prompt,
                )
                break
            except Exception as e:
                if "503" not in str(e) or attempt == 2:
                    raise
                wait_seconds = 2 * (attempt + 1)
                print(f"Gemini API 503: {wait_seconds}秒後に再試行します")
                time.sleep(wait_seconds)

        ai_summary = response.text or "説明文を取得できませんでした。"
        ai_summary_html = markdown.markdown(
            html.escape(ai_summary),
            extensions=["extra"],
        )

    except Exception as e:
        print("Gemini API error:", type(e).__name__, str(e))
        ai_error = (
            "AI説明を取得できませんでした。"
            "時間をおいて再度お試しください。"
        )

    # AI説明を押したあとのページでも、常備薬との注意が消えないようにする。
    is_regular_medicine = False
    regular_medicine_warnings = []
    if request.user.is_authenticated:
        is_regular_medicine = RegularMedicine.objects.filter(
            user=request.user, product=product,
        ).exists()
        regular_medicine_warnings = _regular_medicine_warnings(
            request.user, product)

    return render(request, "kampo/product_detail.html", {
        "product": product,
        "side_effects": side_effects,
        "side_effects_verified": side_effects_verified,
        "is_regular_medicine": is_regular_medicine,
        "regular_medicine_warnings": regular_medicine_warnings,
                "ai_summary": ai_summary,
        "ai_summary_html": ai_summary_html,
        "ai_error": ai_error,
    })



def _gemini_pick_products(query, candidates, max_n, situation):
    """候補リストの中からAIが最大 max_n 件選ぶ。失敗したら [] を返す
    （検索ページは壊さない）。candidates は確認済みの KampoProduct のリスト。
    situation はプロンプトに入れる状況説明。"""
    if not settings.GEMINI_API_KEY or not candidates:
        return []

    catalog = "\n".join(
        f"{p.product_code} {p.product_name}：{p.indications or ''}"
        for p in candidates
    )

    prompt = f"""
あなたは漢方薬の登録情報を整理する補助役です。

ユーザーがキーワード「{query}」で漢方薬を検索しました。{situation}
以下の候補リストの中から、ユーザーのキーワードに最も合いそうな製品を最大{max_n}件選んでください。
リストにない製品を提案してはいけません。製品番号（TJ-番号）を必ず使ってください。
キーワードに合う製品が1つもない場合や、キーワードが意味のない文字列の場合は、無理に選ばず suggestions を空のリスト [] にしてください。
診断、病名の判定、薬の選択・推奨、処方、服用量の変更指示はしないでください。
選んだ理由は、各製品の「効能・効果」の記載に基づいて、やさしい日本語で1〜2文にしてください。

出力は次のJSONだけにしてください。説明文や ``` は付けないでください。
{{"suggestions": [{{"product_code": "TJ-1", "reason": "…"}}]}}

【候補リスト】
{catalog}
"""

    raw_text = ""
    try:
        client = genai.Client(api_key=settings.GEMINI_API_KEY)

        for attempt in range(3):
            try:
                response = client.models.generate_content(
                    model="gemini-3.8-flash",
                    contents=prompt,
                )
                break
            except Exception as e:
                if "503" not in str(e) or attempt == 2:
                    raise
                wait_seconds = 2 * (attempt + 1)
                print(f"Gemini API 503: {wait_seconds}秒後に再試行します")
                time.sleep(wait_seconds)

        raw_text = (response.text or "").strip()
    except Exception as e:
        print("Gemini AI提案 error:", type(e).__name__, str(e))
        return []

    # JSONを読み、製品番号と理由を取り出す。読めなければ文中の TJ-番号を拾う。
    pairs = []
    cleaned = raw_text
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        data = json.loads(cleaned)
        for item in data.get("suggestions", [])[:max_n]:
            code = str(item.get("product_code", "")).strip().upper()
            reason = str(item.get("reason", "")).strip()
            if code:
                pairs.append((code, reason))
    except Exception:
        pairs = [(code, "") for code in re.findall(r"TJ-\d+", raw_text)[:max_n]]

    by_code = {p.product_code.upper(): p for p in candidates}
    suggestions = []
    seen = set()
    for code, reason in pairs:
        product = by_code.get(code)
        if product is None or code in seen:
            continue
        seen.add(code)
        suggestions.append({"product": product, "reason": reason})
    return suggestions[:max_n]


def _gemini_suggest_products(query):
    """検索が0件のとき：登録済み全製品の中からAIが最大5件選ぶ。"""
    candidates = list(KampoProduct.objects.filter(is_verified=True))
    return _gemini_pick_products(
        query, candidates, 5, "該当する製品が見つかりませんでした。"
    )


def _gemini_recommend_products(query, matched):
    """検索結果が多いとき：検索で出た製品の中からAIが最大2件選ぶ。"""
    matched = list(matched)
    return _gemini_pick_products(
        query, matched, 2,
        f"検索結果が{len(matched)}件見つかりました。",
    )


def keyword_search(request):
    query = request.GET.get("q", "").strip()
    products = KampoProduct.objects.none()
    ai_suggestions = []
    ai_recommendations = []

    if query:
        if request.user.is_authenticated:
            SearchHistory.objects.create(
                user=request.user,
                search_type="keyword",
                query=query,
            )
        # 製品番号が完全一致する場合は、その製品だけを表示
        exact_code = KampoProduct.objects.filter(
            product_code__iexact=query,
            is_verified=True,
        )

        if exact_code.exists():
            products = exact_code.select_related(
                "formula", "manufacturer"
            )
        else:
            # スペースで区切って、どれか1語でも合う製品を探す
            # 製品名・処方名・メーカー名に加え、効能・効果の文（症状）も探す
            words = query.split()
            word_q = Q()
            for word in words:
                word_q |= (
                    Q(product_name__icontains=word) |
                    Q(formula__name__icontains=word) |
                    Q(formula__kana__icontains=word) |
                    Q(manufacturer__name__icontains=word) |
                    Q(indications__icontains=word)
                )
            products = KampoProduct.objects.filter(
                word_q,
                is_verified=True,
            ).select_related("formula", "manufacturer")

        # 0件のときだけ、AIに候補を聞く
        # 結果が多いときは、AIにその中からおすすめを2件まで選んでもらう
        if not products.exists():
            ai_suggestions = _gemini_suggest_products(query)
        elif products.count() > 5:
            ai_recommendations = _gemini_recommend_products(query, products)

    return render(request, "kampo/search.html", {
        "query": query,
        "products": products,
        "ai_suggestions": ai_suggestions,
        "ai_recommendations": ai_recommendations,
    })


def register(request):
    if request.user.is_authenticated:
        return redirect("home")

    if request.method == "POST":
        form = MemberCreationForm(request.POST)
        if form.is_valid():
            user = form.save()

            MemberProfile.objects.create(
                user=user,
                plan="free",
            )

            messages.success(
                request,
                "会員登録が完了しました。ログインしてください。"
            )
            return redirect("login")
    else:
        form = MemberCreationForm()

    return render(request, "kampo/register.html", {"form": form})


from django.contrib.auth.decorators import login_required


@login_required
def search_history(request):
    histories = SearchHistory.objects.filter(
        user=request.user
    ).order_by("-created_at")[:10]

    return render(
        request,
        "kampo/history.html",
        {"histories": histories},
    )

@login_required
@require_POST
def toggle_favorite(request, pk):
    product = get_object_or_404(
        KampoProduct,
        pk=pk,
        is_verified=True,
    )

    favorite = Favorite.objects.filter(
        user=request.user,
        product=product,
    ).first()

    if favorite:
        favorite.delete()
        messages.success(request, "お気に入りから削除しました。")
    else:
        profile, _ = MemberProfile.objects.get_or_create(
            user=request.user,
            defaults={"plan": "free"},
        )

        favorite_count = Favorite.objects.filter(
            user=request.user,
        ).count()

        if profile.plan == "free" and favorite_count >= 5:
            messages.warning(
                request,
                "無料会員のお気に入り登録は5件までです。有料会員では無制限でご利用いただけます。",
            )
            return redirect("product_detail", pk=product.pk)

        Favorite.objects.create(
            user=request.user,
            product=product,
        )
        messages.success(request, "お気に入りに追加しました。")

    return redirect("product_detail", pk=product.pk)


@login_required
def favorite_list(request):
    favorites = Favorite.objects.filter(
        user=request.user
    ).select_related(
        "product"
    ).order_by("-created_at")

    return render(
        request,
        "kampo/favorites.html",
        {"favorites": favorites},
    )


@login_required
def regular_medicine_list(request):
    """自分の常備薬だけを一覧で表示する（他人の常備薬は出ない）。"""
    regular_medicines = RegularMedicine.objects.filter(
        user=request.user
    ).select_related(
        "product"
    ).order_by("-created_at")

    return render(
        request,
        "kampo/regular_medicine_list.html",
        {"regular_medicines": regular_medicines},
    )


@login_required
@require_POST
def regular_medicine_add(request, product_id):
    """商品詳細ページの「常備薬に登録する」ボタンから登録する。
    すでに登録済みなら二重に作らない（get_or_create）。"""
    product = get_object_or_404(
        KampoProduct,
        pk=product_id,
        is_verified=True,
    )
    RegularMedicine.objects.get_or_create(
        user=request.user,
        product=product,
    )
    messages.success(request, "常備薬に登録しました。")
    return redirect("product_detail", pk=product.pk)


@login_required
@require_POST
def regular_medicine_remove(request, pk):
    """自分の常備薬だけ削除できる。他人のものは 404 になる。"""
    regular_medicine = get_object_or_404(
        RegularMedicine, pk=pk, user=request.user)
    regular_medicine.delete()
    messages.success(request, "常備薬から削除しました。")
    return redirect("regular_medicine_list")



@login_required
def memo_list(request):
    memos = Memo.objects.filter(
        user=request.user,
    ).select_related("product")

    return render(
        request,
        "kampo/memo_list.html",
        {"memos": memos},
    )


@login_required
def memo_create(request, product_id):
    product = get_object_or_404(
        KampoProduct,
        pk=product_id,
        is_verified=True,
    )

    if request.method == "POST":
        form = MemoForm(request.POST)
        if form.is_valid():
            memo = form.save(commit=False)
            memo.user = request.user
            memo.product = product
            if memo.taken_date is None:
                memo.taken_date = timezone.localdate()
            memo.save()
            messages.success(request, "メモを保存しました。")
            return redirect("product_detail", pk=product.pk)
    else:
        form = MemoForm()

    return render(
        request,
        "kampo/memo_form.html",
        {"form": form, "product": product},
    )


@login_required
def memo_edit(request, pk):
    memo = get_object_or_404(Memo, pk=pk, user=request.user)

    if request.method == "POST":
        form = MemoForm(request.POST, instance=memo)
        if form.is_valid():
            memo = form.save(commit=False)
            if memo.taken_date is None:
                memo.taken_date = timezone.localdate()
            memo.save()
            messages.success(request, "メモを更新しました。")
            return redirect("product_detail", pk=memo.product.pk)
    else:
        form = MemoForm(instance=memo)

    return render(
        request,
        "kampo/memo_form.html",
        {"form": form, "product": memo.product, "memo": memo},
    )


@login_required
def memo_delete(request, pk):
    memo = get_object_or_404(Memo, pk=pk, user=request.user)

    if request.method == "POST":
        product_pk = memo.product.pk
        memo.delete()
        messages.success(request, "メモを削除しました。")
        return redirect("memo_list")

    return render(
        request,
        "kampo/memo_confirm_delete.html",
        {"memo": memo},
    )
