import random
import time
from urllib.parse import quote, urlencode

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.paginator import EmptyPage, PageNotAnInteger, Paginator
from django.core.validators import URLValidator
from django.db.models import Q
from django.http import HttpResponse, HttpResponseForbidden, HttpResponseRedirect, JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse

from apps.core.models import CommunitySubmission
from apps.core.search_utils import (
    build_page_window,
    expand_search_terms,
    score_business_for_query,
    strip_accents,
)
from apps.directory.models import Business, Category, CommunityGroup, Tag, Zone
from apps.directory.pharmacy_duty import get_todays_duty_business_ids
from apps.map_hub.models import Landmark, MapMessage
from apps.news.models import ActivityEvent, NewsArticle

LANDMARK_EMOJIS = {
    "historico": "🏛️",
    "civico": "🏛️",
    "bomberos": "🚒",
    "policia": "👮",
    "salud": "🏥",
    "iglesia": "⛪",
    "educacion": "🏫",
    "deporte": "🏆",
    "plaza": "🌳",
    "transporte": "🚂",
    "cultural": "🎭",
}


def home_view(request):
    """
    Google-style Minimalist Homepage for Hurlingham.xyz.
    Clean search-centric view with Hurlingham branding, quick categories, and local shortcuts.
    """
    featured_businesses = Business.objects.filter(is_active=True, is_featured=True)[:6]
    categories = Category.objects.all()[:10]
    landmarks = Landmark.objects.all()[:6]

    total_businesses = Business.objects.filter(is_active=True).count()
    total_messages = MapMessage.objects.filter(is_approved=True).count()
    total_landmarks = Landmark.objects.count()
    total_news = NewsArticle.objects.filter(is_published=True).count()

    context = {
        "featured_businesses": featured_businesses,
        "categories": categories,
        "landmarks": landmarks,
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
    selected_zone = None
    duty_ids = get_todays_duty_business_ids()
    show_pharmacy_duty_banner = False
    if zona_slug:
        selected_zone = Zone.objects.filter(
            Q(slug=zona_slug) | Q(locality=zona_slug)
        ).first()

    if query or zona_slug:
        norm_query, norm_words, expanded_roots = expand_search_terms(query) if query else ("", [], [])
        is_duty_query = any(w in norm_query for w in ("turno", "farmacia", "remedio", "guardia"))
        show_pharmacy_duty_banner = is_duty_query

        # 1. BUSCAR EN COMERCIOS, EMPRENDIMIENTOS Y PROFESIONALES (Business)
        if tipo in ("todos", "comercios"):
            b_candidates = Business.objects.filter(is_active=True).select_related("category", "zone").prefetch_related("tags")
            if zona_slug:
                b_candidates = b_candidates.filter(Q(zone__slug=zona_slug) | Q(zone__locality=zona_slug))

            for b in b_candidates:
                on_duty_today = b.id in duty_ids
                score = score_business_for_query(b, norm_query, norm_words, expanded_roots)
                match = score > 0
                if on_duty_today and is_duty_query:
                    match = True
                    score += 120

                if match:
                    entity_labels = {
                        "comercio": ("Comercio Local", "🛍️", "emerald"),
                        "emprendimiento": ("Emprendimiento Local", "💡", "amber"),
                        "profesional": ("Profesional u Oficio", "💼", "sky"),
                    }
                    type_disp, icon_disp, badge_col = entity_labels.get(b.entity_type, ("Comercio Local", "🛍️", "emerald"))

                    results.append({
                        "score": score,
                        "type": "comercio",
                        "type_display": b.category.name if b.category else "",
                        "badge_color": badge_col,
                        "icon": icon_disp,
                        "title": b.name,
                        "url": reverse("directory:detail", kwargs={"slug": b.slug}),
                        "breadcrumb": f"hurlingham.xyz › guia › {b.slug}",
                        "description": b.description or f"{type_disp} en Hurlingham. Rubro: {b.category.name if b.category else 'General'}.",
                        "address": b.address,
                        "zone": b.zone.name if b.zone else "Hurlingham",
                        "hours": b.hours_text,
                        "phone": b.phone,
                        "phone_tel_url": b.phone_tel_url,
                        "phone_ping_url": b.phone_ping_url,
                        "on_duty_today": on_duty_today,
                        "has_official_subsite": b.has_official_subsite,
                        "whatsapp_url": b.tracked_whatsapp_url,
                        "subsite_url": b.tracked_website_url,
                        "map_url": f"{reverse('map_hub:view')}?business={b.id}" if b.latitude and b.longitude else "",
                        "tags": list(b.tags.all()[:4]),
                        "item": b,
                    })

        # 2. BUSCAR EN HITOS HISTÓRICOS Y LUGARES (Landmark)
        if tipo in ("todos", "lugares"):
            l_candidates = Landmark.objects.all().select_related("zone")
            if zona_slug:
                l_candidates = l_candidates.filter(Q(zone__slug=zona_slug) | Q(zone__locality=zona_slug))
            for lm in l_candidates:
                if not norm_query:
                    match = True
                    score = 45
                else:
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
                        "url": f"{reverse('map_hub:view')}?landmark={lm.id}",
                        "map_url": f"{reverse('map_hub:view')}?landmark={lm.id}",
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
            if zona_slug:
                n_candidates = n_candidates.filter(Q(zone__slug=zona_slug) | Q(zone__locality=zona_slug))
            for art in n_candidates:
                if not norm_query:
                    match = True
                    score = 30
                else:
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
            if zona_slug:
                e_candidates = e_candidates.filter(Q(zone__slug=zona_slug) | Q(zone__locality=zona_slug))
            for ev in e_candidates:
                if not norm_query:
                    match = True
                    score = 35
                else:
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

        # 5. BUSCAR EN MOVIDAS Y GRUPOS COMUNITARIOS (CommunityGroup)
        if tipo in ("todos", "comunidad", "actividades"):
            g_candidates = CommunityGroup.objects.filter(is_active=True).select_related("zone").prefetch_related("tags")
            if zona_slug:
                g_candidates = g_candidates.filter(Q(zone__slug=zona_slug) | Q(zone__locality=zona_slug))

            for g in g_candidates:
                if not norm_query:
                    match = True
                    score = 40
                else:
                    g_norm_name = strip_accents(g.name)
                    g_norm_desc = strip_accents(g.description)
                    g_norm_place = strip_accents(g.meeting_place)
                    g_norm_tags = [strip_accents(t.name) for t in g.tags.all()]

                    match = False
                    score = 0

                    if norm_query in g_norm_name:
                        match = True
                        score += 85 if norm_query == g_norm_name else 55
                    elif any(w in g_norm_name for w in norm_words):
                        match = True
                        score += 35

                    if any(norm_query in t for t in g_norm_tags):
                        match = True
                        score += 50
                    elif any(any(w in t for t in g_norm_tags) for w in norm_words):
                        match = True
                        score += 30

                    if norm_query in g_norm_desc or any(w in g_norm_desc for w in norm_words):
                        match = True
                        score += 20

                    if norm_query in g_norm_place:
                        match = True
                        score += 20

                    if g.is_featured:
                        score += 10

                if match:
                    group_emojis = {
                        "juegos": "♟️",
                        "deporte": "🏃",
                        "cultura": "🎭",
                        "mascotas": "🐾",
                        "solidario": "🤝",
                        "ecologia": "🌱",
                        "otro": "✨",
                    }
                    icon_disp = group_emojis.get(g.group_type, "♟️")

                    results.append({
                        "score": score,
                        "type": "comunidad",
                        "type_display": f"Movida Vecinal ({g.get_group_type_display()})",
                        "badge_color": "teal",
                        "icon": icon_disp,
                        "title": g.name,
                        "url": reverse("directory:list"),
                        "breadcrumb": f"hurlingham.xyz › comunidad › {g.slug}",
                        "description": f"📍 {g.meeting_place} • 🕒 {g.meeting_schedule}. {g.description}",
                        "address": g.meeting_place,
                        "zone": g.zone.name if g.zone else "Hurlingham",
                        "hours": g.meeting_schedule,
                        "whatsapp_url": g.whatsapp_url,
                        "subsite_url": g.link_url,
                        "tags": list(g.tags.all()[:4]),
                        "item": g,
                    })

        # Ordenar por puntaje de relevancia decreciente
        results.sort(key=lambda r: r["score"], reverse=True)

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
        "selected_zone": selected_zone,
        "results": page_obj,
        "page_window": build_page_window(page_obj, window_size=5),
        "total_results": len(results),
        "show_pharmacy_duty_banner": show_pharmacy_duty_banner,
        "elapsed_seconds": elapsed,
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

    norm_query, norm_words, expanded_roots = expand_search_terms(query)
    suggestions = []

    # 1. Comercios (con sinónimos y stemming liviano)
    for b in Business.objects.filter(is_active=True).select_related("category", "zone").prefetch_related("tags"):
        if score_business_for_query(b, norm_query, norm_words, expanded_roots) >= 30:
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
        lm_norm = strip_accents(lm.name)
        if norm_query in lm_norm or any(r in lm_norm for r in expanded_roots):
            suggestions.append({
                "title": lm.name,
                "subtitle": f"{lm.get_landmark_type_display()} • {lm.address}",
                "type": "Lugar",
                "icon": LANDMARK_EMOJIS.get(lm.landmark_type, "🏛️"),
                "url": f"{reverse('map_hub:view')}?landmark={lm.id}",
            })
            if len(suggestions) >= 6:
                break

    # 3. Categorías
    for c in Category.objects.all():
        c_norm = strip_accents(c.name)
        if norm_query in c_norm or any(r in c_norm for r in expanded_roots):
            suggestions.append({
                "title": c.name,
                "subtitle": "Categoría de comercios en Hurlingham",
                "type": "Rubro",
                "icon": "🏷️",
                "url": f"{reverse('core:search')}?q={c.name}",
            })
            if len(suggestions) >= 7:
                break

    # 4. Movidas y Grupos Comunitarios
    for g in CommunityGroup.objects.filter(is_active=True):
        if norm_query in strip_accents(g.name):
            suggestions.append({
                "title": g.name,
                "subtitle": f"Movida Vecinal • {g.meeting_place}",
                "type": "Comunidad",
                "icon": "♟️" if g.group_type == "juegos" else "🤝",
                "url": f"{reverse('core:search')}?q={g.name}",
            })
            if len(suggestions) >= 8:
                break

    # 5. Tags temáticos
    if len(suggestions) < 8:
        for t in Tag.objects.all():
            if norm_query in strip_accents(t.name):
                suggestions.append({
                    "title": f"#{t.name}",
                    "subtitle": "Etiqueta temática de búsqueda",
                    "type": "Etiqueta",
                    "icon": "🏷️",
                    "url": f"{reverse('core:search')}?q={t.name}",
                })
                if len(suggestions) >= 8:
                    break

    return JsonResponse({
        "status": "success",
        "query": query,
        "suggestions": suggestions[:8],
    })


CLOSURE_REPORT_THRESHOLD = 3


def apply_closure_threshold(submission):
    """Oculta un comercio cuando ≥3 personas distintas reportan un dato incorrecto/cierre.

    Es reversible desde el Admin (Activo / Visible) y no toca fichas confirmadas por su dueño.
    """
    if submission.submission_type != "correccion" or not submission.business_slug:
        return False
    contacts = {
        c.strip().lower()
        for c in CommunitySubmission.objects.filter(
            submission_type="correccion", business_slug=submission.business_slug, status="pendiente"
        ).values_list("applicant_contact", flat=True)
        if c.strip()
    }
    if len(contacts) < CLOSURE_REPORT_THRESHOLD:
        return False
    updated = Business.objects.filter(slug=submission.business_slug, is_active=True).exclude(
        verification_status="owner"
    ).update(is_active=False, locked_from_staging=True)
    return bool(updated)


def submission_view(request):
    """
    Formulario abierto para que vecinos, comerciantes, profesionales
    y organizadores sumen su propuesta al portal Hurlingham.xyz.
    """
    zones = Zone.objects.all()
    categories = Category.objects.all()
    success = False
    form_error = None

    valid_types = {choice[0] for choice in CommunitySubmission.SUBMISSION_TYPES}
    http_url_validator = URLValidator(schemes=["http", "https"])

    if request.method == "POST":
        # Honeypot anti-bots: si se completa el campo oculto, descartar en silencio
        if request.POST.get("company_fax", "").strip():
            return render(
                request,
                "core/submit.html",
                {"zones": zones, "categories": categories, "success": True, "form_error": None},
            )

        submission_type = request.POST.get("submission_type", "comercio").strip()
        title = request.POST.get("title", "").strip()[:180]
        applicant_name = request.POST.get("applicant_name", "").strip()[:100]
        applicant_contact = request.POST.get("applicant_contact", "").strip()[:120]
        zone_id = request.POST.get("zone", "").strip()
        category_text = request.POST.get("category_text", "").strip()[:100]
        address = request.POST.get("address", "").strip()[:200]
        whatsapp = request.POST.get("whatsapp", "").strip()[:50]
        instagram = request.POST.get("instagram", "").strip().lstrip("@")[:80]
        website_url = request.POST.get("website_url", "").strip()
        source_name = request.POST.get("source_name", "").strip()[:120]
        source_url = request.POST.get("source_url", "").strip()
        event_date_str = request.POST.get("event_date", "").strip()
        description = request.POST.get("description", "").strip()
        schedule_or_date = request.POST.get("schedule_or_date", "").strip()[:150]
        price_info = request.POST.get("price_info", "").strip()[:100]
        tags_text = request.POST.get("tags_text", "").strip()[:200]
        business_slug = request.POST.get("business_slug", "").strip()[:100] if submission_type == "correccion" else ""

        if submission_type not in valid_types:
            form_error = "Tipo de propuesta inválido."

        if not form_error and website_url:
            try:
                http_url_validator(website_url)
            except ValidationError:
                form_error = "El sitio web debe ser una URL válida que comience con http:// o https://."

        if not form_error and source_url:
            try:
                http_url_validator(source_url)
            except ValidationError:
                form_error = "El enlace de la fuente debe ser una URL válida que comience con http:// o https://."

        event_date_val = None
        if event_date_str:
            try:
                from datetime import datetime
                event_date_val = datetime.strptime(event_date_str, "%Y-%m-%d").date()
            except ValueError:
                event_date_val = None

        if not form_error and title and applicant_name and applicant_contact:
            zone_obj = None
            if zone_id and zone_id != "general":
                try:
                    zone_obj = Zone.objects.get(id=int(zone_id))
                except (Zone.DoesNotExist, ValueError):
                    pass

            submission = CommunitySubmission.objects.create(
                business_slug=business_slug,
                submission_type=submission_type,
                title=title,
                applicant_name=applicant_name,
                applicant_contact=applicant_contact,
                zone=zone_obj,
                category_text=category_text,
                address=address,
                whatsapp=whatsapp,
                instagram=instagram,
                website_url=website_url,
                source_name=source_name,
                source_url=source_url,
                event_date=event_date_val,
                description=description,
                schedule_or_date=schedule_or_date,
                price_info=price_info,
                tags_text=tags_text,
                status="pendiente",
            )
            apply_closure_threshold(submission)
            success = True

    prefill = {
        "tipo": request.GET.get("tipo", "").strip() if request.GET.get("tipo", "").strip() in valid_types else "comercio",
        "titulo": request.GET.get("titulo", "").strip()[:180],
        "direccion": request.GET.get("direccion", "").strip()[:200],
        "negocio": request.GET.get("negocio", "").strip()[:100],
    }

    context = {
        "zones": zones,
        "categories": categories,
        "success": success,
        "form_error": form_error,
        "prefill": prefill,
    }
    return render(request, "core/submit.html", context)


SCRAPER_UA_TOKENS = (
    "bot",
    "spider",
    "crawl",
    "slurp",
    "ahrefs",
    "semrush",
    "mj12",
    "dotbot",
    "bytespider",
    "gptbot",
    "claudebot",
    "python-requests",
    "python-urllib",
    "curl/",
    "wget/",
    "scrapy",
    "httpx",
    "go-http-client",
)


def contact_whatsapp_view(request):
    """
    Redirección protegida al WhatsApp oficial de Hurlingham.xyz sin exponer el número en el HTML
    público ni entregárselo a bots/scrapers.
    """
    ua = (request.META.get("HTTP_USER_AGENT") or "").lower()
    if any(tok in ua for tok in SCRAPER_UA_TOKENS):
        resp = HttpResponseForbidden("Acceso automatizado no permitido.")
        resp["X-Robots-Tag"] = "noindex, nofollow"
        return resp

    number = getattr(settings, "OFFICIAL_WHATSAPP_NUMBER", "")
    if not number:
        return redirect("core:submit")

    comercio = (request.GET.get("comercio") or "").strip()[:100]
    motivo = (request.GET.get("motivo") or "").strip().lower()
    if comercio:
        msg = f"Hola! Soy titular de {comercio} y quiero consultar por mi ficha / sitio web en Hurlingham.xyz"
    elif motivo == "sumar":
        msg = "Hola! Quiero consultar por mi comercio / sitio web en Hurlingham.xyz"
    else:
        msg = "Hola! Les escribo desde Hurlingham.xyz"

    resp = HttpResponseRedirect(f"https://wa.me/{number}?text={quote(msg)}")
    resp["X-Robots-Tag"] = "noindex, nofollow"
    return resp


def robots_txt_view(request):
    """robots.txt limpio apuntando al sitemap dinámico de Hurlingham.xyz."""
    from django.conf import settings

    canonical_origin = getattr(settings, "CANONICAL_ORIGIN", "https://hurlingham.xyz").rstrip("/")
    sitemap_url = f"{canonical_origin}/sitemap.xml"
    lines = [
        "User-agent: *",
        "Allow: /",
        "Disallow: /admin/",
        "Disallow: /ir/",
        "Disallow: /contacto/",
        f"Sitemap: {sitemap_url}",
    ]
    return HttpResponse("\n".join(lines) + "\n", content_type="text/plain; charset=utf-8")


def favicon_ico_view(request):
    """Sirve /favicon.ico en la raíz para navegadores y Google Search."""
    from pathlib import Path

    from django.conf import settings
    from django.http import FileResponse, Http404

    icon_path = Path(settings.BASE_DIR) / "static" / "img" / "favicon.ico"
    if not icon_path.exists():
        raise Http404("favicon.ico not found")
    resp = FileResponse(icon_path.open("rb"), content_type="image/x-icon")
    resp["Cache-Control"] = "public, max-age=86400"
    return resp
