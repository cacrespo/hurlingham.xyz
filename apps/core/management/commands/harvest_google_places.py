"""
Comando oficial para relevar comercios y profesionales de Google Maps usando
Google Places API (New) mediante una grilla sobre los polígonos del Partido de Hurlingham.

Requiere configurar la variable de entorno GOOGLE_MAPS_API_KEY (nunca guardar en el repo):
    export GOOGLE_MAPS_API_KEY="tu_clave_places_api"

Ejemplos:
    # Ver cuántas celdas y llamadas máximas hará SIN consumir API:
    uv run python manage.py harvest_google_places --preset=carnicerias --dry-run

    # Relevar carnicerías, verdulerías y odontólogos en todo el partido:
    uv run python manage.py harvest_google_places --preset=carnicerias
    uv run python manage.py harvest_google_places --preset=verdulerias
    uv run python manage.py harvest_google_places --preset=odontologos

    # Relevar solo Villa Tesei o un rubro personalizado:
    uv run python manage.py harvest_google_places --preset=odontologos --locality=villa-tesei
    uv run python manage.py harvest_google_places --query="ferretería" --category-name="Hogar, Deco & Bazar" \
        --tags="Ferreteria,Herramientas" --output="data/staging/servicios_esenciales.json"
"""

from __future__ import annotations

import json
import math
import os
import re
import time
import unicodedata
import urllib.error
import urllib.request
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError

from apps.core.geo import _load_locality_polygons, resolve_locality_slug

PLACES_TEXT_SEARCH_URL = "https://places.googleapis.com/v1/places:searchText"

LOCALITY_DISPLAY = {
    "hurlingham": "Hurlingham",
    "villa-tesei": "Villa Tesei",
    "morris": "W. C. Morris",
}

# En AMBA (área 11), los números locales de 8 dígitos que comienzan con 4 son líneas fijas
def _is_amba_landline(local_8_digits: str) -> bool:
    return local_8_digits.startswith("4")


def sanitize_google_website(url: str) -> tuple[str, str]:
    """Devuelve (instagram_handle, clean_website_url) filtrando redirects/redes."""
    u = (url or "").strip()
    if not u:
        return "", ""
    m = re.search(r"instagram\.com/([A-Za-z0-9._]+)/?", u, flags=re.I)
    if m and m.group(1).lower() not in ("p", "reel", "explore", "stories", "accounts"):
        return m.group(1).strip("@/"), ""
    low = u.lower()
    if any(
        bad in low
        for bad in (
            "l.instagram.com",
            "l.facebook.com",
            "facebook.com",
            "fb.com",
            "wa.me",
            "api.whatsapp.com",
            "whatsapp.com",
        )
    ):
        return "", ""
    u = re.sub(r"[?&](utm_[^&]*|fbclid=[^&]*|igsh=[^&]*|gclid=[^&]*)", "", u)
    u = u.rstrip("?&")
    if len(u) > 200:
        return "", ""
    return "", u

PRESETS: dict[str, dict[str, Any]] = {
    "carnicerias": {
        "query": "carnicería",
        "category_name": "Carnicerías & Verdulerías",
        "entity_type": "comercio",
        "tags": ["Carnicería"],
        "output": "data/staging/alimentos_barrio.json",
        "expected_keywords": ("carnic", "carne", "frigor", "granja", "poller", "chanch", "res", "corte", "vacun", "cerdo"),
        "expected_types": ("butcher_shop", "meat_store", "food_store", "grocery_store"),
        "excluded_types": ("supermarket", "hypermarket", "department_store", "restaurant"),
        "description_template": "Carnicería en {locality}.",
    },
    "verdulerias": {
        "query": "verdulería",
        "category_name": "Carnicerías & Verdulerías",
        "entity_type": "comercio",
        "tags": ["Verdulería", "Frutería"],
        "output": "data/staging/alimentos_barrio.json",
        "expected_keywords": ("verdul", "frut", "huerta", "mercado", "quinta", "verdura", "autoservicio"),
        "expected_types": ("produce_market", "market", "food_store", "grocery_store"),
        "excluded_types": ("supermarket", "hypermarket", "department_store", "restaurant"),
        "description_template": "Verdulería y frutería en {locality}.",
    },
    "odontologos": {
        "query": "odontólogo",
        "category_name": "Odontología",
        "entity_type": "profesional",
        "tags": ["Odontología", "Dentista"],
        "output": "data/staging/odontologia_salud.json",
        "expected_keywords": ("odont", "dental", "dentist", "ortodon", "implante", "sonrisa", "dra.", "dr."),
        "expected_types": ("dentist", "dental_clinic", "doctor", "health"),
        "excluded_types": ("pharmacy", "veterinary_care", "hospital"),
        "description_template": "Consultorio odontológico en {locality}.",
    },
}


@dataclass(frozen=True)
class GridCell:
    min_lat: float
    max_lat: float
    min_lon: float
    max_lon: float
    center_lat: float
    center_lon: float
    locality_hint: str


GENERIC_ONLY_NAMES = {
    "carniceria",
    "verduleria",
    "fruteria",
    "polleria",
    "granja",
    "almacen",
    "verduleria almacen",
    "almacen verduleria",
    "carniceria verduleria",
    "ferreteria",
    "cerrajeria",
    "veterinaria",
    "farmacia",
    "odontologo",
    "odontologia",
    "dentista",
    "peluqueria",
    "barberia",
    "panaderia",
    "pizzeria",
    "heladeria",
    "cafeteria",
    "restaurante",
    "kiosco",
    "maxikiosco",
    "libreria",
    "optica",
    "kinesiologia",
    "supermercado",
    "dietetica",
    "inmobiliaria",
    "pintureria",
    "corralon",
    "jugueteria",
    "gimnasio",
    "gomeria",
    "lavadero",
    "lavadero de autos",
    "taller",
    "taller mecanico",
    "algo mas",
    "casa",
    "mi casa",
    "local",
    "negocio",
    "comercio",
    "sin nombre",
    "test",
    "prueba",
}

PROFANITY_OR_TROLL_WORDS = {
    "choto",
    "chota",
    "pija",
    "pito",
    "verga",
    "culo",
    "concha",
    "puto",
    "puta",
    "putos",
    "putas",
    "boludo",
    "boluda",
    "pelotudo",
    "pelotuda",
    "forro",
    "mierda",
    "caca",
    "poronga",
    "garcha",
    "trola",
    "pajero",
    "coger",
    "cojer",
    "gilada",
    "vergas",
    "chupapija",
    "pijudo",
    "tetas",
    "orto",
    "cagada",
    "pene",
    "vagina",
    "falopa",
    "merca",
    "faso",
    "porro",
}


def is_suspicious_name(name: str) -> str | None:
    """Devuelve motivo si el nombre es troll, profano, genérico vacío o raro."""
    raw = (name or "").strip()
    norm = normalize_text(raw)
    if not norm:
        return "nombre vacío"
    if norm in GENERIC_ONLY_NAMES:
        return f"nombre genérico sin marca ({raw})"
    words = norm.split()
    if any(w in PROFANITY_OR_TROLL_WORDS for w in words):
        return f"nombre inapropiado/troll ({raw})"
    if len(norm.replace(" ", "")) < 3:
        return f"nombre demasiado corto ({raw})"
    if re.fullmatch(r"[\d\s\-]+", norm):
        return f"nombre solo numérico ({raw})"
    if re.search(r"\b(mi casa|casa de mi|lo de mi|prueba|testeo)\b", norm):
        return f"nombre personal/prueba ({raw})"
    return None


def normalize_text(value: str) -> str:
    value = unicodedata.normalize("NFKD", value or "")
    value = "".join(ch for ch in value if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()


def haversine_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371000.0
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon / 2) ** 2
    )
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def infer_whatsapp_from_phone(phone: str) -> str:
    digits = re.sub(r"\D+", "", phone or "")
    if not digits:
        return ""
    if digits.startswith("54911") and len(digits) == 13:
        return digits
    if digits.startswith("5411") and len(digits) == 12:
        local = digits[4:]
        return f"54911{local}" if not _is_amba_landline(local) else ""
    if digits.startswith("011") and len(digits) == 11:
        local = digits[3:]
        return f"54911{local}" if not _is_amba_landline(local) else ""
    if digits.startswith("11") and len(digits) == 10:
        local = digits[2:]
        return f"54911{local}" if not _is_amba_landline(local) else ""
    if digits.startswith("15") and len(digits) == 10:
        return f"54911{digits[2:]}"
    return ""


def clean_google_address(formatted_address: str, locality_slug: str) -> str:
    loc_name = LOCALITY_DISPLAY.get(locality_slug, "Hurlingham")
    if not formatted_address:
        return loc_name
    parts = [p.strip() for p in formatted_address.split(",") if p.strip()]
    # Quitar país, provincia y código postal argentino (ej. B1686 / B1688 / B1681)
    cleaned_parts: list[str] = []
    for p in parts:
        p_norm = normalize_text(p)
        if p_norm in ("argentina", "provincia de buenos aires", "buenos aires"):
            continue
        p_no_cp = re.sub(r"\b[A-Z]\d{4}[A-Z]{0,3}\b", "", p)
        p_no_cp = re.sub(r"^\s*16\d{2}\s+", "", p_no_cp).strip(" ,-")
        if not p_no_cp:
            continue
        # Evitar repetir el nombre de la localidad o partido si luego lo anexamos limpio
        if normalize_text(p_no_cp) in (
            "hurlingham",
            "villa tesei",
            "santo tesei",
            "william morris",
            "william c morris",
            "william case morris",
            "w c morris",
            "partido de hurlingham",
            "moron",
            "ituzaingo",
            "el palomar",
            "tres de febrero",
            "san miguel",
        ):
            continue
        cleaned_parts.append(p_no_cp)
    # Quedarse solo con calle + altura (evitando duplicados de calle tipo "Av. Vergara, Av. Vergara 2210")
    if len(cleaned_parts) >= 2 and any(ch.isdigit() for ch in cleaned_parts[1]) and not any(ch.isdigit() for ch in cleaned_parts[0]):
        street = cleaned_parts[1]
    else:
        street = cleaned_parts[0] if cleaned_parts else ""
    return f"{street}, {loc_name}" if street else loc_name


DAY_SHORT = {
    "lunes": "Lun",
    "martes": "Mar",
    "miércoles": "Mié",
    "miercoles": "Mié",
    "jueves": "Jue",
    "viernes": "Vie",
    "sábado": "Sáb",
    "sabado": "Sáb",
    "domingo": "Dom",
}


def compact_hours_string(raw_hours: str, max_len: int = 150) -> str:
    """Compacta 'lunes: 9:00–19:00 | martes: 9:00–19:00 | ...' en 'Lun a Vie 9:00–19:00 · Sáb ...' <= 150 chars."""
    if not raw_hours:
        return ""
    if " | " not in raw_hours:
        return raw_hours[:max_len]
    parts = [p.strip() for p in raw_hours.split(" | ") if p.strip()]
    parsed: list[tuple[str, str]] = []
    for p in parts:
        if ":" not in p:
            return raw_hours[:max_len]
        day_raw, sched = p.split(":", 1)
        day_short = DAY_SHORT.get(day_raw.strip().lower(), day_raw.strip()[:3].capitalize())
        parsed.append((day_short, sched.strip()))
    if not parsed:
        return raw_hours[:max_len]

    # Agrupar días consecutivos con el mismo horario
    groups: list[tuple[str, str, str]] = []  # (start_day, end_day, sched)
    for day, sched in parsed:
        if groups and groups[-1][2] == sched:
            groups[-1] = (groups[-1][0], day, sched)
        else:
            groups.append((day, day, sched))

    # Omitir días "Cerrado" si el texto compacto queda más claro y corto
    chunks = []
    for start, end, sched in groups:
        label = start if start == end else f"{start} a {end}"
        chunks.append(f"{label} {sched}")
    result = " · ".join(chunks)
    if len(result) > max_len:
        # Si sigue excediendo 150, omitir los bloques "Cerrado"
        open_chunks = [c for c in chunks if not c.endswith("Cerrado")]
        if open_chunks:
            result = " · ".join(open_chunks)
    if len(result) > max_len:
        result = result[: max_len - 1].rstrip(" ·,;") + "…"
    return result


def format_opening_hours(regular_hours: dict[str, Any] | None) -> str:
    if not regular_hours:
        return ""
    descs = regular_hours.get("weekdayDescriptions") or []
    if not descs:
        return ""
    raw = " | ".join(line.strip() for line in descs if line and line.strip())
    return compact_hours_string(raw, max_len=150)


def build_polygon_grid(
    *,
    step_meters: int = 1100,
    overlap_ratio: float = 0.15,
    locality: str | None = None,
) -> list[GridCell]:
    """Construye rectángulos solapados que cubren los polígonos oficiales del partido."""
    polygons = _load_locality_polygons()
    if not polygons:
        return []

    target_slugs = [locality] if locality else list(polygons.keys())
    lats: list[float] = []
    lons: list[float] = []
    for slug in target_slugs:
        for ring in polygons.get(slug, []):
            for pt in ring:
                lats.append(pt[0])
                lons.append(pt[1])

    if not lats:
        return []

    min_lat, max_lat = min(lats), max(lats)
    min_lon, max_lon = min(lons), max(lons)
    mid_lat = (min_lat + max_lat) / 2.0

    deg_lat = step_meters / 111_320.0
    deg_lon = step_meters / (111_320.0 * math.cos(math.radians(mid_lat)))
    pad_lat = deg_lat * overlap_ratio
    pad_lon = deg_lon * overlap_ratio

    cells: list[GridCell] = []
    lat = min_lat
    while lat < max_lat:
        lon = min_lon
        while lon < max_lon:
            c_min_lat = lat - pad_lat
            c_max_lat = lat + deg_lat + pad_lat
            c_min_lon = lon - pad_lon
            c_max_lon = lon + deg_lon + pad_lon
            center_lat = lat + deg_lat / 2.0
            center_lon = lon + deg_lon / 2.0

            # Incluir la celda si el centro o cualquiera de sus 4 esquinas/medios cae en el polígono
            sample_points = [
                (center_lat, center_lon),
                (lat, lon),
                (lat, lon + deg_lon),
                (lat + deg_lat, lon),
                (lat + deg_lat, lon + deg_lon),
                (center_lat, lon),
                (center_lat, lon + deg_lon),
                (lat, center_lon),
                (lat + deg_lat, center_lon),
            ]
            hit_slug = None
            for p_lat, p_lon in sample_points:
                resolved = resolve_locality_slug(p_lat, p_lon)
                if resolved and resolved in target_slugs:
                    hit_slug = resolved
                    break

            if hit_slug:
                cells.append(
                    GridCell(
                        min_lat=round(c_min_lat, 6),
                        max_lat=round(c_max_lat, 6),
                        min_lon=round(c_min_lon, 6),
                        max_lon=round(c_max_lon, 6),
                        center_lat=round(center_lat, 6),
                        center_lon=round(center_lon, 6),
                        locality_hint=hit_slug,
                    )
                )
            lon += deg_lon
        lat += deg_lat
    return cells


def search_places_cell(
    *,
    api_key: str,
    query: str,
    cell: GridCell,
    include_contact: bool = True,
    max_pages: int = 2,
    delay_seconds: float = 0.15,
) -> tuple[list[dict[str, Any]], int]:
    """Consulta Places API (New) searchText restringido al rectángulo de la celda."""
    fields = [
        "places.id",
        "places.displayName",
        "places.formattedAddress",
        "places.location",
        "places.businessStatus",
        "places.types",
        "places.primaryType",
        "nextPageToken",
    ]
    if include_contact:
        fields.extend(
            [
                "places.nationalPhoneNumber",
                "places.websiteUri",
                "places.regularOpeningHours.weekdayDescriptions",
                "places.userRatingCount",
            ]
        )

    headers = {
        "Content-Type": "application/json",
        "X-Goog-Api-Key": api_key,
        "X-Goog-FieldMask": ",".join(fields),
    }

    results: list[dict[str, Any]] = []
    calls = 0
    page_token: str | None = None

    for page_idx in range(max_pages):
        payload: dict[str, Any] = {
            "textQuery": query,
            "languageCode": "es",
            "regionCode": "AR",
            "pageSize": 20,
            "locationRestriction": {
                "rectangle": {
                    "low": {"latitude": cell.min_lat, "longitude": cell.min_lon},
                    "high": {"latitude": cell.max_lat, "longitude": cell.max_lon},
                }
            },
        }
        if page_token:
            payload["pageToken"] = page_token

        req = urllib.request.Request(
            PLACES_TEXT_SEARCH_URL,
            data=json.dumps(payload).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="ignore")
            raise CommandError(f"Error HTTP {exc.code} de Google Places API: {body[:400]}") from exc

        calls += 1
        results.extend(data.get("places", []))
        page_token = data.get("nextPageToken")
        if not page_token or page_idx + 1 >= max_pages:
            break
        time.sleep(delay_seconds)

    return results, calls


class Command(BaseCommand):
    help = "Releva comercios y profesionales desde Google Places API (New) en grilla sobre Partido de Hurlingham"

    def add_arguments(self, parser):
        parser.add_argument(
            "--preset",
            type=str,
            choices=sorted(PRESETS.keys()),
            help="Preset preconfigurado: carnicerias, verdulerias, odontologos",
        )
        parser.add_argument("--query", type=str, help="Texto de búsqueda si no usás --preset")
        parser.add_argument("--category-name", type=str, help="Nombre exacto de categoría para staging")
        parser.add_argument("--entity-type", type=str, default="comercio", help="comercio | profesional | institucion")
        parser.add_argument("--tags", type=str, default="", help="Tags separados por coma")
        parser.add_argument("--excluded-types", type=str, default="", help="primaryTypes excluidos separados por coma")
        parser.add_argument("--output", type=str, help="Ruta del JSON de staging destino")
        parser.add_argument(
            "--locality",
            type=str,
            choices=["hurlingham", "villa-tesei", "morris"],
            help="Limitar barrido a una sola localidad",
        )
        parser.add_argument(
            "--step-meters",
            type=int,
            default=1100,
            help="Tamaño de celda de la grilla en metros (default: 1100, menor = más denso)",
        )
        parser.add_argument(
            "--max-pages",
            type=int,
            default=2,
            help="Máximo de páginas (20 resultados c/u) por celda (1 a 3, default: 2)",
        )
        parser.add_argument(
            "--min-reviews",
            type=int,
            default=1,
            help="Mínimo de reseñas/comentarios en Google Maps para aceptar un lugar nuevo (default: 1; 0 desactiva)",
        )
        parser.add_argument(
            "--allow-no-contact",
            action="store_true",
            help="Permitir guardar lugares nuevos sin teléfono, WhatsApp, Instagram ni sitio web",
        )
        parser.add_argument(
            "--no-contact",
            action="store_true",
            help="No pedir teléfono/web/horarios (usa SKU Pro más económico)",
        )
        parser.add_argument(
            "--audit-report",
            type=str,
            default="",
            help="Archivo Markdown opcional para guardar lista de casos dudosos a validar",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Calcula la grilla y llamadas máximas SIN llamar a Google ni escribir archivos",
        )

    def _classify_doubt(
        self,
        place: dict[str, Any],
        *,
        expected_keywords: tuple[str, ...],
        expected_types: tuple[str, ...],
        excluded_types: tuple[str, ...],
    ) -> tuple[bool, list[str]]:
        """Devuelve (excluir, razones_duda) para separar ruido obvio y casos a validar."""
        name = (place.get("displayName") or {}).get("text", "")
        name_norm = normalize_text(name)
        types = set(place.get("types") or [])
        primary = place.get("primaryType") or ""

        if primary in excluded_types:
            return True, [f"primaryType excluido ({primary})"]

        reasons: list[str] = []
        has_kw = any(kw in name_norm for kw in expected_keywords) if expected_keywords else True
        has_type = bool(types.intersection(expected_types)) or (primary in expected_types) if expected_types else True

        if not has_kw and not has_type:
            reasons.append(f"nombre y tipo no coinciden explícitamente (primaryType={primary or 'N/A'})")
        if types.intersection(excluded_types):
            reasons.append(f"comparte tipo amplio ({', '.join(sorted(types.intersection(excluded_types)))})")
        if not place.get("nationalPhoneNumber") and not place.get("regularOpeningHours"):
            reasons.append("sin teléfono ni horarios en Google")

        return False, reasons

    def handle(self, *args, **options):
        preset_key = options.get("preset")
        cfg = dict(PRESETS[preset_key]) if preset_key else {}

        query = options.get("query") or cfg.get("query")
        category_name = options.get("category_name") or cfg.get("category_name")
        entity_type = cfg.get("entity_type") or options.get("entity_type") or "comercio"
        output_path = Path(options.get("output") or cfg.get("output") or "")
        tags = (
            [t.strip() for t in options["tags"].split(",") if t.strip()]
            if options.get("tags")
            else list(cfg.get("tags", []))
        )
        expected_keywords = tuple(cfg.get("expected_keywords", ()))
        expected_types = tuple(cfg.get("expected_types", ()))
        cli_excluded = tuple(t.strip() for t in (options.get("excluded_types") or "").split(",") if t.strip())
        excluded_types = tuple(set(cfg.get("excluded_types", ())) | set(cli_excluded) | {"shopping_mall"})
        desc_tpl = cfg.get("description_template", "{category} en {locality}.")

        if not query or not category_name or not str(output_path):
            raise CommandError("Indicá --preset=<carnicerias|verdulerias|odontologos> o --query, --category-name y --output.")

        locality = options.get("locality")
        step_meters = max(400, int(options["step_meters"]))
        max_pages = max(1, min(3, int(options["max_pages"])))
        min_reviews = max(0, int(options.get("min_reviews", 1)))
        require_contact = not bool(options.get("allow_no_contact", False))
        include_contact = not bool(options["no_contact"])
        dry_run = bool(options["dry_run"])

        cells = build_polygon_grid(step_meters=step_meters, locality=locality)
        by_loc = Counter(c.locality_hint for c in cells)
        self.stdout.write(
            self.style.NOTICE(
                f"🗺️  Grilla calculada para '{query}': {len(cells)} celdas "
                f"(step={step_meters}m, max_pages={max_pages}, max_calls≈{len(cells) * max_pages}) | {dict(by_loc)}"
            )
        )

        if dry_run:
            self.stdout.write(
                self.style.SUCCESS(
                    f"✓ Dry-run OK. SKU estimado: {'Enterprise (con teléfono/horarios)' if include_contact else 'Pro (solo ubicación)'}. "
                    f"Destino: {output_path}"
                )
            )
            return

        api_key = os.environ.get("GOOGLE_MAPS_API_KEY", "").strip()
        if not api_key:
            raise CommandError(
                "Falta la variable de entorno GOOGLE_MAPS_API_KEY.\n"
                "Generá una clave en Google Cloud Console con 'Places API (New)' habilitada y ejecutá:\n"
                "  export GOOGLE_MAPS_API_KEY='tu_clave'\n"
                "  uv run python manage.py harvest_google_places --preset=" + (preset_key or "carnicerias")
            )

        # Cargar todos los staging existentes (por archivo) para enriquecimiento y deduplicación general
        staging_dir = Path("data/staging")
        other_staging_files: dict[Path, list[dict[str, Any]]] = {}
        dirty_other_files: set[Path] = set()
        if staging_dir.exists():
            for p in sorted(staging_dir.glob("*.json")):
                if p.resolve() == output_path.resolve() or p.name in (
                    "ubicaciones_importantes.json",
                    "noticias_locales.json",
                    "deprecations.json",
                ):
                    continue
                try:
                    other_staging_files[p] = json.loads(p.read_text(encoding="utf-8"))
                except Exception:
                    continue

        output_items: list[dict[str, Any]] = []
        if output_path.exists():
            output_items = json.loads(output_path.read_text(encoding="utf-8"))

        raw_places_by_id: dict[str, dict[str, Any]] = {}
        total_calls = 0

        for idx, cell in enumerate(cells, start=1):
            places, calls = search_places_cell(
                api_key=api_key,
                query=query,
                cell=cell,
                include_contact=include_contact,
                max_pages=max_pages,
            )
            total_calls += calls
            for pl in places:
                pid = pl.get("id")
                if pid and pid not in raw_places_by_id:
                    raw_places_by_id[pid] = pl
            self.stdout.write(
                f"  [{idx:02d}/{len(cells):02d}] {cell.locality_hint:11s} -> +{len(places):2d} resultados "
                f"(únicos acumulados: {len(raw_places_by_id)})"
            )
            time.sleep(0.12)

        added = 0
        enriched = 0
        skipped_closed = 0
        skipped_outside = 0
        skipped_excluded = 0
        skipped_no_reviews = 0
        skipped_suspicious = 0
        skipped_duplicate = 0
        doubtful_rows: list[dict[str, Any]] = []

        def find_matching_item(
            items: list[dict[str, Any]], name_norm: str, lat: float, lon: float
        ) -> dict[str, Any] | None:
            for ex in items:
                ex_name = normalize_text(ex.get("name", ""))
                if not ex_name:
                    continue
                if ex_name == name_norm:
                    return ex
                ex_lat, ex_lon = ex.get("latitude"), ex.get("longitude")
                if ex_lat is not None and ex_lon is not None:
                    dist = haversine_meters(lat, lon, float(ex_lat), float(ex_lon))
                    if dist <= 35:
                        # Misma ubicación exacta y al menos una palabra significativa en común
                        w1 = {w for w in name_norm.split() if len(w) >= 4}
                        w2 = {w for w in ex_name.split() if len(w) >= 4}
                        if w1 and w2 and (w1 & w2):
                            return ex
            return None

        for pl in raw_places_by_id.values():
            status = pl.get("businessStatus") or "OPERATIONAL"
            if status != "OPERATIONAL":
                skipped_closed += 1
                continue

            loc = pl.get("location") or {}
            lat, lon = loc.get("latitude"), loc.get("longitude")
            if lat is None or lon is None:
                skipped_outside += 1
                continue

            zone_slug = resolve_locality_slug(lat, lon)
            if not zone_slug or (locality and zone_slug != locality):
                skipped_outside += 1
                continue

            exclude, doubt_reasons = self._classify_doubt(
                pl,
                expected_keywords=expected_keywords,
                expected_types=expected_types,
                excluded_types=excluded_types,
            )
            if exclude:
                skipped_excluded += 1
                continue

            name = ((pl.get("displayName") or {}).get("text") or "").strip()
            if not name:
                continue
            if is_suspicious_name(name):
                skipped_suspicious += 1
                continue
            name_norm = normalize_text(name)
            phone = (pl.get("nationalPhoneNumber") or "").strip()
            whatsapp = infer_whatsapp_from_phone(phone)
            instagram, website = sanitize_google_website(pl.get("websiteUri") or "")
            hours = format_opening_hours(pl.get("regularOpeningHours"))
            address = clean_google_address(pl.get("formattedAddress") or "", zone_slug)

            # 1. Revisar si ya existe en el archivo destino -> enriquecer campos vacíos
            existing = find_matching_item(output_items, name_norm, lat, lon)
            if existing is not None:
                changed = False
                if phone and not existing.get("phone"):
                    existing["phone"] = phone
                    changed = True
                if whatsapp and not existing.get("whatsapp"):
                    existing["whatsapp"] = whatsapp
                    changed = True
                if instagram and not existing.get("instagram"):
                    existing["instagram"] = instagram
                    changed = True
                if website and not existing.get("website_url"):
                    existing["website_url"] = website
                    changed = True
                if hours and not existing.get("hours_text"):
                    existing["hours_text"] = hours
                    changed = True
                for t in tags:
                    if t not in existing.get("tags", []):
                        existing.setdefault("tags", []).append(t)
                        changed = True
                if changed:
                    enriched += 1
                else:
                    skipped_duplicate += 1
                continue

            # 2. Revisar si ya existe en otro staging file -> enriquecer también de forma general
            matched_other = None
            matched_other_path = None
            for other_path, other_items in other_staging_files.items():
                found = find_matching_item(other_items, name_norm, lat, lon)
                if found is not None:
                    matched_other = found
                    matched_other_path = other_path
                    break
            if matched_other is not None and matched_other_path is not None:
                changed = False
                if phone and not matched_other.get("phone"):
                    matched_other["phone"] = phone
                    changed = True
                if whatsapp and not matched_other.get("whatsapp"):
                    matched_other["whatsapp"] = whatsapp
                    changed = True
                if instagram and not matched_other.get("instagram"):
                    matched_other["instagram"] = instagram
                    changed = True
                if website and not matched_other.get("website_url"):
                    matched_other["website_url"] = website
                    changed = True
                if hours and not matched_other.get("hours_text"):
                    matched_other["hours_text"] = hours
                    changed = True
                if changed:
                    dirty_other_files.add(matched_other_path)
                    enriched += 1
                else:
                    skipped_duplicate += 1
                continue

            loc_display = LOCALITY_DISPLAY[zone_slug]
            # Exigir al menos min_reviews reseñas en Google Maps para aceptar lugares nuevos
            rating_count = int(pl.get("userRatingCount") or 0)
            if include_contact and min_reviews > 0 and rating_count < min_reviews:
                skipped_no_reviews += 1
                continue
            # Exigir al menos un canal de contacto (teléfono, WhatsApp, Instagram o web)
            if include_contact and require_contact and not any((phone, whatsapp, instagram, website)):
                skipped_excluded += 1
                continue
            # Descartar pines fantasma sin dirección real (solo localidad) y sin teléfono ni horarios
            if address == loc_display and not phone and not hours:
                skipped_excluded += 1
                continue
            record = {
                "name": name,
                "category_name": category_name,
                "entity_type": entity_type,
                "zone_slug": zone_slug,
                "address": address,
                "phone": phone,
                "whatsapp": whatsapp,
                "instagram": instagram,
                "website_url": website,
                "hours_text": hours,
                "description": desc_tpl.format(category=category_name, locality=loc_display),
                "has_delivery": False,
                "verification_status": "auto",
                "tags": list(tags),
                "latitude": round(float(lat), 6),
                "longitude": round(float(lon), 6),
            }
            output_items.append(record)
            added += 1

            if doubt_reasons:
                doubtful_rows.append(
                    {
                        "name": name,
                        "zone_slug": zone_slug,
                        "address": address,
                        "lat": record["latitude"],
                        "lon": record["longitude"],
                        "reasons": doubt_reasons,
                    }
                )

        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(output_items, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        for dirty_path in sorted(dirty_other_files):
            dirty_path.write_text(
                json.dumps(other_staging_files[dirty_path], ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )

        if options.get("audit_report") and doubtful_rows:
            report_path = Path(options["audit_report"])
            report_path.parent.mkdir(parents=True, exist_ok=True)
            lines = [
                f"# Casos dudosos para validar — {query} ({len(doubtful_rows)} registros)",
                "",
                "| Nombre | Localidad | Dirección | Coordenadas | Motivo |",
                "|---|---|---|---|---|",
            ]
            for d in doubtful_rows:
                lines.append(
                    f"| {d['name']} | {d['zone_slug']} | {d['address']} | "
                    f"{d['lat']}, {d['lon']} | {'; '.join(d['reasons'])} |"
                )
            report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
            self.stdout.write(self.style.WARNING(f"📋 Reporte de casos dudosos guardado en {report_path}"))

        zones_summary = Counter(x.get("zone_slug", "?") for x in output_items)
        self.stdout.write(
            self.style.SUCCESS(
                f"✓ Listo ({total_calls} llamadas API, {len(raw_places_by_id)} únicos crudos): "
                f"+{added} nuevos, {enriched} enriquecidos, {skipped_duplicate} duplicados, "
                f"{skipped_closed} cerrados, {skipped_outside} fuera del partido, "
                f"{skipped_no_reviews} sin reseñas, {skipped_suspicious} nombres raros, {skipped_excluded} excluidos.\n"
                f"  Total en {output_path}: {len(output_items)} | Localidades: {dict(zones_summary)} | Dudosos: {len(doubtful_rows)}"
            )
        )
