import json
from decimal import Decimal

import pytest
from django.test import Client
from django.urls import reverse

from apps.directory.models import Business, Category, Zone
from apps.map_hub.models import Landmark, MapMessage
from apps.news.models import NewsArticle


@pytest.fixture
def client():
    return Client()


@pytest.fixture
def sample_data(db):
    zone = Zone.objects.create(
        name="Hurlingham",
        slug="hurlingham",
        locality="hurlingham",
        center_lat=Decimal("-34.588500"),
        center_lng=Decimal("-58.638500"),
    )
    category = Category.objects.create(
        name="Café & Pastelería",
        slug="cafe-pasteleria",
        icon="coffee",
    )
    business = Business.objects.create(
        name="Facu Juárez Downes Pastelería",
        slug="facu-pasteleria-artesanal",
        category=category,
        zone=zone,
        address="Av. Jauretche 1000",
        latitude=Decimal("-34.587500"),
        longitude=Decimal("-58.638200"),
        whatsapp="5491155551234",
        subsite_url="https://facu.hurlingham.xyz",
        is_featured=True,
    )
    landmark = Landmark.objects.create(
        name="Hurlingham Club",
        slug="hurlingham-club",
        landmark_type="deporte",
        zone=zone,
        address="Av. Roca 1411",
        latitude=Decimal("-34.593600"),
        longitude=Decimal("-58.643800"),
        description="Fundado en 1888",
    )
    message = MapMessage.objects.create(
        author_name="Vecino Test",
        message="Mensaje de prueba",
        latitude=Decimal("-34.587900"),
        longitude=Decimal("-58.639100"),
        is_approved=True,
    )
    article = NewsArticle.objects.create(
        title="Noticia de prueba en Hurlingham",
        slug="noticia-prueba-hurlingham",
        summary="Resumen de la noticia de prueba.",
        content="Contenido completo de la noticia.",
        is_published=True,
    )
    return {
        "zone": zone,
        "category": category,
        "business": business,
        "landmark": landmark,
        "message": message,
        "article": article,
    }


@pytest.mark.django_db
def test_home_page(client, sample_data):
    response = client.get(reverse("core:home"))
    assert response.status_code == 200
    assert "hurlingham" in response.content.decode("utf-8").lower()
    assert "Facu Juárez Downes" in response.content.decode("utf-8")


@pytest.mark.django_db
def test_map_view_and_api(client, sample_data):
    # Test HTML view
    response = client.get(reverse("map_hub:view"))
    assert response.status_code == 200
    html = response.content.decode("utf-8")
    assert "hurlingham-poster-container" in html
    assert "hurlingham-pixel-canvas" in html
    assert "W. C. Morris" in html
    assert "pm-msg-modal" not in html
    assert "hx-compose-btn" not in html
    # Unified filters without Lugares/Comercios split and with collapsible wrap grid + locality pill
    assert 'data-hx-filter="landmarks"' not in html
    assert 'data-hx-filter="businesses"' not in html
    assert "hx-toggle-filters-btn" in html
    assert "hx-active-locality-pill" in html
    assert "hx-mobile-explorer-btn" in html
    assert "hx-mobile-drawer-backdrop" in html
    assert "hx-detail-card" in html
    assert "🏫 Educación" in html

    # Test Data API (only curated landmarks & businesses; server messages disabled)
    api_resp = client.get(reverse("map_hub:data_api"))
    assert api_resp.status_code == 200
    data = api_resp.json()
    assert data["status"] == "success"
    assert len(data["landmarks"]) >= 1
    assert len(data["businesses"]) >= 1
    assert data["landmarks"][0]["zone_slug"] == "hurlingham"
    assert data["businesses"][0]["zone_slug"] == "hurlingham"
    assert data["messages"] == []


@pytest.mark.django_db
def test_post_message_on_map_disabled(client, sample_data):
    before_count = MapMessage.objects.count()
    payload = {
        "author_name": "Vecina de Morris",
        "category": "saludo",
        "message": "¡Excelente iniciativa para el barrio!",
        "latitude": -34.5775,
        "longitude": -58.6580,
    }
    response = client.post(
        reverse("map_hub:post_message_api"),
        data=json.dumps(payload),
        content_type="application/json",
    )
    assert response.status_code == 403
    assert response.json()["status"] == "disabled"
    assert MapMessage.objects.count() == before_count


@pytest.mark.django_db
def test_directory_views(client, sample_data):
    # List view
    list_resp = client.get(reverse("directory:list"))
    assert list_resp.status_code == 200
    assert "Facu Juárez Downes" in list_resp.content.decode("utf-8")

    # Detail view
    detail_resp = client.get(reverse("directory:detail", kwargs={"slug": sample_data["business"].slug}))
    assert detail_resp.status_code == 200
    assert "Av. Jauretche" in detail_resp.content.decode("utf-8")

    # GeoJSON API
    geojson_resp = client.get(reverse("directory:geojson_api"))
    assert geojson_resp.status_code == 200
    geojson_data = geojson_resp.json()
    assert geojson_data["type"] == "FeatureCollection"
    assert len(geojson_data["features"]) >= 1


@pytest.mark.django_db
def test_news_views(client, sample_data):
    # List view
    news_resp = client.get(reverse("news:list"))
    assert news_resp.status_code == 200
    assert sample_data["article"].title in news_resp.content.decode("utf-8")

    # Detail view
    art_resp = client.get(reverse("news:detail", kwargs={"slug": sample_data["article"].slug}))
    assert art_resp.status_code == 200
    assert "Resumen de la noticia" in art_resp.content.decode("utf-8")


@pytest.mark.django_db
def test_google_search_views(client, sample_data):
    # 1. Search home page elements
    home_resp = client.get(reverse("core:home"))
    assert home_resp.status_code == 200
    home_html = home_resp.content.decode("utf-8")
    assert "Buscar en Hurlingham" in home_html
    assert "Descubrir al azar" in home_html
    assert "search-input" in home_html
    assert "Búsquedas populares en el barrio" not in home_html

    # 2. Search query results
    search_resp = client.get(reverse("core:search") + "?q=facu")
    assert search_resp.status_code == 200
    search_html = search_resp.content.decode("utf-8")
    assert "Facu Juárez Downes" in search_html
    assert "resultado" in search_html
    assert "🍰" not in search_html

    # 2b. Explore by locality without text query (?zona=hurlingham)
    zone_resp = client.get(reverse("core:search") + "?zona=hurlingham")
    assert zone_resp.status_code == 200
    zone_html = zone_resp.content.decode("utf-8")
    assert "Facu Juárez Downes" in zone_html
    assert "Hurlingham Club" in zone_html
    assert f"?landmark={sample_data['landmark'].id}" in zone_html
    assert f"?business={sample_data['business'].id}" in zone_html
    assert 'No se encontraron resultados para ""' not in zone_html

    # 3. Lucky redirect
    lucky_resp = client.get(reverse("core:lucky") + "?q=facu")
    assert lucky_resp.status_code == 302
    assert sample_data["business"].slug in lucky_resp["Location"]

    # 4. Search autocomplete API
    sugg_resp = client.get(reverse("core:suggestions_api") + "?q=fac")
    assert sugg_resp.status_code == 200
    sugg_data = sugg_resp.json()
    assert sugg_data["status"] == "success"
    assert len(sugg_data["suggestions"]) >= 1
    assert "Facu Juárez Downes" in sugg_data["suggestions"][0]["title"]


@pytest.mark.django_db
def test_submission_and_community_group(client, sample_data):
    from apps.core.models import CommunitySubmission
    from apps.directory.models import CommunityGroup, Tag

    # 1. Test GET /sumar/
    get_resp = client.get(reverse("core:submit"))
    assert get_resp.status_code == 200
    assert "Sumá tu espacio a Hurlingham.xyz" in get_resp.content.decode("utf-8")

    # 2. Test POST /sumar/
    post_payload = {
        "submission_type": "grupo",
        "title": "Club de Ajedrez Test",
        "applicant_name": "Vecino Carlos",
        "applicant_contact": "11 9999 8888",
        "zone": str(sample_data["zone"].id),
        "address": "Plaza Ravenscroft",
        "description": "Juntadas de ajedrez los sábados",
        "schedule_or_date": "Sábados 16 hs",
        "tags_text": "ajedrez, plaza, juegos",
    }
    post_resp = client.post(reverse("core:submit"), data=post_payload)
    assert post_resp.status_code == 200
    assert "Propuesta enviada con éxito" in post_resp.content.decode("utf-8")
    assert CommunitySubmission.objects.filter(title="Club de Ajedrez Test", status="pendiente").exists()

    # 3. Test CommunityGroup & Tag Search
    tag = Tag.objects.create(name="Ajedrez")
    group = CommunityGroup.objects.create(
        name="Juntadas de Ajedrez Hurlingham",
        zone=sample_data["zone"],
        meeting_place="Plaza Ravenscroft",
        meeting_schedule="Sábados 16 hs",
        description="Ajedrez para todos los niveles",
        is_active=True,
    )
    group.tags.add(tag)

    search_resp = client.get(reverse("core:search") + "?q=ajedrez")
    assert search_resp.status_code == 200
    search_html = search_resp.content.decode("utf-8")
    assert "Juntadas de Ajedrez" in search_html
    assert "Movida Vecinal" in search_html

    # 4. Test Submitting a general News Article with External Source & Approval
    news_payload = {
        "submission_type": "noticia",
        "title": "Nueva Tecnicatura en la UNAHUR",
        "applicant_name": "Vecina Estudiante",
        "applicant_contact": "11 4444 3333",
        "zone": "general",
        "source_name": "Diario Anticipos",
        "source_url": "https://diarioanticipos.com/unahur-carrera",
        "description": "Se abre la inscripción para la nueva tecnicatura en biotecnología.",
        "tags_text": "unahur, educacion, ciencia",
    }
    news_resp = client.post(reverse("core:submit"), data=news_payload)
    assert news_resp.status_code == 200
    assert "Propuesta enviada con éxito" in news_resp.content.decode("utf-8")
    
    sub = CommunitySubmission.objects.get(title="Nueva Tecnicatura en la UNAHUR")
    assert sub.source_name == "Diario Anticipos"
    assert sub.source_url == "https://diarioanticipos.com/unahur-carrera"
    assert sub.zone is None  # "general" maps to None for district-wide news

    # Moderation approval
    from django.contrib.admin.sites import AdminSite

    from apps.core.admin import CommunitySubmissionAdmin
    admin_instance = CommunitySubmissionAdmin(CommunitySubmission, AdminSite())
    admin_instance.approve_and_publish(None, CommunitySubmission.objects.filter(id=sub.id))

    approved_sub = CommunitySubmission.objects.get(id=sub.id)
    assert approved_sub.status == "aprobado"

    art = NewsArticle.objects.get(title="Nueva Tecnicatura en la UNAHUR")
    assert art.source_name == "Diario Anticipos"
    assert art.source_url == "https://diarioanticipos.com/unahur-carrera"
    assert art.zone is None

    # Check that it renders in the news list with "Todo el Distrito"
    list_resp = client.get(reverse("news:list"))
    assert "Todo el Distrito" in list_resp.content.decode("utf-8")
    assert "Nueva Tecnicatura" in list_resp.content.decode("utf-8")

    # Check detail page has source link
    detail_resp = client.get(reverse("news:detail", kwargs={"slug": art.slug}))
    detail_html = detail_resp.content.decode("utf-8")
    assert "Visitar sitio fuente" in detail_html
    assert "https://diarioanticipos.com/unahur-carrera" in detail_html


@pytest.mark.django_db
def test_submission_security_validations(client, sample_data):
    from apps.core.models import CommunitySubmission

    before = CommunitySubmission.objects.count()

    # 1. Reject unsafe javascript: URL in website_url
    bad_url_resp = client.post(
        reverse("core:submit"),
        data={
            "submission_type": "comercio",
            "title": "Comercio XSS",
            "applicant_name": "Tester",
            "applicant_contact": "1100000000",
            "website_url": "javascript:alert(1)",
            "description": "Prueba",
        },
    )
    assert bad_url_resp.status_code == 200
    assert "URL válida" in bad_url_resp.content.decode("utf-8")
    assert CommunitySubmission.objects.count() == before

    # 2. Reject invalid submission_type
    bad_type_resp = client.post(
        reverse("core:submit"),
        data={
            "submission_type": "invalido",
            "title": "Propuesta Inválida",
            "applicant_name": "Tester",
            "applicant_contact": "1100000000",
            "description": "Prueba",
        },
    )
    assert bad_type_resp.status_code == 200
    assert "Tipo de propuesta inválido" in bad_type_resp.content.decode("utf-8")
    assert CommunitySubmission.objects.count() == before

    # 3. Honeypot silently discards bot submissions without saving to DB
    bot_resp = client.post(
        reverse("core:submit"),
        data={
            "submission_type": "comercio",
            "title": "Bot Spam",
            "applicant_name": "Bot",
            "applicant_contact": "1100000000",
            "company_fax": "http://spam.example",
            "description": "Spam",
        },
    )
    assert bot_resp.status_code == 200
    assert CommunitySubmission.objects.count() == before


def test_prod_settings_rejects_missing_or_insecure_secret_key():
    import subprocess
    import sys

    for bad_key in ("", "short-key", "django-insecure-dev-fallback-key", "dummy-build-key-123456789012345678901234"):
        env = {"PATH": "", "DJANGO_SETTINGS_MODULE": "config.settings.prod", "SECRET_KEY": bad_key}
        res = subprocess.run(
            [sys.executable, "-c", "import config.settings.prod"],
            env=env,
            capture_output=True,
            text=True,
        )
        assert res.returncode != 0
        assert "ImproperlyConfigured" in res.stderr



