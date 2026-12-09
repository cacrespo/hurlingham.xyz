import json
from io import StringIO
from unittest.mock import patch

from django.core.management import call_command

from apps.core.management.commands.harvest_google_places import (
    build_polygon_grid,
    clean_google_address,
    infer_whatsapp_from_phone,
)


def test_polygon_grid_covers_all_three_localities():
    cells = build_polygon_grid(step_meters=1200)
    assert len(cells) >= 20
    hints = {c.locality_hint for c in cells}
    assert hints == {"hurlingham", "villa-tesei", "morris"}

    tesei_only = build_polygon_grid(step_meters=1200, locality="villa-tesei")
    assert len(tesei_only) >= 5
    assert all(c.locality_hint == "villa-tesei" for c in tesei_only)


def test_clean_google_address_and_whatsapp_inference():
    assert (
        clean_google_address("Av. Gdor. Vergara 2368, B1688 Villa Tesei, Provincia de Buenos Aires, Argentina", "villa-tesei")
        == "Av. Gdor. Vergara 2368, Villa Tesei"
    )
    assert infer_whatsapp_from_phone("011 3274-7678") == "5491132747678"
    assert infer_whatsapp_from_phone("011 4662-3461") == ""
    assert infer_whatsapp_from_phone("15-6381-7315") == "5491163817315"


def test_harvest_google_places_filters_closed_outside_and_enriches(tmp_path, monkeypatch):
    out_file = tmp_path / "alimentos_test.json"
    audit_file = tmp_path / "dudosos.md"

    # Pre-seed an existing entry without phone so we verify enrichment
    out_file.write_text(
        json.dumps(
            [
                {
                    "name": "Carnicería Alto Corte",
                    "category_name": "Carnicerías & Verdulerías",
                    "entity_type": "comercio",
                    "zone_slug": "villa-tesei",
                    "address": "Ángel Acuña 1334, Villa Tesei",
                    "phone": "",
                    "whatsapp": "",
                    "instagram": "",
                    "website_url": "",
                    "hours_text": "",
                    "description": "Carnicería de barrio en Villa Tesei.",
                    "has_delivery": False,
                    "verification_status": "auto",
                    "tags": ["Carnicería"],
                    "latitude": -34.619873,
                    "longitude": -58.629837,
                }
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    fake_places = [
        # 1. Existing entry -> should enrich phone + whatsapp
        {
            "id": "p-existing",
            "displayName": {"text": "Carnicería Alto Corte"},
            "formattedAddress": "Ángel Acuña 1334, B1688 Villa Tesei, Provincia de Buenos Aires, Argentina",
            "location": {"latitude": -34.619873, "longitude": -58.629837},
            "businessStatus": "OPERATIONAL",
            "types": ["butcher_shop"],
            "primaryType": "butcher_shop",
            "nationalPhoneNumber": "011 3913-4321",
        },
        # 2. Brand new valid butcher in Villa Tesei (with reviews)
        {
            "id": "p-new-tesei",
            "displayName": {"text": "Carnicería Don Tito"},
            "formattedAddress": "Av. Gdor. Vergara 2100, B1688 Villa Tesei, Provincia de Buenos Aires, Argentina",
            "location": {"latitude": -34.617500, "longitude": -58.634100},
            "businessStatus": "OPERATIONAL",
            "types": ["butcher_shop"],
            "primaryType": "butcher_shop",
            "nationalPhoneNumber": "011 4459-1111",
            "userRatingCount": 14,
        },
        # 2b. Zero reviews -> must be skipped
        {
            "id": "p-no-reviews",
            "displayName": {"text": "Carnicería Sin Reseñas"},
            "formattedAddress": "Av. Gdor. Vergara 2150, Villa Tesei",
            "location": {"latitude": -34.617100, "longitude": -58.634150},
            "businessStatus": "OPERATIONAL",
            "types": ["butcher_shop"],
            "primaryType": "butcher_shop",
            "userRatingCount": 0,
        },
        # 2c. Suspicious / troll name -> must be skipped
        {
            "id": "p-troll",
            "displayName": {"text": "Don Choto"},
            "formattedAddress": "Av. Gdor. Vergara 2160, Villa Tesei",
            "location": {"latitude": -34.617000, "longitude": -58.634160},
            "businessStatus": "OPERATIONAL",
            "types": ["butcher_shop"],
            "primaryType": "butcher_shop",
            "nationalPhoneNumber": "011 5555-1234",
            "userRatingCount": 5,
        },
        # 2d. No phone, no website/social -> must be skipped
        {
            "id": "p-no-contact",
            "displayName": {"text": "Carnicería Sin Contacto"},
            "formattedAddress": "Av. Gdor. Vergara 2170, Villa Tesei",
            "location": {"latitude": -34.616900, "longitude": -58.634170},
            "businessStatus": "OPERATIONAL",
            "types": ["butcher_shop"],
            "primaryType": "butcher_shop",
            "userRatingCount": 12,
        },
        # 3. Closed permanently -> must be skipped
        {
            "id": "p-closed",
            "displayName": {"text": "Carnicería Cerrada"},
            "formattedAddress": "Av. Gdor. Vergara 2200, Villa Tesei",
            "location": {"latitude": -34.616500, "longitude": -58.634200},
            "businessStatus": "CLOSED_PERMANENTLY",
            "types": ["butcher_shop"],
            "primaryType": "butcher_shop",
        },
        # 4. Outside Partido de Hurlingham (Morón) -> must be skipped
        {
            "id": "p-moron",
            "displayName": {"text": "Carnicería Morón"},
            "formattedAddress": "Rivadavia 18000, Morón",
            "location": {"latitude": -34.653400, "longitude": -58.619800},
            "businessStatus": "OPERATIONAL",
            "types": ["butcher_shop"],
            "primaryType": "butcher_shop",
        },
        # 5. Excluded primaryType (supermarket) -> must be skipped
        {
            "id": "p-super",
            "displayName": {"text": "Hipermercado X"},
            "formattedAddress": "Av. Vergara 2000, Villa Tesei",
            "location": {"latitude": -34.618500, "longitude": -58.634000},
            "businessStatus": "OPERATIONAL",
            "types": ["supermarket"],
            "primaryType": "supermarket",
        },
    ]

    monkeypatch.setenv("GOOGLE_MAPS_API_KEY", "fake-test-key")
    out = StringIO()

    with (
        patch(
            "apps.core.management.commands.harvest_google_places.build_polygon_grid",
            return_value=build_polygon_grid(step_meters=3000, locality="villa-tesei")[:1],
        ),
        patch(
            "apps.core.management.commands.harvest_google_places.search_places_cell",
            return_value=(fake_places, 1),
        ),
    ):
        call_command(
            "harvest_google_places",
            preset="carnicerias",
            locality="villa-tesei",
            output=str(out_file),
            audit_report=str(audit_file),
            stdout=out,
        )

    result = json.loads(out_file.read_text(encoding="utf-8"))
    names = {r["name"]: r for r in result}
    assert set(names.keys()) == {"Carnicería Alto Corte", "Carnicería Don Tito"}
    assert names["Carnicería Alto Corte"]["phone"] == "011 3913-4321"
    assert names["Carnicería Alto Corte"]["whatsapp"] == "5491139134321"
    assert names["Carnicería Don Tito"]["zone_slug"] == "villa-tesei"
    assert names["Carnicería Don Tito"]["whatsapp"] == ""
