from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render

from .models import Business, Category, Zone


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

    context = {
        "businesses": businesses,
        "categories": categories,
        "zones": zones,
        "selected_category": category_slug,
        "selected_zone": zone_slug,
        "query": query,
        "only_delivery": only_delivery,
    }
    return render(request, "directory/list.html", context)


def business_detail(request, slug):
    """Detailed profile of a single business."""
    business = get_object_or_404(Business, slug=slug, is_active=True)
    related = Business.objects.filter(
        category=business.category, is_active=True
    ).exclude(id=business.id)[:4]

    context = {
        "business": business,
        "related": related,
    }
    return render(request, "directory/detail.html", context)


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
