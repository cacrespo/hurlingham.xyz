"""Utilidades geográficas locales basadas en los polígonos oficiales de Partido de Hurlingham."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from django.conf import settings

POLYGONS_PATH = Path(settings.BASE_DIR) / "static" / "data" / "locality_polygons.json"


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
