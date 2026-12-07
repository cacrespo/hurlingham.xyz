"""Tests para utilidades geográficas e importación segura de staging."""

import json
from io import StringIO

import pytest
from django.core.management import call_command

from apps.core.geo import resolve_locality_slug
from apps.directory.models import Business, Zone
from apps.map_hub.models import Landmark


def test_resolve_locality_slug():
    # Palacio Municipal (Hurlingham)
    assert resolve_locality_slug(-34.602728, -58.651828) == "hurlingham"
    # Club Tesei (Villa Tesei)
    assert resolve_locality_slug(-34.617935, -58.633891) == "villa-tesei"
    # Estación W. C. Morris (W. C. Morris)
    assert resolve_locality_slug(-34.578351, -58.656781) == "morris"
    # Obelisco CABA (fuera del partido)
    assert resolve_locality_slug(-34.603722, -58.381592) is None
    assert resolve_locality_slug(None, None) is None


@pytest.mark.django_db
def test_import_staged_data_safe_mode_preserves_production_edits(tmp_path):
    Zone.objects.create(name="Hurlingham", slug="hurlingham")
    Zone.objects.create(name="Villa Tesei", slug="villa-tesei")
    Zone.objects.create(name="W. C. Morris", slug="morris")

    # Archivo de prueba sin zone_slug explícito para probar auto-resolución por polígono
    (tmp_path / "automotor_talleres.json").write_text(
        json.dumps(
            [
                {
                    "name": "Taller Demo Morris",
                    "category_name": "Automotor & Talleres",
                    "address": "Int. Mustoni 2393, W. C. Morris",
                    "latitude": -34.579640,
                    "longitude": -58.646940,
                    "phone": "011 4665-0284",
                    "description": "Descripción inicial staging",
                    "tags": ["mecanico"],
                }
            ]
        ),
        encoding="utf-8",
    )
    (tmp_path / "ubicaciones_importantes.json").write_text(
        json.dumps(
            [
                {
                    "name": "Club Demo Tesei",
                    "slug": "club-demo-tesei",
                    "landmark_type": "deporte",
                    "address": "Av. Gdor. Vergara 2121, Villa Tesei",
                    "latitude": -34.617935,
                    "longitude": -58.633891,
                    "year_established": 1947,
                    "description": "Descripción inicial club",
                }
            ]
        ),
        encoding="utf-8",
    )

    # 1. Dry-run no escribe nada
    out = StringIO()
    call_command("import_staged_data", "--dry-run", f"--staging-dir={tmp_path}", stdout=out)
    assert Business.objects.count() == 0
    assert Landmark.objects.count() == 0

    # 2. Primera corrida crea registros y auto-resuelve localidades por polígono
    out = StringIO()
    call_command("import_staged_data", f"--staging-dir={tmp_path}", stdout=out)
    biz = Business.objects.get(name="Taller Demo Morris")
    lm = Landmark.objects.get(slug="club-demo-tesei")
    assert biz.zone.slug == "morris"
    assert lm.zone.slug == "villa-tesei"
    assert lm.year_established == 1947

    # 3. Simulamos edición manual en producción (Django Admin)
    biz.phone = "11 9999-8888"
    biz.is_active = False
    biz.save()
    lm.description = "Editado manualmente en producción"
    lm.save()

    # 4. Re-import en modo seguro (default) NO sobrescribe las ediciones de producción
    out = StringIO()
    call_command("import_staged_data", f"--staging-dir={tmp_path}", stdout=out)
    biz.refresh_from_db()
    lm.refresh_from_db()
    assert biz.phone == "11 9999-8888"
    assert biz.is_active is False
    assert lm.description == "Editado manualmente en producción"
    assert "1 omitidos" in out.getvalue()

    # 5. Re-import con --update-existing SÍ resincroniza explícitamente desde staging
    out = StringIO()
    call_command("import_staged_data", "--update-existing", f"--staging-dir={tmp_path}", stdout=out)
    biz.refresh_from_db()
    lm.refresh_from_db()
    assert biz.phone == "011 4665-0284"
    assert biz.is_active is True
    assert lm.description == "Descripción inicial club"
    assert "1 actualizados" in out.getvalue()
