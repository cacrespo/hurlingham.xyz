from django.http import JsonResponse
from django.shortcuts import render
from django.urls import reverse
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_POST

from apps.core.geo import resolve_locality_slug
from apps.directory.models import Business, Zone

from .models import Landmark


@ensure_csrf_cookie
def map_view(request):
    """Full-page interactive stylized map of Hurlingham."""
    landmarks = Landmark.objects.all()
    zones = Zone.objects.all()

    context = {
        "landmarks": landmarks,
        "zones": zones,
    }
    return render(request, "map_hub/map_view.html", context)


def map_data_api(request):
    """JSON API returning curated layers (landmarks and businesses) for the map."""
    # 1. Landmarks
    landmarks = Landmark.objects.all().select_related("zone")
    landmarks_data = [
        {
            "id": lm.id,
            "slug": lm.slug,
            "name": lm.name,
            "type": lm.landmark_type,
            "type_display": lm.get_landmark_type_display(),
            "zone": lm.zone.name if lm.zone else "Hurlingham",
            "zone_slug": (lm.zone.slug if lm.zone else None) or resolve_locality_slug(lm.latitude, lm.longitude) or "hurlingham",
            "lat": float(lm.latitude),
            "lng": float(lm.longitude),
            "address": lm.address,
            "description": lm.description,
            "year": lm.year_established,
            "icon": lm.icon_name,
        }
        for lm in landmarks
    ]

    # 2. Businesses
    businesses = Business.objects.filter(
        is_active=True, latitude__isnull=False, longitude__isnull=False
    ).select_related("category", "zone")
    businesses_data = [
        {
            "id": b.id,
            "name": b.name,
            "category": b.category.name if b.category else "Comercio",
            "category_slug": b.category.slug if b.category else "general",
            "icon": b.category.icon if b.category else "store",
            "zone": b.zone.name if b.zone else "Hurlingham",
            "zone_slug": (b.zone.slug if b.zone else None) or resolve_locality_slug(b.latitude, b.longitude) or "hurlingham",
            "address": b.address,
            "phone": b.phone,
            "instagram": b.instagram,
            "website_url": b.website_url,
            "whatsapp_url": b.whatsapp_url,
            "subsite_url": b.subsite_url,
            "detail_url": reverse("directory:detail", kwargs={"slug": b.slug}),
            "has_delivery": b.has_delivery,
            "is_featured": b.is_featured,
            "hours": b.hours_text,
            "description": b.description,
            "lat": float(b.latitude),
            "lng": float(b.longitude),
        }
        for b in businesses
    ]

    return JsonResponse({
        "status": "success",
        "landmarks": landmarks_data,
        "messages": [],
        "businesses": businesses_data,
    })


@require_POST
def post_message_api(request):
    """Server-side map messages are disabled; planned for P2P/Handshake layer."""
    return JsonResponse(
        {
            "status": "disabled",
            "message": "Los mensajes vecinales en el mapa están deshabilitados por el momento.",
        },
        status=403,
    )
