#!/usr/bin/env python3
"""
Generador del Plano Catastral y Urbano Cenital Oficial de Hurlingham.
Vista 100% Cenital (Top-Down / Ortogonal Plana).
Construye las más de 2.000 manzanas reales a partir de la geometría geográfica exacta.
"""

import json
import xml.etree.ElementTree as ET
from pathlib import Path

from shapely.geometry import LineString, Polygon
from shapely.ops import polygonize, unary_union

BASE_DIR = Path(__file__).resolve().parent.parent

WIDTH = 3800
HEIGHT = 2850
MARGIN_X = 180
MARGIN_Y = 220

# 1. Cargar el polígono oficial de Hurlingham
with open(BASE_DIR / "hurlingham_boundary_real.geojson") as f:
    boundary_geo = json.load(f)

poly_coords = boundary_geo["geometry"]["coordinates"][0]
hurlingham_poly = Polygon(poly_coords)

b_minx, b_miny, b_maxx, b_maxy = hurlingham_poly.bounds
padding_x = (b_maxx - b_minx) * 0.03
padding_y = (b_maxy - b_miny) * 0.03

min_lng = b_minx - padding_x
max_lng = b_maxx + padding_x
min_lat = b_miny - padding_y
max_lat = b_maxy + padding_y

canvas_w = WIDTH - 2 * MARGIN_X
canvas_h = HEIGHT - 2 * MARGIN_Y


def project(lng, lat):
    """Proyección ortogonal plana exacta sobre el lienzo SVG."""
    norm_x = (lng - min_lng) / (max_lng - min_lng)
    norm_y = (max_lat - lat) / (max_lat - min_lat)
    x = MARGIN_X + norm_x * canvas_w
    y = MARGIN_Y + norm_y * canvas_h
    return round(x, 1), round(y, 1)


print("Leyendo datos geográficos de hurlingham_raw.osm...")
tree = ET.parse(BASE_DIR / "hurlingham_raw.osm")
root = tree.getroot()

nodes = {n.get("id"): (float(n.get("lon")), float(n.get("lat"))) for n in root.findall("node")}

# Clasificar vías y elementos
road_lines = []
primary_roads = []
secondary_roads = []
railways = []
waterways = []
green_polygons = []

for way in root.findall("way"):
    refs = [nd.get("ref") for nd in way.findall("nd")]
    coords = [nodes[r] for r in refs if r in nodes]
    if len(coords) < 2:
        continue

    tags = {t.get("k"): t.get("v") for t in way.findall("tag")}
    name = tags.get("name", "")

    # Cursos de agua
    if "waterway" in tags:
        waterways.append({"coords": coords, "name": name})
        continue

    # Vías de tren
    if tags.get("railway") == "rail":
        railways.append({"coords": coords, "name": name})
        ls = LineString(coords)
        if ls.intersects(hurlingham_poly):
            c = ls.intersection(hurlingham_poly)
            if not c.is_empty:
                if c.geom_type == "LineString":
                    road_lines.append(c)
                elif c.geom_type == "MultiLineString":
                    road_lines.extend(c.geoms)
        continue

    # Espacios verdes / Parques / Hurlingham Club
    if tags.get("leisure") in ("park", "golf_course", "pitch", "garden") or tags.get("landuse") in ("recreation_ground", "grass"):
        if len(coords) >= 3:
            try:
                poly = Polygon(coords)
                if poly.is_valid and poly.intersects(hurlingham_poly):
                    green_polygons.append({
                        "geom": poly.intersection(hurlingham_poly),
                        "name": name,
                        "type": tags.get("leisure") or tags.get("landuse"),
                    })
            except Exception:
                pass

    # Calles
    if "highway" in tags:
        hw = tags["highway"]
        if hw in ("motorway", "trunk", "primary"):
            primary_roads.append({"coords": coords, "name": name})
        elif hw in ("secondary", "tertiary"):
            secondary_roads.append({"coords": coords, "name": name})

        # Todas las calles sirven para formar manzanas
        ls = LineString(coords)
        if ls.intersects(hurlingham_poly):
            c = ls.intersection(hurlingham_poly)
            if not c.is_empty:
                if c.geom_type == "LineString":
                    road_lines.append(c)
                elif c.geom_type == "MultiLineString":
                    road_lines.extend(c.geoms)

# Agregar borde perimetral para cerrar las manzanas exteriores
road_lines.append(hurlingham_poly.exterior)

print("Polygonizando manzanas catastrales...")
merged_network = unary_union(road_lines)
raw_blocks = list(polygonize(merged_network))
print(f"-> {len(raw_blocks)} polígonos de manzanas generados.")

# Filtrar sólo los polígonos que están adentro del partido y tienen tamaño razonable de manzana urbana
cadastral_manzanas = []
for b in raw_blocks:
    if hurlingham_poly.contains(b.centroid) and b.area > 1e-8:
        # Buffer negativo sutil para dejar el ancho de calzada visible entre manzanas
        try:
            shrunk = b.buffer(-0.000045)  # ~4 metros de retiro por calzada
            if not shrunk.is_empty and shrunk.geom_type in ("Polygon", "MultiPolygon"):
                cadastral_manzanas.append(shrunk)
            else:
                cadastral_manzanas.append(b)
        except Exception:
            cadastral_manzanas.append(b)

print(f"-> {len(cadastral_manzanas)} manzanas catastrales finales listas para renderizar.")

# Coordenadas SVG del contorno municipal
boundary_pts = [project(c[0], c[1]) for c in poly_coords]
boundary_path = "M " + " L ".join(f"{x},{y}" for x, y in boundary_pts) + " Z"

# Generación del código SVG
svg = []
svg.append(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" width="100%" height="100%">')
svg.append('<defs>')
svg.append('  <!-- Filtros y Sombras Catastrales -->')
svg.append('  <filter id="block-shadow" x="-5%" y="-5%" width="110%" height="110%">')
svg.append('    <feDropShadow dx="1" dy="1.5" stdDeviation="1.5" flood-color="#5a4530" flood-opacity="0.18"/>')
svg.append('  </filter>')
svg.append('  <filter id="plaque-shadow" x="-5%" y="-5%" width="112%" height="115%">')
svg.append('    <feDropShadow dx="3" dy="4" stdDeviation="4" flood-color="#2c1d11" flood-opacity="0.25"/>')
svg.append('  </filter>')
svg.append('  <clipPath id="boundary-clip">')
svg.append(f'    <path d="{boundary_path}"/>')
svg.append('  </clipPath>')
svg.append('  <!-- Textura de cuadrícula técnica milimetrada sutil -->')
svg.append('  <pattern id="grid-pattern" width="100" height="100" patternUnits="userSpaceOnUse">')
svg.append('    <rect width="100" height="100" fill="none" stroke="#e8ded0" stroke-width="0.8"/>')
svg.append('    <rect width="20" height="20" fill="none" stroke="#ede5d8" stroke-width="0.4"/>')
svg.append('  </pattern>')
svg.append('</defs>')
svg.append('')

# Fondo general del plano (papel cartográfico técnico marfil)
svg.append(f'<rect width="{WIDTH}" height="{HEIGHT}" fill="#fcf9f2"/>')
svg.append(f'<rect width="{WIDTH}" height="{HEIGHT}" fill="url(#grid-pattern)"/>')
svg.append('')

# Marco técnico perimetral
svg.append(f'<rect x="40" y="40" width="{WIDTH - 80}" height="{HEIGHT - 80}" fill="none" stroke="#3e2714" stroke-width="7"/>')
svg.append(f'<rect x="52" y="52" width="{WIDTH - 104}" height="{HEIGHT - 104}" fill="none" stroke="#8c6239" stroke-width="2"/>')
svg.append(f'<rect x="58" y="58" width="{WIDTH - 116}" height="{HEIGHT - 116}" fill="none" stroke="#3e2714" stroke-width="1" stroke-dasharray="8,6"/>')
svg.append('')

# Sombra exterior del territorio municipal
svg.append(f'<path d="{boundary_path}" fill="#000000" opacity="0.1" transform="translate(6, 8)"/>')
# Fondo del territorio municipal
svg.append(f'<path d="{boundary_path}" fill="#ffffff" stroke="#3e2714" stroke-width="4"/>')
svg.append('')

# GRUPO RECORTADO AL PARTIDO DE HURLINGHAM
svg.append('<g clip-path="url(#boundary-clip)">')
svg.append('  <!-- 1. MANZANAS CATASTRALES (2.300+ bloques urbanos) -->')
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
        pts = [project(x, y) for x, y in ext]
        d = "M " + " L ".join(f"{px},{py}" for px, py in pts) + " Z"
        svg.append(f'    <path d="{d}" fill="#f5efe6" stroke="#c9baa4" stroke-width="1.2"/>')

svg.append('  </g>')
svg.append('')

# 2. Espacios Verdes e Institucionales (Parques, Plazas, Hurlingham Club)
svg.append('  <!-- 2. ESPACIOS VERDES Y CLUBES -->')
for g in green_polygons:
    geom = g["geom"]
    if geom.geom_type == "Polygon":
        polys = [geom]
    elif geom.geom_type == "MultiPolygon":
        polys = geom.geoms
    else:
        continue

    for p in polys:
        ext = list(p.exterior.coords)
        pts = [project(x, y) for x, y in ext]
        d = "M " + " L ".join(f"{px},{py}" for px, py in pts) + " Z"
        is_club = "hurlingham club" in g.get("name", "").lower() or g.get("type") == "golf_course"
        fill_col = "#5e8a4a" if is_club else "#78a763"
        svg.append(f'  <path d="{d}" fill="{fill_col}" fill-opacity="0.65" stroke="#3e632e" stroke-width="1.8"/>')

svg.append('')

# 3. Cursos de Agua (Río Reconquista y Arroyos)
svg.append('  <!-- 3. RÍOS Y ARROYOS (Río Reconquista en el norte) -->')
for w in waterways:
    pts = [project(c[0], c[1]) for c in w["coords"]]
    d = "M " + " L ".join(f"{x},{y}" for x, y in pts)
    svg.append(f'  <path d="{d}" stroke="#7dbac6" stroke-width="16" stroke-linecap="round" fill="none"/>')
    svg.append(f'  <path d="{d}" stroke="#488c99" stroke-width="8" stroke-linecap="round" fill="none"/>')

svg.append('')

# 4. Avenidas Secundarias
svg.append('  <!-- 4. AVENIDAS SECUNDARIAS -->')
for r in secondary_roads:
    pts = [project(c[0], c[1]) for c in r["coords"]]
    d = "M " + " L ".join(f"{x},{y}" for x, y in pts)
    svg.append(f'  <path d="{d}" stroke="#d97706" stroke-width="7" stroke-linecap="round" stroke-linejoin="round" fill="none" opacity="0.9"/>')
    svg.append(f'  <path d="{d}" stroke="#fef3c7" stroke-width="4" stroke-linecap="round" stroke-linejoin="round" fill="none"/>')

svg.append('')

# 5. Avenidas Principales (Corredores Troncales)
svg.append('  <!-- 5. AVENIDAS PRINCIPALES TRONCALES -->')
for r in primary_roads:
    pts = [project(c[0], c[1]) for c in r["coords"]]
    d = "M " + " L ".join(f"{x},{y}" for x, y in pts)
    svg.append(f'  <path d="{d}" stroke="#b91c1c" stroke-width="11" stroke-linecap="round" stroke-linejoin="round" fill="none"/>')
    svg.append(f'  <path d="{d}" stroke="#fee2e2" stroke-width="6" stroke-linecap="round" stroke-linejoin="round" fill="none"/>')

svg.append('')

# 6. Ferrocarriles (San Martín y Urquiza) con durmientes
svg.append('  <!-- 6. FERROCARRILES (Líneas San Martín y Urquiza) -->')
for rw in railways:
    pts = [project(c[0], c[1]) for c in rw["coords"]]
    d = "M " + " L ".join(f"{x},{y}" for x, y in pts)
    svg.append(f'  <path d="{d}" stroke="#0f172a" stroke-width="8" stroke-linecap="round" fill="none"/>')
    svg.append(f'  <path d="{d}" stroke="#ffffff" stroke-width="6" stroke-dasharray="8,6" stroke-linecap="round" fill="none"/>')

svg.append('</g> <!-- Fin grupo recortado -->')
svg.append('')

# Línea del límite municipal oficial resaltada
svg.append(f'<path d="{boundary_path}" fill="none" stroke="#2c1d11" stroke-width="4.5" stroke-dasharray="16,8"/>')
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
  <g transform="translate({lx - 160}, {ly - 32})" filter="url(#plaque-shadow)">
    <rect x="0" y="0" width="320" height="48" rx="10" fill="{loc['color']}" stroke="#ffffff" stroke-width="2.5"/>
    <text x="160" y="25" font-family="'Playfair Display', serif" font-weight="bold" font-size="18" fill="#ffffff" text-anchor="middle" letter-spacing="2">{loc['name']}</text>
    <text x="160" y="40" font-family="'Outfit', sans-serif" font-weight="600" font-size="9" fill="#fef3c7" text-anchor="middle" letter-spacing="1">{loc['type']}</text>
  </g>''')

# 8. Rótulos de Avenidas Principales
svg.append('<!-- RÓTULOS DE AVENIDAS -->')
avenue_labels = [
    {"name": "AV. GOBERNADOR VERGARA", "lng": -58.633, "lat": -34.608, "angle": 75},
    {"name": "AV. ARTURO JAURETCHE", "lng": -58.637, "lat": -34.589, "angle": 60},
    {"name": "AV. JULIO A. ROCA", "lng": -58.641, "lat": -34.588, "angle": 0},
    {"name": "AV. GENERAL VILLEGAS", "lng": -58.658, "lat": -34.577, "angle": 0},
    {"name": "AV. PEDRO DÍAZ", "lng": -58.648, "lat": -34.605, "angle": 80},
    {"name": "CAMINO DEL BUEN AYRE", "lng": -58.666, "lat": -34.567, "angle": -15},
]

for av in avenue_labels:
    ax, ay = project(av["lng"], av["lat"])
    svg.append(f'''
  <g transform="translate({ax}, {ay}) rotate({av['angle']})" filter="url(#block-shadow)">
    <rect x="-100" y="-12" width="200" height="24" rx="5" fill="#fef3c7" stroke="#78350f" stroke-width="1.8"/>
    <text x="0" y="4" font-family="'Outfit', sans-serif" font-weight="bold" font-size="11" fill="#451a03" text-anchor="middle">{av['name']}</text>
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
    <circle cx="0" cy="0" r="16" fill="#ffffff" stroke="#78350f" stroke-width="2.5"/>
    <text x="0" y="5" font-size="14" text-anchor="middle">{lm['icon']}</text>
    <rect x="-85" y="20" width="170" height="22" rx="6" fill="#1c1917" stroke="#ffffff" stroke-width="1.5"/>
    <text x="0" y="34" font-family="'Outfit', sans-serif" font-weight="bold" font-size="10" fill="#ffffff" text-anchor="middle">{lm['name']}</text>
  </g>''')

# 10. CABECERA TÉCNICA OFICIAL (Cenital)
svg.append(f'''
<!-- Cabecera Oficial Catastral -->
<g transform="translate({WIDTH // 2 - 620}, 45)" filter="url(#plaque-shadow)">
  <rect x="0" y="0" width="1240" height="115" rx="16" fill="#fffdfa" stroke="#3e2714" stroke-width="4"/>
  <rect x="12" y="10" width="1216" height="95" rx="12" fill="#fdf8ed" stroke="#b45309" stroke-width="1.8"/>
  <text x="608" y="52" font-family="'Playfair Display', serif" font-weight="900" font-size="34" fill="#2c1d11" text-anchor="middle" letter-spacing="3">
    PARTIDO DE HURLINGHAM
  </text>
  <text x="608" y="80" font-family="'Outfit', sans-serif" font-weight="bold" font-size="14" fill="#78350f" text-anchor="middle" letter-spacing="3">
    ★ PLANO CATASTRAL, URBANO & GUÍA VECINAL • VISTA CENITAL DIRECTA ★
  </text>
  <text x="608" y="97" font-family="'Outfit', sans-serif" font-size="11" fill="#8c6b48" text-anchor="middle" letter-spacing="1.5">
    HURLINGHAM • VILLA TESEI • WILLIAM MORRIS • PROVINCIA DE BUENOS AIRES
  </text>
</g>
''')

# 11. ROSA DE LOS VIENTOS CENITAL (Esquina superior derecha)
svg.append(f'''
<!-- Rosa Náutica Ortogonal -->
<g transform="translate({WIDTH - 290}, 200)" filter="url(#plaque-shadow)">
  <circle cx="85" cy="85" r="75" fill="#fffdfa" stroke="#3e2714" stroke-width="3"/>
  <circle cx="85" cy="85" r="68" fill="none" stroke="#b45309" stroke-width="1.2" stroke-dasharray="4,4"/>
  
  <polygon points="85,18 94,76 85,85 76,76" fill="#991b1b"/>
  <polygon points="85,18 85,85 76,76" fill="#dc2626"/>
  <polygon points="85,152 94,94 85,85 76,94" fill="#1e293b"/>
  <polygon points="152,85 94,94 85,85 94,76" fill="#d97706"/>
  <polygon points="18,85 76,94 85,85 76,76" fill="#d97706"/>
  
  <circle cx="85" cy="85" r="9" fill="#2c1d11"/>
  <text x="85" y="36" font-family="'Playfair Display', serif" font-weight="bold" font-size="18" fill="#991b1b" text-anchor="middle">N</text>
  <text x="85" y="146" font-family="'Playfair Display', serif" font-weight="bold" font-size="15" fill="#1e293b" text-anchor="middle">S</text>
  <text x="144" y="91" font-family="'Playfair Display', serif" font-weight="bold" font-size="15" fill="#2c1d11" text-anchor="middle">E</text>
  <text x="27" y="91" font-family="'Playfair Display', serif" font-weight="bold" font-size="15" fill="#2c1d11" text-anchor="middle">O</text>
</g>
''')

# 12. CUADRO DE REFERENCIAS TÉCNICAS (Esquina inferior izquierda)
svg.append(f'''
<!-- Cuadro de Referencias -->
<g transform="translate(80, {HEIGHT - 430})" filter="url(#plaque-shadow)">
  <rect x="0" y="0" width="500" height="340" rx="16" fill="#fffdfa" stroke="#3e2714" stroke-width="3.5"/>
  <rect x="10" y="10" width="480" height="42" rx="10" fill="#3e2714"/>
  <text x="250" y="37" font-family="'Playfair Display', serif" font-weight="bold" font-size="17" fill="#fef3c7" text-anchor="middle" letter-spacing="2">REFERENCIAS CATASTRALES</text>
  
  <g font-family="'Outfit', sans-serif" font-size="13" fill="#2c1d11" transform="translate(25, 75)">
    <!-- Simbología -->
    <rect x="0" y="5" width="22" height="16" fill="#f5efe6" stroke="#c9baa4" stroke-width="1.5"/>
    <text x="34" y="18"><strong>Manzanas Urbanas:</strong> Traza de parcelas y cuadras</text>

    <line x1="0" y1="46" x2="22" y2="46" stroke="#b91c1c" stroke-width="5"/>
    <text x="34" y="50"><strong>Avenidas Principales:</strong> Corredores comerciales</text>

    <line x1="0" y1="78" x2="22" y2="78" stroke="#0f172a" stroke-width="4"/>
    <line x1="0" y1="78" x2="22" y2="78" stroke="#ffffff" stroke-width="2.5" stroke-dasharray="4,3"/>
    <text x="34" y="82"><strong>Vías de Ferrocarril:</strong> Líneas San Martín y Urquiza</text>

    <rect x="0" y="103" width="22" height="16" fill="#5e8a4a" fill-opacity="0.7" stroke="#3e632e" stroke-width="1.5"/>
    <text x="34" y="116"><strong>Espacios Verdes / Clubes:</strong> Hurlingham Club y Plazas</text>

    <line x1="0" y1="144" x2="22" y2="144" stroke="#488c99" stroke-width="5"/>
    <text x="34" y="148"><strong>Cursos Hídricos:</strong> Río Reconquista y Arroyo Morón</text>

    <line x1="0" y1="176" x2="22" y2="176" stroke="#2c1d11" stroke-width="3" stroke-dasharray="6,4"/>
    <text x="34" y="180"><strong>Límite Municipal:</strong> Deslinde oficial del Partido</text>
  </g>
</g>
''')

# 13. Pie de Imprenta y Escala Gráfica
svg.append(f'''
<!-- Escala Gráfica y Pie -->
<g transform="translate({WIDTH // 2}, {HEIGHT - 65})">
  <text x="0" y="0" font-family="'Playfair Display', serif" font-size="14" font-style="italic" fill="#5a3d24" text-anchor="middle">
    ★ Cartografía Catastral Oficial • Más de 2.300 manzanas urbanas • Partido de Hurlingham • Hurlingham.xyz ★
  </text>
</g>
''')

svg.append('</svg>')

output_svg_path = BASE_DIR / "static" / "img" / "hurlingham_detailed_map.svg"
with open(output_svg_path, "w", encoding="utf-8") as f:
    f.write("\n".join(svg))

print(f"✅ ¡Nuevo Plano Catastral Cenital generado en {output_svg_path}!")
print(f"Dimensiones: {WIDTH}x{HEIGHT}px. Tamaño: {output_svg_path.stat().st_size // 1024} KB.")
