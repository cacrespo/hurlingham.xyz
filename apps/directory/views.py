import json

from django.core.paginator import EmptyPage, PageNotAnInteger, Paginator
from django.db.models import F, Q
from django.http import Http404, HttpResponseRedirect, JsonResponse
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt

from apps.core.search_utils import (
    build_page_window,
    expand_search_terms,
    score_business_for_query,
    strip_accents,
)

from .models import Business, BusinessClickMetric, Category, Zone
from .pharmacy_duty import (
    COLFARMA_DUTY_URL,
    get_todays_duty_business_ids,
    get_todays_duty_pharmacies,
)


def directory_list(request):
    """List of all businesses with search and filters."""
    category_slug = request.GET.get("categoria")
    zone_slug = request.GET.get("zona")
    query = request.GET.get("q", "").strip()
    only_delivery = request.GET.get("delivery") == "1"

    businesses = Business.objects.filter(is_active=True).select_related("category", "zone").prefetch_related("tags")

    if category_slug:
        businesses = businesses.filter(category__slug=category_slug)
    if zone_slug:
        businesses = businesses.filter(Q(zone__slug=zone_slug) | Q(zone__locality=zone_slug))
    if only_delivery:
        businesses = businesses.filter(has_delivery=True)
    if query:
        norm_query, norm_words, expanded_roots = expand_search_terms(query)
        scored = []
        for b in businesses:
            sc = score_business_for_query(b, norm_query, norm_words, expanded_roots)
            if sc > 0:
                scored.append((sc, b))
        scored.sort(key=lambda pair: (-pair[0], strip_accents(pair[1].name)))
        businesses = [b for _, b in scored]

    paginator = Paginator(businesses, 24)
    page_num = request.GET.get("page", 1)
    try:
        page_obj = paginator.page(page_num)
    except PageNotAnInteger:
        page_obj = paginator.page(1)
    except EmptyPage:
        page_obj = paginator.page(paginator.num_pages)

    categories = Category.objects.all()
    zones = Zone.objects.all().order_by("id")

    duty_ids = get_todays_duty_business_ids()

    context = {
        "businesses": page_obj,
        "page_window": build_page_window(page_obj, window_size=5),
        "total_businesses": paginator.count,
        "categories": categories,
        "zones": zones,
        "selected_category": category_slug,
        "selected_zone": zone_slug,
        "query": query,
        "only_delivery": only_delivery,
        "duty_business_ids": duty_ids,
    }
    return render(request, "directory/list.html", context)


def business_detail(request, slug):
    """Detailed profile of a single business."""
    business = get_object_or_404(Business, slug=slug, is_active=True)
    related = Business.objects.filter(
        category=business.category, is_active=True
    ).exclude(id=business.id)[:4]
    duty_ids = get_todays_duty_business_ids()

    schema_obj = {
        "@context": "https://schema.org",
        "@type": "Pharmacy" if (business.category and business.category.slug == "salud") else "LocalBusiness",
        "name": business.name,
        "description": business.description or "",
        "url": request.build_absolute_uri(request.path),
        "address": {
            "@type": "PostalAddress",
            "streetAddress": business.address,
            "addressLocality": business.zone.name if business.zone else "Hurlingham",
            "addressRegion": "Buenos Aires",
            "addressCountry": "AR",
        },
    }
    if business.phone:
        schema_obj["telephone"] = business.phone
    if business.latitude and business.longitude:
        schema_obj["geo"] = {
            "@type": "GeoCoordinates",
            "latitude": float(business.latitude),
            "longitude": float(business.longitude),
        }
    same_as = []
    if business.subsite_url:
        same_as.append(business.subsite_url)
    if business.website_url:
        same_as.append(business.website_url)
    if business.instagram:
        same_as.append(f"https://www.instagram.com/{business.instagram}/")
    if same_as:
        schema_obj["sameAs"] = same_as

    context = {
        "business": business,
        "related": related,
        "is_on_duty_today": business.id in duty_ids,
        "json_ld": json.dumps(schema_obj, ensure_ascii=False),
    }
    return render(request, "directory/detail.html", context)


def directory_landing_view(request, category_slug, zone_slug=None):
    """Landing SEO por rubro (y opcionalmente localidad canónica), ej. /guia/rubro/salud/villa-tesei/."""
    category = get_object_or_404(Category, slug=category_slug)
    zones = Zone.objects.all().order_by("id")
    selected_zone = None
    qs = Business.objects.filter(is_active=True, category=category).select_related("category", "zone")

    if zone_slug:
        selected_zone = get_object_or_404(Zone, slug=zone_slug)
        qs = qs.filter(zone=selected_zone)

    businesses = list(qs)
    zone_title = selected_zone.name if selected_zone else "Partido de Hurlingham"
    duty_ids = get_todays_duty_business_ids()

    elements = [
        {
            "@type": "ListItem",
            "position": i,
            "url": request.build_absolute_uri(reverse("directory:detail", kwargs={"slug": b.slug})),
            "name": b.name,
        }
        for i, b in enumerate(businesses, start=1)
    ]
    json_ld = json.dumps(
        {
            "@context": "https://schema.org",
            "@type": "ItemList",
            "name": f"{category.name} en {zone_title}",
            "numberOfItems": len(elements),
            "itemListElement": elements,
        },
        ensure_ascii=False,
    )

    context = {
        "category": category,
        "zones": zones,
        "selected_zone": selected_zone,
        "zone_title": zone_title,
        "businesses": businesses,
        "duty_business_ids": duty_ids,
        "json_ld": json_ld,
    }
    return render(request, "directory/landing.html", context)


def pharmacy_duty_view(request):
    """Página SEO dedicada a las Farmacias de Turno hoy en Hurlingham, Villa Tesei y W. C. Morris."""
    zona_filter = request.GET.get("zona", "").strip().lower()
    zone_aliases = {"tesei": "villa-tesei", "william-morris": "morris"}
    zona_slug = zone_aliases.get(zona_filter, zona_filter)

    duty_date, all_duties = get_todays_duty_pharmacies(auto_refresh=True)
    if zona_slug:
        duties = [d for d in all_duties if d.display_zone and d.display_zone.slug == zona_slug]
    else:
        duties = all_duties

    total_pharmacies = Business.objects.filter(is_active=True, category__slug="salud").count()
    last_synced_at = max((d.synced_at for d in all_duties), default=None)

    # JSON-LD estructurado (ItemList + Pharmacy) para buscadores
    item_list_elements = []
    for idx, d in enumerate(duties, start=1):
        entry = {
            "@type": "Pharmacy",
            "name": d.display_name,
            "address": {
                "@type": "PostalAddress",
                "streetAddress": d.display_address,
                "addressLocality": d.display_zone.name if d.display_zone else "Hurlingham",
                "addressRegion": "Buenos Aires",
                "addressCountry": "AR",
            },
        }
        if d.display_phone:
            entry["telephone"] = d.display_phone
        if d.business:
            entry["url"] = request.build_absolute_uri(
                reverse("directory:detail", kwargs={"slug": d.business.slug})
            )
        item_list_elements.append({"@type": "ListItem", "position": idx, "item": entry})

    json_ld = json.dumps(
        {
            "@context": "https://schema.org",
            "@type": "ItemList",
            "name": f"Farmacias de turno en Hurlingham ({duty_date.strftime('%d/%m/%Y')})",
            "numberOfItems": len(item_list_elements),
            "itemListElement": item_list_elements,
        },
        ensure_ascii=False,
    )

    context = {
        "duty_date": duty_date,
        "duties": duties,
        "all_duties_count": len(all_duties),
        "selected_zone": zona_slug,
        "total_pharmacies": total_pharmacies,
        "last_synced_at": last_synced_at,
        "source_url": COLFARMA_DUTY_URL,
        "json_ld": json_ld,
    }
    return render(request, "directory/pharmacy_duty.html", context)


def business_geojson_api(request):
    """Returns geojson features of all businesses with coordinates for the map."""
    businesses = Business.objects.filter(
        is_active=True, latitude__isnull=False, longitude__isnull=False
    ).select_related("category", "zone")

    features = []
    for b in businesses:
        features.append({
            "type": "Feature",
            "geometry": {
                "type": "Point",
                "coordinates": [float(b.longitude), float(b.latitude)],
            },
            "properties": {
                "id": b.id,
                "name": b.name,
                "slug": b.slug,
                "category": b.category.name if b.category else "Comercio",
                "category_slug": b.category.slug if b.category else "general",
                "icon": b.category.icon if b.category else "store",
                "zone": b.zone.name if b.zone else "Hurlingham",
                "address": b.address,
                "whatsapp_url": b.whatsapp_url,
                "subsite_url": b.subsite_url,
                "has_delivery": b.has_delivery,
                "is_featured": b.is_featured,
                "hours": b.hours_text,
                "description": b.description,
            },
        })

    return JsonResponse({
        "type": "FeatureCollection",
        "features": features,
    })


_BOT_UA_TOKENS = (
    "googlebot",
    "bingbot",
    "yandexbot",
    "baiduspider",
    "duckduckbot",
    "slurp",
    "ahrefsbot",
    "semrushbot",
    "mj12bot",
    "dotbot",
    "bytespider",
    "gptbot",
    "petalbot",
    "facebookexternalhit",
    "twitterbot",
    "linkedinbot",
)


def _is_bot_request(request) -> bool:
    ua = (request.META.get("HTTP_USER_AGENT") or "").lower()
    return any(tok in ua for tok in _BOT_UA_TOKENS)


def _record_business_click(business: Business, channel: str, request) -> None:
    """Incrementa atómicamente el contador mensual agregado (sin IPs ni cookies)."""
    if _is_bot_request(request):
        return
    valid_channels = {c[0] for c in BusinessClickMetric.CHANNEL_CHOICES}
    if channel not in valid_channels:
        return
    month_start = timezone.localdate().replace(day=1)
    metric, _ = BusinessClickMetric.objects.get_or_create(
        business=business,
        channel=channel,
        month=month_start,
        defaults={"clicks": 0},
    )
    BusinessClickMetric.objects.filter(pk=metric.pk).update(clicks=F("clicks") + 1)


def _resolve_outbound_target(business: Business, channel: str) -> str | None:
    if channel == "whatsapp":
        return business.whatsapp_url
    if channel == "website":
        return business.subsite_url or business.website_url or None
    if channel == "instagram" and business.instagram:
        handle = business.instagram.lstrip("@").strip()
        return f"https://www.instagram.com/{handle}/"
    if channel == "phone":
        return business.phone_tel_url
    return None


def business_outbound_view(request, slug, channel):
    """Redirección segura (/ir/<slug>/<channel>/) que contabiliza clics salientes sin open-redirect."""
    business = get_object_or_404(Business, slug=slug, is_active=True)
    target = _resolve_outbound_target(business, channel)
    if not target:
        raise Http404("Canal de contacto no disponible para este comercio.")
    _record_business_click(business, channel, request)
    return HttpResponseRedirect(target)


@csrf_exempt
def business_click_ping_view(request, slug, channel):
    """Endpoint liviano para registrar clics en enlaces tel: vía sendBeacon/fetch."""
    if request.method not in ("POST", "GET"):
        return JsonResponse({"status": "method_not_allowed"}, status=405)
    business = get_object_or_404(Business, slug=slug, is_active=True)
    valid_channels = {c[0] for c in BusinessClickMetric.CHANNEL_CHOICES}
    if channel not in valid_channels:
        return JsonResponse({"status": "invalid_channel"}, status=400)
    _record_business_click(business, channel, request)
    return JsonResponse({"status": "ok"})
