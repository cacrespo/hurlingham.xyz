import json

from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.urls import reverse

from .models import Business, Category, Zone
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

    businesses = Business.objects.filter(is_active=True).select_related("category", "zone")

    if category_slug:
        businesses = businesses.filter(category__slug=category_slug)
    if zone_slug:
        businesses = businesses.filter(Q(zone__slug=zone_slug) | Q(zone__locality=zone_slug))
    if only_delivery:
        businesses = businesses.filter(has_delivery=True)
    if query:
        businesses = businesses.filter(
            Q(name__icontains=query)
            | Q(description__icontains=query)
            | Q(address__icontains=query)
        )

    categories = Category.objects.all()
    zones = Zone.objects.all().order_by("id")

    duty_ids = get_todays_duty_business_ids()

    context = {
        "businesses": businesses,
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
