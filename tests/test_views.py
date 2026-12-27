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
    # Clean search-first map sidebar without emoji category filter chips
    assert 'data-hx-filter="landmarks"' not in html
    assert 'data-hx-filter="businesses"' not in html
    assert "hx-toggle-filters-btn" not in html
    assert "hx-subfilter-row" not in html
    assert "hx-sidebar-search" in html
    assert "hx-sidebar-search-clear" in html
    assert "hx-active-locality-pill" in html
    assert "hx-mobile-explorer-btn" in html
    assert "hx-mobile-drawer-backdrop" in html
    assert "hx-detail-card" in html
    assert "🏫 Educación" not in html

    # Test Data API (only curated landmarks & businesses; server messages disabled)
    api_resp = client.get(reverse("map_hub:data_api"))
    assert api_resp.status_code == 200
    assert "max-age=" in api_resp.get("Cache-Control", "")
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


@pytest.mark.django_db
def test_business_whatsapp_fallback_and_phone_tel_url(sample_data):
    # Mobile phone without explicit whatsapp auto-generates wa.me/54911...
    mob = Business.objects.create(
        name="Taller Móvil Test",
        category=sample_data["category"],
        zone=sample_data["zone"],
        address="Av. Roca 1200",
        phone="11 5555-4321",
        whatsapp="",
    )
    assert mob.whatsapp_url is not None
    assert "https://wa.me/5491155554321" in mob.whatsapp_url
    assert mob.phone_tel_url == "tel:+5491155554321"

    # Landline phone does NOT fake WhatsApp, but exposes clickable tel: URI
    land = Business.objects.create(
        name="Farmacia Fijo Test",
        category=sample_data["category"],
        zone=sample_data["zone"],
        address="Av. Vergara 1500",
        phone="011 4665-1234",
        whatsapp="",
    )
    assert land.whatsapp_url is None
    assert land.phone_tel_url == "tel:+541146651234"


@pytest.mark.django_db
def test_pharmacy_duty_sync_and_view(client, sample_data):
    from apps.directory.models import Category, PharmacyDuty
    from apps.directory.pharmacy_duty import current_duty_date, sync_colfarma_duty

    salud_cat = Category.objects.create(name="Salud & Farmacias", slug="salud", icon="heart-pulse")
    ph = Business.objects.create(
        name="Farmacia Abaurrea",
        category=salud_cat,
        zone=sample_data["zone"],
        address="Av. Arturo Jauretche 1361/65, Hurlingham",
        phone="011 4665-7488",
        latitude=Decimal("-34.591122"),
        longitude=Decimal("-58.634536"),
    )
    mock_html = """
    <dl>
      <dt>HURLINGHAM</dt>
      <dd>
        <div>
          <a href="https://goo.gl/maps/test">Ver mapa</a>
          <h4>ABAURREA</h4>
          <p>Jauretche 1361/65</p>
          <p>46657488</p>
          <p>No posee (WhatsApp)</p>
        </div>
      </dd>
      <dt>MORON</dt>
      <dd><div><a href="#">Ver mapa</a><h4>OTRA DE MORON</h4><p>Rivadavia 100</p></div></dd>
    </dl>
    """
    res = sync_colfarma_duty(duty_date=current_duty_date(), html=mock_html)
    assert res["total"] == 1
    assert res["matched"] == 1
    assert PharmacyDuty.objects.filter(business=ph).exists()

    # Dedicated SEO view /farmacias-de-turno/
    resp = client.get(reverse("pharmacy_duty"))
    assert resp.status_code == 200
    html = resp.content.decode("utf-8")
    assert "Farmacia Abaurrea" in html
    assert "OTRA DE MORON" not in html
    assert "application/ld+json" in html

    # Map API includes on_duty_today=True
    api_resp = client.get(reverse("map_hub:data_api"))
    biz_rows = {b["name"]: b for b in api_resp.json()["businesses"]}
    assert biz_rows["Farmacia Abaurrea"]["on_duty_today"] is True

    # Search boosts and shows duty banner
    s_resp = client.get(reverse("core:search") + "?q=farmacia+de+turno")
    s_html = s_resp.content.decode("utf-8")
    assert "Farmacia Abaurrea" in s_html
    assert "De turno hoy" in s_html


@pytest.mark.django_db
def test_seo_sitemap_robots_landings_and_trust(client, sample_data):
    # 1. robots.txt & sitemap.xml
    robots = client.get(reverse("robots_txt"))
    assert robots.status_code == 200
    assert "Sitemap:" in robots.content.decode("utf-8")

    sm = client.get("/sitemap.xml")
    assert sm.status_code == 200
    sm_xml = sm.content.decode("utf-8")
    assert "/farmacias-de-turno/" in sm_xml
    assert f"/guia/{sample_data['business'].slug}/" in sm_xml
    assert f"/lugares/{sample_data['landmark'].slug}/" in sm_xml

    # 2. Indexable landmark detail page (/lugares/<slug>/) with JSON-LD & report link
    lm_resp = client.get(reverse("landmark_detail", kwargs={"slug": sample_data["landmark"].slug}))
    assert lm_resp.status_code == 200
    lm_html = lm_resp.content.decode("utf-8")
    assert "Hurlingham Club" in lm_html
    assert "CivicStructure" in lm_html
    assert "tipo=correccion" in lm_html

    # 3. Category + Zone SEO landing (/guia/rubro/<cat>/<zone>/)
    land_resp = client.get(
        reverse(
            "directory:landing",
            kwargs={"category_slug": sample_data["category"].slug, "zone_slug": sample_data["zone"].slug},
        )
    )
    assert land_resp.status_code == 200
    land_html = land_resp.content.decode("utf-8")
    assert "Café &amp; Pastelería en Hurlingham" in land_html or "Café & Pastelería en Hurlingham" in land_html
    assert "ItemList" in land_html

    # 4. Business detail has LocalBusiness JSON-LD & prefilled report link
    biz_resp = client.get(reverse("directory:detail", kwargs={"slug": sample_data["business"].slug}))
    assert biz_resp.status_code == 200
    biz_html = biz_resp.content.decode("utf-8")
    assert "LocalBusiness" in biz_html
    assert "tipo=correccion" in biz_html

    # 5. /sumar/ prefills correccion from GET params
    rep_resp = client.get(reverse("core:submit") + "?tipo=correccion&titulo=Prueba+Error&direccion=Roca+100")
    assert rep_resp.status_code == 200
    rep_html = rep_resp.content.decode("utf-8")
    assert 'value="Prueba Error"' in rep_html
    assert 'value="Roca 100"' in rep_html


@pytest.mark.django_db
def test_b2b_outbound_click_metrics_and_bot_filtering(client, sample_data):
    from apps.directory.models import BusinessClickMetric

    biz = sample_data["business"]
    biz.phone = "11 6454-6785"
    biz.instagram = "juarezdownes"
    biz.subsite_url = "https://facu.hurlingham.xyz/"
    biz.save()

    assert biz.has_official_subsite is True

    # 1. Human click on /ir/<slug>/whatsapp/ redirects to wa.me and increments metric
    wa_resp = client.get(reverse("business_outbound", kwargs={"slug": biz.slug, "channel": "whatsapp"}))
    assert wa_resp.status_code == 302
    assert wa_resp["Location"].startswith("https://wa.me/")
    assert BusinessClickMetric.objects.get(business=biz, channel="whatsapp").clicks == 1

    # 2. Bot UA does NOT inflate click metrics
    bot_resp = client.get(
        reverse("business_outbound", kwargs={"slug": biz.slug, "channel": "whatsapp"}),
        HTTP_USER_AGENT="Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)",
    )
    assert bot_resp.status_code == 302
    assert BusinessClickMetric.objects.get(business=biz, channel="whatsapp").clicks == 1

    # 3. Website redirect points to official subsite
    web_resp = client.get(reverse("business_outbound", kwargs={"slug": biz.slug, "channel": "website"}))
    assert web_resp.status_code == 302
    assert web_resp["Location"] == "https://facu.hurlingham.xyz/"
    assert BusinessClickMetric.objects.get(business=biz, channel="website").clicks == 1

    # 4. Phone ping endpoint increments phone metric
    ping_resp = client.post(reverse("directory:click_ping", kwargs={"slug": biz.slug, "channel": "phone"}))
    assert ping_resp.status_code == 200
    assert BusinessClickMetric.objects.get(business=biz, channel="phone").clicks == 1

    # 5. Unknown channel returns 404 (no open redirect)
    bad_resp = client.get(reverse("business_outbound", kwargs={"slug": biz.slug, "channel": "evil"}))
    assert bad_resp.status_code == 404

    # 6. robots.txt disallows /ir/
    robots = client.get(reverse("robots_txt")).content.decode("utf-8")
    assert "Disallow: /ir/" in robots


@pytest.mark.django_db
def test_auto_resolve_locality_on_save_business_and_landmark(sample_data):
    from decimal import Decimal

    from apps.directory.models import Business, Zone
    from apps.map_hub.models import Landmark

    tesei = Zone.objects.create(name="Villa Tesei", slug="villa-tesei")
    morris = Zone.objects.create(name="W. C. Morris", slug="morris")

    # Business sin zone pero con coordenadas en Villa Tesei -> asigna villa-tesei automáticamente
    biz = Business.objects.create(
        name="Veterinaria Auto Zona",
        category=sample_data["category"],
        zone=None,
        address="Av. Vergara 3061, Villa Tesei",
        latitude=Decimal("-34.605513"),
        longitude=Decimal("-58.635018"),
    )
    assert biz.zone_id == tesei.id

    # Landmark sin zone pero con coordenadas en W. C. Morris -> asigna morris automáticamente
    lm = Landmark.objects.create(
        name="Plaza Auto Zona Morris",
        landmark_type="plaza",
        zone=None,
        address="Villegas 2200, W. C. Morris",
        latitude=Decimal("-34.582596"),
        longitude=Decimal("-58.658714"),
    )
    assert lm.zone_id == morris.id


@pytest.mark.django_db
def test_seo_canonical_and_og_url_strip_query_params(client, sample_data):
    biz = sample_data["business"]
    url = reverse("directory:detail", kwargs={"slug": biz.slug})
    resp = client.get(f"{url}?utm_source=whatsapp&ref=test")
    assert resp.status_code == 200
    html = resp.content.decode("utf-8")
    assert f'<link rel="canonical" href="https://hurlingham.xyz{url}">' in html
    assert f'<meta property="og:url" content="https://hurlingham.xyz{url}">' in html
    assert "utm_source=" not in html


def test_staged_cultura_and_servicios_data_integrity():
    import json
    from pathlib import Path

    from django.utils.text import slugify

    from apps.core.geo import resolve_locality_slug
    from apps.directory.models import Business

    biz_limits = {f.name: f.max_length for f in Business._meta.fields if getattr(f, "max_length", None)}

    for fname in (
        "cultura_danza.json",
        "servicios_esenciales.json",
        "alimentos_barrio.json",
        "odontologia_salud.json",
        "rubros_ciudad.json",
    ):
        path = Path("data/staging") / fname
        assert path.exists(), f"Falta {path}"
        items = json.loads(path.read_text(encoding="utf-8"))
        assert len(items) >= 15
        for it in items:
            assert it.get("name"), f"Sin nombre en {fname}"
            assert it.get("zone_slug") in ("hurlingham", "villa-tesei", "morris"), it["name"]
            assert "<p>" not in it.get("description", ""), f"HTML crudo en {it['name']}"
            if it.get("latitude") is not None and it.get("longitude") is not None:
                resolved = resolve_locality_slug(it["latitude"], it["longitude"])
                assert resolved == it["zone_slug"], f"{it['name']}: {resolved} != {it['zone_slug']}"

    # Validar max_length de PostgreSQL en TODOS los archivos de negocios de staging
    for path in sorted(Path("data/staging").glob("*.json")):
        if path.name in ("ubicaciones_importantes.json", "noticias_locales.json", "deprecations.json"):
            continue
        for it in json.loads(path.read_text(encoding="utf-8")):
            for field_name, limit in biz_limits.items():
                val = it.get(field_name)
                if isinstance(val, str):
                    assert len(val) <= limit, (
                        f"{path.name} -> {it.get('name')}.{field_name} excede max_length={limit} ({len(val)})"
                    )
            assert len(slugify(it.get("name", ""))) <= biz_limits["slug"], it.get("name")


@pytest.mark.django_db
def test_search_synonyms_find_biodental_for_odontologo(client, sample_data):
    from apps.directory.models import Business, Category, Tag

    cat = Category.objects.create(name="Odontología", slug="odontologia", icon="heart-pulse", badge_color="sky")
    tag_od = Tag.objects.create(name="Odontología", slug="odontologia")
    tag_de = Tag.objects.create(name="Dentista", slug="dentista")
    biz = Business.objects.create(
        name="Bio-Dental",
        category=cat,
        zone=sample_data["zone"],
        address="Av. Gdor. Vergara 1967, Villa Tesei",
        phone="011 2801-5135",
        description="Consultorio odontológico en Villa Tesei.",
    )
    biz.tags.add(tag_od, tag_de)

    # 1. /buscar/?q=odontólogo (con tilde) y sin tilde encuentran Bio-Dental
    for q in ("odontólogo", "odontologo", "dentista"):
        resp = client.get(reverse("core:search"), {"q": q})
        assert resp.status_code == 200
        assert "Bio-Dental" in resp.content.decode("utf-8"), f"No encontró Bio-Dental en /buscar/ para {q}"

        # 2. /guia/?q=odontólogo también encuentra Bio-Dental
        guia_resp = client.get(reverse("directory:list"), {"q": q})
        assert guia_resp.status_code == 200
        assert "Bio-Dental" in guia_resp.content.decode("utf-8"), f"No encontró Bio-Dental en /guia/ para {q}"

        # 3. /api/buscar/sugerencias/?q=odontólogo sugiere Bio-Dental u Odontología
        sug_resp = client.get(reverse("core:suggestions_api"), {"q": q})
        assert sug_resp.status_code == 200
        titles = [s["title"] for s in sug_resp.json()["suggestions"]]
        assert "Bio-Dental" in titles or "Odontología" in titles, f"Sugerencias vacías para {q}: {titles}"


def test_build_page_window_limits_to_five_pages():
    from django.core.paginator import Paginator

    from apps.core.search_utils import build_page_window

    p = Paginator(list(range(1000)), 10)  # 100 páginas
    assert build_page_window(p.page(1), 5) == [1, 2, 3, 4, 5]
    assert build_page_window(p.page(2), 5) == [1, 2, 3, 4, 5]
    assert build_page_window(p.page(50), 5) == [48, 49, 50, 51, 52]
    assert build_page_window(p.page(100), 5) == [96, 97, 98, 99, 100]


@pytest.mark.django_db
def test_official_contact_channels_rendered(client, sample_data):
    contact_url = reverse("core:contact_whatsapp")
    for url in (
        reverse("core:home"),
        reverse("core:submit"),
        reverse("directory:list"),
    ):
        html = client.get(url).content.decode("utf-8")
        assert "hola@hurlingham.xyz" in html
        assert contact_url in html
        # El número crudo jamás queda expuesto en el HTML público
        assert "5491178174194" not in html
        assert "7817-4194" not in html

    # En ficha sin subsite_url, muestra CTA para el titular sin exponer los dígitos
    biz = sample_data["business"]
    biz.subsite_url = ""
    biz.save()
    detail_html = client.get(reverse("directory:detail", kwargs={"slug": biz.slug})).content.decode("utf-8")
    assert contact_url in detail_html
    assert "¿Sos titular de" in detail_html
    assert "5491178174194" not in detail_html

    # Humano haciendo clic redirige a wa.me con mensaje pre-cargado
    human_resp = client.get(
        contact_url,
        {"comercio": "Pastelería Facu"},
        HTTP_USER_AGENT="Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/130.0",
    )
    assert human_resp.status_code == 302
    assert human_resp["Location"].startswith("https://wa.me/5491178174194?text=")
    assert "Pasteler" in human_resp["Location"]

    # Scrapers y bots reciben 403 sin header Location (cero filtración del número)
    for bot_ua in ("Googlebot/2.1", "python-requests/2.32", "curl/8.5.0", "AhrefsBot/7.0"):
        bot_resp = client.get(contact_url, HTTP_USER_AGENT=bot_ua)
        assert bot_resp.status_code == 403
        assert "Location" not in bot_resp

    # robots.txt bloquea /contacto/
    robots_html = client.get(reverse("robots_txt")).content.decode("utf-8")
    assert "Disallow: /contacto/" in robots_html










