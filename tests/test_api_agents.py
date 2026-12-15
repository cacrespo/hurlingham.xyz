"""Tests de integración para Issue #15: /llms.txt, /.well-known/agent.json, /api/v1/, OpenAPI, /mcp y rate limiting."""

from __future__ import annotations

import json

import pytest
from django.conf import settings
from django.core.cache import cache
from django.test import RequestFactory

from apps.core.models import CommunitySubmission
from apps.core.ratelimit import get_client_ip
from apps.directory.models import Business, Category, PharmacyDuty, Tag, Zone
from apps.directory.pharmacy_duty import current_duty_date
from apps.map_hub.models import Landmark
from apps.news.models import NewsArticle


@pytest.fixture(autouse=True)
def _clear_rate_limit_cache():
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def sample_city_data(db):
    z_hur = Zone.objects.create(name="Hurlingham", slug="hurlingham")
    z_tes = Zone.objects.create(name="Villa Tesei", slug="villa-tesei")
    cat_salud = Category.objects.create(name="Salud & Farmacias", slug="salud", icon="pill", badge_color="emerald")
    cat_odonto = Category.objects.create(name="Odontología", slug="odontologia", icon="tooth", badge_color="sky")
    tag_24 = Tag.objects.create(name="Urgencias", slug="urgencias")

    dentist = Business.objects.create(
        name="Consultorio Dental Tesei",
        slug="consultorio-dental-tesei",
        entity_type="profesional",
        category=cat_odonto,
        zone=z_tes,
        address="Av. Vergara 2100, Villa Tesei",
        latitude="-34.614400",
        longitude="-58.635100",
        phone="11 5555-1234",
        whatsapp="5491155551234",
        instagram="dentaltesei",
        hours_text="Lun a Vie 9 a 18 hs",
        description="Atención odontológica integral.",
        is_active=True,
    )
    dentist.tags.add(tag_24)

    pharmacy = Business.objects.create(
        name="Farmacia Central Hurlingham",
        slug="farmacia-central-hurlingham",
        entity_type="comercio",
        category=cat_salud,
        zone=z_hur,
        address="Av. Jauretche 1100, Hurlingham",
        latitude="-34.588300",
        longitude="-58.639200",
        phone="011 4665-0000",
        hours_text="Abierto 24 hs",
        is_active=True,
    )

    Business.objects.create(
        name="Comercio Inactivo Oculto",
        slug="comercio-inactivo-oculto",
        category=cat_salud,
        zone=z_hur,
        address="Calle Falsa 123",
        is_active=False,
    )

    PharmacyDuty.objects.create(
        duty_date=current_duty_date(),
        business=pharmacy,
        zone=z_hur,
        raw_name="FARMACIA CENTRAL HURLINGHAM",
        raw_address="Jauretche 1100",
        raw_phone="4665-0000",
    )

    landmark = Landmark.objects.create(
        name="Estación Hurlingham",
        slug="estacion-hurlingham",
        landmark_type="transporte",
        zone=z_hur,
        address="Av. Jauretche y Riccheri",
        latitude="-34.588900",
        longitude="-58.639500",
        description="Estación ferroviaria histórica.",
    )

    news = NewsArticle.objects.create(
        title="Feria en la Plaza Ravenscroft",
        slug="feria-plaza-ravenscroft",
        summary="Este fin de semana habrá feria local.",
        zone=z_hur,
        is_published=True,
    )

    return {
        "dentist": dentist,
        "pharmacy": pharmacy,
        "landmark": landmark,
        "news": news,
    }


@pytest.mark.django_db
def test_llms_txt_and_agent_card_do_not_expose_official_whatsapp(client, sample_city_data):
    r_llms = client.get("/llms.txt")
    assert r_llms.status_code == 200
    body = r_llms.content.decode("utf-8")
    assert "# Hurlingham.xyz" in body
    assert "/api/v1/openapi.json" in body
    assert "hola@hurlingham.xyz" in body
    assert settings.OFFICIAL_WHATSAPP_NUMBER not in body
    assert r_llms["X-RateLimit-Limit"] == "60"

    r_full = client.get("/llms-full.txt")
    assert r_full.status_code == 200
    assert "Odontología" in r_full.content.decode("utf-8")

    r_agent = client.get("/.well-known/agent.json")
    assert r_agent.status_code == 200
    card = r_agent.json()
    assert card["name"] == "Hurlingham.xyz"
    assert card["mcp"]["endpoint"].endswith("/mcp")
    assert card["openapi_url"].endswith("/api/v1/openapi.json")
    assert settings.OFFICIAL_WHATSAPP_NUMBER not in r_agent.content.decode("utf-8")


@pytest.mark.django_db
def test_api_v1_search_synonyms_detail_and_hidden_exclusion(client, sample_city_data):
    # "odontólogo" debe encontrar "Consultorio Dental Tesei" vía sinónimos en español
    resp = client.get("/api/v1/search/?q=odontólogo&zona=villa-tesei&limit=999")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 1
    item = data["results"][0]
    assert item["slug"] == "consultorio-dental-tesei"
    assert len(item["geohash"]) == 7
    assert "locked_from_staging" not in item

    # El comercio inactivo nunca debe aparecer ni en listado ni en detalle
    r_list = client.get("/api/v1/businesses/")
    slugs = [b["slug"] for b in r_list.json()["results"]]
    assert "comercio-inactivo-oculto" not in slugs

    r_404 = client.get("/api/v1/businesses/comercio-inactivo-oculto/")
    assert r_404.status_code == 404

    r_det = client.get("/api/v1/businesses/consultorio-dental-tesei/")
    assert r_det.status_code == 200
    assert r_det.json()["business"]["contact"]["instagram_handle"] == "dentaltesei"


@pytest.mark.django_db
def test_api_v1_pharmacy_duty_nearby_landmarks_news_and_openapi(client, sample_city_data):
    r_duty = client.get("/api/v1/farmacias-de-turno/")
    assert r_duty.status_code == 200
    duty_json = r_duty.json()
    assert duty_json["count"] == 1
    assert duty_json["pharmacies"][0]["slug"] == "farmacia-central-hurlingham"
    assert duty_json["pharmacies"][0]["on_duty_today"] is True

    # Nearby alrededor de Jauretche 1100 (-34.5883, -58.6392) encuentra la farmacia pero no el de Tesei
    r_near = client.get("/api/v1/nearby/?lat=-34.5884&lon=-58.6393&radius_m=500")
    assert r_near.status_code == 200
    near_json = r_near.json()
    assert near_json["total"] == 1
    assert near_json["results"][0]["slug"] == "farmacia-central-hurlingham"
    assert near_json["results"][0]["distance_m"] < 50

    assert client.get("/api/v1/nearby/?lat=abc&lon=1").status_code == 400
    assert client.get("/api/v1/landmarks/").json()["total"] == 1
    assert client.get("/api/v1/news/").json()["total"] == 1

    r_spec = client.get("/api/v1/openapi.json")
    assert r_spec.status_code == 200
    spec = r_spec.json()
    assert spec["openapi"] == "3.1.0"
    assert "/api/v1/farmacias-de-turno/" in spec["paths"]


@pytest.mark.django_db
def test_mcp_server_jsonrpc_tools_and_moderated_submission(client, sample_city_data, settings):
    settings.API_WRITE_RATE_LIMIT_10M = 2

    r_init = client.post(
        "/mcp",
        data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize"}),
        content_type="application/json",
    )
    assert r_init.status_code == 200
    assert r_init.json()["result"]["serverInfo"]["name"] == "hurlingham-xyz-mcp"

    r_list = client.post(
        "/mcp",
        data=json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}),
        content_type="application/json",
    )
    tool_names = {t["name"] for t in r_list.json()["result"]["tools"]}
    assert "buscar_en_hurlingham" in tool_names
    assert "farmacias_de_turno_hoy" in tool_names

    r_call = client.post(
        "/mcp",
        data=json.dumps(
            {
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {"name": "buscar_en_hurlingham", "arguments": {"query": "dentista"}},
            }
        ),
        content_type="application/json",
    )
    parsed = json.loads(r_call.json()["result"]["content"][0]["text"])
    assert parsed["total"] == 1
    assert parsed["results"][0]["slug"] == "consultorio-dental-tesei"

    # Envío de corrección vía MCP: debe quedar pendiente y NUNCA ocultar automáticamente el comercio
    write_payload = {
        "jsonrpc": "2.0",
        "id": 4,
        "method": "tools/call",
        "params": {
            "name": "sugerir_correccion_o_comercio",
            "arguments": {
                "tipo": "correccion",
                "nombre_comercio": "Consultorio Dental Tesei",
                "descripcion": "Cambió el horario de los viernes",
                "nombre_solicitante": "Agente Vecinal",
                "contacto_solicitante": "vecino@example.com",
                "business_slug": "consultorio-dental-tesei",
            },
        },
    }
    assert client.post("/mcp", data=json.dumps(write_payload), content_type="application/json").status_code == 200
    assert client.post("/mcp", data=json.dumps(write_payload), content_type="application/json").status_code == 200
    # La 3ra escritura supera API_WRITE_RATE_LIMIT_10M=2 y devuelve 429
    r_429 = client.post("/mcp", data=json.dumps(write_payload), content_type="application/json")
    assert r_429.status_code == 429
    assert r_429.json()["scope"] == "ip_write"

    sample_city_data["dentist"].refresh_from_db()
    assert sample_city_data["dentist"].is_active is True
    assert CommunitySubmission.objects.filter(status="pendiente", admin_notes__icontains="MCP").count() == 2


@pytest.mark.django_db
def test_rate_limit_burst_and_anti_ip_spoofing(client, settings):
    settings.API_RATE_BURST_10S = 3
    settings.API_RATE_LIMIT_PER_MIN = 50

    for _ in range(3):
        assert client.get("/api/v1/").status_code == 200
    blocked = client.get("/api/v1/")
    assert blocked.status_code == 429
    assert "Retry-After" in blocked
    assert blocked.json()["error"] == "rate_limit_exceeded"

    # Anti-spoofing: si REMOTE_ADDR es una IP pública directa, ignora CF-Connecting-IP falsificado
    rf = RequestFactory()
    spoofed_req = rf.get("/api/v1/", REMOTE_ADDR="198.51.100.42", HTTP_CF_CONNECTING_IP="203.0.113.99")
    assert get_client_ip(spoofed_req) == "198.51.100.42"

    # Si viene desde proxy local confiable (127.0.0.1 / red docker), respeta CF-Connecting-IP
    proxied_req = rf.get("/api/v1/", REMOTE_ADDR="127.0.0.1", HTTP_CF_CONNECTING_IP="203.0.113.99")
    assert get_client_ip(proxied_req) == "203.0.113.99"
