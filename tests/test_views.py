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
        name="Hurlingham Centro",
        slug="hurlingham-centro",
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
    assert "hurlingham-poster-container" in response.content.decode("utf-8")

    # Test Data API
    api_resp = client.get(reverse("map_hub:data_api"))
    assert api_resp.status_code == 200
    data = api_resp.json()
    assert data["status"] == "success"
    assert len(data["landmarks"]) >= 1
    assert len(data["businesses"]) >= 1
    assert len(data["messages"]) >= 1


@pytest.mark.django_db
def test_post_message_on_map(client, sample_data):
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
    assert response.status_code == 200
    res_data = response.json()
    assert res_data["status"] == "success"
    assert res_data["item"]["author"] == "Vecina de Morris"

    # Verify message is in DB
    msg = MapMessage.objects.get(id=res_data["message_id"])
    assert msg.is_approved is True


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
    assert "Voy a tener suerte" in home_html
    assert "search-input" in home_html

    # 2. Search query results
    search_resp = client.get(reverse("core:search") + "?q=facu")
    assert search_resp.status_code == 200
    search_html = search_resp.content.decode("utf-8")
    assert "Facu Juárez Downes" in search_html
    assert "resultado" in search_html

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

