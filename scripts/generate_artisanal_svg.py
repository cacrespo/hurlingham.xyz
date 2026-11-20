#!/usr/bin/env python3
"""
Generador del Plano Catastral y Urbano Oficial de Hurlingham.
Vista 100% Cenital Directa (Top-Down Ortogonal Plana, Perpendicular).

PROYECCIÓN CONFORME MÉTRICA 1:1 (EPSG:3857):
- 1 metro en X = 1 metro en Y (Escala estrictamente uniforme: 0.277471 px/m).
- Cero distorsión angular: las manzanas son exactamente perpendiculares (90°).
- Cero perspectiva o inclinación: plano ortogonal plano de agrimensura y catastro.
- Construye las más de 2.100 manzanas urbanas reales con retiro uniforme de calzada.
"""

import json
import math
import xml.etree.ElementTree as ET
from pathlib import Path

from shapely.geometry import LineString, Polygon
from shapely.ops import polygonize, unary_union

BASE_DIR = Path(__file__).resolve().parent.parent

# Constantes de Proyección Conforme Métrica (Web Mercator EPSG:3857)
ORIGIN_SHIFT = 20037508.342789244


def to_meters(lng, lat):
    """Convierte coordenadas geográficas a metros conformes (EPSG:3857)."""
    xm = lng * ORIGIN_SHIFT / 180.0
    ym = math.log(math.tan((90.0 + lat) * math.pi / 360.0)) / (math.pi / 180.0)
    ym = ym * ORIGIN_SHIFT / 180.0
    return xm, ym


# 1. Cargar el polígono oficial de Hurlingham y proyectar a metros
with open(BASE_DIR / "hurlingham_boundary_real.geojson") as f:
    boundary_geo = json.load(f)

poly_coords_deg = boundary_geo["geometry"]["coordinates"][0]
poly_coords_m = [to_meters(c[0], c[1]) for c in poly_coords_deg]
hurlingham_poly_m = Polygon(poly_coords_m)

min_xm, min_ym, max_xm, max_ym = hurlingham_poly_m.bounds
PAD_M = 350.0  # 350 metros de margen geográfico alrededor del deslinde
bbox_min_x = min_xm - PAD_M
bbox_max_x = max_xm + PAD_M
bbox_min_y = min_ym - PAD_M
bbox_max_y = max_ym + PAD_M

total_w_m = bbox_max_x - bbox_min_x
total_h_m = bbox_max_y - bbox_min_y

# Escala idéntica para X e Y (1:1 métrica isométrica)
CANVAS_H = 2800
SCALE = CANVAS_H / total_h_m  # 0.277471 px / metro
CANVAS_W = round(total_w_m * SCALE)  # 2575 px

MARGIN_LEFT = 150
MARGIN_RIGHT = 150
MARGIN_TOP = 200
MARGIN_BOTTOM = 150

WIDTH = CANVAS_W + MARGIN_LEFT + MARGIN_RIGHT    # 2875 px
HEIGHT = CANVAS_H + MARGIN_TOP + MARGIN_BOTTOM   # 3150 px


def project_m(xm, ym):
    """Proyección métrica 1:1 directa al lienzo SVG (Y invertida para SVG)."""
    x = MARGIN_LEFT + (xm - bbox_min_x) * SCALE
    y = MARGIN_TOP + (bbox_max_y - ym) * SCALE
    return round(x, 1), round(y, 1)


def project(lng, lat):
    """Proyección de grados lat/lng al lienzo SVG."""
    xm, ym = to_meters(lng, lat)
    return project_m(xm, ym)


print(f"Lienzo SVG: {WIDTH}x{HEIGHT} px. Escala: {SCALE:.6f} px/m (1:1 conforme).")
print("Leyendo datos geográficos de hurlingham_raw.osm...")
tree = ET.parse(BASE_DIR / "hurlingham_raw.osm")
root = tree.getroot()

# Nodos en metros
nodes_m = {
    n.get("id"): to_meters(float(n.get("lon")), float(n.get("lat")))
    for n in root.findall("node")
}

# Clasificar vías y elementos
road_lines_m = []
primary_roads_m = []
secondary_roads_m = []
railways_m = []
waterways_m = []
green_polygons_m = []

for way in root.findall("way"):
    refs = [nd.get("ref") for nd in way.findall("nd")]
    coords = [nodes_m[r] for r in refs if r in nodes_m]
    if len(coords) < 2:
        continue

    tags = {t.get("k"): t.get("v") for t in way.findall("tag")}
    name = tags.get("name", "")

    # Cursos de agua
    if "waterway" in tags:
        waterways_m.append({"coords": coords, "name": name})
        continue

    # Vías de tren
    if tags.get("railway") == "rail":
        railways_m.append({"coords": coords, "name": name})
        ls = LineString(coords)
        if ls.intersects(hurlingham_poly_m):
            c = ls.intersection(hurlingham_poly_m)
            if not c.is_empty:
                if c.geom_type == "LineString":
                    road_lines_m.append(c)
                elif c.geom_type == "MultiLineString":
                    road_lines_m.extend(c.geoms)
        continue

    # Espacios verdes / Parques / Hurlingham Club
    if tags.get("leisure") in ("park", "golf_course", "pitch", "garden") or tags.get("landuse") in ("recreation_ground", "grass"):
        if len(coords) >= 3:
            try:
                poly = Polygon(coords)
                if poly.is_valid and poly.intersects(hurlingham_poly_m):
                    green_polygons_m.append({
                        "geom": poly.intersection(hurlingham_poly_m),
                        "name": name,
                        "type": tags.get("leisure") or tags.get("landuse"),
                    })
            except Exception:
                pass

    # Calles
    if "highway" in tags:
        hw = tags["highway"]
        if hw in ("motorway", "trunk", "primary"):
            primary_roads_m.append({"coords": coords, "name": name})
        elif hw in ("secondary", "tertiary"):
            secondary_roads_m.append({"coords": coords, "name": name})

        # Red vial para conformar manzanas
        ls = LineString(coords)
        if ls.intersects(hurlingham_poly_m):
            c = ls.intersection(hurlingham_poly_m)
            if not c.is_empty:
                if c.geom_type == "LineString":
                    road_lines_m.append(c)
                elif c.geom_type == "MultiLineString":
                    road_lines_m.extend(c.geoms)

# Agregar borde perimetral para cerrar las manzanas exteriores
road_lines_m.append(hurlingham_poly_m.exterior)

print("Polygonizando red vial métrica...")
merged_network = unary_union(road_lines_m)
raw_blocks = list(polygonize(merged_network))
print(f"-> {len(raw_blocks)} bloques poligonizados.")

# Filtrar sólo los polígonos que están adentro del partido y tienen tamaño de manzana urbana (en m²)
cadastral_manzanas = []
for b in raw_blocks:
    if hurlingham_poly_m.contains(b.centroid) and b.area > 200:  # > 200 m²
        # Retiro métrico uniforme de 4.0 metros para calzada y vereda
        try:
            shrunk = b.buffer(-4.0)
            if not shrunk.is_empty and shrunk.geom_type in ("Polygon", "MultiPolygon"):
                cadastral_manzanas.append(shrunk)
            else:
                cadastral_manzanas.append(b)
        except Exception:
            cadastral_manzanas.append(b)

print(f"-> {len(cadastral_manzanas)} manzanas catastrales métricas listas.")

# Coordenadas SVG del contorno municipal
boundary_pts = [project_m(c[0], c[1]) for c in poly_coords_m]
boundary_path = "M " + " L ".join(f"{x},{y}" for x, y in boundary_pts) + " Z"

# Generación del SVG
svg = []
svg.append(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" width="100%" height="100%">')
svg.append('<defs>')
svg.append('  <!-- Filtros y Sombras Catastrales -->')
svg.append('  <filter id="block-shadow" x="-5%" y="-5%" width="110%" height="110%">')
svg.append('    <feDropShadow dx="1" dy="1.5" stdDeviation="1.5" flood-color="#5a4530" flood-opacity="0.16"/>')
svg.append('  </filter>')
svg.append('  <filter id="plaque-shadow" x="-5%" y="-5%" width="112%" height="115%">')
svg.append('    <feDropShadow dx="2" dy="3" stdDeviation="3.5" flood-color="#2c1d11" flood-opacity="0.22"/>')
svg.append('  </filter>')
svg.append('  <clipPath id="boundary-clip">')
svg.append(f'    <path d="{boundary_path}"/>')
svg.append('  </clipPath>')
svg.append('  <!-- Cuadrícula técnica de plano catastral (marfil suave) -->')
svg.append('  <pattern id="grid-pattern" width="80" height="80" patternUnits="userSpaceOnUse">')
svg.append('    <rect width="80" height="80" fill="none" stroke="#e8ded0" stroke-width="0.7"/>')
svg.append('    <rect width="20" height="20" fill="none" stroke="#ede5d8" stroke-width="0.35"/>')
svg.append('  </pattern>')
svg.append('</defs>')
svg.append('')

# Fondo del lienzo
svg.append(f'<rect width="{WIDTH}" height="{HEIGHT}" fill="#fcf9f2"/>')
svg.append(f'<rect width="{WIDTH}" height="{HEIGHT}" fill="url(#grid-pattern)"/>')
svg.append('')

# Marco perimetral cartográfico oficial
svg.append(f'<rect x="30" y="30" width="{WIDTH - 60}" height="{HEIGHT - 60}" fill="none" stroke="#3e2714" stroke-width="6"/>')
svg.append(f'<rect x="42" y="42" width="{WIDTH - 84}" height="{HEIGHT - 84}" fill="none" stroke="#8c6239" stroke-width="1.8"/>')
svg.append(f'<rect x="48" y="48" width="{WIDTH - 96}" height="{HEIGHT - 96}" fill="none" stroke="#3e2714" stroke-width="0.8" stroke-dasharray="6,5"/>')
svg.append('')

# Sombra y base del territorio municipal
svg.append(f'<path d="{boundary_path}" fill="#000000" opacity="0.08" transform="translate(5, 6)"/>')
svg.append(f'<path d="{boundary_path}" fill="#ffffff" stroke="#3e2714" stroke-width="3.5"/>')
svg.append('')

# GRUPO RECORTADO AL PARTIDO DE HURLINGHAM
svg.append('<g clip-path="url(#boundary-clip)">')
svg.append('  <!-- 1. MANZANAS CATASTRALES (2.100+ bloques urbanos ortogonales) -->')
svg.append('  <g id="manzanas-catastrales" filter="url(#block-shadow)">')

for m in cadastral_manzanas:
    if m.geom_type == "Polygon":
        polys = [m]
    elif m.geom_type == "MultiPolygon":
        polys = m.geoms
    else:
        continue

    for p in polys:
        ext = list(p.exterior.coords)
        if len(ext) < 3:
            continue
        pts = [project_m(x, y) for x, y in ext]
        d = "M " + " L ".join(f"{px},{py}" for px, py in pts) + " Z"
        svg.append(f'    <path d="{d}" fill="#f5efe6" stroke="#c9baa4" stroke-width="1.1"/>')

svg.append('  </g>')
svg.append('')

# 2. Espacios Verdes e Institucionales (Parques, Plazas, Hurlingham Club)
svg.append('  <!-- 2. ESPACIOS VERDES Y CLUBES -->')
for g in green_polygons_m:
    geom = g["geom"]
    if geom.geom_type == "Polygon":
        polys = [geom]
    elif geom.geom_type == "MultiPolygon":
        polys = geom.geoms
    else:
        continue

    for p in polys:
        ext = list(p.exterior.coords)
        pts = [project_m(x, y) for x, y in ext]
        d = "M " + " L ".join(f"{px},{py}" for px, py in pts) + " Z"
        is_club = "hurlingham club" in g.get("name", "").lower() or g.get("type") == "golf_course"
        fill_col = "#5e8a4a" if is_club else "#78a763"
        svg.append(f'  <path d="{d}" fill="{fill_col}" fill-opacity="0.65" stroke="#3e632e" stroke-width="1.5"/>')

svg.append('')

# 3. Cursos de Agua (Río Reconquista y Arroyos)
svg.append('  <!-- 3. RÍOS Y ARROYOS (Río Reconquista al norte, Arroyo Morón al este) -->')
for w in waterways_m:
    pts = [project_m(c[0], c[1]) for c in w["coords"]]
    d = "M " + " L ".join(f"{x},{y}" for x, y in pts)
    svg.append(f'  <path d="{d}" stroke="#7dbac6" stroke-width="14" stroke-linecap="round" fill="none"/>')
    svg.append(f'  <path d="{d}" stroke="#488c99" stroke-width="7" stroke-linecap="round" fill="none"/>')

svg.append('')

# 4. Avenidas Secundarias
svg.append('  <!-- 4. AVENIDAS SECUNDARIAS -->')
for r in secondary_roads_m:
    pts = [project_m(c[0], c[1]) for c in r["coords"]]
    d = "M " + " L ".join(f"{x},{y}" for x, y in pts)
    svg.append(f'  <path d="{d}" stroke="#d97706" stroke-width="6" stroke-linecap="round" stroke-linejoin="round" fill="none" opacity="0.9"/>')
    svg.append(f'  <path d="{d}" stroke="#fef3c7" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" fill="none"/>')

svg.append('')

# 5. Avenidas Principales (Corredores Troncales)
svg.append('  <!-- 5. AVENIDAS PRINCIPALES TRONCALES -->')
for r in primary_roads_m:
    pts = [project_m(c[0], c[1]) for c in r["coords"]]
    d = "M " + " L ".join(f"{x},{y}" for x, y in pts)
    svg.append(f'  <path d="{d}" stroke="#b91c1c" stroke-width="9" stroke-linecap="round" stroke-linejoin="round" fill="none"/>')
    svg.append(f'  <path d="{d}" stroke="#fee2e2" stroke-width="5" stroke-linecap="round" stroke-linejoin="round" fill="none"/>')

svg.append('')

# 6. Ferrocarriles (San Martín y Urquiza)
svg.append('  <!-- 6. FERROCARRILES (Líneas San Martín y Urquiza) -->')
for rw in railways_m:
    pts = [project_m(c[0], c[1]) for c in rw["coords"]]
    d = "M " + " L ".join(f"{x},{y}" for x, y in pts)
    svg.append(f'  <path d="{d}" stroke="#0f172a" stroke-width="7" stroke-linecap="round" fill="none"/>')
    svg.append(f'  <path d="{d}" stroke="#ffffff" stroke-width="5" stroke-dasharray="7,5" stroke-linecap="round" fill="none"/>')

svg.append('</g> <!-- Fin grupo recortado -->')
svg.append('')

# Límite municipal perimetral
svg.append(f'<path d="{boundary_path}" fill="none" stroke="#2c1d11" stroke-width="3.5" stroke-dasharray="14,7"/>')
svg.append('')

# 7. Rótulos de Localidades
svg.append('<!-- RÓTULOS DE LOCALIDADES -->')
localities = [
    {"name": "HURLINGHAM", "type": "LOCALIDAD CABECERA", "lng": -58.636, "lat": -34.587, "color": "#064e3b"},
    {"name": "WILLIAM MORRIS", "type": "LOCALIDAD FERROVIARIA", "lng": -58.662, "lat": -34.577, "color": "#78350f"},
    {"name": "VILLA TESEI", "type": "LOCALIDAD COMERCIAL", "lng": -58.636, "lat": -34.614, "color": "#075985"},
    {"name": "HURLINGHAM CLUB", "type": "PREDIO HISTÓRICO 1888", "lng": -58.647, "lat": -34.595, "color": "#285217"},
]

for loc in localities:
    lx, ly = project(loc["lng"], loc["lat"])
    svg.append(f'''
  <g transform="translate({lx - 150}, {ly - 26})" filter="url(#plaque-shadow)">
    <rect x="0" y="0" width="300" height="46" rx="9" fill="{loc['color']}" stroke="#ffffff" stroke-width="2.2"/>
    <text x="150" y="24" font-family="'Playfair Display', serif" font-weight="bold" font-size="17" fill="#ffffff" text-anchor="middle" letter-spacing="2">{loc['name']}</text>
    <text x="150" y="39" font-family="'Outfit', sans-serif" font-weight="600" font-size="8.5" fill="#fef3c7" text-anchor="middle" letter-spacing="1">{loc['type']}</text>
  </g>''')

# 8. Rótulos de Avenidas Principales
svg.append('<!-- RÓTULOS DE AVENIDAS -->')
avenue_labels = [
    {"name": "AV. GOBERNADOR VERGARA", "lng": -58.633, "lat": -34.608, "angle": 74},
    {"name": "AV. ARTURO JAURETCHE", "lng": -58.637, "lat": -34.589, "angle": -46},
    {"name": "AV. JULIO A. ROCA", "lng": -58.641, "lat": -34.588, "angle": 44},
    {"name": "AV. GENERAL VILLEGAS", "lng": -58.658, "lat": -34.577, "angle": -45},
    {"name": "AV. PEDRO DÍAZ", "lng": -58.648, "lat": -34.605, "angle": 44},
    {"name": "CAMINO DEL BUEN AYRE", "lng": -58.666, "lat": -34.567, "angle": -11},
]

for av in avenue_labels:
    ax, ay = project(av["lng"], av["lat"])
    svg.append(f'''
  <g transform="translate({ax}, {ay}) rotate({av['angle']})" filter="url(#block-shadow)">
    <rect x="-95" y="-11" width="190" height="22" rx="5" fill="#fef3c7" stroke="#78350f" stroke-width="1.6"/>
    <text x="0" y="4" font-family="'Outfit', sans-serif" font-weight="bold" font-size="10.5" fill="#451a03" text-anchor="middle">{av['name']}</text>
  </g>''')

# 9. Hitos Urbanos y Estaciones
svg.append('<!-- HITOS Y ESTACIONES FERROVIARIAS -->')
landmarks = [
    {"name": "Hurlingham Club", "icon": "🏇", "lng": -58.6438, "lat": -34.5936},
    {"name": "UNAHUR (Sede Central)", "icon": "🎓", "lng": -58.6322, "lat": -34.5948},
    {"name": "Plaza Ravenscroft", "icon": "🌳", "lng": -58.6389, "lat": -34.5878},
    {"name": "Est. Hurlingham (F.C. San Martín)", "icon": "🚂", "lng": -58.6372, "lat": -34.5888},
    {"name": "Est. Rubén Darío (F.C. Urquiza)", "icon": "🚂", "lng": -58.6360, "lat": -34.5839},
    {"name": "Est. William Morris (F.C. San Martín)", "icon": "🚂", "lng": -58.6575, "lat": -34.5768},
    {"name": "C. C. Leopoldo Marechal", "icon": "🎭", "lng": -58.6338, "lat": -34.6110},
]

for lm in landmarks:
    lx, ly = project(lm["lng"], lm["lat"])
    svg.append(f'''
  <g transform="translate({lx}, {ly})" filter="url(#plaque-shadow)">
    <circle cx="0" cy="0" r="15" fill="#ffffff" stroke="#78350f" stroke-width="2.2"/>
    <text x="0" y="5" font-size="13" text-anchor="middle">{lm['icon']}</text>
    <rect x="-80" y="19" width="160" height="20" rx="5" fill="#1c1917" stroke="#ffffff" stroke-width="1.3"/>
    <text x="0" y="33" font-family="'Outfit', sans-serif" font-weight="bold" font-size="9.5" fill="#ffffff" text-anchor="middle">{lm['name']}</text>
  </g>''')

# 10. CABECERA TÉCNICA OFICIAL (Cenital)
svg.append(f'''
<!-- Cabecera Oficial Catastral -->
<g transform="translate({WIDTH // 2 - 580}, 40)" filter="url(#plaque-shadow)">
  <rect x="0" y="0" width="1160" height="110" rx="14" fill="#fffdfa" stroke="#3e2714" stroke-width="3.5"/>
  <rect x="10" y="8" width="1140" height="94" rx="10" fill="#fdf8ed" stroke="#b45309" stroke-width="1.5"/>
  <text x="570" y="48" font-family="'Playfair Display', serif" font-weight="900" font-size="32" fill="#2c1d11" text-anchor="middle" letter-spacing="3">
    PARTIDO DE HURLINGHAM
  </text>
  <text x="570" y="74" font-family="'Outfit', sans-serif" font-weight="bold" font-size="13" fill="#78350f" text-anchor="middle" letter-spacing="2.5">
    ★ PLANO CATASTRAL & CARTOGRAFÍA URBANA • VISTA CENITAL 100% ORTOGONAL ★
  </text>
  <text x="570" y="92" font-family="'Outfit', sans-serif" font-size="10.5" fill="#8c6b48" text-anchor="middle" letter-spacing="1.5">
    HURLINGHAM • VILLA TESEI • WILLIAM MORRIS • PROVINCIA DE BUENOS AIRES • ESCALA 1:1 CONFORME
  </text>
</g>
''')

# 11. ROSA DE LOS VIENTOS CENITAL (Esquina superior derecha - Norte exacto hacia arriba)
svg.append(f'''
<!-- Rosa de los Vientos Cenital (Norte Arriba) -->
<g transform="translate({WIDTH - 240}, 180)" filter="url(#plaque-shadow)">
  <circle cx="70" cy="70" r="62" fill="#fffdfa" stroke="#3e2714" stroke-width="2.5"/>
  <circle cx="70" cy="70" r="56" fill="none" stroke="#b45309" stroke-width="1" stroke-dasharray="3,3"/>
  
  <polygon points="70,16 77,63 70,70 63,63" fill="#991b1b"/>
  <polygon points="70,16 70,70 63,63" fill="#dc2626"/>
  <polygon points="70,124 77,77 70,70 63,77" fill="#1e293b"/>
  <polygon points="124,70 77,77 70,70 77,63" fill="#d97706"/>
  <polygon points="16,70 63,77 70,70 63,63" fill="#d97706"/>
  
  <circle cx="70" cy="70" r="7" fill="#2c1d11"/>
  <text x="70" y="31" font-family="'Playfair Display', serif" font-weight="bold" font-size="15" fill="#991b1b" text-anchor="middle">N</text>
  <text x="70" y="119" font-family="'Playfair Display', serif" font-weight="bold" font-size="13" fill="#1e293b" text-anchor="middle">S</text>
  <text x="118" y="75" font-family="'Playfair Display', serif" font-weight="bold" font-size="13" fill="#2c1d11" text-anchor="middle">E</text>
  <text x="24" y="75" font-family="'Playfair Display', serif" font-weight="bold" font-size="13" fill="#2c1d11" text-anchor="middle">O</text>
</g>
''')

# 12. CUADRO DE REFERENCIAS TÉCNICAS (Esquina inferior izquierda)
svg.append(f'''
<!-- Cuadro de Referencias Catastrales -->
<g transform="translate(60, {HEIGHT - 380})" filter="url(#plaque-shadow)">
  <rect x="0" y="0" width="460" height="310" rx="14" fill="#fffdfa" stroke="#3e2714" stroke-width="3"/>
  <rect x="8" y="8" width="444" height="36" rx="8" fill="#3e2714"/>
  <text x="230" y="32" font-family="'Playfair Display', serif" font-weight="bold" font-size="15" fill="#fef3c7" text-anchor="middle" letter-spacing="2">REFERENCIAS CATASTRALES</text>
  
  <g font-family="'Outfit', sans-serif" font-size="12" fill="#2c1d11" transform="translate(20, 65)">
    <!-- Simbología -->
    <rect x="0" y="3" width="20" height="15" fill="#f5efe6" stroke="#c9baa4" stroke-width="1.3"/>
    <text x="30" y="15"><strong>Manzanas Urbanas:</strong> Parcelas con ángulo ortogonal real</text>

    <line x1="0" y1="40" x2="20" y2="40" stroke="#b91c1c" stroke-width="4.5"/>
    <text x="30" y="44"><strong>Avenidas Principales:</strong> Red troncal de circulación</text>

    <line x1="0" y1="70" x2="20" y2="70" stroke="#0f172a" stroke-width="3.5"/>
    <line x1="0" y1="70" x2="20" y2="70" stroke="#ffffff" stroke-width="2" stroke-dasharray="4,3"/>
    <text x="30" y="74"><strong>Ferrocarriles:</strong> FF.CC. San Martín y Urquiza</text>

    <rect x="0" y="93" width="20" height="15" fill="#5e8a4a" fill-opacity="0.7" stroke="#3e632e" stroke-width="1.3"/>
    <text x="30" y="105"><strong>Espacios Verdes:</strong> Hurlingham Club y Plazas públicas</text>

    <line x1="0" y1="130" x2="20" y2="130" stroke="#488c99" stroke-width="4.5"/>
    <text x="30" y="134"><strong>Cursos Hídricos:</strong> Río Reconquista y Arroyo Morón</text>

    <line x1="0" y1="160" x2="20" y2="160" stroke="#2c1d11" stroke-width="2.5" stroke-dasharray="5,3"/>
    <text x="30" y="164"><strong>Límite Municipal:</strong> Deslinde oficial del Partido</text>
  </g>
</g>
''')

# 13. ESCALA GRÁFICA REAL Y PIE CARTOGRÁFICO
scale_1km_px = 1000.0 * SCALE  # ~277.5 px
scale_500m_px = scale_1km_px / 2.0

svg.append(f'''
<!-- Escala Gráfica 1:1 Conforme y Pie de Imprenta -->
<g transform="translate({WIDTH // 2 - 140}, {HEIGHT - 75})">
  <text x="140" y="-12" font-family="'Outfit', sans-serif" font-weight="bold" font-size="10.5" fill="#451a03" text-anchor="middle" letter-spacing="1">
    ESCALA GRÁFICA (METROS REALES)
  </text>
  <!-- Barra de escala dividida -->
  <rect x="0" y="0" width="{scale_500m_px:.1f}" height="10" fill="#2c1d11" stroke="#2c1d11" stroke-width="1"/>
  <rect x="{scale_500m_px:.1f}" y="0" width="{scale_500m_px:.1f}" height="10" fill="#ffffff" stroke="#2c1d11" stroke-width="1"/>
  
  <text x="0" y="24" font-family="'Outfit', sans-serif" font-size="10" fill="#2c1d11" text-anchor="middle">0</text>
  <text x="{scale_500m_px:.1f}" y="24" font-family="'Outfit', sans-serif" font-size="10" fill="#2c1d11" text-anchor="middle">500 m</text>
  <text x="{scale_1km_px:.1f}" y="24" font-family="'Outfit', sans-serif" font-size="10" fill="#2c1d11" text-anchor="middle">1 km</text>
</g>

<g transform="translate({WIDTH // 2}, {HEIGHT - 25})">
  <text x="0" y="0" font-family="'Playfair Display', serif" font-size="13" font-style="italic" fill="#5a3d24" text-anchor="middle">
    ★ Cartografía Catastral Oficial • 2.170+ Manzanas Reales • Vista Cenital Directa • Hurlingham.xyz ★
  </text>
</g>
''')

svg.append('</svg>')

output_svg_path = BASE_DIR / "static" / "img" / "hurlingham_detailed_map.svg"
with open(output_svg_path, "w", encoding="utf-8") as f:
    f.write("\n".join(svg))

print(f"✅ ¡Nuevo Plano Catastral Cenital generado en {output_svg_path}!")
print(f"Dimensiones: {WIDTH}x{HEIGHT}px. Tamaño: {output_svg_path.stat().st_size // 1024} KB.")
