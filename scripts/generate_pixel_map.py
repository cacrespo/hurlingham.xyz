#!/usr/bin/env python3
"""
Generador del Mapa Pixel Art HD 16-bit de Hurlingham (Día y Noche).

Alta definición (~8.8 m/px, ~1164x1256 px) basada 100% en cartografía real de
OpenStreetMap (hurlingham_raw.osm) y el límite oficial del partido
(hurlingham_boundary_real.geojson) en proyección métrica conforme 1:1 (EPSG:3857).

Incluye:
  - 1.940+ manzanas urbanas reales con textura pixel art 2.5D
  - 2.200+ huellas reales de edificios OSM rasterizadas con relieve y luces nocturnas
  - Predios verdes reales (Hurlingham Club, Golf Goodyear, INTA/Reserva, 75+ plazas)
  - Cursos de agua reales (Río Reconquista, Arroyo Morón, Arroyo Forleti, lagunas)
  - Ferrocarriles FC San Martín y FC Urquiza con durmientes y trazas animables
  - Extracción automática de 600+ calles, avenidas, plazas y clubes reales con ángulo

Genera:
  - static/img/hurlingham_pixel_day.png
  - static/img/hurlingham_pixel_night.png
  - static/data/pixel_map_meta.json
  - static/data/pixel_map_labels.json
"""

import json
import math
import struct
import xml.etree.ElementTree as ET
import zlib
from collections import defaultdict
from pathlib import Path

import numpy as np
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import polygonize, unary_union

BASE_DIR = Path(__file__).resolve().parent.parent
ORIGIN_SHIFT = 20037508.342789244


def to_meters(lng: float, lat: float) -> tuple[float, float]:
    xm = lng * ORIGIN_SHIFT / 180.0
    ym = math.log(math.tan((90.0 + lat) * math.pi / 360.0)) / (math.pi / 180.0)
    ym = ym * ORIGIN_SHIFT / 180.0
    return xm, ym


def meters_to_latlng(xm: float, ym: float) -> tuple[float, float]:
    lng = (xm / ORIGIN_SHIFT) * 180.0
    lat = math.degrees(2.0 * math.atan(math.exp((ym / ORIGIN_SHIFT) * math.pi)) - math.pi / 2.0)
    return lat, lng


def write_png(path: Path, rgb: np.ndarray) -> None:
    """Escribe un array numpy (H, W, 3) uint8 como PNG RGB estándar sin PIL."""
    height, width, channels = rgb.shape
    assert channels == 3 and rgb.dtype == np.uint8

    def png_chunk(chunk_type: bytes, data: bytes) -> bytes:
        chunk = chunk_type + data
        return struct.pack(">I", len(data)) + chunk + struct.pack(">I", zlib.crc32(chunk) & 0xFFFFFFFF)

    raw = np.concatenate([np.zeros((height, 1), dtype=np.uint8), rgb.reshape(height, width * 3)], axis=1)
    compressed = zlib.compress(raw.tobytes(), level=9)
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)

    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n")
        f.write(png_chunk(b"IHDR", ihdr))
        f.write(png_chunk(b"IDAT", compressed))
        f.write(png_chunk(b"IEND", b""))


def rasterize_polygon(mask: np.ndarray, pts: list[tuple[float, float]], value: int = 1) -> None:
    """Scanline fill rápido de un polígono sobre una máscara 2D numpy."""
    if len(pts) < 3:
        return
    h, w = mask.shape
    xs = np.array([p[0] for p in pts], dtype=np.float64)
    ys = np.array([p[1] for p in pts], dtype=np.float64)

    y_min = max(0, int(math.floor(ys.min())))
    y_max = min(h - 1, int(math.ceil(ys.max())))
    if y_min > y_max:
        return

    x0 = xs
    y0 = ys
    x1 = np.roll(xs, -1)
    y1 = np.roll(ys, -1)

    for y in range(y_min, y_max + 1):
        yc = y + 0.5
        cond = (y0 <= yc) != (y1 <= yc)
        if not np.any(cond):
            continue
        x_inter = x0[cond] + (yc - y0[cond]) * (x1[cond] - x0[cond]) / (y1[cond] - y0[cond])
        x_inter.sort()
        for i in range(0, len(x_inter) - 1, 2):
            x_start = max(0, int(math.ceil(x_inter[i] - 0.5)))
            x_end = min(w - 1, int(math.floor(x_inter[i + 1] - 0.5)))
            if x_start <= x_end:
                mask[y, x_start : x_end + 1] = value


def bresenham_points(x0: int, y0: int, x1: int, y1: int) -> list[tuple[int, int]]:
    pts = []
    dx = abs(x1 - x0)
    dy = abs(y1 - y0)
    sx = 1 if x0 < x1 else -1
    sy = 1 if y0 < y1 else -1
    err = dx - dy
    while True:
        pts.append((x0, y0))
        if x0 == x1 and y0 == y1:
            break
        e2 = 2 * err
        if e2 > -dy:
            err -= dy
            x0 += sx
        if e2 < dx:
            err += dx
            y0 += sy
    return pts


def draw_polyline(
    canvas: np.ndarray,
    pts: list[tuple[float, float]],
    color: tuple[int, int, int],
    thickness: int = 1,
    clip_mask: np.ndarray | None = None,
    dashed: bool = False,
    dash_on: int = 3,
    dash_off: int = 3,
) -> None:
    if len(pts) < 2:
        return
    h, w, _ = canvas.shape
    r = thickness // 2
    offsets = [(dx, dy) for dy in range(-r, thickness - r) for dx in range(-r, thickness - r)]
    step = 0
    cycle = dash_on + dash_off

    for i in range(len(pts) - 1):
        x0, y0 = int(round(pts[i][0])), int(round(pts[i][1]))
        x1, y1 = int(round(pts[i + 1][0])), int(round(pts[i + 1][1]))
        for px, py in bresenham_points(x0, y0, x1, y1):
            if not dashed or (step % cycle) < dash_on:
                for ox, oy in offsets:
                    nx, ny = px + ox, py + oy
                    if 0 <= nx < w and 0 <= ny < h:
                        if clip_mask is None or clip_mask[ny, nx]:
                            canvas[ny, nx] = color
            step += 1


def draw_mask_polyline(
    mask: np.ndarray,
    pts: list[tuple[float, float]],
    thickness: int = 1,
    value: int = 1,
) -> None:
    if len(pts) < 2:
        return
    h, w = mask.shape
    r = thickness // 2
    offsets = [(dx, dy) for dy in range(-r, thickness - r) for dx in range(-r, thickness - r)]
    for i in range(len(pts) - 1):
        x0, y0 = int(round(pts[i][0])), int(round(pts[i][1]))
        x1, y1 = int(round(pts[i + 1][0])), int(round(pts[i + 1][1]))
        for px, py in bresenham_points(x0, y0, x1, y1):
            for ox, oy in offsets:
                nx, ny = px + ox, py + oy
                if 0 <= nx < w and 0 <= ny < h:
                    mask[ny, nx] = value


def stamp_tree(
    canvas: np.ndarray,
    cx: int,
    cy: int,
    night: bool = False,
    variant: int = 0,
    clip_mask: np.ndarray | None = None,
) -> None:
    """Estampa un árbol pixel art HD 7x8 estilo RPG 16-bit."""
    h, w, _ = canvas.shape
    if variant == 0:
        sprite = [
            "..HMW..",
            ".HHMMW.",
            "HHMMMMD",
            "HMMMMDD",
            ".MMDDD.",
            "..DDD..",
            "...TS..",
            "...T...",
        ]
    else:
        sprite = [
            "..HHM..",
            ".HHMMW.",
            "HMMMMMD",
            ".MMDDD.",
            "..DTS..",
            "...T...",
        ]

    if not night:
        palette = {
            "H": (156, 226, 102),
            "W": (126, 204, 86),
            "M": (86, 174, 68),
            "D": (46, 114, 52),
            "T": (108, 68, 42),
            "S": (54, 96, 48),
        }
    else:
        palette = {
            "H": (48, 102, 74),
            "W": (40, 88, 66),
            "M": (32, 72, 58),
            "D": (20, 46, 44),
            "T": (52, 36, 32),
            "S": (18, 36, 38),
        }

    off_y = len(sprite) - 2
    for dy, row in enumerate(sprite):
        for dx, ch in enumerate(row):
            if ch == ".":
                continue
            nx = cx + dx - 3
            ny = cy + dy - off_y
            if 0 <= nx < w and 0 <= ny < h:
                if clip_mask is None or clip_mask[ny, nx]:
                    canvas[ny, nx] = palette[ch]


def normalize_angle_readable(dx: float, dy: float) -> float:
    """Devuelve el ángulo en radianes orientado siempre de izquierda a derecha (legible)."""
    ang = math.atan2(dy, dx)
    if ang > math.pi / 2:
        ang -= math.pi
    elif ang < -math.pi / 2:
        ang += math.pi
    return round(ang, 3)


def build_pixel_maps() -> None:
    # 1. Cargar límite real de Hurlingham
    with open(BASE_DIR / "hurlingham_boundary_real.geojson", encoding="utf-8") as f:
        boundary_geo = json.load(f)

    poly_coords_deg = boundary_geo["geometry"]["coordinates"][0]
    poly_coords_m = [to_meters(c[0], c[1]) for c in poly_coords_deg]
    hurlingham_poly_m = Polygon(poly_coords_m)

    min_xm, min_ym, max_xm, max_ym = hurlingham_poly_m.bounds
    pad_m = 420.0
    bbox_min_x = min_xm - pad_m
    bbox_max_x = max_xm + pad_m
    bbox_min_y = min_ym - pad_m
    bbox_max_y = max_ym + pad_m

    total_w_m = bbox_max_x - bbox_min_x
    total_h_m = bbox_max_y - bbox_min_y

    # Lienzo HD Pixel Art (~8.8 metros por píxel: 4x más definición!)
    canvas_h = 1160
    scale = canvas_h / total_h_m
    canvas_w = round(total_w_m * scale)

    margin_left = 44
    margin_right = 44
    margin_top = 44
    margin_bottom = 44

    width = canvas_w + margin_left + margin_right
    height = canvas_h + margin_top + margin_bottom

    def project_m(xm: float, ym: float) -> tuple[float, float]:
        x = margin_left + (xm - bbox_min_x) * scale
        y = margin_top + (bbox_max_y - ym) * scale
        return x, y

    def project_deg(lng: float, lat: float) -> tuple[float, float]:
        xm, ym = to_meters(lng, lat)
        return project_m(xm, ym)

    print(f"Lienzo HD Pixel Art: {width}x{height} px (escala {scale:.6f} px/m, ~{1/scale:.1f} m/px)")
    print("Leyendo hurlingham_raw.osm...")

    tree = ET.parse(BASE_DIR / "hurlingham_raw.osm")
    root = tree.getroot()

    nodes_m = {
        n.get("id"): to_meters(float(n.get("lon")), float(n.get("lat")))
        for n in root.findall("node")
    }

    road_lines_m = []
    motorway_roads = []
    primary_roads = []
    secondary_roads = []
    tertiary_roads = []
    residential_roads = []

    railways_san_martin = []
    railways_urquiza = []
    railways_other = []

    waterways_major = []
    waterways_minor = []
    water_polygons = []
    pool_polygons = []

    park_polygons = []
    wood_polygons = []
    golf_polygons = []
    pitch_polygons = []
    industrial_polygons = []
    building_polygons = []

    # Recolector de segmentos de calles con nombre para etiquetas cartográficas reales
    # rank: 1 = motorway/trunk, 2 = primary/secondary, 3 = tertiary, 4 = residential
    street_segments_by_key: dict[tuple[str, int], list[list[tuple[float, float]]]] = defaultdict(list)
    named_places_raw: list[dict] = []

    for way in root.findall("way"):
        refs = [nd.get("ref") for nd in way.findall("nd")]
        coords = [nodes_m[r] for r in refs if r in nodes_m]
        if len(coords) < 2:
            continue

        tags = {t.get("k"): t.get("v") for t in way.findall("tag")}
        name = tags.get("name", "").strip()
        name_low = name.lower()

        # Huellas reales de edificios OSM
        if "building" in tags and len(coords) >= 3:
            building_polygons.append(coords)

        # Agua (polígonos)
        if tags.get("natural") == "water" or tags.get("waterway") == "riverbank":
            if len(coords) >= 3:
                water_polygons.append(coords)
            continue

        if tags.get("leisure") == "swimming_pool":
            if len(coords) >= 3:
                pool_polygons.append(coords)
            continue

        # Agua (líneas)
        if "waterway" in tags:
            ww = tags["waterway"]
            if ww == "river" or "reconquista" in name_low or "morón" in name_low or "moron" in name_low:
                waterways_major.append(coords)
            elif ww in ("stream", "canal"):
                waterways_minor.append(coords)
            continue

        # Ferrocarriles
        if tags.get("railway") == "rail":
            if "san mart" in name_low:
                railways_san_martin.append(coords)
            elif "urquiza" in name_low:
                railways_urquiza.append(coords)
            else:
                railways_other.append(coords)

            ls = LineString(coords)
            if ls.intersects(hurlingham_poly_m):
                c = ls.intersection(hurlingham_poly_m)
                if not c.is_empty:
                    if c.geom_type == "LineString":
                        road_lines_m.append(c)
                    elif c.geom_type == "MultiLineString":
                        road_lines_m.extend(c.geoms)
            continue

        # Zonas industriales
        if tags.get("landuse") == "industrial" and len(coords) >= 3:
            industrial_polygons.append(coords)

        # Espacios verdes y lugares nombrados
        leisure = tags.get("leisure", "")
        landuse = tags.get("landuse", "")
        natural = tags.get("natural", "")
        amenity = tags.get("amenity", "")

        if len(coords) >= 3:
            if leisure == "golf_course" or "hurlingham club" in name_low:
                golf_polygons.append(coords)
            elif natural in ("wood", "scrub") or leisure == "nature_reserve":
                wood_polygons.append(coords)
            elif leisure == "pitch":
                pitch_polygons.append(coords)
            elif leisure in ("park", "garden", "playground", "sports_centre") or landuse in ("grass", "recreation_ground", "cemetery"):
                park_polygons.append(coords)

            if name and (
                leisure in ("park", "sports_centre", "golf_course", "nature_reserve")
                or amenity in ("university", "hospital")
            ):
                try:
                    poly = Polygon(coords)
                    if poly.is_valid and poly.area > 1800 and hurlingham_poly_m.contains(poly.centroid):
                        cx_m, cy_m = poly.centroid.x, poly.centroid.y
                        px, py = project_m(cx_m, cy_m)
                        lat, lng = meters_to_latlng(cx_m, cy_m)
                        kind = "park" if leisure in ("park", "golf_course", "nature_reserve") else "place"
                        rank = 2 if (poly.area > 30000 or "hurlingham club" in name_low or "ravenscroft" in name_low or "ravencroft" in name_low or "curupayt" in name_low) else 3
                        clean_name = name.replace("Ravencroft", "Ravenscroft")
                        named_places_raw.append({
                            "name": clean_name,
                            "kind": kind,
                            "rank": rank,
                            "px": [round(px, 1), round(py, 1)],
                            "lat": round(lat, 5),
                            "lng": round(lng, 5),
                            "area": poly.area,
                        })
                except Exception:
                    pass

        # Calles y avenidas
        if "highway" in tags:
            hw = tags["highway"]
            if hw in ("motorway", "motorway_link", "trunk"):
                motorway_roads.append(coords)
                if name and hw in ("motorway", "trunk"):
                    street_segments_by_key[(name, 1)].append(coords)
            elif hw in ("primary", "primary_link"):
                primary_roads.append(coords)
                if name and hw == "primary":
                    street_segments_by_key[(name, 2)].append(coords)
            elif hw == "secondary":
                secondary_roads.append(coords)
                if name:
                    street_segments_by_key[(name, 2)].append(coords)
            elif hw == "tertiary":
                tertiary_roads.append(coords)
                if name:
                    street_segments_by_key[(name, 3)].append(coords)
            elif hw in ("residential", "unclassified", "living_street"):
                residential_roads.append(coords)
                if name:
                    street_segments_by_key[(name, 4)].append(coords)

            if hw not in ("footway", "path", "steps", "cycleway"):
                ls = LineString(coords)
                if ls.intersects(hurlingham_poly_m):
                    c = ls.intersection(hurlingham_poly_m)
                    if not c.is_empty:
                        if c.geom_type == "LineString":
                            road_lines_m.append(c)
                        elif c.geom_type == "MultiLineString":
                            road_lines_m.extend(c.geoms)

    # Poligonizar manzanas reales
    print("Poligonizando manzanas urbanas reales...")
    road_lines_m.append(hurlingham_poly_m.exterior)
    merged_net = unary_union(road_lines_m)
    raw_blocks = list(polygonize(merged_net))

    manzanas_px = []
    meadow_px = []
    for b in raw_blocks:
        if not hurlingham_poly_m.contains(b.centroid):
            continue
        if 250 < b.area < 280000:
            try:
                shrunk = b.buffer(-5.2)
                geom = shrunk if (not shrunk.is_empty and shrunk.geom_type in ("Polygon", "MultiPolygon")) else b
            except Exception:
                geom = b
            polys = [geom] if geom.geom_type == "Polygon" else list(geom.geoms)
            for p in polys:
                ext = [project_m(x, y) for x, y in p.exterior.coords]
                if len(ext) >= 3:
                    manzanas_px.append(ext)
        elif b.area >= 280000:
            ext = [project_m(x, y) for x, y in b.exterior.coords]
            if len(ext) >= 3:
                meadow_px.append(ext)

    print(f"-> {len(manzanas_px)} manzanas, {len(meadow_px)} predios verdes y {len(building_polygons)} huellas de edificios OSM.")

    # Máscaras base HD
    boundary_px = [project_m(c[0], c[1]) for c in poly_coords_m]
    inside_mask = np.zeros((height, width), dtype=np.uint8)
    rasterize_polygon(inside_mask, boundary_px, 1)

    blocks_mask = np.zeros((height, width), dtype=np.uint8)
    block_id_map = np.zeros((height, width), dtype=np.int32)
    for idx, poly in enumerate(manzanas_px, start=1):
        rasterize_polygon(blocks_mask, poly, 1)
        rasterize_polygon(block_id_map, poly, idx)
    blocks_mask &= inside_mask

    # Huellas reales de edificios OSM
    buildings_mask = np.zeros((height, width), dtype=np.uint8)
    for poly in building_polygons:
        rasterize_polygon(buildings_mask, [project_m(x, y) for x, y in poly], 1)
    buildings_mask &= inside_mask

    industrial_mask = np.zeros((height, width), dtype=np.uint8)
    for poly in industrial_polygons:
        rasterize_polygon(industrial_mask, [project_m(x, y) for x, y in poly], 1)
    industrial_mask &= inside_mask

    park_mask = np.zeros((height, width), dtype=np.uint8)
    for poly in park_polygons:
        rasterize_polygon(park_mask, [project_m(x, y) for x, y in poly], 1)
    park_mask &= inside_mask

    wood_mask = np.zeros((height, width), dtype=np.uint8)
    for poly in wood_polygons:
        rasterize_polygon(wood_mask, [project_m(x, y) for x, y in poly], 1)
    wood_mask &= inside_mask

    golf_mask = np.zeros((height, width), dtype=np.uint8)
    for poly in golf_polygons:
        rasterize_polygon(golf_mask, [project_m(x, y) for x, y in poly], 1)
    golf_mask &= inside_mask

    meadow_mask = np.zeros((height, width), dtype=np.uint8)
    for poly in meadow_px:
        rasterize_polygon(meadow_mask, poly, 1)
    meadow_mask &= inside_mask
    meadow_mask &= (blocks_mask == 0).astype(np.uint8)
    meadow_mask &= (industrial_mask == 0).astype(np.uint8)

    pitch_mask = np.zeros((height, width), dtype=np.uint8)
    for poly in pitch_polygons:
        rasterize_polygon(pitch_mask, [project_m(x, y) for x, y in poly], 1)
    pitch_mask &= inside_mask

    water_mask = np.zeros((height, width), dtype=np.uint8)
    for poly in water_polygons:
        rasterize_polygon(water_mask, [project_m(x, y) for x, y in poly], 1)
    for line in waterways_major:
        draw_mask_polyline(water_mask, [project_m(x, y) for x, y in line], thickness=7, value=1)
    for line in waterways_minor:
        draw_mask_polyline(water_mask, [project_m(x, y) for x, y in line], thickness=3, value=1)

    pool_mask = np.zeros((height, width), dtype=np.uint8)
    for poly in pool_polygons:
        rasterize_polygon(pool_mask, [project_m(x, y) for x, y in poly], 1)
    pool_mask &= inside_mask

    # Grillas de patrones pixel art HD
    yy, xx = np.mgrid[0:height, 0:width]
    bayer2 = (xx & 1) ^ (yy & 1)
    diag_stripe = ((xx + yy) // 7) & 1

    # Parcelas de casas de 3x3 px dentro de manzanas reales
    cell_x = xx // 3
    cell_y = yy // 3
    cell_hash = ((cell_x * 73856093) ^ (cell_y * 19349663) ^ (block_id_map * 83492791)) & 0xFFFF
    px_hash = ((xx * 374761393) ^ (yy * 668265263)) & 0xFFFF

    # Sombra exterior del partido (+5px, +6px)
    shadow_mask = np.zeros((height, width), dtype=np.uint8)
    shadow_mask[6:, 5:] = inside_mask[:-6, :-5]
    shadow_mask = (shadow_mask == 1) & (inside_mask == 0)

    # Bordes 2.5D de manzanas y edificios reales
    def edges_25d(mask: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        up = np.zeros_like(mask)
        up[1:, :] = mask[:-1, :]
        left = np.zeros_like(mask)
        left[:, 1:] = mask[:, :-1]
        down = np.zeros_like(mask)
        down[:-1, :] = mask[1:, :]
        right = np.zeros_like(mask)
        right[:, :-1] = mask[:, 1:]
        m = mask == 1
        return m & ((up == 0) | (left == 0)), m & ((down == 0) | (right == 0))

    block_tl, block_br = edges_25d(blocks_mask)
    bldg_tl, bldg_br = edges_25d(buildings_mask)

    # Árboles pixel art HD (evitando calles, vías, agua, canchas y edificios)
    road_avoid = np.zeros((height, width), dtype=np.uint8)
    for group, thick in [
        (motorway_roads, 10),
        (primary_roads, 8),
        (secondary_roads, 7),
        (tertiary_roads, 6),
        (railways_san_martin + railways_urquiza + railways_other, 7),
    ]:
        for line in group:
            draw_mask_polyline(road_avoid, [project_m(x, y) for x, y in line], thickness=thick, value=1)

    tree_coords = []
    for ty in range(12, height - 12, 9):
        for tx in range(12, width - 12, 9):
            jx = tx + ((tx * 13 + ty * 7) % 5) - 2
            jy = ty + ((tx * 5 + ty * 17) % 5) - 2
            if not (0 <= jx < width and 0 <= jy < height):
                continue
            if road_avoid[jy, jx] or water_mask[jy, jx] or pitch_mask[jy, jx] or buildings_mask[jy, jx]:
                continue
            hval = (jx * 2654435761 ^ jy * 2246822519) & 0xFF
            variant = (hval >> 7) & 1
            if wood_mask[jy, jx] and hval < 175:
                tree_coords.append((jx, jy, variant))
            elif park_mask[jy, jx] and hval < 105:
                tree_coords.append((jx, jy, variant))
            elif meadow_mask[jy, jx] and hval < 74:
                tree_coords.append((jx, jy, variant))
            elif golf_mask[jy, jx] and hval < 44:
                tree_coords.append((jx, jy, variant))

    tree_coords.sort(key=lambda pt: pt[1])

    def render_theme(night: bool) -> np.ndarray:
        canvas = np.zeros((height, width, 3), dtype=np.uint8)

        # 1. Fondo fuera del partido
        if not night:
            bg_a = np.array([214, 224, 206], dtype=np.uint8)
            bg_b = np.array([205, 216, 197], dtype=np.uint8)
            grid_c = np.array([192, 204, 184], dtype=np.uint8)
            shadow_c = np.array([144, 158, 142], dtype=np.uint8)
        else:
            bg_a = np.array([15, 21, 35], dtype=np.uint8)
            bg_b = np.array([18, 25, 41], dtype=np.uint8)
            grid_c = np.array([25, 35, 55], dtype=np.uint8)
            shadow_c = np.array([8, 11, 20], dtype=np.uint8)

        canvas[bayer2 == 0] = bg_a
        canvas[bayer2 == 1] = bg_b
        canvas[(xx % 48 == 0) | (yy % 48 == 0)] = grid_c

        if not night:
            canvas[(water_mask == 1) & (inside_mask == 0)] = (152, 196, 212)
        else:
            canvas[(water_mask == 1) & (inside_mask == 0)] = (22, 46, 74)

        canvas[shadow_mask] = shadow_c

        # 2. Base interior del partido (calzadas y veredas)
        if not night:
            street_base = np.array([182, 180, 172], dtype=np.uint8)
            street_alt = np.array([175, 173, 165], dtype=np.uint8)
        else:
            street_base = np.array([32, 39, 56], dtype=np.uint8)
            street_alt = np.array([28, 34, 50], dtype=np.uint8)

        canvas[(inside_mask == 1) & (bayer2 == 0)] = street_base
        canvas[(inside_mask == 1) & (bayer2 == 1)] = street_alt

        # 3. Manzanas urbanas reales con parcelas y techos pixel art
        if not night:
            roof_palette = np.array([
                [214, 126, 94],   # Teja terracota
                [226, 168, 108],  # Ocre arena
                [235, 224, 202],  # Losa crema
                [196, 146, 114],  # Teja colonial
                [154, 168, 178],  # Chapa gris
                [130, 184, 96],   # Patio verde
                [222, 206, 182],  # Revoque cálido
                [184, 108, 86],   # Teja oscura
            ], dtype=np.uint8)
            ind_palette = np.array([
                [156, 168, 182],
                [138, 152, 168],
                [172, 182, 194],
                [128, 140, 156],
            ], dtype=np.uint8)
            block_edge_light = np.array([244, 238, 224], dtype=np.uint8)
            block_edge_dark = np.array([116, 106, 96], dtype=np.uint8)
            bldg_fill = np.array([218, 208, 194], dtype=np.uint8)
            bldg_light = np.array([248, 244, 236], dtype=np.uint8)
            bldg_dark = np.array([96, 88, 84], dtype=np.uint8)
        else:
            roof_palette = np.array([
                [64, 52, 74],
                [56, 58, 82],
                [72, 66, 92],
                [52, 50, 72],
                [46, 58, 80],
                [34, 62, 58],
                [60, 62, 86],
                [68, 48, 68],
            ], dtype=np.uint8)
            ind_palette = np.array([
                [48, 60, 82],
                [42, 52, 72],
                [56, 68, 92],
                [38, 48, 68],
            ], dtype=np.uint8)
            block_edge_light = np.array([78, 84, 112], dtype=np.uint8)
            block_edge_dark = np.array([20, 24, 36], dtype=np.uint8)
            bldg_fill = np.array([78, 84, 114], dtype=np.uint8)
            bldg_light = np.array([104, 112, 148], dtype=np.uint8)
            bldg_dark = np.array([22, 26, 40], dtype=np.uint8)

        b_bool = blocks_mask == 1
        canvas[b_bool] = roof_palette[(cell_hash % len(roof_palette))[b_bool]]

        ind_bool = b_bool & (industrial_mask == 1)
        canvas[ind_bool] = ind_palette[(((xx + yy) // 3 + (block_id_map & 3)) % len(ind_palette))[ind_bool]]

        canvas[block_tl] = block_edge_light
        canvas[block_br] = block_edge_dark

        if night:
            win_warm = b_bool & (~block_tl) & (~block_br) & ((px_hash % 37) == 0)
            win_amber = b_bool & (~block_tl) & (~block_br) & ((px_hash % 61) == 7)
            canvas[win_warm] = (255, 224, 118)
            canvas[win_amber] = (255, 168, 76)

        # 4. Espacios Verdes (INTA/Reserva, Parques, Bosques, Golf, Canchas)
        if not night:
            meadow_a, meadow_b, meadow_field = (138, 192, 102), (126, 180, 92), (156, 198, 108)
            grass_a, grass_b = (114, 186, 84), (102, 174, 74)
            wood_a, wood_b = (76, 148, 66), (64, 134, 58)
            golf_a, golf_b = (122, 198, 86), (106, 182, 74)
            pitch_c, pitch_line = (84, 176, 82), (232, 244, 224)
        else:
            meadow_a, meadow_b, meadow_field = (26, 62, 50), (22, 54, 46), (30, 68, 54)
            grass_a, grass_b = (32, 76, 56), (28, 68, 52)
            wood_a, wood_b = (22, 56, 48), (18, 48, 42)
            golf_a, golf_b = (36, 84, 62), (30, 72, 54)
            pitch_c, pitch_line = (32, 88, 68), (120, 168, 152)

        meadow_patch = (((xx // 40) + (yy // 34)) % 3 == 0)
        canvas[(meadow_mask == 1) & (bayer2 == 0)] = meadow_a
        canvas[(meadow_mask == 1) & (bayer2 == 1)] = meadow_b
        canvas[(meadow_mask == 1) & meadow_patch & (bayer2 == 0)] = meadow_field

        canvas[(park_mask == 1) & (bayer2 == 0)] = grass_a
        canvas[(park_mask == 1) & (bayer2 == 1)] = grass_b
        canvas[(wood_mask == 1) & (bayer2 == 0)] = wood_a
        canvas[(wood_mask == 1) & (bayer2 == 1)] = wood_b
        canvas[(golf_mask == 1) & (diag_stripe == 0)] = golf_a
        canvas[(golf_mask == 1) & (diag_stripe == 1)] = golf_b

        p_bool = pitch_mask == 1
        canvas[p_bool] = pitch_c
        p_tl, _ = edges_25d(pitch_mask)
        canvas[p_tl] = pitch_line

        # 5. Huellas REALES de edificios OSM (coincidencia precisa con mapa satelital!)
        bldg_bool = buildings_mask == 1
        canvas[bldg_bool] = bldg_fill
        canvas[bldg_tl] = bldg_light
        canvas[bldg_br] = bldg_dark
        if night:
            bldg_lights = bldg_bool & (~bldg_tl) & (~bldg_br) & ((px_hash % 19) == 0)
            canvas[bldg_lights] = (255, 232, 140)

        # 6. Agua (Río Reconquista, Arroyo Morón, lagunas, piletas)
        w_in = (water_mask == 1) & (inside_mask == 1)
        w_dil = np.zeros_like(water_mask)
        w_dil[1:, :] |= water_mask[:-1, :]
        w_dil[:-1, :] |= water_mask[1:, :]
        w_dil[:, 1:] |= water_mask[:, :-1]
        w_dil[:, :-1] |= water_mask[:, 1:]
        bank = (w_dil == 1) & (water_mask == 0) & (inside_mask == 1)

        if not night:
            canvas[bank] = (176, 154, 114)
            canvas[w_in] = (64, 158, 212)
            canvas[w_in & ((xx + yy * 3) % 9 == 0)] = (128, 210, 244)
            canvas[w_in & ((xx * 2 + yy) % 13 == 0)] = (44, 126, 180)
            canvas[pool_mask == 1] = (96, 216, 242)
        else:
            canvas[bank] = (44, 52, 66)
            canvas[w_in] = (24, 62, 108)
            canvas[w_in & ((xx + yy * 3) % 9 == 0)] = (52, 106, 164)
            canvas[pool_mask == 1] = (46, 128, 168)

        # 7. Red Vial HD jerarquizada
        if not night:
            res_col = (158, 156, 148)
            ter_out, ter_in = (114, 112, 116), (226, 218, 194)
            sec_out, sec_in = (96, 96, 104), (242, 224, 166)
            pri_out, pri_in, pri_dash = (70, 70, 80), (114, 116, 126), (250, 218, 96)
            mot_out, mot_in, mot_dash = (56, 50, 62), (88, 92, 106), (252, 164, 72)
        else:
            res_col = (40, 48, 66)
            ter_out, ter_in = (42, 50, 72), (68, 76, 98)
            sec_out, sec_in = (40, 48, 70), (80, 88, 112)
            pri_out, pri_in, pri_dash = (34, 40, 60), (62, 70, 96), (236, 194, 94)
            mot_out, mot_in, mot_dash = (28, 34, 52), (52, 60, 86), (242, 146, 68)

        for line in residential_roads:
            draw_polyline(canvas, [project_m(x, y) for x, y in line], res_col, thickness=2, clip_mask=inside_mask)

        for line in tertiary_roads:
            pts = [project_m(x, y) for x, y in line]
            draw_polyline(canvas, pts, ter_out, thickness=4, clip_mask=inside_mask)
            draw_polyline(canvas, pts, ter_in, thickness=2, clip_mask=inside_mask)

        for line in secondary_roads:
            pts = [project_m(x, y) for x, y in line]
            draw_polyline(canvas, pts, sec_out, thickness=5, clip_mask=inside_mask)
            draw_polyline(canvas, pts, sec_in, thickness=3, clip_mask=inside_mask)

        for line in primary_roads:
            pts = [project_m(x, y) for x, y in line]
            draw_polyline(canvas, pts, pri_out, thickness=6, clip_mask=inside_mask)
            draw_polyline(canvas, pts, pri_in, thickness=4, clip_mask=inside_mask)
            draw_polyline(canvas, pts, pri_dash, thickness=1, clip_mask=inside_mask, dashed=True, dash_on=4, dash_off=4)

        for line in motorway_roads:
            pts = [project_m(x, y) for x, y in line]
            draw_polyline(canvas, pts, mot_out, thickness=8, clip_mask=inside_mask)
            draw_polyline(canvas, pts, mot_in, thickness=6, clip_mask=inside_mask)
            draw_polyline(canvas, pts, mot_dash, thickness=2, clip_mask=inside_mask, dashed=True, dash_on=5, dash_off=4)

        # 8. Ferrocarriles HD (San Martín y Urquiza) con durmientes nítidos
        if not night:
            rail_bed, rail_tie, rail_steel = (112, 94, 78), (62, 46, 36), (218, 226, 236)
        else:
            rail_bed, rail_tie, rail_steel = (48, 42, 46), (26, 22, 28), (138, 154, 180)

        for line in railways_san_martin + railways_urquiza + railways_other:
            pts = [project_m(x, y) for x, y in line]
            draw_polyline(canvas, pts, rail_bed, thickness=5, clip_mask=inside_mask)
            draw_polyline(canvas, pts, rail_tie, thickness=5, clip_mask=inside_mask, dashed=True, dash_on=2, dash_off=3)
            draw_polyline(canvas, pts, rail_steel, thickness=1, clip_mask=inside_mask)

        # 9. Árboles pixel art HD
        for tx, ty, var in tree_coords:
            stamp_tree(canvas, tx, ty, night=night, variant=var, clip_mask=inside_mask)

        # 10. Borde perimetral del Partido de Hurlingham
        if not night:
            draw_polyline(canvas, boundary_px, (44, 34, 30), thickness=4)
            draw_polyline(canvas, boundary_px, (246, 230, 172), thickness=2)
        else:
            draw_polyline(canvas, boundary_px, (10, 14, 24), thickness=4)
            draw_polyline(canvas, boundary_px, (116, 186, 168), thickness=2)

        return canvas

    print("Renderizando HD Pixel Art DÍA...")
    day_img = render_theme(night=False)
    day_path = BASE_DIR / "static" / "img" / "hurlingham_pixel_day.png"
    write_png(day_path, day_img)
    print(f"  ✓ Guardado: {day_path} ({day_path.stat().st_size / 1024:.1f} KB)")

    print("Renderizando HD Pixel Art NOCHE...")
    night_img = render_theme(night=True)
    night_path = BASE_DIR / "static" / "img" / "hurlingham_pixel_night.png"
    write_png(night_path, night_img)
    print(f"  ✓ Guardado: {night_path} ({night_path.stat().st_size / 1024:.1f} KB)")

    # 11. Trazas ferroviarias continuas de alta precisión para los trenes animados
    def extract_main_rail_track(rail_list: list[list[tuple[float, float]]]) -> list[list[float]]:
        all_pts = []
        for coords in rail_list:
            ls = LineString(coords)
            if ls.intersects(hurlingham_poly_m):
                c = ls.intersection(hurlingham_poly_m)
                geoms = [c] if c.geom_type == "LineString" else (list(c.geoms) if c.geom_type == "MultiLineString" else [])
                for g in geoms:
                    for x, y in g.coords:
                        px, py = project_m(x, y)
                        all_pts.append((px, py))
        if len(all_pts) < 2:
            return []
        all_pts.sort(key=lambda p: p[0])
        min_x_p, max_x_p = all_pts[0][0], all_pts[-1][0]
        bins = max(16, int((max_x_p - min_x_p) / 22))
        step = (max_x_p - min_x_p) / bins
        track = []
        for i in range(bins + 1):
            lo = min_x_p + i * step - step * 0.5
            hi = min_x_p + i * step + step * 0.5
            bucket = [p for p in all_pts if lo <= p[0] <= hi]
            if bucket:
                track.append([
                    round(float(np.median([p[0] for p in bucket])), 1),
                    round(float(np.median([p[1] for p in bucket])), 1),
                ])
        return track

    san_martin_track = extract_main_rail_track(railways_san_martin)
    urquiza_track = extract_main_rail_track(railways_urquiza)

    # 12. Extraer etiquetas reales de calles (con ángulo y posición dentro del partido)
    print("Extrayendo etiquetas de calles y plazas reales de OSM...")
    street_labels = []
    for (name, rank), seg_list in street_segments_by_key.items():
        # Unir o elegir segmentos representativos dentro del partido
        clipped_lines = []
        for coords in seg_list:
            ls = LineString(coords)
            if ls.intersects(hurlingham_poly_m):
                c = ls.intersection(hurlingham_poly_m)
                if c.geom_type == "LineString" and c.length > 45:
                    clipped_lines.append(c)
                elif c.geom_type == "MultiLineString":
                    clipped_lines.extend([g for g in c.geoms if g.length > 45])
        if not clipped_lines:
            continue

        # Ordenar por longitud y colocar 1 etiqueta cada ~650m (en avenidas largas hasta 3, en calles residenciales 1)
        clipped_lines.sort(key=lambda g: g.length, reverse=True)
        max_labels = 3 if rank <= 2 else (2 if rank == 3 else 1)
        min_sep_m = 650.0 if rank <= 2 else 420.0
        placed_pts_m: list[Point] = []

        for g in clipped_lines:
            if len(placed_pts_m) >= max_labels:
                break
            mid = g.interpolate(0.5, normalized=True)
            if not hurlingham_poly_m.contains(mid):
                continue
            if any(mid.distance(prev) < min_sep_m for prev in placed_pts_m):
                continue

            # Calcular ángulo local tangente alrededor del punto medio
            p_before = g.interpolate(max(0.0, 0.5 - 30.0 / max(g.length, 60.0)), normalized=True)
            p_after = g.interpolate(min(1.0, 0.5 + 30.0 / max(g.length, 60.0)), normalized=True)
            px1, py1 = project_m(p_before.x, p_before.y)
            px2, py2 = project_m(p_after.x, p_after.y)
            ang = normalize_angle_readable(px2 - px1, py2 - py1)

            mx, my = project_m(mid.x, mid.y)
            lat, lng = meters_to_latlng(mid.x, mid.y)
            placed_pts_m.append(mid)

            # Abreviar prefijos muy largos para legibilidad
            short_name = (
                name.replace("Avenida Gobernador ", "Av. Gdor. ")
                .replace("Avenida Teniente General ", "Av. Tte. Gral. ")
                .replace("Avenida General ", "Av. Gral. ")
                .replace("Avenida ", "Av. ")
                .replace("Camino Parque del ", "Cno. ")
            )

            street_labels.append({
                "name": short_name,
                "fullName": name,
                "rank": rank,
                "px": [round(mx, 1), round(my, 1)],
                "angle": ang,
                "lat": round(lat, 5),
                "lng": round(lng, 5),
            })

    # Deduplicar plazas/lugares nombrados por nombre (quedarse con el de mayor área)
    best_places: dict[str, dict] = {}
    for pl in named_places_raw:
        k = pl["name"].lower()
        if k not in best_places or pl["area"] > best_places[k]["area"]:
            best_places[k] = pl

    place_labels = [
        {
            "name": v["name"],
            "kind": v["kind"],
            "rank": v["rank"],
            "px": v["px"],
            "lat": v["lat"],
            "lng": v["lng"],
        }
        for v in best_places.values()
    ]
    # Agregar referencia del INTA / Reserva Natural Urbana y cursos de agua
    place_labels.extend([
        {
            "name": "INTA / Reserva Urbana",
            "kind": "park",
            "rank": 1,
            "px": [round(v, 1) for v in project_deg(-58.6710, -34.6020)],
            "lat": -34.6020,
            "lng": -58.6710,
        },
        {
            "name": "Río Reconquista",
            "kind": "water",
            "rank": 1,
            "px": [round(v, 1) for v in project_deg(-58.6520, -34.5615)],
            "lat": -34.5615,
            "lng": -58.6520,
        },
        {
            "name": "Arroyo Morón",
            "kind": "water",
            "rank": 2,
            "px": [round(v, 1) for v in project_deg(-58.6225, -34.5880)],
            "lat": -34.5880,
            "lng": -58.6225,
        },
    ])

    labels_data = {
        "streets": street_labels,
        "places": place_labels,
    }
    labels_path = BASE_DIR / "static" / "data" / "pixel_map_labels.json"
    with open(labels_path, "w", encoding="utf-8") as f:
        json.dump(labels_data, f, ensure_ascii=False, separators=(",", ":"))
    print(f"  ✓ Guardado etiquetas: {labels_path} ({len(street_labels)} calles, {len(place_labels)} plazas/lugares, {labels_path.stat().st_size / 1024:.1f} KB)")

    # 13. Calcular cuadrantes Geohash exactos que intersectan el partido de Hurlingham
    hurlingham_poly_deg = Polygon(poly_coords_deg)
    hb_min_lon, hb_min_lat, hb_max_lon, hb_max_lat = hurlingham_poly_deg.bounds

    gh_base32 = "0123456789bcdefghjkmnpqrstuvwxyz"

    def gh_decode_box(gh: str):
        even = True
        lat_lo, lat_hi = -90.0, 90.0
        lon_lo, lon_hi = -180.0, 180.0
        for ch in gh:
            cd = gh_base32.index(ch)
            for mask in (16, 8, 4, 2, 1):
                if even:
                    mid = (lon_lo + lon_hi) / 2.0
                    if cd & mask:
                        lon_lo = mid
                    else:
                        lon_hi = mid
                else:
                    mid = (lat_lo + lat_hi) / 2.0
                    if cd & mask:
                        lat_lo = mid
                    else:
                        lat_hi = mid
                even = not even
        return box(lon_lo, lat_lo, lon_hi, lat_hi)

    def find_intersecting_geohashes(precision: int, prefix: str = "69y") -> list[str]:
        if len(prefix) == precision:
            return [prefix] if hurlingham_poly_deg.intersects(gh_decode_box(prefix)) else []
        out = []
        for ch in gh_base32:
            cand = prefix + ch
            if hurlingham_poly_deg.intersects(gh_decode_box(cand)):
                out.extend(find_intersecting_geohashes(precision, cand))
        return out

    valid_gh_5 = find_intersecting_geohashes(5)
    valid_gh_6 = find_intersecting_geohashes(6)

    # Polígono simplificado (~80 vértices) en [lat, lng] para clamp exacto en JS
    simplified_poly = hurlingham_poly_deg.simplify(0.00018, preserve_topology=True)
    boundary_latlng = [
        [round(lat, 5), round(lng, 5)]
        for lng, lat in simplified_poly.exterior.coords[:-1]
    ]

    # 14. Exportar metadata de proyección y referencias
    meta = {
        "width": width,
        "height": height,
        "originShift": ORIGIN_SHIFT,
        "bboxMinX": round(bbox_min_x, 3),
        "bboxMaxX": round(bbox_max_x, 3),
        "bboxMinY": round(bbox_min_y, 3),
        "bboxMaxY": round(bbox_max_y, 3),
        "scale": round(scale, 8),
        "marginLeft": margin_left,
        "marginTop": margin_top,
        "hurlinghamBounds": {
            "minLat": round(hb_min_lat, 5),
            "maxLat": round(hb_max_lat, 5),
            "minLon": round(hb_min_lon, 5),
            "maxLon": round(hb_max_lon, 5),
        },
        "boundaryLatLng": boundary_latlng,
        "validGeohashes": {
            "5": valid_gh_5,
            "6": valid_gh_6,
        },
        "localities": [
            {
                "slug": "hurlingham",
                "name": "HURLINGHAM",
                "subtitle": "Centro · Jauretche · Roca",
                "lat": -34.5898,
                "lng": -58.6328,
                "px": [round(v, 1) for v in project_deg(-58.6328, -34.5898)],
                "color": "#10b981",
            },
            {
                "slug": "villa-tesei",
                "name": "VILLA TESEI",
                "subtitle": "Av. Vergara · Marechal",
                "lat": -34.6144,
                "lng": -58.6351,
                "px": [round(v, 1) for v in project_deg(-58.6351, -34.6144)],
                "color": "#38bdf8",
            },
            {
                "slug": "morris",
                "name": "W. C. MORRIS",
                "subtitle": "Av. Villegas · Estación",
                "lat": -34.5784,
                "lng": -58.6568,
                "px": [round(v, 1) for v in project_deg(-58.6568, -34.5784)],
                "color": "#f59e0b",
            },
        ],
        "stations": [
            {"name": "Est. W. C. Morris", "line": "san_martin", "px": [round(v, 1) for v in project_deg(-58.656781, -34.578351)]},
            {"name": "Est. Hurlingham", "line": "san_martin", "px": [round(v, 1) for v in project_deg(-58.632303, -34.591119)]},
            {"name": "Est. J. B. de La Salle", "line": "urquiza", "px": [round(v, 1) for v in project_deg(-58.645580, -34.573301)]},
            {"name": "Est. Ejército de los Andes", "line": "urquiza", "px": [round(v, 1) for v in project_deg(-58.640346, -34.580218)]},
            {"name": "Est. Rubén Darío", "line": "urquiza", "px": [round(v, 1) for v in project_deg(-58.629851, -34.587541)]},
            {"name": "Est. Jorge Newbery", "line": "urquiza", "px": [round(v, 1) for v in project_deg(-58.621030, -34.587856)]},
        ],
        "railTracks": {
            "san_martin": san_martin_track,
            "urquiza": urquiza_track,
        },
        "railStops": {
            "san_martin": [
                round(LineString(san_martin_track).project(Point(project_deg(-58.656781, -34.578351)), normalized=True), 3),
                round(LineString(san_martin_track).project(Point(project_deg(-58.632303, -34.591119)), normalized=True), 3),
            ] if len(san_martin_track) >= 2 else [],
            "urquiza": [
                round(LineString(urquiza_track).project(Point(project_deg(-58.645580, -34.573301)), normalized=True), 3),
                round(LineString(urquiza_track).project(Point(project_deg(-58.640346, -34.580218)), normalized=True), 3),
                round(LineString(urquiza_track).project(Point(project_deg(-58.629851, -34.587541)), normalized=True), 3),
                round(LineString(urquiza_track).project(Point(project_deg(-58.621030, -34.587856)), normalized=True), 3),
            ] if len(urquiza_track) >= 2 else [],
        },
    }

    meta_path = BASE_DIR / "static" / "data" / "pixel_map_meta.json"
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    print(f"  ✓ Guardado metadata: {meta_path}")
    print(f"  ✓ Vías animables HD -> San Martín: {len(san_martin_track)} pts, Urquiza: {len(urquiza_track)} pts")


if __name__ == "__main__":
    build_pixel_maps()
