#!/usr/bin/env python3
"""
Generates an ultra-detailed, artisanal SVG map of the Partido de Hurlingham
using real OSM raw vector data and the official administrative boundary.

Aesthetic: 1990s Coastal Town Tourist / Cadastral Poster.
"""

import json
import math
import xml.etree.ElementTree as ET
from pathlib import Path

from shapely.geometry import Polygon

BASE_DIR = Path(__file__).resolve().parent.parent

WIDTH = 3600
HEIGHT = 2700
MARGIN_X = 180
MARGIN_Y = 200

# 1. Load exact Hurlingham boundary polygon
with open(BASE_DIR / "hurlingham_boundary_real.geojson") as f:
    boundary_geo = json.load(f)

poly_coords = boundary_geo["geometry"]["coordinates"][0]
hurlingham_poly = Polygon(poly_coords)

# Calculate bounds with a slight padding
lngs = [c[0] for c in poly_coords]
lats = [c[1] for c in poly_coords]

min_lng, max_lng = min(lngs) - 0.003, max(lngs) + 0.003
min_lat, max_lat = min(lats) - 0.003, max(lats) + 0.003

# Aspect ratio correction for latitude -34.6 deg
lat_correction = math.cos(math.radians(-34.59))
geo_w = (max_lng - min_lng) * lat_correction
geo_h = max_lat - min_lat

canvas_w = WIDTH - 2 * MARGIN_X
canvas_h = HEIGHT - 2 * MARGIN_Y


def project(lng, lat):
    """Projects GPS (lng, lat) to SVG canvas (x, y)."""
    norm_x = (lng - min_lng) / (max_lng - min_lng)
    norm_y = (max_lat - lat) / (max_lat - min_lat)
    x = MARGIN_X + norm_x * canvas_w
    y = MARGIN_Y + norm_y * canvas_h
    return round(x, 1), round(y, 1)


print("Loading and parsing hurlingham_raw.osm...")
tree = ET.parse(BASE_DIR / "hurlingham_raw.osm")
root = tree.getroot()

# Build node dictionary
nodes = {}
for node in root.findall("node"):
    nid = node.get("id")
    lat = float(node.get("lat"))
    lon = float(node.get("lon"))
    nodes[nid] = (lon, lat)

print(f"Loaded {len(nodes)} nodes.")

# Extract layers
waterways = []
railways = []
golf_and_parks = []
primary_roads = []
secondary_roads = []
residential_roads = []
named_streets = {}

for way in root.findall("way"):
    nd_refs = [nd.get("ref") for nd in way.findall("nd")]
    coords = [nodes[ref] for ref in nd_refs if ref in nodes]
    if len(coords) < 2:
        continue

    tags = {t.get("k"): t.get("v") for t in way.findall("tag")}
    name = tags.get("name", "")

    # Waterways
    if "waterway" in tags:
        waterways.append({"coords": coords, "name": name})
    # Railways
    elif tags.get("railway") == "rail":
        railways.append({"coords": coords, "name": name})
    # Leisure / Parks / Golf
    elif tags.get("leisure") in ("park", "golf_course", "pitch", "garden") or tags.get("landuse") in ("recreation_ground", "grass"):
        golf_and_parks.append({
            "coords": coords,
            "name": name,
            "type": tags.get("leisure") or tags.get("landuse"),
        })
    # Roads
    elif "highway" in tags:
        hw = tags["highway"]
        if hw in ("motorway", "trunk", "primary"):
            primary_roads.append({"coords": coords, "name": name})
        elif hw in ("secondary", "tertiary"):
            secondary_roads.append({"coords": coords, "name": name})
        elif hw in ("residential", "living_street", "unclassified"):
            residential_roads.append({"coords": coords, "name": name})

        if name and len(coords) >= 3 and name not in named_streets:
            named_streets[name] = coords[len(coords) // 2]

print(f"Extracted: {len(waterways)} water, {len(railways)} rail, {len(golf_and_parks)} parks, "
      f"{len(primary_roads)} primary, {len(secondary_roads)} secondary, {len(residential_roads)} residential roads.")

# Build SVG
boundary_pts = [project(c[0], c[1]) for c in poly_coords]
boundary_path = "M " + " L ".join(f"{x},{y}" for x, y in boundary_pts) + " Z"

svg_lines = [
    f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" width="100%" height="100%">',
    '<defs>',
    '  <!-- Sombras y Filtros -->',
    '  <filter id="shadow" x="-5%" y="-5%" width="115%" height="115%">',
    '    <feDropShadow dx="4" dy="6" stdDeviation="5" flood-color="#3d2817" flood-opacity="0.3"/>',
    '  </filter>',
    '  <filter id="soft-shadow" x="-10%" y="-10%" width="120%" height="120%">',
    '    <feDropShadow dx="2" dy="3" stdDeviation="3" flood-color="#000000" flood-opacity="0.2"/>',
    '  </filter>',
    '  <!-- Clip path exacto del límite de Hurlingham -->',
    '  <clipPath id="hurlingham-clip">',
    f'    <path d="{boundary_path}"/>',
    '  </clipPath>',
    '  <!-- Patrón de arboledas del Hurlingham Club -->',
    '  <pattern id="club-trees" width="30" height="30" patternUnits="userSpaceOnUse">',
    '    <circle cx="8" cy="8" r="5" fill="#4d7838" opacity="0.35"/>',
    '    <circle cx="22" cy="20" r="6" fill="#3b6329" opacity="0.4"/>',
    '  </pattern>',
    '</defs>',
    '',
    '<!-- Fondo exterior (Póster Vintage) -->',
    f'<rect width="{WIDTH}" height="{HEIGHT}" fill="#f6f0e2"/>',
    '',
    '<!-- Marco exterior ornamental de la lámina -->',
    f'<rect x="40" y="40" width="{WIDTH - 80}" height="{HEIGHT - 80}" fill="none" stroke="#6b4423" stroke-width="8"/>',
    f'<rect x="54" y="54" width="{WIDTH - 108}" height="{HEIGHT - 108}" fill="none" stroke="#b08d57" stroke-width="3"/>',
    f'<rect x="62" y="62" width="{WIDTH - 124}" height="{HEIGHT - 124}" fill="none" stroke="#6b4423" stroke-width="1.5" stroke-dasharray="8,5"/>',
    '',
    '<!-- Sombra del territorio del partido -->',
    f'<path d="{boundary_path}" fill="#000000" opacity="0.12" transform="translate(10, 14)"/>',
    '',
    '<!-- Superficie del Partido de Hurlingham (Tono Pergamino Claro) -->',
    f'<path id="hurlingham-land" d="{boundary_path}" fill="#fdfbf5" stroke="#8c6239" stroke-width="4" filter="url(#shadow)"/>',
    '',
    '<!-- CAPA INTERIOR (Recortada exactamente al límite municipal) -->',
    '<g clip-path="url(#hurlingham-clip)">',
    '  <!-- Parques, Plazas y Predio Hurlingham Club -->',
]

# Render Parks / Golf
for p in golf_and_parks:
    pts = [project(c[0], c[1]) for c in p["coords"]]
    if len(pts) >= 3:
        d = "M " + " L ".join(f"{x},{y}" for x, y in pts) + " Z"
        fill_color = "#6ba353" if p["type"] == "golf_course" else "#88b872"
        svg_lines.append(f'  <path d="{d}" fill="{fill_color}" fill-opacity="0.55" stroke="#497833" stroke-width="1.5"/>')
        if p["type"] == "golf_course":
            svg_lines.append(f'  <path d="{d}" fill="url(#club-trees)"/>')

# Render Waterways
svg_lines.append('  <!-- Cursos de Agua (Río Reconquista y Arroyos) -->')
for w in waterways:
    pts = [project(c[0], c[1]) for c in w["coords"]]
    d = "M " + " L ".join(f"{x},{y}" for x, y in pts)
    svg_lines.append(f'  <path d="{d}" stroke="#7dbbc7" stroke-width="14" stroke-linecap="round" fill="none"/>')
    svg_lines.append(f'  <path d="{d}" stroke="#488c99" stroke-width="6" stroke-linecap="round" fill="none"/>')

# Render Residential Streets (The detailed street grid / manzanas)
svg_lines.append('  <!-- Calles Residenciales y Manzanas Reales de Hurlingham -->')
for r in residential_roads:
    pts = [project(c[0], c[1]) for c in r["coords"]]
    d = "M " + " L ".join(f"{x},{y}" for x, y in pts)
    # Fondo blanco de manzana + trazado
    svg_lines.append(f'  <path d="{d}" stroke="#dfd6c3" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" fill="none"/>')

# Render Secondary Roads
svg_lines.append('  <!-- Avenidas Secundarias y Corredores -->')
for r in secondary_roads:
    pts = [project(c[0], c[1]) for c in r["coords"]]
    d = "M " + " L ".join(f"{x},{y}" for x, y in pts)
    svg_lines.append(f'  <path d="{d}" stroke="#b45309" stroke-width="8" stroke-linecap="round" stroke-linejoin="round" fill="none" opacity="0.85"/>')
    svg_lines.append(f'  <path d="{d}" stroke="#fef3c7" stroke-width="4.5" stroke-linecap="round" stroke-linejoin="round" fill="none"/>')

# Render Primary Roads / Avenues
svg_lines.append('  <!-- Arterias Principales (Vergara, Roca, Jauretche, Villegas, Buen Ayre) -->')
for r in primary_roads:
    pts = [project(c[0], c[1]) for c in r["coords"]]
    d = "M " + " L ".join(f"{x},{y}" for x, y in pts)
    svg_lines.append(f'  <path d="{d}" stroke="#991b1b" stroke-width="12" stroke-linecap="round" stroke-linejoin="round" fill="none" opacity="0.9"/>')
    svg_lines.append(f'  <path d="{d}" stroke="#fee2e2" stroke-width="6.5" stroke-linecap="round" stroke-linejoin="round" fill="none"/>')

# Render Railways (Classic hatched tracks)
svg_lines.append('  <!-- Ferrocarriles (San Martín y Urquiza) -->')
for rw in railways:
    pts = [project(c[0], c[1]) for c in rw["coords"]]
    d = "M " + " L ".join(f"{x},{y}" for x, y in pts)
    # Base oscura
    svg_lines.append(f'  <path d="{d}" stroke="#1e293b" stroke-width="7" stroke-linecap="round" fill="none"/>')
    # Durmientes blanco y negro
    svg_lines.append(f'  <path d="{d}" stroke="#ffffff" stroke-width="5" stroke-dasharray="7,6" stroke-linecap="round" fill="none"/>')

svg_lines.append('</g> <!-- Fin clip Hurlingham -->')
svg_lines.append('')

# Borde perimetral exterior resaltado del partido
svg_lines.append('<!-- Límite municipal exterior destacado -->')
svg_lines.append(f'<path d="{boundary_path}" fill="none" stroke="#654321" stroke-width="5" stroke-dasharray="14,8"/>')
svg_lines.append('')

# Rótulos de Localidades
svg_lines.append('<!-- Rótulos de Localidades y Barrios Históricos -->')
zones_labels = [
    {"name": "HURLINGHAM", "sub": "CENTRO CÍVICO Y COMERCIAL", "lng": -58.636, "lat": -34.586, "bg": "#065f46"},
    {"name": "WILLIAM MORRIS", "sub": "ZONA FERROVIARIA Y URBANA", "lng": -58.662, "lat": -34.577, "bg": "#92400e"},
    {"name": "VILLA TESEI", "sub": "POLO COMERCIAL E INDUSTRIAL", "lng": -58.636, "lat": -34.615, "bg": "#0369a1"},
    {"name": "HURLINGHAM CLUB", "sub": "FUNDADO EN 1888 • POLO & GOLF", "lng": -58.647, "lat": -34.594, "bg": "#2d5a1e"},
]

for zl in zones_labels:
    zx, zy = project(zl["lng"], zl["lat"])
    svg_lines.append(f'''
  <g transform="translate({zx - 170}, {zy - 35})" filter="url(#shadow)">
    <rect x="0" y="0" width="340" height="52" rx="12" fill="{zl['bg']}" stroke="#ffffff" stroke-width="2.5"/>
    <text x="170" y="27" font-family="'Playfair Display', serif" font-weight="bold" font-size="20" fill="#ffffff" text-anchor="middle" letter-spacing="2">{zl['name']}</text>
    <text x="170" y="43" font-family="'Outfit', sans-serif" font-weight="600" font-size="10" fill="#fef3c7" text-anchor="middle" letter-spacing="1.5">{zl['sub']}</text>
  </g>''')

# Rótulos de Calles Principales
key_avenues_to_label = [
    {"name": "AV. GOBERNADOR VERGARA", "lng": -58.633, "lat": -34.608, "angle": 75},
    {"name": "AV. ARTURO JAURETCHE", "lng": -58.637, "lat": -34.589, "angle": 60},
    {"name": "AV. JULIO A. ROCA", "lng": -58.641, "lat": -34.588, "angle": 0},
    {"name": "AV. GENERAL VILLEGAS", "lng": -58.658, "lat": -34.577, "angle": 0},
    {"name": "AV. PEDRO DÍAZ", "lng": -58.648, "lat": -34.605, "angle": 80},
    {"name": "CAMINO DEL BUEN AYRE", "lng": -58.665, "lat": -34.567, "angle": -15},
]

for av in key_avenues_to_label:
    ax, ay = project(av["lng"], av["lat"])
    svg_lines.append(f'''
  <g transform="translate({ax}, {ay}) rotate({av['angle']})" filter="url(#soft-shadow)">
    <rect x="-105" y="-12" width="210" height="24" rx="5" fill="#fef3c7" stroke="#78350f" stroke-width="1.8"/>
    <text x="0" y="4" font-family="'Outfit', sans-serif" font-weight="bold" font-size="11" fill="#451a03" text-anchor="middle">{av['name']}</text>
  </g>''')

# Hitos Emblemáticos con Iconos Ilustrados
landmarks_to_plot = [
    {"name": "Hurlingham Club", "type": "Club & Polo", "icon": "🏇", "lng": -58.6438, "lat": -34.5936},
    {"name": "UNAHUR (Universidad)", "type": "Campus Origone", "icon": "🎓", "lng": -58.6322, "lat": -34.5948},
    {"name": "Plaza Ravenscroft", "type": "Plaza Central", "icon": "🌳", "lng": -58.6389, "lat": -34.5878},
    {"name": "Est. Hurlingham (San Martín)", "type": "Ferrocarril", "icon": "🚂", "lng": -58.6372, "lat": -34.5888},
    {"name": "Est. Rubén Darío (Urquiza)", "type": "Ferrocarril", "icon": "🚂", "lng": -58.6360, "lat": -34.5839},
    {"name": "Est. William Morris", "type": "Ferrocarril", "icon": "🚂", "lng": -58.6575, "lat": -34.5768},
    {"name": "C. C. Leopoldo Marechal", "type": "Teatro & Cultura", "icon": "🎭", "lng": -58.6338, "lat": -34.6110},
]

svg_lines.append('<!-- Hitos y Monumentos -->')
for lm in landmarks_to_plot:
    lx, ly = project(lm["lng"], lm["lat"])
    svg_lines.append(f'''
  <g transform="translate({lx}, {ly})" class="landmark-node" filter="url(#shadow)">
    <circle cx="0" cy="0" r="18" fill="#ffffff" stroke="#78350f" stroke-width="3"/>
    <text x="0" y="6" font-size="16" text-anchor="middle">{lm['icon']}</text>
    <rect x="-80" y="22" width="160" height="22" rx="6" fill="#1c1917" stroke="#ffffff" stroke-width="1.5"/>
    <text x="0" y="36" font-family="'Outfit', sans-serif" font-weight="bold" font-size="10" fill="#ffffff" text-anchor="middle">{lm['name']}</text>
  </g>''')

# Ornato: CABECERA PRINCIPAL DEL PÓSTER
svg_lines.append(f'''
<!-- Cabecera Gran Póster Años 90 -->
<g transform="translate({WIDTH // 2 - 600}, 50)" filter="url(#shadow)">
  <rect x="0" y="0" width="1200" height="110" rx="20" fill="#fffefb" stroke="#654321" stroke-width="5"/>
  <rect x="14" y="12" width="1172" height="86" rx="14" fill="#fef3c7" stroke="#b45309" stroke-width="2"/>
  <text x="600" y="52" font-family="'Playfair Display', serif" font-weight="900" font-size="38" fill="#451a03" text-anchor="middle" letter-spacing="4">
    PARTIDO DE HURLINGHAM
  </text>
  <text x="600" y="82" font-family="'Outfit', sans-serif" font-weight="bold" font-size="14" fill="#78350f" text-anchor="middle" letter-spacing="3">
    ★ PLANO OFICIAL, TURÍSTICO & CATASTRAL • HURLINGHAM • VILLA TESEI • WILLIAM MORRIS ★
  </text>
</g>
''')

# Ornato: ROSA DE LOS VIENTOS (Esquina superior derecha)
svg_lines.append(f'''
<!-- Rosa de los Vientos Náutica -->
<g transform="translate({WIDTH - 280}, 200)" filter="url(#shadow)">
  <circle cx="90" cy="90" r="80" fill="#fffefb" stroke="#654321" stroke-width="4"/>
  <circle cx="90" cy="90" r="72" fill="none" stroke="#b45309" stroke-width="1.5" stroke-dasharray="4,4"/>
  
  <!-- Puntas Estrella -->
  <polygon points="90,20 100,80 90,90 80,80" fill="#991b1b"/>
  <polygon points="90,20 90,90 80,80" fill="#dc2626"/>
  <polygon points="90,160 100,100 90,90 80,100" fill="#1e293b"/>
  <polygon points="160,90 100,100 90,90 100,80" fill="#d97706"/>
  <polygon points="20,90 80,100 90,90 80,80" fill="#d97706"/>
  
  <circle cx="90" cy="90" r="10" fill="#451a03"/>
  <text x="90" y="38" font-family="'Playfair Display', serif" font-weight="bold" font-size="18" fill="#991b1b" text-anchor="middle">N</text>
  <text x="90" y="154" font-family="'Playfair Display', serif" font-weight="bold" font-size="16" fill="#1e293b" text-anchor="middle">S</text>
  <text x="152" y="96" font-family="'Playfair Display', serif" font-weight="bold" font-size="16" fill="#451a03" text-anchor="middle">E</text>
  <text x="30" y="96" font-family="'Playfair Display', serif" font-weight="bold" font-size="16" fill="#451a03" text-anchor="middle">O</text>
</g>
''')

# Ornato: CUADRO DE REFERENCIAS (Esquina inferior izquierda)
svg_lines.append(f'''
<!-- Cuadro de Referencias -->
<g transform="translate(90, {HEIGHT - 420})" filter="url(#shadow)">
  <rect x="0" y="0" width="480" height="320" rx="18" fill="#fffefb" stroke="#654321" stroke-width="4"/>
  <rect x="10" y="10" width="460" height="42" rx="10" fill="#78350f"/>
  <text x="240" y="37" font-family="'Playfair Display', serif" font-weight="bold" font-size="18" fill="#fef3c7" text-anchor="middle" letter-spacing="2">REFERENCIAS DEL PLANO</text>
  
  <g font-family="'Outfit', sans-serif" font-size="13" fill="#451a03" transform="translate(25, 75)">
    <text x="0" y="20">🏇 <strong>Hurlingham Club:</strong> Av. Julio A. Roca 1411 (Fund. 1888)</text>
    <text x="0" y="52">🎓 <strong>UNAHUR:</strong> Tte. Manuel Origone 151 (Universidad Nacional)</text>
    <text x="0" y="84">🌳 <strong>Plaza John Ravenscroft:</strong> Av. Roca y Gral. O'Higgins</text>
    <text x="0" y="116">🚂 <strong>Estación Hurlingham:</strong> Línea San Martín (Av. Jauretche)</text>
    <text x="0" y="148">🚂 <strong>Estación Rubén Darío:</strong> Línea Urquiza (Av. Vergara)</text>
    <text x="0" y="180">🚂 <strong>Estación William Morris:</strong> Línea San Martín (Av. Villegas)</text>
    <text x="0" y="212">🎭 <strong>C. C. Leopoldo Marechal:</strong> Av. Vergara 2396 (Villa Tesei)</text>
  </g>
</g>
''')

# Pie de Imprenta
svg_lines.append(f'''
<g transform="translate({WIDTH // 2}, {HEIGHT - 60})">
  <text x="0" y="0" font-family="'Playfair Display', serif" font-size="15" font-style="italic" fill="#78350f" text-anchor="middle">
    ★ Cartografía Oficial Vectorial de Alta Resolución • Partido de Hurlingham, Pcia. de Buenos Aires • Hurlingham.xyz ★
  </text>
</g>
''')

svg_lines.append('</svg>')

output_svg_path = BASE_DIR / "static" / "img" / "hurlingham_detailed_map.svg"
with open(output_svg_path, "w", encoding="utf-8") as f:
    f.write("\n".join(svg_lines))

print(f"✅ ¡SVG generado exitosamente en {output_svg_path}!")
print(f"Dimensiones: {WIDTH}x{HEIGHT}px. Tamaño del archivo: {output_svg_path.stat().st_size // 1024} KB.")
