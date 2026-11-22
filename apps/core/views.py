import random
import time
import unicodedata
from urllib.parse import urlencode

from django.core.paginator import EmptyPage, PageNotAnInteger, Paginator
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse

from apps.directory.models import Business, Category, Zone
from apps.map_hub.models import Landmark, MapMessage
from apps.news.models import ActivityEvent, NewsArticle

LANDMARK_EMOJIS = {
    "historico": "🏛️",
    "educacion": "🎓",
    "deporte": "🏇",
    "plaza": "🌳",
    "transporte": "🚂",
    "cultural": "🎭",
}


def strip_accents(text):
    """Normaliza texto eliminando acentos/diacríticos para búsquedas flexibles en español."""
    if not text:
        return ""
    return "".join(
        c for c in unicodedata.normalize("NFD", text.lower())
        if unicodedata.category(c) != "Mn"
    )


def home_view(request):
    """
    Google-style Minimalist Homepage for Hurlingham.xyz.
    Clean search-centric view with Hurlingham branding, quick categories, and local shortcuts.
    """
    featured_businesses = Business.objects.filter(is_active=True, is_featured=True)[:6]
    categories = Category.objects.all()[:10]
    landmarks = Landmark.objects.all()[:6]

    # Trending search shortcuts (styled like Google trending queries)
    trending_queries = [
        {"label": "Facu Pastelería", "query": "Facu Juárez Downes", "icon": "🥐"},
        {"label": "Hurlingham Club", "query": "Hurlingham Club", "icon": "🏇"},
        {"label": "UNAHUR", "query": "Universidad Nacional de Hurlingham", "icon": "🎓"},
        {"label": "Cervecería Ravenscroft", "query": "Ravenscroft", "icon": "🍻"},
        {"label": "Gastronomía & Bares", "query": "Gastronomía", "icon": "🍕"},
        {"label": "Eventos del finde", "query": "Feria", "icon": "📅"},
        {"label": "Estaciones de tren", "query": "Estación", "icon": "🚂"},
        {"label": "Farmacias de turno", "query": "Farmacia", "icon": "💊"},
    ]

    total_businesses = Business.objects.filter(is_active=True).count()
    total_messages = MapMessage.objects.filter(is_approved=True).count()
    total_landmarks = Landmark.objects.count()
    total_news = NewsArticle.objects.filter(is_published=True).count()

    context = {
        "featured_businesses": featured_businesses,
        "categories": categories,
        "landmarks": landmarks,
        "trending_queries": trending_queries,
        "stats": {
            "businesses": total_businesses,
            "messages": total_messages,
            "landmarks": total_landmarks,
            "news": total_news,
        },
    }
    return render(request, "core/home.html", context)


def search_view(request):
    """
    Google-style Search Engine Results Page (SERP) for Hurlingham.xyz.
    Aggregates and ranks results from Businesses, Landmarks, News, Events, and Categories.
    """
    t_start = time.perf_counter()
    query = request.GET.get("q", "").strip()
    tipo = request.GET.get("tipo", "todos").strip().lower()
    zona_slug = request.GET.get("zona", "").strip().lower()
    page_num = request.GET.get("page", 1)

    results = []
    knowledge_panel = None

    if query:
        norm_query = strip_accents(query)
        norm_words = norm_query.split()

        # 1. BUSCAR EN COMERCIOS (Business)
        if tipo in ("todos", "comercios"):
            b_candidates = Business.objects.filter(is_active=True).select_related("category", "zone")
            if zona_slug:
                b_candidates = b_candidates.filter(Q(zone__slug=zona_slug) | Q(zone__locality=zona_slug))

            for b in b_candidates:
                b_norm_name = strip_accents(b.name)
                b_norm_desc = strip_accents(b.description)
                b_norm_addr = strip_accents(b.address)
                b_norm_cat = strip_accents(b.category.name if b.category else "")

                # Evaluar coincidencia
                match = False
                score = 0

                if norm_query in b_norm_name:
                    match = True
                    score += 80 if norm_query == b_norm_name else 50
                elif any(w in b_norm_name for w in norm_words):
                    match = True
                    score += 35

                if norm_query in b_norm_cat:
                    match = True
                    score += 40
                elif any(w in b_norm_cat for w in norm_words):
                    match = True
                    score += 25

                if norm_query in b_norm_desc or any(w in b_norm_desc for w in norm_words):
                    match = True
                    score += 20

                if norm_query in b_norm_addr:
                    match = True
                    score += 15

                if b.is_featured:
                    score += 10

                if match:
                    results.append({
                        "score": score,
                        "type": "comercio",
                        "type_display": "Comercio Local",
                        "badge_color": "emerald",
                        "icon": "🛍️",
                        "title": b.name,
                        "url": reverse("directory:detail", kwargs={"slug": b.slug}),
                        "breadcrumb": f"hurlingham.xyz › guia › {b.slug}",
                        "description": b.description or f"Comercio local en Hurlingham. Rubro: {b.category.name if b.category else 'General'}.",
                        "address": b.address,
                        "zone": b.zone.name if b.zone else "Hurlingham",
                        "hours": b.hours_text,
                        "whatsapp_url": b.whatsapp_url,
                        "subsite_url": b.subsite_url,
                        "item": b,
                    })

        # 2. BUSCAR EN HITOS HISTÓRICOS Y LUGARES (Landmark)
        if tipo in ("todos", "lugares"):
            l_candidates = Landmark.objects.all().select_related("zone")
            for lm in l_candidates:
                lm_norm_name = strip_accents(lm.name)
                lm_norm_desc = strip_accents(lm.description)
                lm_norm_addr = strip_accents(lm.address)

                match = False
                score = 0

                if norm_query in lm_norm_name:
                    match = True
                    score += 85 if norm_query == lm_norm_name else 55
                elif any(w in lm_norm_name for w in norm_words):
                    match = True
                    score += 35

                if norm_query in lm_norm_desc or any(w in lm_norm_desc for w in norm_words):
                    match = True
                    score += 20

                if norm_query in lm_norm_addr:
                    match = True
                    score += 15

                if match:
                    results.append({
                        "score": score,
                        "type": "lugar",
                        "type_display": lm.get_landmark_type_display(),
                        "badge_color": "amber",
                        "icon": LANDMARK_EMOJIS.get(lm.landmark_type, "🏛️"),
                        "title": lm.name,
                        "url": reverse("map_hub:view"),
                        "breadcrumb": f"hurlingham.xyz › mapa › {lm.slug}",
                        "description": lm.description,
                        "address": lm.address,
                        "zone": lm.zone.name if lm.zone else "Hurlingham",
                        "hours": "",
                        "whatsapp_url": "",
                        "subsite_url": "",
                        "item": lm,
                    })

        # 3. BUSCAR EN NOTICIAS (NewsArticle)
        if tipo in ("todos", "noticias"):
            n_candidates = NewsArticle.objects.filter(is_published=True)
            for art in n_candidates:
                art_norm_title = strip_accents(art.title)
                art_norm_summary = strip_accents(art.summary)

                match = False
                score = 0

                if norm_query in art_norm_title:
                    match = True
                    score += 45
                elif any(w in art_norm_title for w in norm_words):
                    match = True
                    score += 30

                if norm_query in art_norm_summary or any(w in art_norm_summary for w in norm_words):
                    match = True
                    score += 15

                if match:
                    results.append({
                        "score": score,
                        "type": "noticia",
                        "type_display": "Noticia Local",
                        "badge_color": "sky",
                        "icon": "📰",
                        "title": art.title,
                        "url": reverse("news:detail", kwargs={"slug": art.slug}),
                        "breadcrumb": f"hurlingham.xyz › noticias › {art.slug}",
                        "description": art.summary,
                        "address": "",
                        "zone": art.source_name,
                        "hours": art.published_at.strftime("%d/%m/%Y") if art.published_at else "",
                        "whatsapp_url": "",
                        "subsite_url": "",
                        "item": art,
                    })

        # 4. BUSCAR EN AGENDA CULTURAL Y EVENTOS (ActivityEvent)
        if tipo in ("todos", "agenda", "eventos"):
            e_candidates = ActivityEvent.objects.filter(is_published=True)
            for ev in e_candidates:
                ev_norm_title = strip_accents(ev.title)
                ev_norm_desc = strip_accents(ev.description)
                ev_norm_loc = strip_accents(ev.location_name)

                match = False
                score = 0

                if norm_query in ev_norm_title:
                    match = True
                    score += 45
                elif any(w in ev_norm_title for w in norm_words):
                    match = True
                    score += 30

                if norm_query in ev_norm_desc or norm_query in ev_norm_loc:
                    match = True
                    score += 20

                if match:
                    results.append({
                        "score": score,
                        "type": "evento",
                        "type_display": "Agenda Cultural",
                        "badge_color": "indigo",
                        "icon": "📅",
                        "title": ev.title,
                        "url": reverse("news:agenda"),
                        "breadcrumb": f"hurlingham.xyz › agenda › {ev.slug}",
                        "description": ev.description,
                        "address": f"{ev.location_name} • {ev.address}",
                        "zone": ev.time_str,
                        "hours": ev.date_start.strftime("%d/%m/%Y") if ev.date_start else "",
                        "whatsapp_url": "",
                        "subsite_url": "",
                        "item": ev,
                    })

        # Ordenar por puntaje de relevancia decreciente
        results.sort(key=lambda r: r["score"], reverse=True)

        # Determinar si hay un Knowledge Panel (Ficha tipo Google Mi Negocio a la derecha)
        if results and results[0]["score"] >= 50 and results[0]["type"] in ("comercio", "lugar"):
            knowledge_panel = results[0]

    elapsed = f"{time.perf_counter() - t_start:.2f}"

    paginator = Paginator(results, 10)
    try:
        page_obj = paginator.page(page_num)
    except PageNotAnInteger:
        page_obj = paginator.page(1)
    except EmptyPage:
        page_obj = paginator.page(paginator.num_pages)

    # Construir URLs base para mantener filtros al paginar
    base_params = {}
    if query:
        base_params["q"] = query
    if tipo != "todos":
        base_params["tipo"] = tipo
    if zona_slug:
        base_params["zona"] = zona_slug
    query_string = urlencode(base_params)

    context = {
        "query": query,
        "tipo": tipo,
        "zona": zona_slug,
        "results": page_obj,
        "total_results": len(results),
        "elapsed_seconds": elapsed,
        "knowledge_panel": knowledge_panel,
        "query_string": query_string,
        "categories": Category.objects.all()[:8],
        "zones": Zone.objects.all(),
    }
    return render(request, "core/search.html", context)


def lucky_view(request):
    """
    'Voy a tener suerte' — Google Lucky Button.
    Redirects directly to the most relevant result or a random local highlight.
    """
    query = request.GET.get("q", "").strip()
    if query:
        norm_query = strip_accents(query)

        # 1. Buscar en comercios activos
        for b in Business.objects.filter(is_active=True):
            if norm_query in strip_accents(b.name) or norm_query in strip_accents(b.description) or norm_query in strip_accents(b.category.name if b.category else ""):
                return redirect("directory:detail", slug=b.slug)

        # 2. Buscar en lugares
        for lm in Landmark.objects.all():
            if norm_query in strip_accents(lm.name) or norm_query in strip_accents(lm.description):
                return redirect("map_hub:view")

        # 3. Buscar en noticias
        for n in NewsArticle.objects.filter(is_published=True):
            if norm_query in strip_accents(n.title):
                return redirect("news:detail", slug=n.slug)

    # Si no hay query o no hay match exacto, elegir al azar un comercio o hito destacado
    lucky_pool = list(Business.objects.filter(is_active=True))
    if lucky_pool:
        picked = random.choice(lucky_pool)
        return redirect("directory:detail", slug=picked.slug)

    return redirect("core:home")


def search_suggestions_api(request):
    """
    API de autocompletado en vivo tipo Google Search suggestions.
    Devuelve sugerencias instantáneas en formato JSON a medida que el usuario tipea.
    """
    query = request.GET.get("q", "").strip()
    if not query or len(query) < 2:
        return JsonResponse({"status": "success", "suggestions": []})

    norm_query = strip_accents(query)
    suggestions = []

    # 1. Comercios
    for b in Business.objects.filter(is_active=True).select_related("category", "zone"):
        if norm_query in strip_accents(b.name) or norm_query in strip_accents(b.category.name if b.category else ""):
            suggestions.append({
                "title": b.name,
                "subtitle": f"{b.category.name if b.category else 'Comercio'} • {b.address}",
                "type": "Comercio",
                "icon": "🛍️",
                "url": reverse("directory:detail", kwargs={"slug": b.slug}),
            })
            if len(suggestions) >= 4:
                break

    # 2. Hitos y Lugares
    for lm in Landmark.objects.all():
        if norm_query in strip_accents(lm.name):
            suggestions.append({
                "title": lm.name,
                "subtitle": f"{lm.get_landmark_type_display()} • {lm.address}",
                "type": "Lugar",
                "icon": LANDMARK_EMOJIS.get(lm.landmark_type, "🏛️"),
                "url": reverse("map_hub:view"),
            })
            if len(suggestions) >= 6:
                break

    # 3. Categorías
    for c in Category.objects.all():
        if norm_query in strip_accents(c.name):
            suggestions.append({
                "title": c.name,
                "subtitle": "Categoría de comercios en Hurlingham",
                "type": "Rubro",
                "icon": "🏷️",
                "url": f"{reverse('core:search')}?q={c.name}",
            })
            if len(suggestions) >= 8:
                break

    return JsonResponse({
        "status": "success",
        "query": query,
        "suggestions": suggestions[:8],
    })
