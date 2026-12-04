"""
Comando para inspeccionar, depurar e importar datos de staging al portal Hurlingham.xyz.
Permite una incorporación limpia y controlada de fuentes municipales, comerciales y de noticias.

Uso:
    python manage.py import_staged_data --list
    python manage.py import_staged_data --dry-run
    python manage.py import_staged_data [--category=all|salud|educacion|seguridad|comercios|noticias]
"""

import json
from decimal import Decimal
from pathlib import Path

from django.core.management.base import BaseCommand
from django.utils import timezone
from django.utils.text import slugify

from apps.directory.models import Business, Category, Tag, Zone
from apps.map_hub.models import Landmark
from apps.news.models import NewsArticle

STAGING_DIR = Path("data/staging")


class Command(BaseCommand):
    help = "Inspecciona y vuelca datos locales compilados en data/staging hacia la base de datos oficial"

    def add_arguments(self, parser):
        parser.add_argument(
            "--list",
            action="store_true",
            help="Lista y resume los conjuntos de datos en data/staging sin importar",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Simula la importación sin guardar cambios en la base de datos",
        )
        parser.add_argument(
            "--category",
            type=str,
            default="all",
            help="Filtrar por categoría: all, salud, educacion, seguridad, comercios, noticias",
        )

    def handle(self, *args, **options):
        show_list = options["list"]
        dry_run = options["dry_run"]
        target_category = options["category"].lower()

        if not STAGING_DIR.exists():
            self.stdout.write(self.style.ERROR(f"No se encontró el directorio {STAGING_DIR}."))
            return

        staging_files = {
            "ubicaciones": STAGING_DIR / "ubicaciones_importantes.json",
            "salud": STAGING_DIR / "municipio_salud.json",
            "educacion": STAGING_DIR / "municipio_educacion.json",
            "seguridad": STAGING_DIR / "municipio_seguridad.json",
            "comercios": STAGING_DIR / "comercios_gastronomia.json",
            "noticias": STAGING_DIR / "noticias_locales.json",
        }

        # 1. Modo Lista / Resumen
        if show_list:
            self.stdout.write(self.style.NOTICE("📦 Conjuntos de datos compilados en data/staging/:"))
            total_items = 0
            for key, path in staging_files.items():
                if path.exists():
                    try:
                        with open(path, encoding="utf-8") as f:
                            data = json.load(f)
                        count = len(data)
                        total_items += count
                        self.stdout.write(f"  • {key.upper()} ({path.name}): {count} registros")
                        # Muestra los primeros 2
                        for sample in data[:2]:
                            sample_title = sample.get("name") or sample.get("title", "Sin título")
                            self.stdout.write(f"      - {sample_title}")
                    except Exception as e:
                        self.stdout.write(self.style.WARNING(f"  • {key.upper()}: Error leyendo archivo ({e})"))
                else:
                    self.stdout.write(self.style.WARNING(f"  • {key.upper()}: No encontrado ({path.name})"))
            self.stdout.write(self.style.SUCCESS(f"Total en staging: {total_items} registros preparados."))
            return

        # 2. Modo Importación / Simulación
        if dry_run:
            self.stdout.write(self.style.WARNING("🔍 Modo simulación (--dry-run) activado: no se escribirán cambios."))
        else:
            self.stdout.write(self.style.NOTICE("🚀 Iniciando importación y depuración hacia la base de datos..."))

        zones_map = {z.slug: z for z in Zone.objects.all()}

        # A. Cargar Categorías necesarias
        cats = {
            "salud": ("Salud & Farmacias", "salud", "heart-pulse", "emerald"),
            "educacion": ("Educación & Cursos", "educacion", "graduation-cap", "indigo"),
            "seguridad": ("Servicios Públicos & Seguridad", "seguridad", "shield", "sky"),
            "gastronomia": ("Gastronomía & Bares", "gastronomia", "utensils", "rose"),
            "cafe": ("Café & Pastelería", "cafe-pasteleria", "coffee", "amber"),
        }
        category_objs = {}
        for c_key, (c_name, c_slug, c_icon, c_badge) in cats.items():
            if not dry_run:
                obj, _ = Category.objects.get_or_create(
                    slug=c_slug,
                    defaults={"name": c_name, "icon": c_icon, "badge_color": c_badge}
                )
                category_objs[c_key] = obj

        imported_counts = {"ubicaciones": 0, "salud": 0, "educacion": 0, "seguridad": 0, "comercios": 0, "noticias": 0}

        # A2. Procesar Ubicaciones Importantes (Bomberos, Policía, Salud, Iglesias, Escuelas, Cívico, Clubes, Plazas -> Landmark)
        if target_category in ("all", "ubicaciones") and staging_files["ubicaciones"].exists():
            with open(staging_files["ubicaciones"], encoding="utf-8") as f:
                items = json.load(f)
            for it in items:
                zone = zones_map.get(it.get("zone_slug", "hurlingham"))
                if not dry_run:
                    Landmark.objects.update_or_create(
                        slug=it["slug"],
                        defaults={
                            "name": it["name"],
                            "landmark_type": it.get("landmark_type", "historico"),
                            "zone": zone,
                            "address": it.get("address", "Partido de Hurlingham"),
                            "latitude": Decimal(str(it["latitude"])),
                            "longitude": Decimal(str(it["longitude"])),
                            "description": it.get("description", ""),
                            "order": it.get("order", 50),
                        },
                    )
                imported_counts["ubicaciones"] += 1

        # B. Procesar Salud (CAPS)
        if target_category in ("all", "salud") and staging_files["salud"].exists():
            with open(staging_files["salud"], encoding="utf-8") as f:
                items = json.load(f)
            for it in items:
                name = it["name"]
                zone = zones_map.get(it.get("zone_slug", "hurlingham"))
                desc = f"{it.get('specialties', '')}. {it.get('hours', '')}. Contacto: {it.get('contact', '')}"
                if not dry_run:
                    biz, _ = Business.objects.update_or_create(
                        name=name,
                        defaults={
                            "entity_type": "comercio",
                            "category": category_objs.get("salud"),
                            "zone": zone,
                            "address": it.get("address", "Hurlingham"),
                            "hours_text": it.get("hours", "8 a 17 hs"),
                            "description": desc.strip(),
                            "website_url": it.get("source_url", ""),
                            "is_active": True,
                        }
                    )
                    for t in it.get("tags", []):
                        tag_obj, _ = Tag.objects.get_or_create(slug=slugify(t), defaults={"name": t.capitalize()})
                        biz.tags.add(tag_obj)
                imported_counts["salud"] += 1

        # C. Procesar Educación (Jardines)
        if target_category in ("all", "educacion") and staging_files["educacion"].exists():
            with open(staging_files["educacion"], encoding="utf-8") as f:
                items = json.load(f)
            for it in items:
                name = it["name"]
                zone = zones_map.get(it.get("zone_slug", "hurlingham"))
                if not dry_run:
                    biz, _ = Business.objects.update_or_create(
                        name=name,
                        defaults={
                            "entity_type": "comercio",
                            "category": category_objs.get("educacion"),
                            "zone": zone,
                            "address": it.get("details", "")[:120],
                            "hours_text": "Jornada Simple y Completa",
                            "description": it.get("details", ""),
                            "website_url": it.get("source_url", ""),
                            "is_active": True,
                        }
                    )
                    for t in it.get("tags", []):
                        tag_obj, _ = Tag.objects.get_or_create(slug=slugify(t), defaults={"name": t.capitalize()})
                        biz.tags.add(tag_obj)
                imported_counts["educacion"] += 1

        # D. Procesar Seguridad (Postas Policiales)
        if target_category in ("all", "seguridad") and staging_files["seguridad"].exists():
            with open(staging_files["seguridad"], encoding="utf-8") as f:
                items = json.load(f)
            for it in items:
                name = it["name"]
                zone = zones_map.get(it.get("zone_slug", "hurlingham"))
                if not dry_run:
                    biz, _ = Business.objects.update_or_create(
                        name=name,
                        defaults={
                            "entity_type": "comercio",
                            "category": category_objs.get("seguridad"),
                            "zone": zone,
                            "address": it.get("intersection", "Hurlingham"),
                            "hours_text": "Atención y monitoreo 24 hs",
                            "description": it.get("details", ""),
                            "website_url": it.get("source_url", ""),
                            "is_active": True,
                        }
                    )
                    for t in it.get("tags", []):
                        tag_obj, _ = Tag.objects.get_or_create(slug=slugify(t), defaults={"name": t.capitalize()})
                        biz.tags.add(tag_obj)
                imported_counts["seguridad"] += 1

        # E. Procesar Comercios & Gastronomía
        if target_category in ("all", "comercios") and staging_files["comercios"].exists():
            with open(staging_files["comercios"], encoding="utf-8") as f:
                items = json.load(f)
            for it in items:
                name = it["name"]
                zone = zones_map.get(it.get("zone_slug", "hurlingham"))
                cat_name = it.get("category_name", "Gastronomía & Bares")
                if not dry_run:
                    cat_obj, _ = Category.objects.get_or_create(
                        name=cat_name,
                        defaults={"icon": "store", "badge_color": "emerald"}
                    )
                    biz, _ = Business.objects.update_or_create(
                        name=name,
                        defaults={
                            "entity_type": it.get("entity_type", "comercio"),
                            "category": cat_obj,
                            "zone": zone,
                            "address": it.get("address", "Hurlingham"),
                            "hours_text": it.get("hours_text", ""),
                            "description": it.get("description", ""),
                            "is_active": True,
                        }
                    )
                    for t in it.get("tags", []):
                        tag_obj, _ = Tag.objects.get_or_create(slug=slugify(t), defaults={"name": t.capitalize()})
                        biz.tags.add(tag_obj)
                imported_counts["comercios"] += 1

        # F. Procesar Noticias
        if target_category in ("all", "noticias") and staging_files["noticias"].exists():
            with open(staging_files["noticias"], encoding="utf-8") as f:
                items = json.load(f)
            for it in items:
                title = it["title"]
                zone = zones_map.get(it.get("zone_slug")) if it.get("zone_slug") else None
                if not dry_run:
                    article, _ = NewsArticle.objects.update_or_create(
                        title=title,
                        defaults={
                            "summary": it.get("summary", ""),
                            "content": it.get("content", ""),
                            "source_name": it.get("source_name", "Medios Locales"),
                            "source_url": it.get("source_url", ""),
                            "zone": zone,
                            "is_published": True,
                            "published_at": timezone.now(),
                        }
                    )
                    for t in it.get("tags", []):
                        tag_obj, _ = Tag.objects.get_or_create(slug=slugify(t), defaults={"name": t.capitalize()})
                        article.tags.add(tag_obj)
                imported_counts["noticias"] += 1

        # Resumen final
        self.stdout.write(self.style.SUCCESS("✓ Proceso completado exitosamente."))
        for k, v in imported_counts.items():
            if v > 0:
                self.stdout.write(f"  • {k.capitalize()}: {v} procesados.")
