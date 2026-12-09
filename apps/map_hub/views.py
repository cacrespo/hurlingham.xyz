import json

from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_POST

from apps.core.geo import resolve_locality_slug
from apps.directory.models import Business, Zone
from apps.directory.pharmacy_duty import get_todays_duty_business_ids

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
            "detail_url": reverse("landmark_detail", kwargs={"slug": lm.slug}),
            "verification_status": lm.verification_status,
            "verification_label": lm.get_verification_status_display(),
            "verified_at": lm.verified_at.strftime("%d/%m/%Y") if lm.verified_at else "",
        }
        for lm in landmarks
    ]

    # 2. Businesses
    duty_ids = get_todays_duty_business_ids()
    businesses = Business.objects.filter(
        is_active=True, latitude__isnull=False, longitude__isnull=False
    ).select_related("category", "zone").prefetch_related("tags")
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
            "phone_ping_url": b.phone_ping_url,
            "instagram": b.instagram,
            "instagram_url": b.tracked_instagram_url,
            "website_url": b.tracked_website_url,
            "whatsapp_url": b.tracked_whatsapp_url,
            "subsite_url": b.tracked_website_url if b.subsite_url else "",
            "has_official_subsite": b.has_official_subsite,
            "detail_url": reverse("directory:detail", kwargs={"slug": b.slug}),
            "has_delivery": b.has_delivery,
            "is_featured": b.is_featured,
            "on_duty_today": b.id in duty_ids,
            "verification_status": b.verification_status,
            "verification_label": b.get_verification_status_display(),
            "verified_at": b.verified_at.strftime("%d/%m/%Y") if b.verified_at else b.updated_at.strftime("%d/%m/%Y"),
            "hours": b.hours_text,
            "description": b.description,
            "tags": " ".join(t.name for t in b.tags.all()),
            "lat": float(b.latitude),
            "lng": float(b.longitude),
        }
        for b in businesses
    ]

    response = JsonResponse({
        "status": "success",
        "landmarks": landmarks_data,
        "messages": [],
        "businesses": businesses_data,
    })
    response["Cache-Control"] = "public, max-age=120"
    return response


def landmark_detail_view(request, slug):
    """Ficha pública indexable para cada institución / hito del partido (/lugares/<slug>/)."""
    landmark = get_object_or_404(Landmark.objects.select_related("zone"), slug=slug)
    related = Landmark.objects.filter(landmark_type=landmark.landmark_type).exclude(id=landmark.id)[:4]

    schema_obj = {
        "@context": "https://schema.org",
        "@type": "CivicStructure",
        "name": landmark.name,
        "description": landmark.description,
        "url": request.build_absolute_uri(request.path),
        "address": {
            "@type": "PostalAddress",
            "streetAddress": landmark.address,
            "addressLocality": landmark.zone.name if landmark.zone else "Hurlingham",
            "addressRegion": "Buenos Aires",
            "addressCountry": "AR",
        },
        "geo": {
            "@type": "GeoCoordinates",
            "latitude": float(landmark.latitude),
            "longitude": float(landmark.longitude),
        },
    }

    context = {
        "landmark": landmark,
        "related": related,
        "json_ld": json.dumps(schema_obj, ensure_ascii=False),
    }
    return render(request, "map_hub/landmark_detail.html", context)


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
