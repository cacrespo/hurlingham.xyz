import json

from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_POST

from apps.directory.models import Business, Zone

from .models import Landmark, MapMessage

# Hurlingham geographic bounding box
MIN_LAT, MAX_LAT = -34.6400, -34.5500
MIN_LNG, MAX_LNG = -58.7000, -58.5800

# Basic profanity / spam blacklist for instant moderation
SPAM_KEYWORDS = ["viagra", "casino", "crypto", "forex", "loan", "porn"]


@ensure_csrf_cookie
def map_view(request):
    """Full-page interactive stylized map of Hurlingham."""
    landmarks = Landmark.objects.all()
    recent_messages = MapMessage.objects.filter(is_approved=True).order_by("-created_at")[:15]
    zones = Zone.objects.all()

    context = {
        "landmarks": landmarks,
        "recent_messages": recent_messages,
        "zones": zones,
    }
    return render(request, "map_hub/map_view.html", context)


def map_data_api(request):
    """JSON API returning all layers for the stylized Leaflet map."""
    # 1. Landmarks
    landmarks = Landmark.objects.all()
    landmarks_data = [
        {
            "id": lm.id,
            "name": lm.name,
            "type": lm.landmark_type,
            "type_display": lm.get_landmark_type_display(),
            "lat": float(lm.latitude),
            "lng": float(lm.longitude),
            "address": lm.address,
            "description": lm.description,
            "year": lm.year_established,
            "icon": lm.icon_name,
        }
        for lm in landmarks
    ]

    # 2. Approved Community Messages
    messages = MapMessage.objects.filter(is_approved=True).order_by("-created_at")[:50]
    messages_data = [
        {
            "id": m.id,
            "author": m.author_name,
            "category": m.category,
            "category_display": m.get_category_display(),
            "message": m.message,
            "lat": float(m.latitude),
            "lng": float(m.longitude),
            "created_at": m.created_at.strftime("%d/%m/%Y %H:%M"),
        }
        for m in messages
    ]

    # 3. Businesses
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
            "address": b.address,
            "whatsapp_url": b.whatsapp_url,
            "subsite_url": b.subsite_url,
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
        "messages": messages_data,
        "businesses": businesses_data,
    })


@require_POST
def post_message_api(request):
    """API endpoint to anchor a new message on the map."""
    try:
        data = json.loads(request.body.decode("utf-8"))
    except json.JSONDecodeError:
        return JsonResponse({"status": "error", "message": "Datos inválidos"}, status=400)

    author = data.get("author_name", "").strip() or "Vecino/a anónimo/a"
    category = data.get("category", "saludo")
    message_text = data.get("message", "").strip()
    
    try:
        lat = float(data.get("latitude"))
        lng = float(data.get("longitude"))
    except (TypeError, ValueError):
        return JsonResponse({"status": "error", "message": "Coordenadas inválidas"}, status=400)

    if not message_text:
        return JsonResponse({"status": "error", "message": "El mensaje no puede estar vacío"}, status=400)

    if len(message_text) > 500:
        return JsonResponse({"status": "error", "message": "El mensaje no puede superar 500 caracteres"}, status=400)

    # Validate Hurlingham bounds
    if not (MIN_LAT <= lat <= MAX_LAT and MIN_LNG <= lng <= MAX_LNG):
        return JsonResponse({
            "status": "error",
            "message": "La ubicación debe estar dentro del partido de Hurlingham.",
        }, status=400)

    # Basic moderation check
    is_spam = any(keyword in message_text.lower() for keyword in SPAM_KEYWORDS)
    is_approved = not is_spam

    # Extract client IP
    x_forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR")
    if x_forwarded_for:
        ip = x_forwarded_for.split(",")[0]
    else:
        ip = request.META.get("REMOTE_ADDR")

    new_msg = MapMessage.objects.create(
        author_name=author[:60],
        category=category,
        message=message_text,
        latitude=lat,
        longitude=lng,
        is_approved=is_approved,
        ip_address=ip,
    )

    return JsonResponse({
        "status": "success",
        "is_approved": is_approved,
        "message_id": new_msg.id,
        "item": {
            "id": new_msg.id,
            "author": new_msg.author_name,
            "category": new_msg.category,
            "category_display": new_msg.get_category_display(),
            "message": new_msg.message,
            "lat": float(new_msg.latitude),
            "lng": float(new_msg.longitude),
            "created_at": "Recién",
        },
    })
