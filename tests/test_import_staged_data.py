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


@pytest.mark.django_db
def test_sync_if_changed_zero_ssh_respects_locks_owner_and_deprecations(tmp_path):
    from django.contrib.admin.sites import AdminSite

    from apps.core.models import DataSyncState
    from apps.directory.admin import BusinessAdmin

    Zone.objects.create(name="Hurlingham", slug="hurlingham")
    Zone.objects.create(name="Villa Tesei", slug="villa-tesei")
    Zone.objects.create(name="W. C. Morris", slug="morris")

    staging_file = tmp_path / "comercios_gastronomia.json"
    staging_file.write_text(
        json.dumps(
            [
                {
                    "name": "Pizzería Libre",
                    "category_name": "Gastronomía & Bares",
                    "address": "Av. Jauretche 1000, Hurlingham",
                    "phone": "11 1111-1111",
                    "description": "Versión 1",
                },
                {
                    "name": "Café Editado Admin",
                    "category_name": "Café & Pastelería",
                    "address": "Av. Jauretche 1050, Hurlingham",
                    "phone": "11 2222-2222",
                    "description": "Versión 1",
                },
                {
                    "name": "Local Confirmado Dueño",
                    "category_name": "Gastronomía & Bares",
                    "address": "Av. Jauretche 1100, Hurlingham",
                    "phone": "11 3333-3333",
                    "description": "Versión 1",
                },
                {
                    "name": "Comercio Retirado",
                    "category_name": "Gastronomía & Bares",
                    "address": "Av. Jauretche 1150, Hurlingham",
                    "phone": "11 4444-4444",
                    "description": "A retirar",
                },
            ]
        ),
        encoding="utf-8",
    )

    # 1. Primera corrida: importa todo y guarda hash SHA-256 en DataSyncState
    out1 = StringIO()
    call_command("import_staged_data", "--sync-if-changed", f"--staging-dir={tmp_path}", stdout=out1)
    assert Business.objects.count() == 4
    state1 = DataSyncState.objects.get(key="staging")
    assert len(state1.content_hash) == 64

    # 2. Segunda corrida sin cambios: no-op inmediato
    out2 = StringIO()
    call_command("import_staged_data", "--sync-if-changed", f"--staging-dir={tmp_path}", stdout=out2)
    assert "Sin cambios" in out2.getvalue()

    # 3. Simulamos edición en Django Admin sobre 'Café Editado Admin' (debe activar locked_from_staging)
    cafe = Business.objects.get(name="Café Editado Admin")
    cafe.phone = "11 9999-0000"
    admin_instance = BusinessAdmin(Business, AdminSite())

    class _DummyForm:
        changed_data = ["phone"]

    admin_instance.save_model(None, cafe, _DummyForm(), change=True)
    cafe.refresh_from_db()
    assert cafe.locked_from_staging is True

    # 4. Simulamos ficha verificada por titular ('owner')
    owner_biz = Business.objects.get(name="Local Confirmado Dueño")
    owner_biz.verification_status = "owner"
    owner_biz.phone = "11 8888-0000"
    owner_biz.save()

    # 5. Cambiamos el JSON de staging + agregamos deprecations.json
    staging_file.write_text(
        json.dumps(
            [
                {
                    "name": "Pizzería Libre",
                    "category_name": "Gastronomía & Bares",
                    "address": "Av. Jauretche 1000, Hurlingham",
                    "phone": "11 1111-9999",
                    "description": "Versión 2 actualizada",
                },
                {
                    "name": "Café Editado Admin",
                    "category_name": "Café & Pastelería",
                    "address": "Av. Jauretche 1050, Hurlingham",
                    "phone": "11 2222-9999",
                    "description": "No debería pisar Admin",
                },
                {
                    "name": "Local Confirmado Dueño",
                    "category_name": "Gastronomía & Bares",
                    "address": "Av. Jauretche 1100, Hurlingham",
                    "phone": "11 3333-9999",
                    "description": "No debería pisar Owner",
                },
            ]
        ),
        encoding="utf-8",
    )
    (tmp_path / "deprecations.json").write_text(
        json.dumps({"businesses": ["Comercio Retirado"]}),
        encoding="utf-8",
    )

    out3 = StringIO()
    call_command("import_staged_data", "--sync-if-changed", f"--staging-dir={tmp_path}", stdout=out3)

    # Pizzería Libre SÍ se actualizó automáticamente
    libre = Business.objects.get(name="Pizzería Libre")
    assert libre.phone == "11 1111-9999"
    assert libre.description == "Versión 2 actualizada"

    # Café Editado Admin y Local Confirmado Dueño NO se pisaron
    cafe.refresh_from_db()
    owner_biz.refresh_from_db()
    assert cafe.phone == "11 9999-0000"
    assert owner_biz.phone == "11 8888-0000"

    # Comercio Retirado pasó a is_active=False (soft-delete reversible, sigue existiendo en DB)
    retired = Business.objects.get(name="Comercio Retirado")
    assert retired.is_active is False
    assert "Bajas declarativas (soft-delete): 1" in out3.getvalue()

    # Hash actualizado en DataSyncState
    state2 = DataSyncState.objects.get(key="staging")
    assert state2.content_hash != state1.content_hash

