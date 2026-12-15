"""Utilidades geográficas locales basadas en los polígonos oficiales de Partido de Hurlingham."""

from __future__ import annotations

import json
import math
from functools import lru_cache
from pathlib import Path

from django.conf import settings

POLYGONS_PATH = Path(settings.BASE_DIR) / "static" / "data" / "locality_polygons.json"
GEOHASH_BASE32 = "0123456789bcdefghjkmnpqrstuvwxyz"


@lru_cache(maxsize=1)
def _load_locality_polygons() -> dict[str, list[list[list[float]]]]:
    if not POLYGONS_PATH.exists():
        return {}
    with open(POLYGONS_PATH, encoding="utf-8") as f:
        raw = json.load(f)
    return {slug: obj.get("rings", []) for slug, obj in raw.items()}


def _point_in_ring(lat: float, lon: float, ring: list[list[float]]) -> bool:
    inside = False
    j = len(ring) - 1
    for i in range(len(ring)):
        yi, xi = ring[i][0], ring[i][1]
        yj, xj = ring[j][0], ring[j][1]
        if ((yi > lat) != (yj > lat)) and (lon < (xj - xi) * (lat - yi) / (yj - yi + 1e-15) + xi):
            inside = not inside
        j = i
    return inside


def resolve_locality_slug(lat: float | None, lon: float | None) -> str | None:
    """Devuelve el slug canónico ('hurlingham', 'villa-tesei', 'morris') según polígono oficial OSM."""
    if lat is None or lon is None:
        return None
    flat, flon = float(lat), float(lon)
    for slug, rings in _load_locality_polygons().items():
        for ring in rings:
            if _point_in_ring(flat, flon, ring):
                return slug
    return None


def encode_geohash(lat: float | None, lon: float | None, precision: int = 7) -> str:
    """Codifica coordenadas (lat, lon) en geohash estándar Base32 (precision=7 ≈ manzana de ~150 m)."""
    if lat is None or lon is None:
        return ""
    flat, flon = float(lat), float(lon)
    lat_min, lat_max = -90.0, 90.0
    lon_min, lon_max = -180.0, 180.0
    idx = 0
    bit = 0
    even_bit = True
    chars: list[str] = []

    while len(chars) < precision:
        if even_bit:
            mid = (lon_min + lon_max) / 2.0
            if flon >= mid:
                idx = idx * 2 + 1
                lon_min = mid
            else:
                idx = idx * 2
                lon_max = mid
        else:
            mid = (lat_min + lat_max) / 2.0
            if flat >= mid:
                idx = idx * 2 + 1
                lat_min = mid
            else:
                idx = idx * 2
                lat_max = mid
        even_bit = not even_bit
        bit += 1
        if bit == 5:
            chars.append(GEOHASH_BASE32[idx])
            bit = 0
            idx = 0
    return "".join(chars)


def haversine_distance_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Distancia ortodrómica en metros entre dos coordenadas WGS84."""
    r = 6_371_000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2.0) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2.0) ** 2
    return 2.0 * r * math.asin(math.sqrt(a))
