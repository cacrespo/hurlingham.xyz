"""
Comando para inspeccionar e importar datos curados de data/staging hacia la base de datos.

Por defecto opera en MODO SEGURO (solo agrega registros nuevos con get_or_create, sin
sobrescribir ediciones hechas en producción desde el Django Admin). Usar --update-existing
solo cuando se quiera resincronizar registros ya existentes desde los JSON de staging.

Uso:
    python manage.py import_staged_data --list
    python manage.py import_staged_data --dry-run
    python manage.py import_staged_data [--category=all|ubicaciones|comercios|deportes|automotor|farmacias|bien|cultura|servicios|alimentos|odontologia|rubros|noticias]
    python manage.py import_staged_data --category=automotor --update-existing
"""

import hashlib
import json
from contextlib import nullcontext
from decimal import Decimal
from pathlib import Path

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone
from django.utils.text import slugify

from apps.core.geo import resolve_locality_slug
from apps.core.models import DataSyncState
from apps.directory.models import Business, Category, Tag, Zone
from apps.map_hub.models import Landmark
from apps.news.models import NewsArticle

STAGING_DIR = Path("data/staging")


def compute_staging_hash(staging_dir: Path) -> str:
    """Calcula un SHA-256 determinístico de todos los archivos JSON en staging_dir."""
    hasher = hashlib.sha256()
    for path in sorted(staging_dir.glob("*.json")):
        hasher.update(path.name.encode("utf-8"))
        hasher.update(b"\0")
        hasher.update(path.read_bytes())
        hasher.update(b"\0")
    return hasher.hexdigest()


class Command(BaseCommand):
    help = "Inspecciona y vuelca datos curados en data/staging hacia la base de datos (modo seguro por defecto)"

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
            "--update-existing",
            action="store_true",
            help="Sobrescribe registros existentes (por defecto solo crea nuevos para proteger ediciones de producción)",
        )
        parser.add_argument(
            "--sync-if-changed",
            action="store_true",
            help="Modo Zero-SSH para entrypoint: sincroniza solo si cambió el hash SHA-256 de data/staging, protegiendo fichas bloqueadas/owner",
        )
        parser.add_argument(
            "--category",
            type=str,
            default="all",
            help="Filtrar por conjunto: all, ubicaciones, comercios, deportes, automotor, farmacias, bien, cultura, servicios, alimentos, odontologia, rubros, noticias",
        )
        parser.add_argument(
            "--staging-dir",
            type=str,
            default=str(STAGING_DIR),
            help="Directorio de staging alternativo (útil para tests)",
        )

    def _resolve_zone(self, item: dict, zones_map: dict[str, Zone]) -> Zone | None:
        zone_slug = item.get("zone_slug")
        if not zone_slug and item.get("latitude") is not None and item.get("longitude") is not None:
            zone_slug = resolve_locality_slug(item["latitude"], item["longitude"])
        return zones_map.get(zone_slug) if zone_slug else zones_map.get("hurlingham")

    def _upsert(
        self,
        model,
        lookup: dict,
        defaults: dict,
        *,
        update_existing: bool,
        respect_locks: bool = False,
    ):
        existing = model.objects.filter(**lookup).first()
        if existing is not None:
            if not update_existing:
                return existing, "skipped"
            if respect_locks and (
                getattr(existing, "locked_from_staging", False)
                or getattr(existing, "verification_status", "") == "owner"
            ):
                return existing, "skipped"
            for field, value in defaults.items():
                setattr(existing, field, value)
            existing.save()
            return existing, "updated"
        obj = model.objects.create(**lookup, **defaults)
        return obj, "created"

    def handle(self, *args, **options):
        show_list = options["list"]
        dry_run = options["dry_run"]
        sync_if_changed = options["sync_if_changed"]
        update_existing = options["update_existing"] or sync_if_changed
        respect_locks = sync_if_changed
        target_category = options["category"].lower()
        staging_dir = Path(options["staging_dir"])

        if not staging_dir.exists():
            self.stdout.write(self.style.ERROR(f"No se encontró el directorio {staging_dir}."))
            return

        current_hash = compute_staging_hash(staging_dir) if sync_if_changed else ""
        if sync_if_changed and not show_list:
            state = DataSyncState.objects.filter(key="staging").first()
            if state and state.content_hash == current_hash:
                self.stdout.write(
                    self.style.SUCCESS(
                        f"✓ Sin cambios en {staging_dir} (hash {current_hash[:12]}); sincronización omitida."
                    )
                )
                return

        staging_files = {
            "ubicaciones": staging_dir / "ubicaciones_importantes.json",
            "comercios": staging_dir / "comercios_gastronomia.json",
            "deportes": staging_dir / "canchas_deportes.json",
            "automotor": staging_dir / "automotor_talleres.json",
            "farmacias": staging_dir / "farmacias_salud.json",
            "bien": staging_dir / "bien_de_hurlingham.json",
            "cultura": staging_dir / "cultura_danza.json",
            "servicios": staging_dir / "servicios_esenciales.json",
            "alimentos": staging_dir / "alimentos_barrio.json",
            "odontologia": staging_dir / "odontologia_salud.json",
            "rubros": staging_dir / "rubros_ciudad.json",
            "noticias": staging_dir / "noticias_locales.json",
        }

        # 1. Modo Lista / Resumen
        if show_list:
            self.stdout.write(self.style.NOTICE(f"📦 Conjuntos de datos curados en {staging_dir}/:"))
            total_items = 0
            for key, path in staging_files.items():
                if path.exists():
                    try:
                        with open(path, encoding="utf-8") as f:
                            data = json.load(f)
                        count = len(data)
                        total_items += count
                        self.stdout.write(f"  • {key.upper()} ({path.name}): {count} registros")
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
        elif update_existing:
            self.stdout.write(self.style.WARNING("⚠️  Modo --update-existing: se actualizarán registros existentes."))
        else:
            self.stdout.write(
                self.style.NOTICE("🚀 Modo seguro (solo nuevos): los registros existentes en DB no serán modificados.")
            )

        zones_map = {z.slug: z for z in Zone.objects.all()}

        cats = {
            "salud": ("Salud & Farmacias", "salud", "heart-pulse", "emerald"),
            "educacion": ("Educación & Cursos", "educacion", "graduation-cap", "indigo"),
            "seguridad": ("Servicios Públicos & Seguridad", "seguridad", "shield", "sky"),
            "gastronomia": ("Gastronomía & Bares", "gastronomia", "utensils", "rose"),
            "cafe": ("Café & Pastelería", "cafe-pasteleria", "coffee", "amber"),
            "deportes": ("Deportes & Canchas", "deportes-canchas", "trophy", "emerald"),
            "automotor": ("Automotor & Talleres", "automotor", "car", "amber"),
            "hogar": ("Hogar, Deco & Bazar", "hogar-deco-bazar", "home", "teal"),
            "indumentaria": ("Indumentaria & Accesorios", "indumentaria-accesorios", "shirt", "purple"),
            "artesanias": ("Artesanías & Regalos", "artesanias-regalos", "gift", "pink"),
            "infancias": ("Infancias & Juguetes", "infancias-juguetes", "smile", "sky"),
            "belleza": ("Belleza & Bienestar", "belleza-bienestar", "sparkles", "rose"),
            "servicios": ("Servicios & Oficios", "servicios-oficios", "wrench", "slate"),
            "mascotas": ("Mascotas & Veterinarias", "mascotas-veterinarias", "paw-print", "emerald"),
            "alimentos": ("Carnicerías & Verdulerías", "carnicerias-verdulerias", "shopping-basket", "emerald"),
            "almacenes": ("Almacenes & Supermercados", "almacenes-supermercados", "shopping-cart", "emerald"),
            "odontologia": ("Odontología", "odontologia", "heart-pulse", "sky"),
            "emprendimientos": ("Emprendimientos Locales", "emprendimientos-locales", "store", "amber"),
        }

        stats = {k: {"created": 0, "updated": 0, "skipped": 0} for k in staging_files}

        ctx = nullcontext() if dry_run else transaction.atomic()
        with ctx:
            category_objs = {}
            category_by_name = {}
            if not dry_run:
                for c_key, (c_name, c_slug, c_icon, c_badge) in cats.items():
                    obj, _ = Category.objects.get_or_create(
                        slug=c_slug,
                        defaults={"name": c_name, "icon": c_icon, "badge_color": c_badge},
                    )
                    category_objs[c_key] = obj
                    category_by_name[c_name] = obj

            # A. Ubicaciones Importantes -> Landmark
            if target_category in ("all", "ubicaciones") and staging_files["ubicaciones"].exists():
                with open(staging_files["ubicaciones"], encoding="utf-8") as f:
                    items = json.load(f)
                for it in items:
                    zone = self._resolve_zone(it, zones_map)
                    if dry_run:
                        exists = Landmark.objects.filter(slug=it["slug"]).exists()
                        status = ("updated" if update_existing else "skipped") if exists else "created"
                    else:
                        _, status = self._upsert(
                            Landmark,
                            {"slug": it["slug"]},
                            {
                                "name": it["name"],
                                "landmark_type": it.get("landmark_type", "historico"),
                                "zone": zone,
                                "address": it.get("address", "Hurlingham"),
                                "latitude": Decimal(str(it["latitude"])),
                                "longitude": Decimal(str(it["longitude"])),
                                "description": it.get("description", ""),
                                "year_established": it.get("year_established"),
                                "order": it.get("order", 50),
                                "verification_status": it.get("verification_status", "team"),
                                "verified_at": timezone.localdate(),
                            },
                            update_existing=update_existing,
                            respect_locks=respect_locks,
                        )
                    stats["ubicaciones"][status] += 1

            # B. Comercios, Deportes & Canchas, Automotor & Talleres, Salud & Farmacias, Bien de Hurlingham -> Business
            for biz_key, default_cat, default_cat_key in (
                ("comercios", "Gastronomía & Bares", "gastronomia"),
                ("deportes", "Deportes & Canchas", "deportes"),
                ("automotor", "Automotor & Talleres", "automotor"),
                ("farmacias", "Salud & Farmacias", "salud"),
                ("bien", "Emprendimientos Locales", "emprendimientos"),
                ("cultura", "Educación & Cursos", "educacion"),
                ("servicios", "Servicios & Oficios", "servicios"),
                ("alimentos", "Carnicerías & Verdulerías", "alimentos"),
                ("odontologia", "Odontología", "odontologia"),
                ("rubros", "Servicios & Oficios", "servicios"),
            ):
                if target_category in ("all", biz_key) and staging_files[biz_key].exists():
                    with open(staging_files[biz_key], encoding="utf-8") as f:
                        items = json.load(f)
                    for it in items:
                        name = it["name"]
                        zone = self._resolve_zone(it, zones_map)
                        cat_name = it.get("category_name", default_cat)
                        if dry_run:
                            exists = Business.objects.filter(name=name).exists()
                            status = ("updated" if update_existing else "skipped") if exists else "created"
                        else:
                            cat_obj = category_by_name.get(cat_name)
                            if cat_obj is None:
                                cat_obj = (
                                    category_objs.get(default_cat_key)
                                    if cat_name == default_cat and default_cat_key in category_objs
                                    else None
                                )
                            if cat_obj is None:
                                cat_obj = Category.objects.filter(name=cat_name).first()
                            if cat_obj is None:
                                cat_obj, _ = Category.objects.get_or_create(
                                    slug=slugify(cat_name),
                                    defaults={"name": cat_name, "icon": "store", "badge_color": "emerald"},
                                )
                                category_by_name[cat_name] = cat_obj
                            defaults = {
                                "entity_type": it.get("entity_type", "comercio"),
                                "category": cat_obj,
                                "zone": zone,
                                "address": it.get("address", "Hurlingham"),
                                "phone": it.get("phone", ""),
                                "whatsapp": it.get("whatsapp", ""),
                                "instagram": it.get("instagram", ""),
                                "website_url": it.get("website_url", ""),
                                "subsite_url": it.get("subsite_url", ""),
                                "hours_text": it.get("hours_text", ""),
                                "description": it.get("description", ""),
                                "has_delivery": bool(it.get("has_delivery", False)),
                                "is_featured": bool(it.get("is_featured", False)),
                                "is_verified": bool(it.get("is_verified", False)),
                                "verification_status": it.get("verification_status", "team"),
                                "verified_at": timezone.localdate(),
                                "is_active": True,
                            }
                            if it.get("latitude") is not None and it.get("longitude") is not None:
                                defaults["latitude"] = Decimal(str(it["latitude"]))
                                defaults["longitude"] = Decimal(str(it["longitude"]))
                            biz, status = self._upsert(
                                Business,
                                {"name": name},
                                defaults,
                                update_existing=update_existing,
                                respect_locks=respect_locks,
                            )
                            if status in ("created", "updated"):
                                for t in it.get("tags", []):
                                    tag_obj, _ = Tag.objects.get_or_create(
                                        slug=slugify(t),
                                        defaults={"name": t.capitalize()},
                                    )
                                    biz.tags.add(tag_obj)
                        stats[biz_key][status] += 1

            # C. Noticias -> NewsArticle
            if target_category in ("all", "noticias") and staging_files["noticias"].exists():
                with open(staging_files["noticias"], encoding="utf-8") as f:
                    items = json.load(f)
                for it in items:
                    title = it["title"]
                    zone = zones_map.get(it.get("zone_slug")) if it.get("zone_slug") else None
                    if dry_run:
                        exists = NewsArticle.objects.filter(title=title).exists()
                        status = ("updated" if update_existing else "skipped") if exists else "created"
                    else:
                        article, status = self._upsert(
                            NewsArticle,
                            {"title": title},
                            {
                                "summary": it.get("summary", ""),
                                "content": it.get("content", ""),
                                "source_name": it.get("source_name", "Medios Locales"),
                                "source_url": it.get("source_url", ""),
                                "zone": zone,
                                "is_published": True,
                                "published_at": timezone.now(),
                            },
                            update_existing=update_existing,
                        )
                        if status in ("created", "updated"):
                            for t in it.get("tags", []):
                                tag_obj, _ = Tag.objects.get_or_create(
                                    slug=slugify(t),
                                    defaults={"name": t.capitalize()},
                                )
                                article.tags.add(tag_obj)
                    stats["noticias"][status] += 1

            # D. Bajas / fusiones declarativas reversibles (soft-delete: is_active=False)
            deprecations_path = staging_dir / "deprecations.json"
            deactivated_count = 0
            if target_category == "all" and deprecations_path.exists():
                dep_data = json.loads(deprecations_path.read_text(encoding="utf-8"))
                biz_names = dep_data.get("businesses", []) if isinstance(dep_data, dict) else []
                for dep_name in biz_names:
                    qs = Business.objects.filter(name=dep_name, is_active=True)
                    if respect_locks:
                        qs = qs.filter(locked_from_staging=False).exclude(verification_status="owner")
                    if dry_run:
                        deactivated_count += qs.count()
                    else:
                        deactivated_count += qs.update(is_active=False)

            if sync_if_changed and not dry_run:
                summary_parts = [
                    f"{k}:{s['created']}+/{s['updated']}~/{s['skipped']}="
                    for k, s in stats.items()
                    if (s["created"] + s["updated"] + s["skipped"]) > 0
                ]
                if deactivated_count:
                    summary_parts.append(f"bajas:{deactivated_count}")
                DataSyncState.objects.update_or_create(
                    key="staging",
                    defaults={
                        "content_hash": current_hash,
                        "summary": ", ".join(summary_parts),
                    },
                )

        self.stdout.write(self.style.SUCCESS("✓ Proceso completado exitosamente."))
        for k, s in stats.items():
            total = s["created"] + s["updated"] + s["skipped"]
            if total > 0:
                self.stdout.write(
                    f"  • {k.capitalize()}: {s['created']} creados, "
                    f"{s['updated']} actualizados, {s['skipped']} omitidos."
                )
        if deactivated_count:
            self.stdout.write(f"  • Bajas declarativas (soft-delete): {deactivated_count} desactivados.")
