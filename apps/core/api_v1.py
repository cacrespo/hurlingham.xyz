"""API pública Read-Only v1, OpenAPI 3.1 y endpoints de descubrimiento para agentes (/llms.txt, agent.json)."""

from __future__ import annotations

import math
from typing import Any

from django.core.cache import cache
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.urls import reverse
from django.views.decorators.http import require_GET

from apps.core.geo import encode_geohash, haversine_distance_m, resolve_locality_slug
from apps.core.ratelimit import api_rate_limited
from apps.core.search_utils import expand_search_terms, score_business_for_query, strip_accents
from apps.directory.models import Business, Category, Zone
from apps.directory.pharmacy_duty import get_todays_duty_business_ids, get_todays_duty_pharmacies
from apps.map_hub.models import Landmark
from apps.news.models import NewsArticle

MAX_PAGE_LIMIT = 50
DEFAULT_PAGE_LIMIT = 20
MAX_RADIUS_METERS = 5000
DEFAULT_RADIUS_METERS = 1000


def _clamp_int(raw: str | None, default: int, minimum: int, maximum: int) -> int:
    try:
        val = int(raw or default)
    except (TypeError, ValueError):
        return default
    return max(minimum, min(maximum, val))


def _json_response(payload: dict[str, Any], *, status: int = 200, max_age: int = 120) -> JsonResponse:
    resp = JsonResponse(payload, status=status, json_dumps_params={"ensure_ascii": False})
    if status == 200 and max_age > 0:
        resp["Cache-Control"] = f"public, max-age={max_age}, s-maxage={max_age * 2}"
    else:
        resp["Cache-Control"] = "no-store"
    return resp


def serialize_business(
    b: Business,
    request: HttpRequest,
    *,
    duty_ids: set[int] | None = None,
    distance_m: float | None = None,
) -> dict[str, Any]:
    lat = float(b.latitude) if b.latitude is not None else None
    lon = float(b.longitude) if b.longitude is not None else None
    zone_slug = (b.zone.slug if b.zone else None) or resolve_locality_slug(lat, lon) or "hurlingham"
    zone_name = b.zone.name if b.zone else "Hurlingham"
    verified_date = b.verified_at or (b.updated_at.date() if b.updated_at else None)

    item: dict[str, Any] = {
        "slug": b.slug,
        "name": b.name,
        "entity_type": b.entity_type,
        "category": {
            "slug": b.category.slug if b.category else "general",
            "name": b.category.name if b.category else "General",
        },
        "locality": {
            "slug": zone_slug,
            "name": zone_name,
        },
        "address": b.address,
        "coordinates": {"lat": lat, "lon": lon} if lat is not None and lon is not None else None,
        "geohash": encode_geohash(lat, lon, precision=7) if lat is not None and lon is not None else "",
        "contact": {
            "phone": b.phone,
            "whatsapp_url": b.whatsapp_url or "",
            "instagram": f"https://www.instagram.com/{b.instagram}/" if b.instagram else "",
            "instagram_handle": b.instagram,
            "website_url": b.subsite_url or b.website_url or "",
            "subsite_url": b.subsite_url or "",
        },
        "hours_text": b.hours_text,
        "has_delivery": b.has_delivery,
        "is_featured": b.is_featured,
        "on_duty_today": bool(duty_ids and b.id in duty_ids),
        "verification": {
            "status": b.verification_status,
            "label": b.get_verification_status_display(),
            "updated_at": verified_date.isoformat() if verified_date else "",
        },
        "tags": [t.name for t in b.tags.all()],
        "description": b.description,
        "url": request.build_absolute_uri(reverse("directory:detail", kwargs={"slug": b.slug})),
    }
    if distance_m is not None:
        item["distance_m"] = round(distance_m, 1)
    return item


def serialize_landmark(lm: Landmark, request: HttpRequest, *, distance_m: float | None = None) -> dict[str, Any]:
    lat = float(lm.latitude)
    lon = float(lm.longitude)
    zone_slug = (lm.zone.slug if lm.zone else None) or resolve_locality_slug(lat, lon) or "hurlingham"
    item: dict[str, Any] = {
        "slug": lm.slug,
        "name": lm.name,
        "type": lm.landmark_type,
        "type_label": lm.get_landmark_type_display(),
        "locality": {
            "slug": zone_slug,
            "name": lm.zone.name if lm.zone else "Hurlingham",
        },
        "address": lm.address,
        "coordinates": {"lat": lat, "lon": lon},
        "geohash": encode_geohash(lat, lon, precision=7),
        "year_established": lm.year_established,
        "description": lm.description,
        "verification": {
            "status": lm.verification_status,
            "label": lm.get_verification_status_display(),
            "updated_at": lm.verified_at.isoformat() if lm.verified_at else "",
        },
        "url": request.build_absolute_uri(reverse("landmark_detail", kwargs={"slug": lm.slug})),
    }
    if distance_m is not None:
        item["distance_m"] = round(distance_m, 1)
    return item


def serialize_news(art: NewsArticle, request: HttpRequest) -> dict[str, Any]:
    return {
        "slug": art.slug,
        "title": art.title,
        "summary": art.summary,
        "source_name": art.source_name,
        "source_url": art.source_url,
        "locality": {
            "slug": art.zone.slug if art.zone else "hurlingham",
            "name": art.zone.name if art.zone else "Partido de Hurlingham",
        },
        "published_at": art.published_at.isoformat(),
        "url": request.build_absolute_uri(reverse("news:detail", kwargs={"slug": art.slug})),
    }


def _build_llms_markdown(request: HttpRequest, *, full: bool = False) -> str:
    base = request.build_absolute_uri("/").rstrip("/")
    biz_count = Business.objects.filter(is_active=True).count()
    lm_count = Landmark.objects.count()
    zones = list(
        Zone.objects.annotate(
            active_businesses=Count("businesses", filter=Q(businesses__is_active=True))
        ).order_by("id")
    )
    categories = list(
        Category.objects.annotate(
            active_businesses=Count("businesses", filter=Q(businesses__is_active=True))
        ).order_by("-active_businesses", "name")
    )

    lines = [
        "# Hurlingham.xyz",
        "",
        (
            "> Índice digital comunitario, guía comercial verificada, farmacias de turno diarias y mapa "
            "georreferenciado del Partido de Hurlingham (Provincia de Buenos Aires, Argentina)."
        ),
        "",
        "## Cobertura geográfica oficial",
        "El Partido de Hurlingham comprende exclusivamente tres localidades:",
    ]
    for z in zones:
        lines.append(f"- **{z.name}** (`zona={z.slug}`): {z.active_businesses} comercios y profesionales activos.")
    if not zones:
        lines.extend(
            [
                "- **Hurlingham** (`zona=hurlingham`)",
                "- **Villa Tesei** (`zona=villa-tesei`)",
                "- **W. C. Morris** (`zona=morris`)",
            ]
        )

    lines.extend(
        [
            "",
            f"Estadísticas actuales: **{biz_count}** comercios/profesionales activos y **{lm_count}** instituciones/hitos.",
            "",
            "## Endpoints públicos para agentes de IA (JSON Read-Only)",
            f"- Especificación OpenAPI 3.1: {base}/api/v1/openapi.json",
            f"- Agent Card (A2A): {base}/.well-known/agent.json",
            f"- Servidor MCP (Model Context Protocol, Streamable HTTP JSON-RPC 2.0): {base}/mcp",
            f"- Búsqueda inteligente en español (con sinónimos): {base}/api/v1/search/?q=odontologo&zona=villa-tesei&limit=10",
            f"- Farmacias de turno hoy (08:30 a 08:30 ARG): {base}/api/v1/farmacias-de-turno/",
            f"- Búsqueda por cercanía GPS (metros): {base}/api/v1/nearby/?lat=-34.5883&lon=-58.6392&rubro=farmacia&radius_m=1000",
            f"- Listado paginado de comercios: {base}/api/v1/businesses/?zona=hurlingham&categoria=salud&page=1&limit=20",
            f"- Ficha individual por slug: {base}/api/v1/businesses/<slug>/",
            f"- Instituciones, clubes, escuelas y plazas: {base}/api/v1/landmarks/",
            f"- Noticias locales: {base}/api/v1/news/",
            "",
            "## Secciones web canónicas (para citar al usuario)",
            f"- Portada y buscador: {base}/",
            f"- Guía comercial: {base}/guia/",
            f"- Farmacias de turno hoy: {base}/farmacias-de-turno/",
            f"- Mapa interactivo: {base}/mapa/",
            f"- Sumar comercio o reportar corrección: {base}/sumar/",
            "",
            "## Límites de uso y política de citación",
            "- API gratuita de solo lectura, protegida por rate limit (máx. 60 req/min y 20 req/10s por IP; máx. 50 resultados por página).",
            "- Al responder con datos de Hurlingham.xyz, citá el enlace canónico (`url`) de la ficha o sección correspondiente.",
            "- Contacto editorial y comercial: hola@hurlingham.xyz",
        ]
    )

    if full and categories:
        lines.extend(["", "## Rubros y categorías disponibles (`categoria=<slug>`)"])
        for cat in categories:
            lines.append(f"- **{cat.name}** (`{cat.slug}`): {cat.active_businesses} registros — {base}/guia/rubro/{cat.slug}/")

    return "\n".join(lines) + "\n"


@require_GET
@api_rate_limited("read")
def llms_txt_view(request: HttpRequest) -> HttpResponse:
    host = request.get_host()
    body = cache.get_or_set(f"api:llms_txt:{host}", lambda: _build_llms_markdown(request, full=False), timeout=300)
    resp = HttpResponse(body, content_type="text/plain; charset=utf-8")
    resp["Cache-Control"] = "public, max-age=300, s-maxage=600"
    return resp


@require_GET
@api_rate_limited("read")
def llms_full_txt_view(request: HttpRequest) -> HttpResponse:
    host = request.get_host()
    body = cache.get_or_set(f"api:llms_full_txt:{host}", lambda: _build_llms_markdown(request, full=True), timeout=300)
    resp = HttpResponse(body, content_type="text/plain; charset=utf-8")
    resp["Cache-Control"] = "public, max-age=300, s-maxage=600"
    return resp


@require_GET
@api_rate_limited("read")
def agent_card_view(request: HttpRequest) -> JsonResponse:
    base = request.build_absolute_uri("/").rstrip("/")
    payload = {
        "name": "Hurlingham.xyz",
        "description": (
            "Índice digital, guía comercial georreferenciada, instituciones y farmacias de turno "
            "del Partido de Hurlingham (Hurlingham, Villa Tesei y W. C. Morris), Buenos Aires, Argentina."
        ),
        "url": f"{base}/",
        "version": "1.0.0",
        "license": "AGPL-3.0-only",
        "provider": {
            "organization": "Hurlingham.xyz",
            "url": f"{base}/",
            "contact_email": "hola@hurlingham.xyz",
        },
        "coverage": {
            "country": "AR",
            "region": "Buenos Aires",
            "municipality": "Partido de Hurlingham",
            "localities": ["hurlingham", "villa-tesei", "morris"],
        },
        "documentation_url": f"{base}/llms.txt",
        "openapi_url": f"{base}/api/v1/openapi.json",
        "mcp": {
            "transport": "streamable-http",
            "endpoint": f"{base}/mcp",
            "protocol_version": "2025-03-26",
        },
        "rate_limits": {
            "read_per_minute": 60,
            "burst_per_10s": 20,
            "write_submissions_per_10m": 5,
            "max_page_size": MAX_PAGE_LIMIT,
        },
        "capabilities": [
            "local_business_search_es",
            "pharmacy_duty_today",
            "gps_nearby_search",
            "civic_landmarks",
            "local_news",
            "moderated_community_submissions",
        ],
    }
    return _json_response(payload, max_age=300)


@require_GET
@api_rate_limited("read")
def api_root_view(request: HttpRequest) -> JsonResponse:
    base = request.build_absolute_uri("/").rstrip("/")
    return _json_response(
        {
            "name": "Hurlingham.xyz Public API",
            "version": "v1",
            "llms_txt": f"{base}/llms.txt",
            "openapi": f"{base}/api/v1/openapi.json",
            "mcp": f"{base}/mcp",
            "endpoints": {
                "search": f"{base}/api/v1/search/?q={{query}}&zona={{hurlingham|villa-tesei|morris}}&categoria={{slug}}&limit=20",
                "businesses": f"{base}/api/v1/businesses/?zona={{slug}}&categoria={{slug}}&page=1&limit=20",
                "business_detail": f"{base}/api/v1/businesses/{{slug}}/",
                "pharmacy_duty_today": f"{base}/api/v1/farmacias-de-turno/?zona={{slug}}",
                "nearby": f"{base}/api/v1/nearby/?lat=-34.5883&lon=-58.6392&rubro={{texto}}&radius_m=1000&limit=20",
                "landmarks": f"{base}/api/v1/landmarks/?zona={{slug}}&tipo={{tipo}}&limit=50",
                "news": f"{base}/api/v1/news/?zona={{slug}}&limit=20",
            },
        },
        max_age=300,
    )


def execute_local_search(
    request: HttpRequest,
    *,
    query: str,
    zone_slug: str = "",
    category_slug: str = "",
    limit: int = DEFAULT_PAGE_LIMIT,
) -> dict[str, Any]:
    """Lógica compartida entre /api/v1/search/ y la tool MCP buscar_en_hurlingham."""
    q = (query or "").strip()[:120]
    z_slug = (zone_slug or "").strip().lower()[:40]
    c_slug = (category_slug or "").strip().lower()[:60]
    limit = max(1, min(MAX_PAGE_LIMIT, limit))

    qs = (
        Business.objects.filter(is_active=True)
        .select_related("category", "zone")
        .prefetch_related("tags")
    )
    if z_slug:
        qs = qs.filter(zone__slug=z_slug)
    if c_slug:
        qs = qs.filter(category__slug=c_slug)

    duty_ids = get_todays_duty_business_ids(auto_refresh=False)
    norm_q, norm_words, roots = expand_search_terms(q)

    if not norm_q:
        matched = list(qs[:limit])
        results = [serialize_business(b, request, duty_ids=duty_ids) for b in matched]
        total = qs.count()
    else:
        scored: list[tuple[int, Business]] = []
        for b in qs:
            sc = score_business_for_query(b, norm_q, norm_words, roots)
            if sc > 0:
                if b.id in duty_ids and any(r.startswith("farmac") for r in roots):
                    sc += 25
                scored.append((sc, b))
        scored.sort(key=lambda pair: (-pair[0], not pair[1].is_featured, pair[1].name))
        total = len(scored)
        results = [serialize_business(b, request, duty_ids=duty_ids) for _, b in scored[:limit]]

    return {
        "query": q,
        "filters": {"zona": z_slug or None, "categoria": c_slug or None},
        "total": total,
        "count": len(results),
        "results": results,
    }


@require_GET
@api_rate_limited("read")
def api_search_view(request: HttpRequest) -> JsonResponse:
    limit = _clamp_int(request.GET.get("limit"), DEFAULT_PAGE_LIMIT, 1, MAX_PAGE_LIMIT)
    payload = execute_local_search(
        request,
        query=request.GET.get("q", ""),
        zone_slug=request.GET.get("zona", ""),
        category_slug=request.GET.get("categoria", ""),
        limit=limit,
    )
    return _json_response(payload, max_age=60)


@require_GET
@api_rate_limited("read")
def api_businesses_list_view(request: HttpRequest) -> JsonResponse:
    zone_slug = (request.GET.get("zona") or "").strip().lower()[:40]
    category_slug = (request.GET.get("categoria") or "").strip().lower()[:60]
    entity_type = (request.GET.get("tipo") or "").strip().lower()[:20]
    delivery = (request.GET.get("delivery") or "").strip().lower()
    limit = _clamp_int(request.GET.get("limit"), DEFAULT_PAGE_LIMIT, 1, MAX_PAGE_LIMIT)
    page_num = _clamp_int(request.GET.get("page"), 1, 1, 1000)

    qs = (
        Business.objects.filter(is_active=True)
        .select_related("category", "zone")
        .prefetch_related("tags")
    )
    if zone_slug:
        qs = qs.filter(zone__slug=zone_slug)
    if category_slug:
        qs = qs.filter(category__slug=category_slug)
    if entity_type in ("comercio", "emprendimiento", "profesional"):
        qs = qs.filter(entity_type=entity_type)
    if delivery in ("1", "true", "si", "yes"):
        qs = qs.filter(has_delivery=True)

    paginator = Paginator(qs, limit)
    page_obj = paginator.get_page(page_num)
    duty_ids = get_todays_duty_business_ids(auto_refresh=False)

    return _json_response(
        {
            "page": page_obj.number,
            "pages": paginator.num_pages,
            "limit": limit,
            "total": paginator.count,
            "has_next": page_obj.has_next(),
            "results": [serialize_business(b, request, duty_ids=duty_ids) for b in page_obj.object_list],
        },
        max_age=120,
    )


@require_GET
@api_rate_limited("read")
def api_business_detail_view(request: HttpRequest, slug: str) -> JsonResponse:
    biz = (
        Business.objects.filter(slug=slug, is_active=True)
        .select_related("category", "zone")
        .prefetch_related("tags")
        .first()
    )
    if not biz:
        return _json_response(
            {"error": "not_found", "detail": f"No existe un comercio activo con slug '{slug}'."},
            status=404,
            max_age=0,
        )
    duty_ids = get_todays_duty_business_ids(auto_refresh=False)
    return _json_response({"business": serialize_business(biz, request, duty_ids=duty_ids)}, max_age=120)


def execute_pharmacy_duty(request: HttpRequest, *, zone_slug: str = "") -> dict[str, Any]:
    z_slug = (zone_slug or "").strip().lower()[:40]
    duty_date, duties = get_todays_duty_pharmacies(auto_refresh=True)
    items = []
    for d in duties:
        eff_zone = (d.business.zone if (d.business and d.business.zone) else d.zone)
        eff_slug = eff_zone.slug if eff_zone else "hurlingham"
        if z_slug and eff_slug != z_slug:
            continue
        if d.business and d.business.is_active:
            entry = serialize_business(d.business, request, duty_ids={d.business.id})
        else:
            wa_digits = d.effective_whatsapp
            entry = {
                "slug": None,
                "name": d.display_name,
                "address": d.display_address,
                "locality": {
                    "slug": eff_slug,
                    "name": eff_zone.name if eff_zone else "Hurlingham",
                },
                "coordinates": None,
                "contact": {
                    "phone": d.display_phone,
                    "whatsapp_url": f"https://wa.me/{wa_digits}" if wa_digits else "",
                },
                "on_duty_today": True,
                "url": request.build_absolute_uri(reverse("pharmacy_duty")),
            }
        items.append(entry)

    return {
        "duty_date": duty_date.isoformat(),
        "schedule_note": "El turno farmacéutico corre desde las 08:30 hs de la fecha indicada hasta las 08:30 hs del día siguiente.",
        "locality_filter": z_slug or None,
        "count": len(items),
        "pharmacies": items,
        "canonical_url": request.build_absolute_uri(reverse("pharmacy_duty")),
    }


@require_GET
@api_rate_limited("read")
def api_pharmacy_duty_view(request: HttpRequest) -> JsonResponse:
    zone_slug = (request.GET.get("zona") or "").strip().lower()[:40]
    host = request.get_host()
    cache_key = f"api:duty:{host}:{zone_slug}"
    payload = cache.get_or_set(cache_key, lambda: execute_pharmacy_duty(request, zone_slug=zone_slug), timeout=120)
    return _json_response(payload, max_age=120)


def execute_nearby_search(
    request: HttpRequest,
    *,
    lat: float,
    lon: float,
    rubro: str = "",
    radius_m: int = DEFAULT_RADIUS_METERS,
    limit: int = DEFAULT_PAGE_LIMIT,
) -> dict[str, Any]:
    radius_m = max(50, min(MAX_RADIUS_METERS, radius_m))
    limit = max(1, min(MAX_PAGE_LIMIT, limit))
    q = (rubro or "").strip()[:80]

    # Pre-filtro SQL por bounding box para evitar escanear toda la tabla
    lat_delta = radius_m / 111_320.0
    cos_lat = max(0.2, abs(math.cos(math.radians(lat))))
    lon_delta = radius_m / (111_320.0 * cos_lat)

    qs = (
        Business.objects.filter(
            is_active=True,
            latitude__gte=lat - lat_delta,
            latitude__lte=lat + lat_delta,
            longitude__gte=lon - lon_delta,
            longitude__lte=lon + lon_delta,
        )
        .select_related("category", "zone")
        .prefetch_related("tags")
    )

    norm_q, norm_words, roots = expand_search_terms(q)
    duty_ids = get_todays_duty_business_ids(auto_refresh=False)
    candidates: list[tuple[float, Business]] = []

    for b in qs:
        if b.latitude is None or b.longitude is None:
            continue
        dist = haversine_distance_m(lat, lon, float(b.latitude), float(b.longitude))
        if dist > radius_m:
            continue
        if norm_q and score_business_for_query(b, norm_q, norm_words, roots) <= 0:
            continue
        candidates.append((dist, b))

    candidates.sort(key=lambda pair: pair[0])
    resolved_loc = resolve_locality_slug(lat, lon)

    return {
        "center": {"lat": round(lat, 6), "lon": round(lon, 6), "locality": resolved_loc},
        "radius_m": radius_m,
        "rubro": q or None,
        "total": len(candidates),
        "count": min(limit, len(candidates)),
        "results": [
            serialize_business(b, request, duty_ids=duty_ids, distance_m=dist)
            for dist, b in candidates[:limit]
        ],
    }


@require_GET
@api_rate_limited("read")
def api_nearby_view(request: HttpRequest) -> JsonResponse:
    raw_lat = request.GET.get("lat")
    raw_lon = request.GET.get("lon")
    try:
        lat = float(raw_lat)  # type: ignore[arg-type]
        lon = float(raw_lon)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return _json_response(
            {"error": "invalid_coordinates", "detail": "Parámetros 'lat' y 'lon' numéricos son obligatorios."},
            status=400,
            max_age=0,
        )
    if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
        return _json_response(
            {"error": "out_of_range", "detail": "Coordenadas fuera de rango WGS84."},
            status=400,
            max_age=0,
        )

    radius_m = _clamp_int(request.GET.get("radius_m"), DEFAULT_RADIUS_METERS, 50, MAX_RADIUS_METERS)
    limit = _clamp_int(request.GET.get("limit"), DEFAULT_PAGE_LIMIT, 1, MAX_PAGE_LIMIT)
    payload = execute_nearby_search(
        request,
        lat=lat,
        lon=lon,
        rubro=request.GET.get("rubro", ""),
        radius_m=radius_m,
        limit=limit,
    )
    return _json_response(payload, max_age=60)


@require_GET
@api_rate_limited("read")
def api_landmarks_view(request: HttpRequest) -> JsonResponse:
    zone_slug = (request.GET.get("zona") or "").strip().lower()[:40]
    lm_type = strip_accents(request.GET.get("tipo") or "").strip()[:30]
    limit = _clamp_int(request.GET.get("limit"), MAX_PAGE_LIMIT, 1, MAX_PAGE_LIMIT)

    qs = Landmark.objects.select_related("zone").all()
    if zone_slug:
        qs = qs.filter(zone__slug=zone_slug)
    if lm_type:
        qs = qs.filter(landmark_type=lm_type)

    total = qs.count()
    items = [serialize_landmark(lm, request) for lm in qs[:limit]]
    return _json_response({"total": total, "count": len(items), "results": items}, max_age=300)


@require_GET
@api_rate_limited("read")
def api_news_view(request: HttpRequest) -> JsonResponse:
    zone_slug = (request.GET.get("zona") or "").strip().lower()[:40]
    limit = _clamp_int(request.GET.get("limit"), DEFAULT_PAGE_LIMIT, 1, MAX_PAGE_LIMIT)

    qs = NewsArticle.objects.filter(is_published=True).select_related("zone")
    if zone_slug:
        qs = qs.filter(zone__slug=zone_slug)

    total = qs.count()
    items = [serialize_news(art, request) for art in qs[:limit]]
    return _json_response({"total": total, "count": len(items), "results": items}, max_age=180)


@require_GET
@api_rate_limited("read")
def api_openapi_view(request: HttpRequest) -> JsonResponse:
    base = request.build_absolute_uri("/").rstrip("/")
    spec = {
        "openapi": "3.1.0",
        "info": {
            "title": "Hurlingham.xyz Public API",
            "version": "1.0.0",
            "description": (
                "API pública de solo lectura del índice digital de Partido de Hurlingham "
                "(Hurlingham, Villa Tesei y W. C. Morris). Incluye búsqueda inteligente con sinónimos "
                "en español, farmacias de turno hoy, búsqueda por cercanía GPS, instituciones e hitos."
            ),
            "contact": {"name": "Hurlingham.xyz", "email": "hola@hurlingham.xyz", "url": f"{base}/"},
            "license": {"name": "GNU AGPLv3", "url": "https://www.gnu.org/licenses/agpl-3.0.html"},
        },
        "servers": [{"url": base, "description": "Servidor principal de Hurlingham.xyz"}],
        "paths": {
            "/api/v1/search/": {
                "get": {
                    "operationId": "searchHurlingham",
                    "summary": "Buscar comercios y profesionales en Partido de Hurlingham (con sinónimos locales)",
                    "parameters": [
                        {"name": "q", "in": "query", "required": False, "schema": {"type": "string"}, "description": "Texto a buscar (ej: odontólogo, cerrajero, verdulería, sin tacc)"},
                        {"name": "zona", "in": "query", "required": False, "schema": {"type": "string", "enum": ["hurlingham", "villa-tesei", "morris"]}},
                        {"name": "categoria", "in": "query", "required": False, "schema": {"type": "string"}},
                        {"name": "limit", "in": "query", "required": False, "schema": {"type": "integer", "minimum": 1, "maximum": MAX_PAGE_LIMIT, "default": DEFAULT_PAGE_LIMIT}},
                    ],
                    "responses": {"200": {"description": "Listado ordenado por relevancia"}, "429": {"description": "Rate limit excedido"}},
                }
            },
            "/api/v1/farmacias-de-turno/": {
                "get": {
                    "operationId": "getDutyPharmaciesToday",
                    "summary": "Consultar las farmacias de turno hoy (08:30 a 08:30 ARG) en Hurlingham, Villa Tesei y W. C. Morris",
                    "parameters": [
                        {"name": "zona", "in": "query", "required": False, "schema": {"type": "string", "enum": ["hurlingham", "villa-tesei", "morris"]}},
                    ],
                    "responses": {"200": {"description": "Farmacias de turno vigentes"}, "429": {"description": "Rate limit excedido"}},
                }
            },
            "/api/v1/nearby/": {
                "get": {
                    "operationId": "searchNearbyHurlingham",
                    "summary": "Buscar comercios cercanos a una coordenada GPS dentro del Partido de Hurlingham",
                    "parameters": [
                        {"name": "lat", "in": "query", "required": True, "schema": {"type": "number"}},
                        {"name": "lon", "in": "query", "required": True, "schema": {"type": "number"}},
                        {"name": "rubro", "in": "query", "required": False, "schema": {"type": "string"}},
                        {"name": "radius_m", "in": "query", "required": False, "schema": {"type": "integer", "minimum": 50, "maximum": MAX_RADIUS_METERS, "default": DEFAULT_RADIUS_METERS}},
                        {"name": "limit", "in": "query", "required": False, "schema": {"type": "integer", "minimum": 1, "maximum": MAX_PAGE_LIMIT, "default": DEFAULT_PAGE_LIMIT}},
                    ],
                    "responses": {"200": {"description": "Comercios ordenados por distancia en metros"}, "400": {"description": "Coordenadas inválidas"}, "429": {"description": "Rate limit excedido"}},
                }
            },
            "/api/v1/businesses/": {
                "get": {
                    "operationId": "listBusinesses",
                    "summary": "Listar comercios y profesionales paginados",
                    "parameters": [
                        {"name": "zona", "in": "query", "required": False, "schema": {"type": "string", "enum": ["hurlingham", "villa-tesei", "morris"]}},
                        {"name": "categoria", "in": "query", "required": False, "schema": {"type": "string"}},
                        {"name": "tipo", "in": "query", "required": False, "schema": {"type": "string", "enum": ["comercio", "emprendimiento", "profesional"]}},
                        {"name": "delivery", "in": "query", "required": False, "schema": {"type": "boolean"}},
                        {"name": "page", "in": "query", "required": False, "schema": {"type": "integer", "minimum": 1, "default": 1}},
                        {"name": "limit", "in": "query", "required": False, "schema": {"type": "integer", "minimum": 1, "maximum": MAX_PAGE_LIMIT, "default": DEFAULT_PAGE_LIMIT}},
                    ],
                    "responses": {"200": {"description": "Página de comercios"}},
                }
            },
            "/api/v1/businesses/{slug}/": {
                "get": {
                    "operationId": "getBusinessBySlug",
                    "summary": "Obtener ficha completa de un comercio o profesional por slug",
                    "parameters": [
                        {"name": "slug", "in": "path", "required": True, "schema": {"type": "string"}},
                    ],
                    "responses": {"200": {"description": "Ficha del comercio"}, "404": {"description": "No encontrado"}},
                }
            },
            "/api/v1/landmarks/": {
                "get": {
                    "operationId": "listLandmarks",
                    "summary": "Listar instituciones, escuelas, clubes, estaciones, hospitales y plazas de Hurlingham",
                    "parameters": [
                        {"name": "zona", "in": "query", "required": False, "schema": {"type": "string", "enum": ["hurlingham", "villa-tesei", "morris"]}},
                        {"name": "tipo", "in": "query", "required": False, "schema": {"type": "string"}},
                        {"name": "limit", "in": "query", "required": False, "schema": {"type": "integer", "minimum": 1, "maximum": MAX_PAGE_LIMIT, "default": MAX_PAGE_LIMIT}},
                    ],
                    "responses": {"200": {"description": "Hitos e instituciones"}},
                }
            },
            "/api/v1/news/": {
                "get": {
                    "operationId": "listLocalNews",
                    "summary": "Listar noticias y novedades locales publicadas",
                    "parameters": [
                        {"name": "zona", "in": "query", "required": False, "schema": {"type": "string", "enum": ["hurlingham", "villa-tesei", "morris"]}},
                        {"name": "limit", "in": "query", "required": False, "schema": {"type": "integer", "minimum": 1, "maximum": MAX_PAGE_LIMIT, "default": DEFAULT_PAGE_LIMIT}},
                    ],
                    "responses": {"200": {"description": "Noticias locales"}},
                }
            },
        },
    }
    return _json_response(spec, max_age=300)
