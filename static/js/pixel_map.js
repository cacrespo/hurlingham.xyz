/**
 * Hurlingham.xyz — Visor Espacial Estilo Handshake + Mapa Pixel Art 16-bit
 *
 * Combina:
 * - Arquitectura Zero-Tile Canvas estilo Handshake (HUD Liquid Glass flotante,
 *   mira central fija, grilla Geohash interactiva con niveles de precisión,
 *   beacons pulsantes, teletransporte rápido, favoritos ★, inercia física y
 *   panel lateral explorador sincronizado por cercanía).
 * - Cartografía Pixel Art 16-bit real de Hurlingham (Día, Noche y Radar Matrix)
 *   con trencitos animados en las trazas del FC San Martín y FC Urquiza.
 * - Switch instantáneo a Mapa 2D Leaflet con los 5 estilos de Handshake
 *   (Minimalista Claro, Cómic, Calles HD, Satélite HD, Dark Canvas).
 */

/* ============================================================================
   1. Geohash Math (Zero-dependency, compatible con Handshake / BitChat)
   ============================================================================ */
const GH_BASE32 = '0123456789bcdefghjkmnpqrstuvwxyz';

const PRECISION_LEVELS = [
  { precision: 5, label: 'Localidad', dim: '~4.9 km', zoom: 0.62, leafletZoom: 13 },
  { precision: 6, label: 'Barrio', dim: '~1.2 km', zoom: 1.32, leafletZoom: 15 },
  { precision: 7, label: 'Manzana', dim: '~150 m', zoom: 2.55, leafletZoom: 17 },
  { precision: 8, label: 'Cuadra', dim: '~38 m', zoom: 4.35, leafletZoom: 18 },
];

function encodeGeohash(lat, lon, precision = 6) {
  let idx = 0;
  let bit = 0;
  let evenBit = true;
  let geohash = '';
  let latMin = -90, latMax = 90;
  let lonMin = -180, lonMax = 180;

  while (geohash.length < precision) {
    if (evenBit) {
      const lonMid = (lonMin + lonMax) / 2;
      if (lon >= lonMid) {
        idx = idx * 2 + 1;
        lonMin = lonMid;
      } else {
        idx = idx * 2;
        lonMax = lonMid;
      }
    } else {
      const latMid = (latMin + latMax) / 2;
      if (lat >= latMid) {
        idx = idx * 2 + 1;
        latMin = latMid;
      } else {
        idx = idx * 2;
        latMax = latMid;
      }
    }
    evenBit = !evenBit;
    if (++bit === 5) {
      geohash += GH_BASE32.charAt(idx);
      bit = 0;
      idx = 0;
    }
  }
  return geohash;
}

function decodeGeohashBounds(geohash) {
  let evenBit = true;
  let latMin = -90, latMax = 90;
  let lonMin = -180, lonMax = 180;
  const clean = geohash.toLowerCase();

  for (let i = 0; i < clean.length; i++) {
    const cd = GH_BASE32.indexOf(clean[i]);
    if (cd === -1) break;
    for (let mask = 16; mask >= 1; mask >>= 1) {
      if (evenBit) {
        const mid = (lonMin + lonMax) / 2;
        if (cd & mask) lonMin = mid;
        else lonMax = mid;
      } else {
        const mid = (latMin + latMax) / 2;
        if (cd & mask) latMin = mid;
        else latMax = mid;
      }
      evenBit = !evenBit;
    }
  }
  return {
    minLat: latMin,
    maxLat: latMax,
    minLon: lonMin,
    maxLon: lonMax,
    lat: (latMin + latMax) / 2,
    lon: (lonMin + lonMax) / 2,
  };
}

function isValidGeohash(val) {
  const clean = val.trim().replace(/^#/, '').toLowerCase();
  if (clean.length < 2 || clean.length > 10) return false;
  for (let i = 0; i < clean.length; i++) {
    if (GH_BASE32.indexOf(clean[i]) === -1) return false;
  }
  return true;
}

function getGeohashNeighborhood(centerGh) {
  const b = decodeGeohashBounds(centerGh);
  const dLat = b.maxLat - b.minLat;
  const dLon = b.maxLon - b.minLon;
  const p = centerGh.length;
  const set = new Set([centerGh]);
  for (let r = -2; r <= 2; r++) {
    for (let c = -2; c <= 2; c++) {
      if (r === 0 && c === 0) continue;
      set.add(encodeGeohash(b.lat + r * dLat, b.lon + c * dLon, p));
    }
  }
  return Array.from(set);
}

function precisionForZoom(zoom) {
  if (zoom < 0.95) return 5;
  if (zoom < 1.9) return 6;
  if (zoom < 3.4) return 7;
  return 8;
}

function levelInfoForPrecision(p) {
  return PRECISION_LEVELS.find((l) => l.precision === p) || PRECISION_LEVELS[1];
}

function haversineMeters(lat1, lon1, lat2, lon2) {
  const R = 6371000;
  const dLat = ((lat2 - lat1) * Math.PI) / 180;
  const dLon = ((lon2 - lon1) * Math.PI) / 180;
  const a =
    Math.sin(dLat / 2) ** 2 +
    Math.cos((lat1 * Math.PI) / 180) *
      Math.cos((lat2 * Math.PI) / 180) *
      Math.sin(dLon / 2) ** 2;
  return R * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
}

const MAP_SEARCH_SYNONYMS = [
  [['odontologo', 'odontologa', 'odontologos', 'odontologia', 'odontologico', 'dentista', 'dentistas', 'dental', 'ortodoncia'], ['odontolog', 'dentist', 'dental', 'ortodon']],
  [['carniceria', 'carnicerias', 'carnicero', 'carne', 'carnes', 'frigorifico', 'polleria', 'granja'], ['carnic', 'frigorif', 'poller', 'granja', 'carne']],
  [['verduleria', 'verdulerias', 'verdulero', 'fruteria', 'verdura', 'verduras', 'fruta', 'frutas'], ['verdul', 'fruter', 'huerta']],
  [['veterinaria', 'veterinarias', 'veterinario', 'vet', 'mascota', 'mascotas', 'perro', 'gato'], ['veterin', 'mascot', 'pet shop']],
  [['ferreteria', 'ferreterias', 'ferretero', 'bulonera', 'herramientas'], ['ferret', 'buloner', 'herramient']],
  [['cerrajeria', 'cerrajerias', 'cerrajero', 'llave', 'llaves'], ['cerraj', 'llave']],
  [['farmacia', 'farmacias', 'remedio', 'remedios'], ['farmac']],
  [['peluqueria', 'peluquerias', 'peluquero', 'barberia', 'barbero'], ['peluquer', 'barber']],
  [['panaderia', 'panaderias', 'panadero', 'facturas', 'confiteria', 'pasteleria'], ['panader', 'confiter', 'pastel']],
  [['pizzeria', 'pizzerias', 'pizza', 'pizzas', 'empanadas'], ['pizz', 'empanad']],
  [['heladeria', 'heladerias', 'helado', 'helados'], ['helad']],
  [['cafeteria', 'cafe', 'cafes'], ['cafe', 'pastel']],
  [['restaurante', 'restaurantes', 'resto', 'parrilla', 'comida'], ['restaur', 'gastronom', 'parrill', 'bodegon']],
  [['mecanico', 'mecanica', 'taller', 'talleres', 'gomeria', 'lavadero', 'automotor', 'auto'], ['mecanic', 'taller', 'automot', 'gomer', 'lavadero']],
  [['gimnasio', 'gimnasios', 'gym', 'fitness', 'pilates'], ['gimnas', 'gym', 'fitness', 'pilates']],
  [['libreria', 'librerias', 'papeleria'], ['librer', 'papeler']],
  [['optica', 'opticas', 'anteojos', 'lentes'], ['optic', 'lentes']],
  [['kinesiologo', 'kinesiologa', 'kinesiologia', 'fisioterapia', 'fisio'], ['kines', 'fisioter', 'rehabilit']],
  [['supermercado', 'supermercados', 'super', 'almacen'], ['supermerc', 'almacen', 'autoservicio']],
  [['dietetica', 'dieteticas', 'natural'], ['dietet', 'almacen natural', 'sin tacc']],
  [['inmobiliaria', 'inmobiliarias', 'alquiler', 'propiedades'], ['inmobiliar', 'propiedad']],
  [['pintureria', 'pinturerias', 'pintura'], ['pintur']],
  [['corralon', 'corralones', 'materiales'], ['corralon', 'construcc']],
  [['electricidad', 'electricista', 'iluminacion'], ['electric', 'iluminac']],
  [['ropa', 'indumentaria', 'calzado', 'zapateria'], ['indumentar', 'ropa', 'calzad', 'zapater']],
  [['jugueteria', 'jugueterias', 'juguetes'], ['jugueter', 'infancia']],
  [['danza', 'baile', 'ballet', 'folklore', 'tango'], ['danza', 'bail', 'ballet', 'folkl', 'tango']],
];

function normalizeMapSearch(str) {
  return String(str || '')
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()
    .trim();
}

function expandMapSearchTerms(rawQuery) {
  const norm = normalizeMapSearch(rawQuery);
  if (!norm) return [];
  const words = norm.split(/\s+/).filter((w) => w && !['de', 'del', 'la', 'las', 'el', 'los', 'en', 'y'].includes(w));
  const targetWords = words.length ? words : [norm];
  // Cada palabra del query se convierte en un grupo OR de raíces/sinónimos (y entre palabras es AND)
  return targetWords.map((w) => {
    const group = new Set([w]);
    if (w.length > 4 && w.endsWith('s')) group.add(w.slice(0, -1));
    if (w.length > 5 && w.endsWith('es')) group.add(w.slice(0, -2));
    for (const [triggers, expansions] of MAP_SEARCH_SYNONYMS) {
      if (
        triggers.includes(w) ||
        (w.length >= 5 && triggers.some((t) => t.length >= 5 && (w.startsWith(t) || t.startsWith(w))))
      ) {
        expansions.forEach((e) => group.add(e));
      }
    }
    return Array.from(group);
  });
}

function formatDistance(meters) {
  if (meters < 1000) return `${Math.round(meters / 10) * 10} m`;
  return `${(meters / 1000).toFixed(1)} km`;
}

let LOCALITY_POLYGONS = null;

function inferLocalityName(lat, lng) {
  if (LOCALITY_POLYGONS) {
    for (const info of Object.values(LOCALITY_POLYGONS)) {
      if (info && Array.isArray(info.rings)) {
        for (const ring of info.rings) {
          if (pointInPolygon(lat, lng, ring)) return info.name;
        }
      }
    }
  }
  if (lat < -34.599) return 'Villa Tesei';
  if (lng < -58.649 && lat > -34.592) return 'W. C. Morris';
  return 'Hurlingham';
}

/* Geometría de límite real de Hurlingham (point-in-polygon, clamp y box-vs-polygon) */
function pointInPolygon(lat, lon, poly) {
  let inside = false;
  for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
    const yi = poly[i][0], xi = poly[i][1];
    const yj = poly[j][0], xj = poly[j][1];
    const intersect = (yi > lat) !== (yj > lat) && lon < ((xj - xi) * (lat - yi)) / (yj - yi) + xi;
    if (intersect) inside = !inside;
  }
  return inside;
}

function closestPointOnPolygon(lat, lon, poly) {
  let bestLat = lat;
  let bestLon = lon;
  let bestDistSq = Infinity;
  for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
    const ay = poly[j][0], ax = poly[j][1];
    const by = poly[i][0], bx = poly[i][1];
    const dx = bx - ax;
    const dy = by - ay;
    const lenSq = dx * dx + dy * dy;
    let t = lenSq > 0 ? ((lon - ax) * dx + (lat - ay) * dy) / lenSq : 0;
    t = Math.max(0, Math.min(1, t));
    const px = ax + t * dx;
    const py = ay + t * dy;
    const dSq = (lon - px) * (lon - px) + (lat - py) * (lat - py);
    if (dSq < bestDistSq) {
      bestDistSq = dSq;
      bestLat = py;
      bestLon = px;
    }
  }
  return { lat: bestLat, lng: bestLon };
}

function segmentsIntersect(ax, ay, bx, by, cx, cy, dx, dy) {
  const ccw = (p1x, p1y, p2x, p2y, p3x, p3y) =>
    (p3y - p1y) * (p2x - p1x) > (p2y - p1y) * (p3x - p1x);
  return (
    ccw(ax, ay, cx, cy, dx, dy) !== ccw(bx, by, cx, cy, dx, dy) &&
    ccw(ax, ay, bx, by, cx, cy) !== ccw(ax, ay, bx, by, dx, dy)
  );
}

function boxIntersectsPolygon(b, poly) {
  // 1. Alguna esquina o centro de la celda dentro del polígono
  if (
    pointInPolygon(b.lat, b.lon, poly) ||
    pointInPolygon(b.minLat, b.minLon, poly) ||
    pointInPolygon(b.minLat, b.maxLon, poly) ||
    pointInPolygon(b.maxLat, b.minLon, poly) ||
    pointInPolygon(b.maxLat, b.maxLon, poly)
  ) {
    return true;
  }
  // 2. Algún vértice del polígono dentro de la celda
  for (let i = 0; i < poly.length; i++) {
    const py = poly[i][0], px = poly[i][1];
    if (py >= b.minLat && py <= b.maxLat && px >= b.minLon && px <= b.maxLon) {
      return true;
    }
  }
  // 3. Alguna arista del polígono cruza alguna arista de la celda
  const edges = [
    [b.minLon, b.minLat, b.maxLon, b.minLat],
    [b.maxLon, b.minLat, b.maxLon, b.maxLat],
    [b.maxLon, b.maxLat, b.minLon, b.maxLat],
    [b.minLon, b.maxLat, b.minLon, b.minLat],
  ];
  for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
    const ax = poly[j][1], ay = poly[j][0];
    const bx = poly[i][1], by = poly[i][0];
    for (let e = 0; e < 4; e++) {
      const [cx, cy, dx, dy] = edges[e];
      if (segmentsIntersect(ax, ay, bx, by, cx, cy, dx, dy)) return true;
    }
  }
  return false;
}

/* ============================================================================
   2. Estilos 2D Leaflet (mismos estilos visuales de Handshake)
   ============================================================================ */
const LEAFLET_STYLES = {
  leaflet_clean: {
    label: 'Minimalista Claro (2D)',
    url: 'https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}',
    attribution: 'Tiles &copy; Esri',
    maxZoom: 16,
  },
  leaflet_comic: {
    label: 'Ilustración / Cómic (2D)',
    url: 'https://{s}.tile.openstreetmap.fr/hot/{z}/{x}/{y}.png',
    attribution: '&copy; OpenStreetMap contributors, HOT',
    maxZoom: 19,
  },
  leaflet_streets: {
    label: 'Calles HD (Esri 2D)',
    url: 'https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}',
    attribution: 'Tiles &copy; Esri',
    maxZoom: 19,
  },
  leaflet_satellite: {
    label: 'Satélite HD (Esri 2D)',
    url: 'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
    attribution: 'Tiles &copy; Esri',
    maxZoom: 19,
  },
  leaflet_dark: {
    label: 'Dark Canvas (Esri 2D)',
    url: 'https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Base/MapServer/tile/{z}/{y}/{x}',
    attribution: 'Tiles &copy; Esri',
    maxZoom: 16,
  },
};

/* ============================================================================
   3. Sprites Pixel Art 11x11
   ============================================================================ */
const PIXEL_SPRITES = {
  train: {
    palette: { K: '#1b1b24', R: '#d9483b', r: '#9e2a2b', W: '#f8fafc', B: '#38bdf8', G: '#94a3b8', Y: '#facc15' },
    grid: [
      '...KKKKK...',
      '..KRRRRRK..',
      '.KRRRRRRRK.',
      '.KWWWWWWWK.',
      '.KWBBWBBWK.',
      '.KWBBWBBWK.',
      '.KWWWWWWWK.',
      '.KrrYKYrrK.',
      '..KGGGGGK..',
      '..KK...KK..',
      '...........',
    ],
  },
  education: {
    palette: { K: '#1b1b24', B: '#2563eb', b: '#1d4ed8', W: '#f8fafc', C: '#bae6fd', Y: '#facc15', G: '#cbd5e1' },
    grid: [
      '.....K.....',
      '...KKYKK...',
      '..KBBBBBK..',
      '.KbbbbbbbK.',
      '.KWWWWWWWK.',
      '.KWCKWKCWK.',
      '.KWWWWWWWK.',
      '.KWCKGKCWK.',
      '.KWWKGKWWK.',
      '.KKKKKKKKK.',
      '...........',
    ],
  },
  sport: {
    palette: { K: '#1b1b24', R: '#ef4444', W: '#ffffff', G: '#22c55e', g: '#15803d' },
    grid: [
      '...KK......',
      '...KRRK....',
      '...KRRRRK..',
      '...KRRK....',
      '...KW......',
      '...KW......',
      '..KGWGGK...',
      '.KGGGGGGK..',
      '.KggggggK..',
      '..KKKKKK...',
      '...........',
    ],
  },
  park: {
    palette: { K: '#1b1b24', L: '#86efac', G: '#22c55e', D: '#15803d', T: '#92400e', t: '#78350f' },
    grid: [
      '...KKKKK...',
      '..KLLGGGK..',
      '.KLLGGGGDK.',
      '.KLGGGGDDK.',
      '.KGGGDDDDK.',
      '..KDDDDDK..',
      '...KKTKK...',
      '....KTt....',
      '...KTTtK...',
      '..KKKKKKK..',
      '...........',
    ],
  },
  cultural: {
    palette: { K: '#1b1b24', P: '#9333ea', p: '#6b21a8', Y: '#facc15', W: '#faf5ff', G: '#d8b4fe' },
    grid: [
      '....KKK....',
      '..KKYYYKK..',
      '.KPPPPPPPK.',
      '.KKKKKKKKK.',
      '.KWGWGWGWK.',
      '.KWGWGWGWK.',
      '.KWWpppWWK.',
      '.KWWpppWWK.',
      '.KKKKKKKKK.',
      '...........',
      '...........',
    ],
  },
  business: {
    palette: { K: '#1b1b24', R: '#e11d48', W: '#ffffff', C: '#fef3c7', B: '#38bdf8', D: '#92400e' },
    grid: [
      '.KKKKKKKKK.',
      'KRRWWRRWWRK',
      'KRRWWRRWWRK',
      '.KKKKKKKKK.',
      '.KCCCCCCCK.',
      '.KCBBKDDKK.',
      '.KCBBKDDKK.',
      '.KCCCKDDKK.',
      '.KKKKKKKKK.',
      '...........',
      '...........',
    ],
  },
  message: {
    palette: { K: '#1b1b24', W: '#fffbeb', Y: '#fde68a', R: '#f43f5e' },
    grid: [
      '.KKKKKKKKK.',
      'KWWWWWWWWWK',
      'KWWWRWRWWWK',
      'KWWRRRRRWWK',
      'KWWWRRRWWWK',
      'KWWWWRWWWWK',
      'KYYYYYYYYYK',
      '.KKKKKKWWK.',
      '......KWK..',
      '.......K...',
      '...........',
    ],
  },
  fire: {
    palette: { K: '#1b1b24', R: '#dc2626', r: '#991b1b', Y: '#facc15', W: '#f8fafc', B: '#38bdf8', G: '#475569' },
    grid: [
      '....KKK....',
      '...KYYYK...',
      '.KKKKKKKKK.',
      'KRRRRRRRRRK',
      'KRWWWRBBBRK',
      'KRRRRRRRRRK',
      'KrrrrrrrrrK',
      'KrrYrrYrKK.',
      '.KKGKKKGK..',
      '..KK...KK..',
      '...........',
    ],
  },
  police: {
    palette: { K: '#1b1b24', B: '#1d4ed8', b: '#1e3a8a', L: '#60a5fa', Y: '#facc15', W: '#f8fafc' },
    grid: [
      '..KKKKKKK..',
      '.KLLLLLLLK.',
      'KBBBBBBBBBK',
      'KBBBYBYBBBK',
      'KBBBYYYBBBK',
      'KBBBYBYBBBK',
      '.KbbbbbbbK.',
      '..KbbbbbK..',
      '...KbbbK...',
      '....KKK....',
      '...........',
    ],
  },
  health: {
    palette: { K: '#1b1b24', W: '#ffffff', G: '#e2e8f0', R: '#ef4444' },
    grid: [
      '.KKKKKKKKK.',
      'KWWWWWWWWWK',
      'KWWWRRRWWWK',
      'KWWWRRRWWWK',
      'KWRRRRRRRWK',
      'KWRRRRRRRWK',
      'KWWWRRRWWWK',
      'KWWWRRRWWWK',
      'KGGGGGGGGGK',
      '.KKKKKKKKK.',
      '...........',
    ],
  },
  church: {
    palette: { K: '#1b1b24', Y: '#facc15', R: '#c2410c', W: '#fef3c7', D: '#78350f', B: '#60a5fa' },
    grid: [
      '.....K.....',
      '....KYK....',
      '....KYK....',
      '...KRRRK...',
      '..KRRRRRK..',
      '.KWWWWWWWK.',
      '.KWWKBKWWK.',
      '.KWWKDKWWK.',
      '.KWWKDKWWK.',
      '.KKKKKKKKK.',
      '...........',
    ],
  },
  civic: {
    palette: { K: '#1b1b24', Y: '#eab308', W: '#f8fafc', G: '#cbd5e1', D: '#64748b' },
    grid: [
      '.....K.....',
      '...KKYKK...',
      '.KKWWWWWKK.',
      'KWWWWWWWWWK',
      '.KKKKKKKKK.',
      '.KWGWGWGWK.',
      '.KWGWGWGWK.',
      '.KWGWDWGWK.',
      'KGGGGGGGGGK',
      'KKKKKKKKKKK',
      '...........',
    ],
  },
};

/* ============================================================================
   4. Controlador Principal del Mapa Espacial Hurlingham.xyz
   ============================================================================ */
class HurlinghamSpatialMap {
  constructor(canvasId) {
    this.canvas = document.getElementById(canvasId);
    if (!this.canvas) return;
    this.ctx = this.canvas.getContext('2d');

    this.meta = null;
    this.labelsData = { streets: [], places: [] };
    this.dayImg = new Image();
    this.nightImg = new Image();
    this.imagesLoaded = { day: false, night: false };

    // Modo visual actual: pixel_day | pixel_night | matrix_radar | leaflet_*
    const docTheme = document.documentElement.getAttribute('data-bs-theme');
    this.visualStyle = docTheme === 'dark' ? 'pixel_night' : 'pixel_day';
    this.showGeohashGrid = false;
    this.animateWorld = true;

    // Leaflet 2D (carga perezosa cuando el usuario elige un estilo 2D)
    this.leafletMap = null;
    this.leafletTileLayer = null;
    this.leafletMarkersGroup = null;
    this.leafletLocalityGroup = null;

    // Localidad demarcada activamente (null | 'hurlingham' | 'villa-tesei' | 'morris')
    this.activeLocalitySlug = null;

    // Cámara Canvas HD (con inercia suave estilo Handshake)
    this.zoom = 0.68;
    this.targetZoom = 0.68;
    this.panX = 0;
    this.panY = 0;
    this.targetPanX = 0;
    this.targetPanY = 0;
    this.velX = 0;
    this.velY = 0;
    this.isAnimatingCamera = false;

    // Interacción
    this.isDragging = false;
    this.dragMoved = false;
    this.lastMouseX = 0;
    this.lastMouseY = 0;
    this.hoverItem = null;
    this.hoverCluster = null;
    this.hoveredSidebarItemId = null;
    this.selectedItem = null;
    this.renderedClusters = [];

    // Estado HUD bajo la mira central
    this.centerGeo = { lat: -34.5885, lng: -58.6385 };
    this.userGeo = null;
    this.activePrecision = 6;
    this.activeGeohash = encodeGeohash(-34.5885, -58.6385, 6);
    this.lastHudUpdateKey = '';

    // Favoritos guardados en localStorage (estilo Saved Places de Handshake)
    this.savedPlaces = this.loadSavedPlaces();

    // Datos y filtros unificados
    this.items = [];
    this.activeSubtype = 'all'; // all | bomberos | policia | salud | educacion | iglesia | transporte | civico | deporte | canchas | plaza | cultural | gastronomia | automotor
    this.filtersExpanded = true;
    this.sidebarScope = 'viewport'; // viewport | all
    this.sidebarQuery = '';

    // Pre-cache sprites pixel art
    this.spriteCache = {};
    this.buildSpriteCache();

    // Nubes pixel art suaves (escala HD)
    this.clouds = [
      { x: 90, y: 140, speed: 7.5 },
      { x: 660, y: 320, speed: 5.8 },
      { x: 340, y: 780, speed: 8.6 },
      { x: 900, y: 980, speed: 6.4 },
    ];
    // 4 formaciones ferroviarias (ida y vuelta en FC San Martín y FC Urquiza) con parada en estaciones
    this.trains = [
      { key: 'san_martin', progress: 0.14, dir: 1, speed: 0.026, pause: 0, lastStop: -1, colorLoco: '#0369a1', colorCar: '#38bdf8', colorRoof: '#e0f2fe', stops: [0.30, 0.72] },
      { key: 'san_martin', progress: 0.84, dir: -1, speed: 0.024, pause: 0, lastStop: -1, colorLoco: '#0284c7', colorCar: '#7dd3fc', colorRoof: '#f0f9ff', stops: [0.30, 0.72] },
      { key: 'urquiza', progress: 0.22, dir: 1, speed: 0.022, pause: 0, lastStop: -1, colorLoco: '#b91c1c', colorCar: '#ef4444', colorRoof: '#fef2f2', stops: [0.64] },
      { key: 'urquiza', progress: 0.78, dir: -1, speed: 0.023, pause: 0, lastStop: -1, colorLoco: '#991b1b', colorCar: '#f87171', colorRoof: '#fff1f2', stops: [0.64] },
    ];

    this.lastFrameTime = performance.now();
    this.init();
  }

  loadSavedPlaces() {
    try {
      const raw = localStorage.getItem('hurlingham_saved_geohashes');
      const parsed = raw ? JSON.parse(raw) : [];
      return Array.isArray(parsed) ? parsed.slice(0, 8) : [];
    } catch {
      return [];
    }
  }

  persistSavedPlaces() {
    try {
      localStorage.setItem('hurlingham_saved_geohashes', JSON.stringify(this.savedPlaces));
    } catch {
      // ignore storage errors
    }
  }

  buildSpriteCache() {
    for (const [key, spec] of Object.entries(PIXEL_SPRITES)) {
      const c = document.createElement('canvas');
      c.width = 11;
      c.height = 11;
      const g = c.getContext('2d');
      spec.grid.forEach((row, y) => {
        for (let x = 0; x < row.length; x++) {
          const ch = row[x];
          if (ch !== '.' && spec.palette[ch]) {
            g.fillStyle = spec.palette[ch];
            g.fillRect(x, y, 1, 1);
          }
        }
      });
      this.spriteCache[key] = c;
    }
  }

  async init() {
    this.resizeCanvas();
    window.addEventListener('resize', () => this.resizeCanvas());
    this.bindCanvasEvents();
    this.bindUI();
    this.syncStyleUI();
    this.renderBookmarksRow();

    try {
      const [metaRes, labelsRes, locRes] = await Promise.all([
        fetch('/static/data/pixel_map_meta.json?v=6'),
        fetch('/static/data/pixel_map_labels.json?v=6'),
        fetch('/static/data/locality_polygons.json?v=1'),
      ]);
      this.meta = await metaRes.json();
      if (locRes.ok) {
        LOCALITY_POLYGONS = await locRes.json();
      }
      this.validGh5Set = new Set((this.meta.validGeohashes && this.meta.validGeohashes['5']) || []);
      this.validGh6Set = new Set((this.meta.validGeohashes && this.meta.validGeohashes['6']) || []);
      this.boundaryPoly = this.meta.boundaryLatLng || [];

      // Sincronizar paradas exactas de cada tren con las estaciones reales calculadas de OSM
      if (this.meta.railStops) {
        this.trains.forEach((tr) => {
          if (Array.isArray(this.meta.railStops[tr.key]) && this.meta.railStops[tr.key].length > 0) {
            tr.stops = this.meta.railStops[tr.key];
          }
        });
      }

      if (labelsRes.ok) {
        this.labelsData = await labelsRes.json();
      }

      this.dayImg.onload = () => {
        this.imagesLoaded.day = true;
        if (!this.hasFittedOnce) this.fitToContainer(false);
      };
      this.nightImg.onload = () => {
        this.imagesLoaded.night = true;
        if (!this.hasFittedOnce) this.fitToContainer(false);
      };
      this.dayImg.src = '/static/img/hurlingham_pixel_day.png?v=5';
      this.nightImg.src = '/static/img/hurlingham_pixel_night.png?v=5';

      await this.loadMapData();
    } catch (err) {
      console.error('Error inicializando visor espacial:', err);
    }

    requestAnimationFrame((t) => this.loop(t));
  }

  resizeCanvas() {
    const parent = this.canvas.parentElement;
    if (!parent) return;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const rect = parent.getBoundingClientRect();
    this.viewW = rect.width;
    this.viewH = rect.height;
    this.canvas.width = Math.round(rect.width * dpr);
    this.canvas.height = Math.round(rect.height * dpr);
    this.dpr = dpr;
    if (this.meta && !this.hasFittedOnce && this.viewW > 0 && this.viewH > 0) {
      this.fitToContainer(false);
    }
    if (this.leafletMap) {
      this.leafletMap.invalidateSize();
    }
  }

  isLeafletMode() {
    return this.visualStyle.startsWith('leaflet_');
  }

  isDarkCanvas() {
    return this.visualStyle === 'pixel_night' || this.visualStyle === 'matrix_radar';
  }

  fitToContainer(animate = true) {
    if (!this.meta || !this.viewW || !this.viewH) return;
    this.hasFittedOnce = true;
    const scaleX = (this.viewW * 0.88) / this.meta.width;
    const scaleY = (this.viewH * 0.84) / this.meta.height;
    const fitZoom = Math.max(0.45, Math.min(scaleX, scaleY, 1.2));
    this.focusMapPoint(this.meta.width / 2, this.meta.height / 2, fitZoom, animate);
  }

  geohashTouchesHurlingham(gh) {
    if (!gh) return false;
    const clean = gh.toLowerCase();
    if (clean.length === 5 && this.validGh5Set && this.validGh5Set.size > 0) {
      return this.validGh5Set.has(clean);
    }
    if (clean.length === 6 && this.validGh6Set && this.validGh6Set.size > 0) {
      return this.validGh6Set.has(clean);
    }
    if (clean.length > 6 && this.validGh6Set && this.validGh6Set.size > 0) {
      if (!this.validGh6Set.has(clean.slice(0, 6))) return false;
    }
    if (this.boundaryPoly && this.boundaryPoly.length >= 3) {
      const b = decodeGeohashBounds(clean);
      return boxIntersectsPolygon(b, this.boundaryPoly);
    }
    return true;
  }

  clampLatLngToHurlingham(lat, lng) {
    if (!this.boundaryPoly || this.boundaryPoly.length < 3) {
      return { lat, lng, clamped: false };
    }
    if (pointInPolygon(lat, lng, this.boundaryPoly)) {
      return { lat, lng, clamped: false };
    }
    const closest = closestPointOnPolygon(lat, lng, this.boundaryPoly);
    return { lat: closest.lat, lng: closest.lng, clamped: true };
  }

  clampCameraToHurlingham() {
    if (!this.meta || !this.viewW || !this.viewH || !this.boundaryPoly || this.boundaryPoly.length < 3) {
      return false;
    }
    const centerMap = this.screenToMap(this.viewW / 2, this.viewH / 2);
    const geo = this.pixelToLatLng(centerMap.x, centerMap.y);
    const res = this.clampLatLngToHurlingham(geo.lat, geo.lng);
    if (res.clamped) {
      const clampedPx = this.latLngToPixel(res.lat, res.lng);
      this.panX = this.viewW / 2 - clampedPx.x * this.zoom;
      this.panY = this.viewH / 2 - clampedPx.y * this.zoom;
      this.targetPanX = this.panX;
      this.targetPanY = this.panY;
      this.velX = 0;
      this.velY = 0;
      return true;
    }
    return false;
  }

  isMobileViewport() {
    return typeof window !== 'undefined' && window.innerWidth <= 960;
  }

  openMobileDrawer() {
    if (!this.isMobileViewport()) return;
    const sidebar = document.getElementById('hx-map-sidebar');
    const backdrop = document.getElementById('hx-mobile-drawer-backdrop');
    const trigger = document.getElementById('hx-mobile-explorer-btn');
    if (sidebar) sidebar.classList.add('is-open');
    if (backdrop) backdrop.classList.add('is-open');
    if (trigger) trigger.setAttribute('aria-expanded', 'true');
  }

  closeMobileDrawer() {
    const sidebar = document.getElementById('hx-map-sidebar');
    const backdrop = document.getElementById('hx-mobile-drawer-backdrop');
    const trigger = document.getElementById('hx-mobile-explorer-btn');
    if (sidebar) sidebar.classList.remove('is-open');
    if (backdrop) backdrop.classList.remove('is-open');
    if (trigger) trigger.setAttribute('aria-expanded', 'false');
  }

  updateMobileExplorerButton(filteredCount) {
    const labelEl = document.getElementById('hx-mobile-explorer-label');
    if (!labelEl) return;
    const parts = [];
    if (this.activeSubtype && this.activeSubtype !== 'all') {
      const chip = document.querySelector(`[data-hx-subtype="${this.activeSubtype}"]`);
      if (chip) parts.push(chip.textContent.trim().replace(/^[^\p{L}\p{N}]+\s*/u, ''));
    }
    if (this.activeLocalitySlug) {
      const locNames = { hurlingham: 'Hurlingham', 'villa-tesei': 'Villa Tesei', morris: 'W. C. Morris' };
      parts.push(locNames[this.activeLocalitySlug] || this.activeLocalitySlug);
    }
    const base = parts.length ? parts.join(' · ') : 'Explorar';
    labelEl.textContent = typeof filteredCount === 'number' ? `${base} (${filteredCount})` : base;
  }

  focusMapPoint(mx, my, zoom, animate = true, screenYRatio = null) {
    const clampedZoom = Math.max(0.42, Math.min(zoom, 9));
    // Asegurar que el punto destino esté dentro del polígono de Hurlingham
    let targetMx = mx;
    let targetMy = my;
    if (this.meta && this.boundaryPoly && this.boundaryPoly.length >= 3) {
      const geo = this.pixelToLatLng(mx, my);
      const res = this.clampLatLngToHurlingham(geo.lat, geo.lng);
      if (res.clamped) {
        const px = this.latLngToPixel(res.lat, res.lng);
        targetMx = px.x;
        targetMy = px.y;
      }
    }
    const yRatio =
      screenYRatio !== null ? screenYRatio : this.isMobileViewport() && this.selectedItem ? 0.3 : 0.5;
    const tx = this.viewW / 2 - targetMx * clampedZoom;
    const ty = this.viewH * yRatio - targetMy * clampedZoom;

    this.velX = 0;
    this.velY = 0;

    if (animate) {
      this.targetZoom = clampedZoom;
      this.targetPanX = tx;
      this.targetPanY = ty;
      this.isAnimatingCamera = true;
    } else {
      this.zoom = this.targetZoom = clampedZoom;
      this.panX = this.targetPanX = tx;
      this.panY = this.targetPanY = ty;
      this.isAnimatingCamera = false;
      this.syncCenterFromCamera(true);
    }
  }

  flyToLatLng(lat, lng, precision = null) {
    const lvl = precision ? levelInfoForPrecision(precision) : null;
    if (this.isLeafletMode() && this.leafletMap) {
      const z = lvl ? lvl.leafletZoom : Math.max(this.leafletMap.getZoom(), 15);
      this.leafletMap.flyTo([lat, lng], z, { duration: 0.55 });
      if (this.isMobileViewport() && this.selectedItem) {
        setTimeout(() => {
          if (this.leafletMap && this.selectedItem) {
            this.leafletMap.panBy([0, Math.round(this.leafletMap.getSize().y * 0.2)], { animate: true });
          }
        }, 600);
      }
      return;
    }
    const px = this.latLngToPixel(lat, lng);
    const z = lvl ? lvl.zoom : Math.max(this.zoom, 1.4);
    this.focusMapPoint(px.x, px.y, z, true);
  }

  latLngToPixel(lat, lng) {
    if (!this.meta) return { x: 0, y: 0 };
    const xm = (lng * this.meta.originShift) / 180.0;
    let ym = Math.log(Math.tan(((90.0 + lat) * Math.PI) / 360.0)) / (Math.PI / 180.0);
    ym = (ym * this.meta.originShift) / 180.0;
    const x = this.meta.marginLeft + (xm - this.meta.bboxMinX) * this.meta.scale;
    const y = this.meta.marginTop + (this.meta.bboxMaxY - ym) * this.meta.scale;
    return { x, y };
  }

  pixelToLatLng(px, py) {
    if (!this.meta) return { lat: -34.5885, lng: -58.6385 };
    const xm = this.meta.bboxMinX + (px - this.meta.marginLeft) / this.meta.scale;
    const ym = this.meta.bboxMaxY - (py - this.meta.marginTop) / this.meta.scale;
    const lng = (xm / this.meta.originShift) * 180.0;
    const latRad = 2 * Math.atan(Math.exp((ym / this.meta.originShift) * Math.PI)) - Math.PI / 2;
    const lat = (latRad * 180.0) / Math.PI;
    return { lat, lng };
  }

  screenToMap(sx, sy) {
    return {
      x: (sx - this.panX) / this.zoom,
      y: (sy - this.panY) / this.zoom,
    };
  }

  mapToScreen(mx, my) {
    return {
      x: mx * this.zoom + this.panX,
      y: my * this.zoom + this.panY,
    };
  }

  syncCenterFromCamera(forceSidebar = false) {
    if (!this.meta || !this.viewW || !this.viewH) return;
    let lat, lng, p;

    if (this.isLeafletMode() && this.leafletMap) {
      const c = this.leafletMap.getCenter();
      lat = c.lat;
      lng = c.lng;
      const lz = this.leafletMap.getZoom();
      p = lz <= 13 ? 5 : lz <= 15 ? 6 : lz <= 17 ? 7 : 8;
    } else {
      const centerMap = this.screenToMap(this.viewW / 2, this.viewH / 2);
      const geo = this.pixelToLatLng(centerMap.x, centerMap.y);
      lat = geo.lat;
      lng = geo.lng;
      p = precisionForZoom(this.zoom);
    }

    this.centerGeo = { lat, lng };
    this.activePrecision = p;
    this.activeGeohash = encodeGeohash(lat, lng, p);

    const zoomBucket = this.isLeafletMode() && this.leafletMap ? this.leafletMap.getZoom() : Math.round(this.zoom * 8);
    const key = `${this.activeGeohash}|${lat.toFixed(3)}|${lng.toFixed(3)}|${zoomBucket}`;
    if (key !== this.lastHudUpdateKey || forceSidebar) {
      this.lastHudUpdateKey = key;
      this.updateBottomHud();
      this.renderLevelStrip();
      this.renderSidebar();
      this.syncSaveButton();
    }
  }

  /* ==========================================================================
     5. Carga de Datos desde Django API
     ========================================================================== */
  async loadMapData() {
    const res = await fetch('/mapa/api/data/');
    const data = await res.json();
    if (data.status !== 'success') return;

    const list = [];

    const lmStyleMap = {
      transporte: { sprite: 'train', color: '#ef4444', priority: 45 },
      bomberos: { sprite: 'fire', color: '#dc2626', priority: 50 },
      policia: { sprite: 'police', color: '#3b82f6', priority: 46 },
      salud: { sprite: 'health', color: '#f43f5e', priority: 42 },
      iglesia: { sprite: 'church', color: '#a855f7', priority: 30 },
      civico: { sprite: 'civic', color: '#eab308', priority: 48 },
      educacion: { sprite: 'education', color: '#2563eb', priority: 26 },
      deporte: { sprite: 'sport', color: '#22c55e', priority: 38 },
      cultural: { sprite: 'cultural', color: '#9333ea', priority: 40 },
      plaza: { sprite: 'park', color: '#16a34a', priority: 34 },
      historico: { sprite: 'civic', color: '#f59e0b', priority: 36 },
    };

    (data.landmarks || []).forEach((lm) => {
      const p = this.latLngToPixel(lm.lat, lm.lng);
      const st = lmStyleMap[lm.type] || { sprite: 'park', color: '#fbbf24', priority: 30 };
      const isMajor =
        lm.type === 'bomberos' ||
        lm.type === 'transporte' ||
        lm.type === 'civico' ||
        lm.type === 'cultural' ||
        lm.name.toLowerCase().includes('hospital') ||
        lm.name.toLowerCase().includes('comisaría') ||
        lm.name.toLowerCase().includes('unahur') ||
        lm.name.toLowerCase().includes('hurlingham club') ||
        lm.name.toLowerCase().includes('ravenscroft') ||
        lm.name.toLowerCase().includes('reserva natural');

      list.push({
        id: `lm-${lm.id}`,
        rawId: lm.id,
        layer: 'landmarks',
        subtype: lm.type,
        filterGroup: lm.type === 'historico' ? 'civico' : lm.type,
        zoneSlug: lm.zone_slug || 'hurlingham',
        spriteKey: st.sprite,
        badge: lm.type_display,
        color: st.color,
        priority: isMajor ? st.priority + 12 : st.priority,
        isMajor,
        name: lm.name,
        subtitle: lm.type_display,
        address: lm.address,
        description: lm.description,
        year: lm.year,
        detailUrl: lm.detail_url || '',
        verificationLabel: lm.verification_label || '',
        verifiedAt: lm.verified_at || '',
        lat: lm.lat,
        lng: lm.lng,
        geohash: encodeGeohash(lm.lat, lm.lng, 8),
        x: p.x,
        y: p.y,
      });
    });

    const bizGroupMap = {
      automotor: 'automotor',
      'deportes-canchas': 'canchas',
      gastronomia: 'gastronomia',
      'cafe-pasteleria': 'gastronomia',
      salud: 'salud',
      'mascotas-veterinarias': 'salud',
      odontologia: 'salud',
      educacion: 'educacion',
      seguridad: 'policia',
    };
    const bizColorMap = {
      automotor: '#f59e0b',
      canchas: '#10b981',
      gastronomia: '#fb7185',
      salud: '#f43f5e',
      educacion: '#6366f1',
      comercios: '#14b8a6',
    };

    (data.businesses || []).forEach((b) => {
      const p = this.latLngToPixel(b.lat, b.lng);
      const fg = bizGroupMap[b.category_slug] || 'comercios';
      list.push({
        id: `biz-${b.id}`,
        rawId: b.id,
        layer: 'businesses',
        subtype: fg,
        filterGroup: fg,
        zoneSlug: b.zone_slug || 'hurlingham',
        spriteKey: fg === 'salud' ? 'health' : 'business',
        badge: b.category || 'Comercio',
        color: bizColorMap[fg] || '#34d399',
        name: b.name,
        subtitle: `${b.category} · ${b.zone}`,
        address: b.address,
        description: b.description,
        hours: b.hours,
        phone: b.phone,
        phonePingUrl: b.phone_ping_url || '',
        instagram: b.instagram,
        instagramUrl: b.instagram_url || '',
        websiteUrl: b.website_url,
        whatsappUrl: b.whatsapp_url,
        subsiteUrl: b.subsite_url,
        hasOfficialSubsite: Boolean(b.has_official_subsite),
        detailUrl: b.detail_url,
        onDutyToday: Boolean(b.on_duty_today),
        verificationLabel: b.verification_label || '',
        verifiedAt: b.verified_at || '',
        tags: b.tags || '',
        lat: b.lat,
        lng: b.lng,
        geohash: encodeGeohash(b.lat, b.lng, 8),
        x: p.x,
        y: p.y,
      });
    });

    // Pre-computar índice de búsqueda sin acentos una sola vez para filtrado en <2ms
    for (let i = 0; i < list.length; i++) {
      const it = list[i];
      it._searchText = normalizeMapSearch(
        `${it.name} ${it.subtitle || ''} ${it.badge || ''} ${it.tags || ''} ${it.address || ''} ${it.description || ''} #${it.geohash}`
      );
    }

    this.items = list;
    this._filteredCacheKey = null;
    this._filteredCache = list;
    this._clusterCacheKey = null;
    this._sidebarRenderLimit = 45;
    this.syncCenterFromCamera(true);
    this.syncSubtypeButtons();
    this.syncActiveLocalityPill();
    if (this.leafletMap) this.syncLeafletMarkers();
    this.applyInitialUrlFocus();
  }

  applyInitialUrlFocus() {
    const params = new URLSearchParams(window.location.search);
    const filtro = params.get('filtro');
    const onlyTurno = params.get('turno') === '1';
    if (onlyTurno) {
      this.onlyOnDuty = true;
      this.activeSubtype = 'salud';
      this.syncSubtypeButtons();
      this.renderSidebar();
      if (this.leafletMap) this.syncLeafletMarkers();
    } else if (filtro) {
      this.activeSubtype = filtro;
      this.syncSubtypeButtons();
      this.renderSidebar();
      if (this.leafletMap) this.syncLeafletMarkers();
    }

    const lmId = params.get('landmark');
    const bizId = params.get('business');
    let targetId = null;
    if (lmId) targetId = `lm-${lmId}`;
    else if (bizId) targetId = `biz-${bizId}`;
    if (!targetId) return;

    const match = this.items.find((it) => it.id === targetId);
    if (!match) return;

    this.selectedItem = match;
    if (this.isLeafletMode() && this.leafletMap) {
      this.leafletMap.setView([match.lat, match.lng], 18, { animate: true });
      this.syncLeafletMarkers();
    } else if (this.meta) {
      const px = this.latLngToPixel(match.lat, match.lng);
      this.focusMapPoint(px.x, px.y, Math.max(this.zoom, 3.8), true);
    }
    this.showDetailCard(match);
    this.renderSidebar();
  }

  getFilteredItems() {
    const q = this.sidebarQuery.trim();
    const cacheKey = `${this.items.length}|${this.onlyOnDuty ? 1 : 0}|${this.activeLocalitySlug || ''}|${this.activeSubtype}|${q}`;
    if (this._filteredCacheKey === cacheKey && this._filteredCache) {
      return this._filteredCache;
    }

    const termGroups = expandMapSearchTerms(q);
    const out = this.items.filter((it) => {
      if (this.onlyOnDuty && !it.onDutyToday) return false;
      if (this.activeLocalitySlug && it.zoneSlug !== this.activeLocalitySlug) return false;
      if (this.activeSubtype !== 'all' && it.filterGroup !== this.activeSubtype) return false;
      if (!termGroups.length) return true;
      const hay = it._searchText || '';
      for (let g = 0; g < termGroups.length; g++) {
        const alts = termGroups[g];
        let matched = false;
        for (let a = 0; a < alts.length; a++) {
          if (hay.includes(alts[a])) {
            matched = true;
            break;
          }
        }
        if (!matched) return false;
      }
      return true;
    });

    this._filteredCacheKey = cacheKey;
    this._filteredCache = out;
    return out;
  }

  updateFilterCounts() {
    // Mantenido como no-op compatible; los conteos en vivo se muestran en #hx-sidebar-showing
  }

  /* ==========================================================================
     6. HUD Estilo Handshake (Barra Inferior, Tira de Niveles, Sidebar)
     ========================================================================== */
  updateBottomHud() {
    const hashEl = document.getElementById('hx-cell-hash');
    const covEl = document.getElementById('hx-cell-coverage');
    const badgeEl = document.getElementById('hx-activity-badge');
    const badgeCountEl = document.getElementById('hx-activity-count');
    const sideCellEl = document.getElementById('hx-sidebar-cell');

    const info = levelInfoForPrecision(this.activePrecision);
    const locality = inferLocalityName(this.centerGeo.lat, this.centerGeo.lng);

    if (hashEl) hashEl.textContent = `#${this.activeGeohash}`;
    if (covEl) {
      covEl.textContent = `${info.label} · ${info.dim} · ${locality} · ${this.centerGeo.lat.toFixed(3)}, ${this.centerGeo.lng.toFixed(3)}`;
    }
    if (sideCellEl) {
      sideCellEl.textContent = `#${this.activeGeohash} · ${locality}`;
    }

    const prefix = this.activeGeohash.toLowerCase();
    const matchCount = this.items.filter((it) => it.geohash.startsWith(prefix)).length;
    if (badgeEl && badgeCountEl) {
      badgeCountEl.textContent = matchCount;
      badgeEl.classList.toggle('hidden', matchCount === 0);
    }
  }

  renderLevelStrip() {
    const strip = document.getElementById('hx-level-strip');
    if (!strip) return;
    const fullGh = encodeGeohash(this.centerGeo.lat, this.centerGeo.lng, 8);
    strip.innerHTML = '';

    PRECISION_LEVELS.forEach((lvl) => {
      const gh = fullGh.slice(0, lvl.precision);
      const count = this.items.filter((it) => it.geohash.startsWith(gh)).length;
      const isActive = this.activePrecision === lvl.precision;

      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = `hx-level-pill ${isActive ? 'active' : ''}`;
      btn.title = `${lvl.label} (#${gh} · ${lvl.dim})`;
      btn.innerHTML = `<span>${lvl.label}</span><code class="hx-pill-hash">#${gh}</code>${
        count > 0 ? `<span class="hx-pill-count">${count}</span>` : ''
      }`;
      btn.addEventListener('click', () => {
        this.flyToLatLng(this.centerGeo.lat, this.centerGeo.lng, lvl.precision);
      });
      strip.appendChild(btn);
    });
  }

  renderBookmarksRow() {
    const row = document.getElementById('hx-bookmarks-row');
    if (!row) return;
    row.innerHTML = '';

    // 3 localidades canónicas con demarcación de límite oficial OSM al cliquear
    const presets = [
      { slug: 'hurlingham', label: 'Hurlingham', lat: -34.5898, lng: -58.6328, dot: '#10b981' },
      { slug: 'villa-tesei', label: 'Villa Tesei', lat: -34.6144, lng: -58.6351, dot: '#38bdf8' },
      { slug: 'morris', label: 'W. C. Morris', lat: -34.5840, lng: -58.6620, dot: '#f59e0b' },
    ];

    presets.forEach((z) => {
      const isSelected = this.activeLocalitySlug === z.slug;
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = `hx-bookmark-chip ${isSelected ? 'active' : ''}`;
      btn.title = isSelected
        ? `Quitar demarcación de ${z.label}`
        : `Demarcar y centrar en ${z.label}`;
      if (isSelected) {
        btn.style.background = z.dot;
        btn.style.borderColor = z.dot;
        btn.style.color = '#0f172a';
      }
      btn.innerHTML = `<span style="width:7px;height:7px;border-radius:999px;background:${
        isSelected ? '#0f172a' : z.dot
      };display:inline-block;"></span><span>${z.label}</span>${
        isSelected ? '<span style="font-size:10px;opacity:0.8;margin-left:2px;">✕</span>' : ''
      }`;
      btn.addEventListener('click', () => this.toggleLocalityHighlight(z.slug, z));
      row.appendChild(btn);
    });

    // Lugares guardados por el usuario con ★
    this.savedPlaces.forEach((gh) => {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = `hx-bookmark-chip ${this.activeGeohash === gh ? 'active' : ''}`;
      btn.innerHTML = `<span>★</span><span class="font-mono">#${gh}</span>`;
      btn.title = `Ir a celda guardada #${gh}`;
      btn.addEventListener('click', () => this.teleportToGeohash(gh));
      row.appendChild(btn);
    });
  }

  getLocalityAccent(slug) {
    if (slug === 'villa-tesei') return '#38bdf8';
    if (slug === 'morris') return '#f59e0b';
    return '#10b981';
  }

  syncActiveLocalityPill() {
    const pill = document.getElementById('hx-active-locality-pill');
    const lbl = document.getElementById('hx-active-locality-label');
    if (!pill || !lbl) return;
    if (!this.activeLocalitySlug) {
      pill.classList.add('hidden');
      return;
    }
    const names = { hurlingham: 'Hurlingham', 'villa-tesei': 'Villa Tesei', morris: 'W. C. Morris' };
    lbl.textContent = `📍 ${names[this.activeLocalitySlug] || this.activeLocalitySlug}`;
    pill.classList.remove('hidden');
  }

  toggleLocalityHighlight(slug, preset) {
    if (this.activeLocalitySlug === slug) {
      this.activeLocalitySlug = null;
      this.renderBookmarksRow();
      this.syncActiveLocalityPill();
      this.syncLeafletLocalityOverlay();
      this.renderSidebar();
      if (this.leafletMap) this.syncLeafletMarkers();
      return;
    }

    this.activeLocalitySlug = slug;
    this.renderBookmarksRow();
    this.syncActiveLocalityPill();
    this.syncLeafletLocalityOverlay();
    this.renderSidebar();
    if (this.leafletMap) this.syncLeafletMarkers();

    const info = LOCALITY_POLYGONS && LOCALITY_POLYGONS[slug];
    if (info && Array.isArray(info.rings) && info.rings.length > 0) {
      let minLat = Infinity,
        maxLat = -Infinity,
        minLng = Infinity,
        maxLng = -Infinity;
      info.rings.forEach((ring) => {
        ring.forEach(([lat, lng]) => {
          if (lat < minLat) minLat = lat;
          if (lat > maxLat) maxLat = lat;
          if (lng < minLng) minLng = lng;
          if (lng > maxLng) maxLng = lng;
        });
      });

      if (this.isLeafletMode() && this.leafletMap) {
        this.leafletMap.fitBounds(
          [
            [minLat, minLng],
            [maxLat, maxLng],
          ],
          { padding: [48, 48], animate: true }
        );
        return;
      }

      if (this.meta && this.viewW && this.viewH) {
        const tl = this.latLngToPixel(maxLat, minLng);
        const br = this.latLngToPixel(minLat, maxLng);
        const spanW = Math.max(10, br.x - tl.x);
        const spanH = Math.max(10, br.y - tl.y);
        const fitZoom = Math.min((this.viewW * 0.72) / spanW, (this.viewH * 0.68) / spanH);
        const cx = (tl.x + br.x) / 2;
        const cy = (tl.y + br.y) / 2;
        this.focusMapPoint(cx, cy, Math.max(0.55, Math.min(fitZoom, 2.2)), true);
        return;
      }
    }

    if (preset) {
      this.flyToLatLng(preset.lat, preset.lng, 6);
    }
  }

  syncSaveButton() {
    const btn = document.getElementById('hx-save-place-btn');
    if (!btn) return;
    const saved = this.savedPlaces.includes(this.activeGeohash);
    btn.classList.toggle('active', saved);
    btn.title = saved ? 'Quitar celda de guardados' : `Guardar #${this.activeGeohash}`;
  }

  isItemInCurrentViewport(it) {
    if (this.isLeafletMode() && this.leafletMap) {
      return this.leafletMap.getBounds().contains([it.lat, it.lng]);
    }
    if (!this.viewW || !this.viewH) return true;
    const sp = this.mapToScreen(it.x, it.y);
    const pad = 28;
    return sp.x >= -pad && sp.x <= this.viewW + pad && sp.y >= -pad && sp.y <= this.viewH + pad;
  }

  getItemEmoji(it) {
    if (it.layer === 'businesses') {
      if (it.filterGroup === 'automotor') return '🚗';
      if (it.filterGroup === 'canchas') return '⚽';
      if (it.filterGroup === 'gastronomia') return '🍽️';
      if (it.filterGroup === 'salud') return '🏥';
      if (it.filterGroup === 'educacion') return '🏫';
      return '🛍️';
    }
    if (it.layer === 'messages') return '💬';
    if (it.spriteKey === 'fire') return '🚒';
    if (it.spriteKey === 'police') return '👮';
    if (it.spriteKey === 'health') return '🏥';
    if (it.spriteKey === 'church') return '⛪';
    if (it.spriteKey === 'civic') return '🏛️';
    if (it.spriteKey === 'train') return '🚂';
    if (it.spriteKey === 'education') return '🏫';
    if (it.spriteKey === 'cultural') return '🎭';
    if (it.spriteKey === 'sport') return '🏆';
    return '🌳';
  }

  renderSidebar() {
    const container = document.getElementById('hx-sidebar-list');
    const showingEl = document.getElementById('hx-sidebar-showing');
    if (!container) return;

    const filteredAll = this.getFilteredItems();
    const useViewportScope = this.sidebarScope === 'viewport' && !this.sidebarQuery.trim();
    const scoped = useViewportScope
      ? filteredAll.filter((it) => this.isItemInCurrentViewport(it))
      : filteredAll;

    const list = scoped
      .map((it) => ({
        ...it,
        dist: haversineMeters(this.centerGeo.lat, this.centerGeo.lng, it.lat, it.lng),
      }))
      .sort((a, b) => a.dist - b.dist);

    if (showingEl) {
      showingEl.textContent = useViewportScope
        ? `${list.length} de ${filteredAll.length} en vista`
        : `${list.length} en total`;
    }
    this.updateMobileExplorerButton(filteredAll.length);

    if (list.length === 0) {
      container.innerHTML = `
        <div class="text-center py-10 px-4 text-slate-500 dark:text-slate-400">
          <div class="text-2xl mb-2">🧭</div>
          <p class="text-xs font-semibold">${
            useViewportScope ? 'No hay puntos en esta zona del mapa' : 'Sin coincidencias en este filtro'
          }</p>
          <p class="text-[11px] mt-1">Alejá el zoom o cambiá a <strong>Todo el partido</strong> para ver todos los lugares.</p>
        </div>`;
      return;
    }

    container.innerHTML = '';
    const pageLimit = this._sidebarRenderLimit || 45;
    const slice = list.slice(0, pageLimit);
    const frag = document.createDocumentFragment();

    slice.forEach((it) => {
      const isSelected = this.selectedItem && this.selectedItem.id === it.id;
      const isMessage = it.layer === 'messages';
      const card = document.createElement('button');
      card.type = 'button';
      card.className = `w-full text-left p-3 rounded-xl border transition flex flex-col gap-1.5 ${
        isSelected
          ? 'border-amber-500 ring-2 ring-amber-400/45 bg-amber-50/75 dark:bg-amber-950/35 shadow-sm'
          : isMessage
          ? 'border-sky-200/80 dark:border-sky-900/60 bg-sky-50/40 dark:bg-slate-900/70 hover:border-sky-400'
          : 'border-slate-200/80 dark:border-slate-800 bg-white/75 dark:bg-slate-900/60 hover:border-emerald-400'
      }`;

      const iconEmoji = this.getItemEmoji(it);

      if (isMessage) {
        card.innerHTML = `
          <div class="flex items-center justify-between gap-2 w-full">
            <span class="text-xs font-bold text-slate-900 dark:text-white truncate">${iconEmoji} ${this.escapeHtml(it.name)}</span>
            <span class="text-[10px] font-mono px-1.5 py-0.5 rounded bg-sky-100/80 dark:bg-sky-950/70 text-sky-700 dark:text-sky-300 flex-shrink-0">${formatDistance(it.dist)}</span>
          </div>
          <div class="text-[10.5px] text-sky-700 dark:text-sky-400 font-semibold truncate">${this.escapeHtml(it.subtitle || '')}</div>
          <p class="text-xs text-slate-700 dark:text-slate-200 leading-relaxed bg-white/80 dark:bg-slate-950/60 border-l-2 border-sky-400 pl-2.5 py-1 rounded-r-md">“${this.escapeHtml(it.description || '')}”</p>
          <div class="flex items-center justify-between text-[10px] text-slate-400 pt-0.5">
            <span class="font-mono">#${it.geohash.slice(0, 6)}</span>
            <span>Muro vecinal</span>
          </div>
        `;
      } else {
        card.innerHTML = `
          <div class="flex items-center justify-between gap-2 w-full">
            <span class="text-xs font-bold text-slate-900 dark:text-white truncate">${iconEmoji} ${this.escapeHtml(it.name)}</span>
            <span class="text-[10px] font-mono px-1.5 py-0.5 rounded bg-slate-100 dark:bg-slate-800 text-slate-500 dark:text-slate-400 flex-shrink-0">${formatDistance(it.dist)}</span>
          </div>
          ${it.onDutyToday ? '<div class="inline-flex items-center gap-1 w-fit px-2 py-0.5 rounded-full bg-emerald-100 dark:bg-emerald-900/60 text-emerald-800 dark:text-emerald-200 text-[10px] font-bold">🟢 DE TURNO HOY</div>' : ''}
          <div class="text-[11px] text-emerald-700 dark:text-emerald-400 font-medium truncate">${this.escapeHtml(it.subtitle || '')}</div>
          <p class="text-[11px] text-slate-600 dark:text-slate-400 line-clamp-2 leading-relaxed">${this.escapeHtml(it.description || '')}</p>
          ${it.address ? `<div class="text-[11px] font-medium text-slate-700 dark:text-slate-300 leading-snug">📍 ${this.escapeHtml(it.address)}</div>` : ''}
          <div class="flex items-center justify-between text-[10px] text-slate-400 pt-0.5">
            <span class="font-mono">#${it.geohash.slice(0, 6)}</span>
          </div>
        `;
      }

      card.addEventListener('mouseenter', () => {
        this.hoveredSidebarItemId = it.id;
      });
      card.addEventListener('mouseleave', () => {
        if (this.hoveredSidebarItemId === it.id) this.hoveredSidebarItemId = null;
      });

      card.addEventListener('click', () => {
        this.selectedItem = it;
        this.showDetailCard(it);
        this.flyToLatLng(it.lat, it.lng, 8);
        this.renderSidebar();
        if (this.leafletMap) this.syncLeafletMarkers();
      });

      frag.appendChild(card);
    });

    if (list.length > slice.length) {
      const remaining = list.length - slice.length;
      const moreBtn = document.createElement('button');
      moreBtn.type = 'button';
      moreBtn.className = 'w-full py-2.5 px-3 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-100/80 dark:bg-slate-800/80 hover:bg-emerald-50 dark:hover:bg-emerald-950/40 text-xs font-bold text-slate-700 dark:text-slate-200 transition';
      moreBtn.textContent = `Mostrar más (${remaining} restantes)`;
      moreBtn.addEventListener('click', () => {
        this._sidebarRenderLimit = (this._sidebarRenderLimit || 45) + 50;
        this.renderSidebar();
      });
      frag.appendChild(moreBtn);
    }

    container.appendChild(frag);
  }

  escapeHtml(str) {
    return String(str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  /* ==========================================================================
     7. Cambio de Estilo Visual + Switch a Leaflet 2D (Handshake Style)
     ========================================================================== */
  setVisualStyle(styleKey) {
    const prevWasLeaflet = this.isLeafletMode();
    this.visualStyle = styleKey;
    const nowLeaflet = this.isLeafletMode();

    const canvasEl = this.canvas;
    const leafletEl = document.getElementById('hx-leaflet-container');

    if (nowLeaflet) {
      canvasEl.classList.add('hidden');
      if (leafletEl) leafletEl.classList.remove('hidden');
      this.ensureLeafletMap(styleKey);
    } else {
      if (leafletEl) leafletEl.classList.add('hidden');
      canvasEl.classList.remove('hidden');
      if (prevWasLeaflet && this.leafletMap) {
        const c = this.leafletMap.getCenter();
        const px = this.latLngToPixel(c.lat, c.lng);
        this.focusMapPoint(px.x, px.y, Math.max(this.zoom, 2.2), false);
      }
    }

    this.syncStyleUI();
    this.syncCenterFromCamera(true);
  }

  ensureLeafletMap(styleKey) {
    const container = document.getElementById('hx-leaflet-container');
    if (!container || typeof L === 'undefined') return;

    const cfg = LEAFLET_STYLES[styleKey] || LEAFLET_STYLES.leaflet_clean;

    if (!this.leafletMap) {
      const hb = this.meta && this.meta.hurlinghamBounds;
      const pad = 0.002;
      const mapOpts = {
        center: [this.centerGeo.lat, this.centerGeo.lng],
        zoom: levelInfoForPrecision(this.activePrecision).leafletZoom,
        minZoom: 13,
        maxZoom: 20,
        zoomControl: false,
      };
      if (hb) {
        mapOpts.maxBounds = [
          [hb.minLat - pad, hb.minLon - pad],
          [hb.maxLat + pad, hb.maxLon + pad],
        ];
        mapOpts.maxBoundsViscosity = 1.0;
      }
      this.leafletMap = L.map(container, mapOpts);

      this.leafletMarkersGroup = L.layerGroup().addTo(this.leafletMap);
      this.leafletLocalityGroup = L.layerGroup().addTo(this.leafletMap);

      this.leafletMap.on('moveend zoomend', () => {
        if (this.isLeafletMode()) {
          this.syncCenterFromCamera(false);
          this.syncLeafletMarkers();
        }
      });
      this.leafletMap.on('click', () => {
        if (this.selectedItem) {
          this.clearSelection();
        }
      });
    } else {
      this.leafletMap.setView(
        [this.centerGeo.lat, this.centerGeo.lng],
        levelInfoForPrecision(this.activePrecision).leafletZoom,
        { animate: false }
      );
    }

    if (this.leafletTileLayer) {
      this.leafletMap.removeLayer(this.leafletTileLayer);
    }
    this.leafletTileLayer = L.tileLayer(cfg.url, {
      attribution: cfg.attribution,
      maxZoom: 20,
      maxNativeZoom: cfg.maxZoom,
    }).addTo(this.leafletMap);

    setTimeout(() => this.leafletMap.invalidateSize(), 60);
    this.syncLeafletLocalityOverlay();
    this.syncLeafletMarkers();
  }

  syncLeafletLocalityOverlay() {
    if (!this.leafletMap || !this.leafletLocalityGroup) return;
    this.leafletLocalityGroup.clearLayers();
    if (!this.activeLocalitySlug || !LOCALITY_POLYGONS) return;
    const info = LOCALITY_POLYGONS[this.activeLocalitySlug];
    if (!info || !Array.isArray(info.rings)) return;
    const color = this.getLocalityAccent(this.activeLocalitySlug);
    info.rings.forEach((ring) => {
      L.polygon(ring, {
        color,
        weight: 3,
        opacity: 0.95,
        fillColor: color,
        fillOpacity: 0.14,
        dashArray: '8 4',
      }).addTo(this.leafletLocalityGroup);
    });
  }

  clearSelection() {
    this.selectedItem = null;
    this.hideDetailCard();
    if (window.history && window.history.replaceState && window.location.search) {
      const params = new URLSearchParams(window.location.search);
      if (params.has('landmark') || params.has('business')) {
        params.delete('landmark');
        params.delete('business');
        const qs = params.toString();
        window.history.replaceState(null, '', qs ? `${window.location.pathname}?${qs}` : window.location.pathname);
      }
    }
    this.renderSidebar();
    if (this.leafletMap) this.syncLeafletMarkers();
  }

  syncLeafletMarkers() {
    if (!this.leafletMap || !this.leafletMarkersGroup) return;
    this.leafletMarkersGroup.clearLayers();

    const filteredAll = this.getFilteredItems();
    const zoom = this.leafletMap.getZoom();
    const bounds = this.leafletMap.getBounds().pad(0.15);
    const filtered = filteredAll.filter(
      (it) => bounds.contains([it.lat, it.lng]) || (this.selectedItem && this.selectedItem.id === it.id)
    );
    const hasSelected = Boolean(this.selectedItem && filtered.some((it) => it.id === this.selectedItem.id));

    // En zoom alejado con muchos puntos visibles, agrupar por grilla rápida para mantener Leaflet fluido
    if (zoom < 18 && filtered.length > 25) {
      const cellPx = zoom <= 13 ? 72 : zoom === 14 ? 62 : zoom === 15 ? 54 : zoom === 16 ? 48 : 42;
      const grid = new Map();
      filtered.forEach((it) => {
        const pt = this.leafletMap.latLngToContainerPoint([it.lat, it.lng]);
        const key = `${Math.floor(pt.x / cellPx)}:${Math.floor(pt.y / cellPx)}`;
        let cl = grid.get(key);
        if (!cl) {
          cl = { latSum: 0, lngSum: 0, items: [] };
          grid.set(key, cl);
        }
        cl.latSum += it.lat;
        cl.lngSum += it.lng;
        cl.items.push(it);
      });

      grid.forEach((cl) => {
        const n = cl.items.length;
        const cLat = cl.latSum / n;
        const cLng = cl.lngSum / n;
        if (n === 1) {
          const it = cl.items[0];
          const marker = L.circleMarker([it.lat, it.lng], {
            radius: it.layer === 'landmarks' ? 8 : 6.5,
            color: '#0f172a',
            weight: 2,
            fillColor: it.color,
            fillOpacity: 0.92,
          });
          marker.bindTooltip(it.name, { direction: 'top', offset: [0, -6] });
          marker.on('click', (e) => {
            L.DomEvent.stopPropagation(e);
            this.selectedItem = it;
            this.showDetailCard(it);
            this.renderSidebar();
            this.syncLeafletMarkers();
          });
          marker.addTo(this.leafletMarkersGroup);
        } else {
          const sz = n >= 50 ? 38 : n >= 15 ? 34 : 28;
          const icon = L.divIcon({
            className: 'hx-leaflet-cluster',
            html: `<div style="width:${sz}px;height:${sz}px;border-radius:9999px;background:#059669;color:#fff;border:2.5px solid #0f172a;display:flex;align-items:center;justify-content:center;font-weight:800;font-size:12px;box-shadow:0 4px 12px rgba(0,0,0,0.28);">${n}</div>`,
            iconSize: [sz, sz],
            iconAnchor: [sz / 2, sz / 2],
          });
          const m = L.marker([cLat, cLng], { icon });
          m.on('click', (e) => {
            L.DomEvent.stopPropagation(e);
            this.leafletMap.setView([cLat, cLng], Math.min(19, zoom + 2), { animate: true });
          });
          m.addTo(this.leafletMarkersGroup);
        }
      });
      return;
    }

    // En zoom alto (>= 17), separar ligeramente ítems con coordenadas casi idénticas para que se vean pegaditos
    const displayPos = new Map();
    if (zoom >= 17) {
      const buckets = [];
      const eps = 0.00014;
      filtered.forEach((it) => {
        let bucket = null;
        for (let i = 0; i < buckets.length; i++) {
          const b = buckets[i];
          if (Math.abs(it.lat - b.lat) < eps && Math.abs(it.lng - b.lng) < eps) {
            bucket = b;
            break;
          }
        }
        if (bucket) {
          bucket.items.push(it);
        } else {
          buckets.push({ lat: it.lat, lng: it.lng, items: [it] });
        }
      });

      const stepDeg = zoom >= 18 ? 0.00011 : 0.00016;
      buckets.forEach((b) => {
        if (b.items.length === 1) {
          displayPos.set(b.items[0].id, { lat: b.items[0].lat, lng: b.items[0].lng, offset: false });
          return;
        }
        const ordered = [...b.items].sort((a, c) => String(a.id).localeCompare(String(c.id)));
        const k = ordered.length;
        ordered.forEach((it, idx) => {
          let dLat = 0;
          let dLng = 0;
          if (k === 2) {
            dLng = idx === 0 ? -stepDeg : stepDeg;
          } else {
            const angle = -Math.PI / 2 + (idx * Math.PI * 2) / k;
            const r = stepDeg * (1 + Math.max(0, k - 4) * 0.12);
            dLat = Math.sin(angle) * r * 0.85;
            dLng = Math.cos(angle) * r;
          }
          displayPos.set(it.id, { lat: b.lat + dLat, lng: b.lng + dLng, offset: true });
        });
      });
    }

    // Dibujar primero los no seleccionados y al final el seleccionado para que quede siempre arriba
    const orderedItems = [...filtered].sort((a, b) => {
      const aSel = this.selectedItem && a.id === this.selectedItem.id ? 1 : 0;
      const bSel = this.selectedItem && b.id === this.selectedItem.id ? 1 : 0;
      return aSel - bSel;
    });

    orderedItems.forEach((it) => {
      const isSelected = Boolean(this.selectedItem && this.selectedItem.id === it.id);
      const pos = displayPos.get(it.id) || { lat: it.lat, lng: it.lng, offset: false };

      if (pos.offset) {
        L.polyline(
          [
            [it.lat, it.lng],
            [pos.lat, pos.lng],
          ],
          {
            color: isSelected ? '#facc15' : '#64748b',
            weight: isSelected ? 2 : 1,
            opacity: isSelected ? 0.9 : hasSelected ? 0.3 : 0.55,
            dashArray: '3 3',
            interactive: false,
          }
        ).addTo(this.leafletMarkersGroup);
      }

      if (isSelected) {
        L.circleMarker([pos.lat, pos.lng], {
          radius: 19,
          color: '#facc15',
          weight: 2.5,
          fillColor: '#facc15',
          fillOpacity: 0.25,
          interactive: false,
        }).addTo(this.leafletMarkersGroup);
      }

      const marker = L.circleMarker([pos.lat, pos.lng], {
        radius: isSelected ? 12 : hasSelected ? 6 : it.layer === 'landmarks' ? 8 : 7,
        color: isSelected ? '#facc15' : '#0f172a',
        weight: isSelected ? 4 : hasSelected ? 1.5 : 2,
        opacity: isSelected ? 1 : hasSelected ? 0.45 : 0.95,
        fillColor: it.color,
        fillOpacity: isSelected ? 1 : hasSelected ? 0.35 : 0.92,
      });
      marker.bindTooltip(it.name, {
        direction: 'top',
        offset: [0, isSelected ? -14 : -6],
        permanent: isSelected,
      });
      marker.on('click', (e) => {
        L.DomEvent.stopPropagation(e);
        this.selectedItem = it;
        this.showDetailCard(it);
        this.renderSidebar();
        this.syncLeafletMarkers();
        if (this.isMobileViewport() && this.leafletMap) {
          this.leafletMap.panTo([it.lat, it.lng], { animate: true });
          setTimeout(() => {
            if (this.leafletMap && this.selectedItem && this.selectedItem.id === it.id) {
              this.leafletMap.panBy([0, Math.round(this.leafletMap.getSize().y * 0.2)], { animate: true });
            }
          }, 260);
        }
      });
      marker.addTo(this.leafletMarkersGroup);
      if (isSelected) {
        marker.bringToFront();
      }
    });
  }

  syncStyleUI() {
    const labels = {
      pixel_day: ['🕹️', 'Pixel Día'],
      pixel_night: ['🌙', 'Pixel Noche'],
      matrix_radar: ['📡', 'Radar Matrix'],
      leaflet_clean: ['🗺️', '2D Claro'],
      leaflet_comic: ['🎨', '2D Cómic'],
      leaflet_streets: ['🛣️', '2D Calles'],
      leaflet_satellite: ['🛰️', '2D Satélite'],
      leaflet_dark: ['🌑', '2D Oscuro'],
    };
    const [icon, text] = labels[this.visualStyle] || ['🗺️', 'Capas'];
    const iconEl = document.getElementById('hx-style-icon');
    const textEl = document.getElementById('hx-style-text');
    if (iconEl && textEl) {
      iconEl.textContent = icon;
      textEl.textContent = text;
    } else {
      const btnLabel = document.getElementById('hx-style-current-label');
      if (btnLabel) btnLabel.textContent = `${icon} ${text}`;
    }

    document.querySelectorAll('[data-hx-style]').forEach((opt) => {
      opt.classList.toggle('active', opt.getAttribute('data-hx-style') === this.visualStyle);
    });

    const gridBtn = document.getElementById('hx-toggle-grid-btn');
    if (gridBtn) {
      gridBtn.classList.toggle('active', this.showGeohashGrid);
    }
  }

  /* ==========================================================================
     8. Teletransporte, Eventos y Controles UI
     ========================================================================== */
  teleportToGeohash(raw) {
    const clean = raw.trim().replace(/^#/, '').toLowerCase();
    if (!isValidGeohash(clean)) return false;
    if (!this.geohashTouchesHurlingham(clean)) {
      const tpForm = document.getElementById('hx-teleport-form');
      if (tpForm) {
        tpForm.style.borderColor = '#ef4444';
        setTimeout(() => {
          tpForm.style.borderColor = '';
        }, 900);
      }
      return false;
    }
    const b = decodeGeohashBounds(clean);
    const clamped = this.clampLatLngToHurlingham(b.lat, b.lon);
    const p = Math.max(5, Math.min(8, clean.length));
    this.flyToLatLng(clamped.lat, clamped.lng, p);
    return true;
  }

  handleTeleportQuery(raw) {
    const q = raw.trim();
    if (!q) return;

    // 1. ¿Es un #geohash?
    if (q.startsWith('#') || (isValidGeohash(q) && q.length >= 5 && q.length <= 8 && !q.includes(' '))) {
      if (this.teleportToGeohash(q)) return;
    }

    const low = q.toLowerCase();
    // 2. ¿Es una de las 3 localidades?
    if (low.includes('morris')) return this.flyToLatLng(-34.5784, -58.6568, 6);
    if (low.includes('tesei')) return this.flyToLatLng(-34.6144, -58.6351, 6);
    if (low === 'hurlingham' || low.includes('centro')) return this.flyToLatLng(-34.5898, -58.6328, 6);

    // 3. Buscar coincidencia en hitos/comercios/mensajes
    const match = this.items.find((it) =>
      `${it.name} ${it.address || ''} ${it.subtitle || ''}`.toLowerCase().includes(low)
    );
    if (match) {
      this.selectedItem = match;
      this.showDetailCard(match);
      this.flyToLatLng(match.lat, match.lng, 8);
      this.renderSidebar();
      if (this.leafletMap) this.syncLeafletMarkers();
      return;
    }

    // 4. Buscar en plazas/clubes reales de OSM
    const placeMatch = (this.labelsData.places || []).find((pl) =>
      pl.name.toLowerCase().includes(low)
    );
    if (placeMatch) {
      this.flyToLatLng(placeMatch.lat, placeMatch.lng, 7);
      return;
    }

    // 5. Buscar en cualquiera de las 446+ calles reales de Hurlingham
    const streetMatch = (this.labelsData.streets || []).find((st) =>
      `${st.name} ${st.fullName || ''}`.toLowerCase().includes(low)
    );
    if (streetMatch) {
      this.flyToLatLng(streetMatch.lat, streetMatch.lng, 7);
    }
  }

  stepPrecision(delta) {
    const curIdx = PRECISION_LEVELS.findIndex((l) => l.precision === this.activePrecision);
    const nextIdx = Math.max(0, Math.min(PRECISION_LEVELS.length - 1, (curIdx === -1 ? 1 : curIdx) + delta));
    const target = PRECISION_LEVELS[nextIdx];
    this.flyToLatLng(this.centerGeo.lat, this.centerGeo.lng, target.precision);
  }

  bindUI() {
    // Teletransporte superior
    const tpForm = document.getElementById('hx-teleport-form');
    const tpInput = document.getElementById('hx-teleport-input');
    if (tpForm && tpInput) {
      tpForm.addEventListener('submit', (e) => {
        e.preventDefault();
        this.handleTeleportQuery(tpInput.value);
      });
    }

    // Guardar celda ★
    const saveBtn = document.getElementById('hx-save-place-btn');
    if (saveBtn) {
      saveBtn.addEventListener('click', () => {
        const gh = this.activeGeohash;
        if (this.savedPlaces.includes(gh)) {
          this.savedPlaces = this.savedPlaces.filter((x) => x !== gh);
        } else {
          this.savedPlaces = [gh, ...this.savedPlaces].slice(0, 6);
        }
        this.persistSavedPlaces();
        this.renderBookmarksRow();
        this.syncSaveButton();
      });
    }

    // Mi ubicación / Centrar
    const locBtn = document.getElementById('hx-locate-btn');
    if (locBtn) {
      locBtn.addEventListener('click', () => {
        if (navigator.geolocation) {
          navigator.geolocation.getCurrentPosition(
            (pos) => {
              const { latitude, longitude } = pos.coords;
              this.userGeo = { lat: latitude, lng: longitude };
              if (latitude >= -34.64 && latitude <= -34.55 && longitude >= -58.7 && longitude <= -58.58) {
                this.flyToLatLng(latitude, longitude, 7);
              } else {
                this.fitToContainer(true);
              }
            },
            () => this.fitToContainer(true),
            { timeout: 4000 }
          );
        } else {
          this.fitToContainer(true);
        }
      });
    }

    // Toggle Grilla Geohash
    const gridBtn = document.getElementById('hx-toggle-grid-btn');
    if (gridBtn) {
      gridBtn.addEventListener('click', () => {
        this.showGeohashGrid = !this.showGeohashGrid;
        this.syncStyleUI();
      });
    }

    // Toggle Trenes/Animación
    const animBtn = document.getElementById('hx-toggle-anim-btn');
    if (animBtn) {
      animBtn.addEventListener('click', () => {
        this.animateWorld = !this.animateWorld;
        animBtn.classList.toggle('active', this.animateWorld);
      });
    }

    // Menú desplegable de estilos visuales (Pixel Día / Noche / Radar / Leaflet 2D)
    const styleBtn = document.getElementById('hx-style-menu-btn');
    const styleMenu = document.getElementById('hx-style-dropdown');
    if (styleBtn && styleMenu) {
      styleBtn.addEventListener('click', (e) => {
        e.stopPropagation();
        styleMenu.classList.toggle('hidden');
      });
      document.addEventListener('click', () => styleMenu.classList.add('hidden'));
      styleMenu.addEventListener('click', (e) => e.stopPropagation());
    }

    document.querySelectorAll('[data-hx-style]').forEach((opt) => {
      opt.addEventListener('click', () => {
        this.setVisualStyle(opt.getAttribute('data-hx-style'));
        if (styleMenu) styleMenu.classList.add('hidden');
      });
    });

    // Stepper - / +
    const btnMinus = document.getElementById('hx-step-minus');
    const btnPlus = document.getElementById('hx-step-plus');
    if (btnMinus) btnMinus.addEventListener('click', () => this.stepPrecision(-1));
    if (btnPlus) btnPlus.addEventListener('click', () => this.stepPrecision(1));

    // CTA Dejar mensaje (directo bajo la mira central, estilo Handshake)
    const composeBtn = document.getElementById('hx-compose-btn');
    if (composeBtn) {
      composeBtn.addEventListener('click', () => this.openMessageModal());
    }

    // Sidebar search (debounced 120ms + botón limpiar)
    const sideSearch = document.getElementById('hx-sidebar-search');
    const sideSearchClear = document.getElementById('hx-sidebar-search-clear');
    let searchDebounce = null;
    if (sideSearch) {
      const applySearch = (val) => {
        this.sidebarQuery = val;
        this._sidebarRenderLimit = 45;
        if (sideSearchClear) sideSearchClear.classList.toggle('hidden', !val.trim());
        this.renderSidebar();
        if (this.leafletMap) this.syncLeafletMarkers();
      };
      sideSearch.addEventListener('input', () => {
        const val = sideSearch.value;
        if (sideSearchClear) sideSearchClear.classList.toggle('hidden', !val.trim());
        clearTimeout(searchDebounce);
        searchDebounce = setTimeout(() => applySearch(val), 120);
      });
      if (sideSearchClear) {
        sideSearchClear.addEventListener('click', () => {
          sideSearch.value = '';
          applySearch('');
          sideSearch.focus();
        });
      }
    }

    // Toggle para mostrar/ocultar la grilla de filtros apilados (arranca plegada en celular para mostrar la lista de una)
    const toggleFiltersBtn = document.getElementById('hx-toggle-filters-btn');
    const subRowEl = document.getElementById('hx-subfilter-row');
    const toggleArrowEl = document.getElementById('hx-toggle-filters-arrow');
    const applyFiltersExpanded = (expanded) => {
      this.filtersExpanded = expanded;
      if (subRowEl) subRowEl.classList.toggle('hidden', !expanded);
      if (toggleFiltersBtn) toggleFiltersBtn.setAttribute('aria-expanded', String(expanded));
      if (toggleArrowEl) toggleArrowEl.textContent = expanded ? '▴' : '▾';
    };
    if (toggleFiltersBtn && subRowEl) {
      if (this.isMobileViewport()) {
        applyFiltersExpanded(false);
      }
      toggleFiltersBtn.addEventListener('click', () => {
        applyFiltersExpanded(!this.filtersExpanded);
      });
    }

    // Drawer táctil móvil del Explorador
    const mobileExplorerBtn = document.getElementById('hx-mobile-explorer-btn');
    const mobileDrawerClose = document.getElementById('hx-mobile-drawer-close');
    const mobileBackdrop = document.getElementById('hx-mobile-drawer-backdrop');
    if (mobileExplorerBtn) {
      mobileExplorerBtn.addEventListener('click', () => this.openMobileDrawer());
    }
    if (mobileDrawerClose) {
      mobileDrawerClose.addEventListener('click', () => this.closeMobileDrawer());
    }
    if (mobileBackdrop) {
      mobileBackdrop.addEventListener('click', () => this.closeMobileDrawer());
    }

    // Quitar filtro de localidad desde el pill del panel lateral
    const activeLocPill = document.getElementById('hx-active-locality-pill');
    if (activeLocPill) {
      activeLocPill.addEventListener('click', () => {
        if (this.activeLocalitySlug) {
          this.toggleLocalityHighlight(this.activeLocalitySlug);
        }
      });
    }

    // Filtros unificados por categoría / tipo (combinables con localidad y búsqueda)
    document.querySelectorAll('[data-hx-subtype]').forEach((chip) => {
      chip.addEventListener('click', () => {
        this.onlyOnDuty = false;
        this.activeSubtype = chip.getAttribute('data-hx-subtype');
        this.syncSubtypeButtons();
        this.renderSidebar();
        if (this.leafletMap) this.syncLeafletMarkers();
      });
    });

    // Scope selector del panel lateral (En vista vs Todo el partido)
    document.querySelectorAll('[data-hx-scope]').forEach((btn) => {
      btn.addEventListener('click', () => {
        this.sidebarScope = btn.getAttribute('data-hx-scope');
        document.querySelectorAll('[data-hx-scope]').forEach((b) => {
          b.classList.remove('bg-white', 'dark:bg-slate-900', 'text-emerald-700', 'dark:text-emerald-400', 'shadow-xs');
          b.classList.add('text-slate-500', 'dark:text-slate-400');
        });
        btn.classList.remove('text-slate-500', 'dark:text-slate-400');
        btn.classList.add('bg-white', 'dark:bg-slate-900', 'text-emerald-700', 'dark:text-emerald-400', 'shadow-xs');
        this.renderSidebar();
      });
    });

    // Detalle flotante
    const closeCard = document.getElementById('pm-detail-close');
    if (closeCard) {
      closeCard.addEventListener('click', () => {
        this.clearSelection();
      });
    }

    window.addEventListener('keydown', (e) => {
      if (e.key === 'Escape') {
        this.closeMobileDrawer();
        if (this.selectedItem) {
          this.clearSelection();
        }
      }
    });

    // Modal mensaje comunitario
    const cancelBtn = document.getElementById('pm-msg-cancel');
    const modal = document.getElementById('pm-msg-modal');
    const form = document.getElementById('pm-msg-form');
    if (cancelBtn && modal) {
      cancelBtn.addEventListener('click', () => modal.classList.add('hidden'));
    }
    if (form) {
      form.addEventListener('submit', (e) => this.handleMessageSubmit(e));
    }
  }

  bindCanvasEvents() {
    this.canvas.addEventListener('mousedown', (e) => {
      this.isAnimatingCamera = false;
      this.isDragging = true;
      this.dragMoved = false;
      this.velX = 0;
      this.velY = 0;
      this.lastMouseX = e.clientX;
      this.lastMouseY = e.clientY;
    });

    window.addEventListener('mousemove', (e) => {
      const rect = this.canvas.getBoundingClientRect();
      const sx = e.clientX - rect.left;
      const sy = e.clientY - rect.top;

      if (this.isDragging) {
        const dx = e.clientX - this.lastMouseX;
        const dy = e.clientY - this.lastMouseY;
        if (Math.abs(dx) > 3 || Math.abs(dy) > 3) this.dragMoved = true;
        this.panX += dx;
        this.panY += dy;
        this.velX = dx * 0.65;
        this.velY = dy * 0.65;
        this.lastMouseX = e.clientX;
        this.lastMouseY = e.clientY;
        this.clampCameraToHurlingham();
        this.syncCenterFromCamera(false);
        return;
      }

      if (!this.isLeafletMode() && sx >= 0 && sy >= 0 && sx <= this.viewW && sy <= this.viewH) {
        const hit = this.hitTest(sx, sy);
        this.hoverCluster = hit;
        this.hoverItem = hit && !hit.isCluster ? hit.lead : null;
        this.canvas.style.cursor = hit ? 'pointer' : 'grab';
        const isCoarsePointer = window.matchMedia && window.matchMedia('(hover: none)').matches;
        const hitsSelected = Boolean(
          hit && this.selectedItem && hit.items && hit.items.some((it) => it.id === this.selectedItem.id)
        );
        if (hit && !isCoarsePointer && !this.lastInputWasTouch && !hitsSelected) {
          this.showTooltip(hit, sx, sy);
        } else {
          this.hideTooltip();
        }
      }
    });

    window.addEventListener('mouseup', () => {
      this.isDragging = false;
    });

    this.canvas.addEventListener('click', (e) => {
      if (this.dragMoved) return;
      this.hideTooltip();
      const rect = this.canvas.getBoundingClientRect();
      const sx = e.clientX - rect.left;
      const sy = e.clientY - rect.top;
      const hit = this.hitTest(sx, sy);
      if (hit) {
        if (hit.isCluster) {
          // Al hacer clic en un cluster, acercar suavemente hasta desagrupar los elementos individualmente
          if (this.zoom < 3.4) {
            const nextZoom = hit.maxSpreadMeters <= 85 ? 5.2 : Math.min(5.2, Math.max(this.zoom * 2.2, 2.2));
            this.focusMapPoint(hit.mx, hit.my, nextZoom, true);
            this.hideDetailCard();
          } else {
            this.selectedItem = null;
            this.showClusterCard(hit);
            this.focusMapPoint(hit.mx, hit.my, Math.max(this.zoom, 4.35), true);
          }
        } else {
          this.selectedItem = hit.lead;
          this.showDetailCard(hit.lead);
          this.focusMapPoint(hit.lead.x, hit.lead.y, Math.max(this.zoom, 2.6), true);
          this.renderSidebar();
        }
      } else {
        this.clearSelection();
      }
    });

    this.canvas.addEventListener('dblclick', () => {
      this.stepPrecision(1);
    });

    this.canvas.addEventListener(
      'wheel',
      (e) => {
        e.preventDefault();
        this.isAnimatingCamera = false;
        this.velX = 0;
        this.velY = 0;
        const rect = this.canvas.getBoundingClientRect();
        const sx = e.clientX - rect.left;
        const sy = e.clientY - rect.top;
        const before = this.screenToMap(sx, sy);

        const factor = Math.exp(-e.deltaY * 0.0022);
        this.zoom = Math.max(0.42, Math.min(this.zoom * factor, 9));
        this.targetZoom = this.zoom;
        this.panX = sx - before.x * this.zoom;
        this.panY = sy - before.y * this.zoom;
        this.clampCameraToHurlingham();
        this.syncCenterFromCamera(false);
      },
      { passive: false }
    );

    // Touch pan + pinch (con umbral total de 8px para no confundir un toque con arrastre)
    let lastTouchDist = null;
    let touchStartX = 0;
    let touchStartY = 0;
    this.canvas.addEventListener(
      'touchstart',
      (e) => {
        this.lastInputWasTouch = true;
        this.hideTooltip();
        this.isAnimatingCamera = false;
        this.velX = 0;
        this.velY = 0;
        if (e.touches.length === 1) {
          this.isDragging = true;
          this.dragMoved = false;
          touchStartX = e.touches[0].clientX;
          touchStartY = e.touches[0].clientY;
          this.lastMouseX = touchStartX;
          this.lastMouseY = touchStartY;
        } else if (e.touches.length === 2) {
          this.isDragging = false;
          this.dragMoved = true;
          lastTouchDist = Math.hypot(
            e.touches[0].clientX - e.touches[1].clientX,
            e.touches[0].clientY - e.touches[1].clientY
          );
        }
      },
      { passive: true }
    );

    this.canvas.addEventListener(
      'touchmove',
      (e) => {
        if (e.touches.length === 1 && this.isDragging) {
          e.preventDefault();
          const curX = e.touches[0].clientX;
          const curY = e.touches[0].clientY;
          const dx = curX - this.lastMouseX;
          const dy = curY - this.lastMouseY;
          if (Math.hypot(curX - touchStartX, curY - touchStartY) > 8) {
            this.dragMoved = true;
          }
          this.panX += dx;
          this.panY += dy;
          this.lastMouseX = curX;
          this.lastMouseY = curY;
          this.clampCameraToHurlingham();
          this.syncCenterFromCamera(false);
        } else if (e.touches.length === 2 && lastTouchDist) {
          e.preventDefault();
          const dist = Math.hypot(
            e.touches[0].clientX - e.touches[1].clientX,
            e.touches[0].clientY - e.touches[1].clientY
          );
          const ratio = dist / lastTouchDist;
          lastTouchDist = dist;
          const rect = this.canvas.getBoundingClientRect();
          const cx = (e.touches[0].clientX + e.touches[1].clientX) / 2 - rect.left;
          const cy = (e.touches[0].clientY + e.touches[1].clientY) / 2 - rect.top;
          const before = this.screenToMap(cx, cy);
          this.zoom = Math.max(0.42, Math.min(this.zoom * ratio, 9));
          this.panX = cx - before.x * this.zoom;
          this.panY = cy - before.y * this.zoom;
          this.clampCameraToHurlingham();
          this.syncCenterFromCamera(false);
        }
      },
      { passive: false }
    );

    this.canvas.addEventListener('touchend', () => {
      this.isDragging = false;
      lastTouchDist = null;
    });
  }

  syncSubtypeButtons() {
    let activeLabel = 'Todo';
    document.querySelectorAll('[data-hx-subtype]').forEach((btn) => {
      const active = btn.getAttribute('data-hx-subtype') === this.activeSubtype;
      if (active) activeLabel = btn.textContent.trim();
      btn.classList.toggle('bg-slate-900', active);
      btn.classList.toggle('dark:bg-emerald-500', active);
      btn.classList.toggle('text-white', active);
      btn.classList.toggle('dark:text-slate-950', active);
      btn.classList.toggle('bg-slate-100', !active);
      btn.classList.toggle('dark:bg-slate-800', !active);
      btn.classList.toggle('text-slate-600', !active);
      btn.classList.toggle('dark:text-slate-300', !active);
    });
    const badge = document.getElementById('hx-active-filter-badge');
    if (badge) badge.textContent = activeLabel;
  }

  computeScreenClusters() {
    const visible = this.getFilteredItems();
    const selId = this.selectedItem ? this.selectedItem.id : '';
    const hovId = this.hoveredSidebarItemId || '';
    const cacheKey = `${this.zoom.toFixed(3)}|${this.panX.toFixed(1)}|${this.panY.toFixed(1)}|${this.viewW}x${this.viewH}|${this._filteredCacheKey || ''}|${selId}|${hovId}`;
    if (this._clusterCacheKey === cacheKey && this._clusterCache) {
      return this._clusterCache;
    }

    const priority = (it) => {
      if (this.selectedItem && this.selectedItem.id === it.id) return 200;
      if (this.hoveredSidebarItemId === it.id) return 180;
      if (it.priority) return it.priority;
      if (it.layer === 'landmarks') return 30;
      if (it.layer === 'businesses') return 20;
      return 10;
    };

    // En zoom alto (nivel Cuadra >= 3.4 hasta máximo zoom): SIN agrupamiento.
    // Si dos o más elementos están muy juntos, se acomodan pegaditos para que se vean y clickeen todos.
    if (this.zoom >= 4.6) {
      const onScreen = [];
      for (let i = 0; i < visible.length; i++) {
        const it = visible[i];
        const sp = this.mapToScreen(it.x, it.y);
        if (sp.x < -70 || sp.x > this.viewW + 70 || sp.y < -70 || sp.y > this.viewH + 70) continue;
        onScreen.push({ it, rawSx: sp.x, rawSy: sp.y });
      }

      // Agrupar solo para micro-separar ítems que se superpondrían en pantalla
      const overlapRadius = 28;
      const overlapSq = overlapRadius * overlapRadius;
      const buckets = [];
      for (let i = 0; i < onScreen.length; i++) {
        const entry = onScreen[i];
        let assigned = null;
        for (let b = 0; b < buckets.length; b++) {
          const bk = buckets[b];
          const dx = entry.rawSx - bk.cx;
          const dy = entry.rawSy - bk.cy;
          if (dx * dx + dy * dy <= overlapSq) {
            assigned = bk;
            break;
          }
        }
        if (assigned) {
          assigned.entries.push(entry);
          const n = assigned.entries.length;
          assigned.cx += (entry.rawSx - assigned.cx) / n;
          assigned.cy += (entry.rawSy - assigned.cy) / n;
        } else {
          buckets.push({ cx: entry.rawSx, cy: entry.rawSy, entries: [entry] });
        }
      }

      const singles = [];
      for (let b = 0; b < buckets.length; b++) {
        const bk = buckets[b];
        const k = bk.entries.length;
        if (k === 1) {
          const e = bk.entries[0];
          singles.push({
            lead: e.it,
            items: [e.it],
            sx: e.rawSx,
            sy: e.rawSy,
            anchorSx: e.rawSx,
            anchorSy: e.rawSy,
            isOffset: false,
            mx: e.it.x,
            my: e.it.y,
            id: e.it.id,
            isCluster: false,
            allMessages: e.it.layer === 'messages',
            allBusinesses: e.it.layer === 'businesses',
            dominantColor: e.it.color,
            maxSpreadMeters: 0,
          });
        } else {
          // Orden estable por id para que no salten al pasar el mouse o seleccionar
          const ordered = [...bk.entries].sort((a, c) => String(a.it.id).localeCompare(String(c.it.id)));
          const ringR = k === 2 ? 18 : Math.max(22, Math.round((k * 32) / (2 * Math.PI)));
          for (let j = 0; j < k; j++) {
            const e = ordered[j];
            let sx;
            let sy;
            if (k === 2) {
              sx = bk.cx + (j === 0 ? -ringR : ringR);
              sy = bk.cy;
            } else {
              const angle = -Math.PI / 2 + (j * Math.PI * 2) / k;
              sx = bk.cx + Math.cos(angle) * ringR;
              sy = bk.cy + Math.sin(angle) * ringR;
            }
            singles.push({
              lead: e.it,
              items: [e.it],
              sx,
              sy,
              anchorSx: e.rawSx,
              anchorSy: e.rawSy,
              isOffset: true,
              mx: e.it.x,
              my: e.it.y,
              id: e.it.id,
              isCluster: false,
              allMessages: e.it.layer === 'messages',
              allBusinesses: e.it.layer === 'businesses',
              dominantColor: e.it.color,
              maxSpreadMeters: 0,
            });
          }
        }
      }

      // Dibujar al final (siempre encima) el ítem seleccionado o resaltado desde el panel
      singles.sort((a, b) => priority(a.lead) - priority(b.lead));
      this._clusterCacheKey = cacheKey;
      this._clusterCache = singles;
      return singles;
    }

    // Spatial Grid Hashing O(N) — reemplaza el doble bucle O(N²) para mantener 60 FPS con 2.000+ puntos
    const cellSize = this.zoom < 0.95 ? 76 : this.zoom < 1.9 ? 62 : this.zoom < 3.2 ? 50 : 40;
    const grid = new Map();

    for (let i = 0; i < visible.length; i++) {
      const it = visible[i];
      const sp = this.mapToScreen(it.x, it.y);
      if (sp.x < -50 || sp.x > this.viewW + 50 || sp.y < -50 || sp.y > this.viewH + 50) continue;

      const gx = Math.floor(sp.x / cellSize);
      const gy = Math.floor(sp.y / cellSize);
      const gKey = `${gx}:${gy}`;
      let cl = grid.get(gKey);
      if (!cl) {
        cl = {
          lead: it,
          leadPriority: priority(it),
          items: [it],
          sx: sp.x,
          sy: sp.y,
          anchorSx: sp.x,
          anchorSy: sp.y,
          isOffset: false,
          mx: it.x,
          my: it.y,
        };
        grid.set(gKey, cl);
      } else {
        cl.items.push(it);
        const n = cl.items.length;
        cl.sx += (sp.x - cl.sx) / n;
        cl.sy += (sp.y - cl.sy) / n;
        cl.mx += (it.x - cl.mx) / n;
        cl.my += (it.y - cl.my) / n;
        const p = priority(it);
        if (p > cl.leadPriority) {
          cl.lead = it;
          cl.leadPriority = p;
        }
      }
    }
    const clusters = Array.from(grid.values());

    // Finalizar metadatos de cada cluster y dejar el seleccionado/resaltado al final (siempre arriba)
    const finalized = clusters.map((cl) => {
      const isCluster = cl.items.length > 1;
      let maxSpreadMeters = 0;
      if (isCluster) {
        const ref = cl.items[0];
        for (let i = 1; i < cl.items.length; i++) {
          const d = haversineMeters(ref.lat, ref.lng, cl.items[i].lat, cl.items[i].lng);
          if (d > maxSpreadMeters) maxSpreadMeters = d;
        }
      }
      const allMessages = cl.items.every((it) => it.layer === 'messages');
      const allBusinesses = cl.items.every((it) => it.layer === 'businesses');
      const hasLandmarks = cl.items.some((it) => it.layer === 'landmarks');
      const dominantColor = allMessages
        ? '#38bdf8'
        : allBusinesses
        ? '#10b981'
        : hasLandmarks
        ? '#f59e0b'
        : '#10b981';

      return {
        ...cl,
        id: isCluster ? `cluster-${cl.lead.id}-${cl.items.length}` : cl.lead.id,
        isCluster,
        allMessages,
        allBusinesses,
        dominantColor,
        maxSpreadMeters,
      };
    });

    finalized.sort((a, b) => {
      const aSel = this.selectedItem && a.items.some((i) => i.id === this.selectedItem.id) ? 2 : 0;
      const bSel = this.selectedItem && b.items.some((i) => i.id === this.selectedItem.id) ? 2 : 0;
      const aHov = this.hoveredSidebarItemId && a.items.some((i) => i.id === this.hoveredSidebarItemId) ? 1 : 0;
      const bHov = this.hoveredSidebarItemId && b.items.some((i) => i.id === this.hoveredSidebarItemId) ? 1 : 0;
      return aSel + aHov - (bSel + bHov);
    });
    this._clusterCacheKey = cacheKey;
    this._clusterCache = finalized;
    return finalized;
  }

  hitTest(sx, sy) {
    const clusters = this.renderedClusters || [];
    const touchBonus = this.isMobileViewport() ? 6 : 0;
    let best = null;
    let bestDistSq = Infinity;
    for (let i = clusters.length - 1; i >= 0; i--) {
      const cl = clusters[i];
      const isSelected = Boolean(this.selectedItem && cl.items.some((it) => it.id === this.selectedItem.id));
      const hitR = (isSelected ? 26 : cl.isCluster ? 18 : 16) + touchBonus;
      const dx = sx - cl.sx;
      const dy = sy - (cl.isCluster ? cl.sy : cl.sy - 6);
      const distSq = dx * dx + dy * dy;
      if (distSq <= hitR * hitR) {
        if (isSelected) return cl;
        if (distSq < bestDistSq) {
          bestDistSq = distSq;
          best = cl;
        }
      }
    }
    return best;
  }

  showTooltip(cluster, sx, sy) {
    const tip = document.getElementById('pm-tooltip');
    if (!tip) return;
    if (this.lastInputWasTouch || (window.matchMedia && window.matchMedia('(hover: none)').matches)) {
      tip.classList.add('hidden');
      return;
    }
    if (this.selectedItem && cluster.items && cluster.items.some((it) => it.id === this.selectedItem.id)) {
      tip.classList.add('hidden');
      return;
    }
    if (cluster.isCluster) {
      const names = cluster.items.slice(0, 2).map((it) => it.name).join(', ');
      const extra = cluster.items.length > 2 ? ` +${cluster.items.length - 2}` : '';
      tip.textContent = `${cluster.items.length} en esta zona: ${names}${extra}`;
    } else {
      const item = cluster.lead;
      tip.textContent = `${item.name} · #${item.geohash.slice(0, 6)}`;
    }
    tip.style.left = `${Math.min(sx + 14, this.viewW - 240)}px`;
    tip.style.top = `${Math.max(sy - 34, 60)}px`;
    tip.classList.remove('hidden');
  }

  hideTooltip() {
    const tip = document.getElementById('pm-tooltip');
    if (tip) tip.classList.add('hidden');
  }

  showDetailCard(item) {
    const card = document.getElementById('pm-detail-card');
    if (!card) return;
    document.getElementById('pm-detail-title').textContent = item.name;
    document.getElementById('pm-detail-sub').textContent =
      (item.onDutyToday ? '🟢 DE TURNO HOY · ' : '') + `${item.subtitle || ''} · #${item.geohash.slice(0, 7)}`;

    const addrEl = document.getElementById('pm-detail-address');
    if (addrEl) {
      if (item.address) {
        addrEl.textContent = `📍 ${item.address}`;
        addrEl.classList.remove('hidden');
      } else {
        addrEl.textContent = '';
        addrEl.classList.add('hidden');
      }
    }

    document.getElementById('pm-detail-desc').textContent = item.description || '';
    document.getElementById('pm-detail-desc').classList.remove('hidden');

    const clusterListEl = document.getElementById('pm-cluster-list');
    if (clusterListEl) {
      clusterListEl.innerHTML = '';
      clusterListEl.classList.add('hidden');
    }

    const metaBox = document.getElementById('pm-detail-meta');
    const parts = [];
    if (!addrEl && item.address) parts.push(`📍 ${item.address}`);
    if (item.phone) parts.push(`📞 ${item.phone}`);
    if (item.hours) parts.push(`🕒 ${item.hours}`);
    if (item.year) parts.push(`🏛️ Fundado en ${item.year}`);
    if (item.verificationLabel) {
      parts.push(`✓ ${item.verificationLabel}${item.verifiedAt ? ` (${item.verifiedAt})` : ''}`);
    }
    metaBox.textContent = parts.join('  ·  ');
    metaBox.classList.toggle('hidden', parts.length === 0);

    const actions = document.getElementById('pm-detail-actions');
    actions.innerHTML = '';
    if (item.whatsappUrl) {
      const a = document.createElement('a');
      a.href = item.whatsappUrl;
      a.target = '_blank';
      a.rel = 'noopener';
      a.className = 'inline-flex items-center gap-1.5 px-3 py-2 sm:py-1.5 bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold rounded-xl sm:rounded-lg transition';
      a.textContent = '💬 WhatsApp';
      actions.appendChild(a);
    }
    if (item.instagram) {
      const a = document.createElement('a');
      a.href = item.instagramUrl || `https://www.instagram.com/${encodeURIComponent(item.instagram)}/`;
      a.target = '_blank';
      a.rel = 'noopener nofollow';
      a.className = 'inline-flex items-center gap-1.5 px-3 py-2 sm:py-1.5 bg-pink-600 hover:bg-pink-700 text-white text-xs font-semibold rounded-xl sm:rounded-lg transition';
      a.title = `@${item.instagram}`;
      a.textContent = '📸 Instagram';
      actions.appendChild(a);
    }
    if (item.subsiteUrl || item.websiteUrl) {
      const a = document.createElement('a');
      a.href = item.subsiteUrl || item.websiteUrl;
      a.target = '_blank';
      a.rel = 'noopener nofollow';
      a.className = item.hasOfficialSubsite
        ? 'inline-flex items-center gap-1.5 px-3 py-2 sm:py-1.5 bg-amber-500 hover:bg-amber-600 text-slate-950 text-xs font-bold rounded-xl sm:rounded-lg transition'
        : 'inline-flex items-center gap-1.5 px-3 py-2 sm:py-1.5 bg-slate-800 hover:bg-slate-700 text-white text-xs font-semibold rounded-xl sm:rounded-lg transition';
      a.textContent = item.hasOfficialSubsite ? '✨ Sitio Web' : '🌐 Sitio Web';
      actions.appendChild(a);
    }
    if (item.detailUrl) {
      const a = document.createElement('a');
      a.href = item.detailUrl;
      a.className = 'inline-flex items-center gap-1.5 px-3 py-2 sm:py-1.5 bg-slate-100 dark:bg-slate-800 hover:bg-slate-200 dark:hover:bg-slate-700 text-slate-800 dark:text-slate-100 text-xs font-semibold rounded-xl sm:rounded-lg transition';
      a.textContent = 'Ver ficha →';
      actions.appendChild(a);
    }
    if (item.phone) {
      const firstPhone = String(item.phone).split(/[/,;]/)[0].trim();
      const digits = firstPhone.replace(/\D/g, '');
      if (digits) {
        const telHref =
          digits.length === 8
            ? `tel:+5411${digits}`
            : digits.length === 11 && digits.startsWith('011')
            ? `tel:+54${digits.slice(1)}`
            : digits.length === 10 && digits.startsWith('11')
            ? `tel:+549${digits}`
            : `tel:${digits}`;
        const call = document.createElement('a');
        call.href = telHref;
        if (item.phonePingUrl) call.setAttribute('data-hx-click-ping', item.phonePingUrl);
        call.className = 'inline-flex items-center gap-1.5 px-3 py-2 sm:py-1.5 bg-slate-100 dark:bg-slate-800 hover:bg-emerald-50 dark:hover:bg-emerald-950/50 text-slate-700 dark:text-slate-200 hover:text-emerald-700 dark:hover:text-emerald-300 text-xs font-semibold rounded-xl sm:rounded-lg transition';
        call.textContent = `📞 ${firstPhone}`;
        actions.appendChild(call);
      }
    }
    const report = document.createElement('a');
    report.href = `/sumar/?tipo=correccion&titulo=${encodeURIComponent(item.name || '')}&direccion=${encodeURIComponent(item.address || '')}`;
    report.className = 'inline-flex items-center gap-1 px-2.5 py-2 sm:py-1.5 text-slate-500 dark:text-slate-400 hover:text-rose-600 dark:hover:text-rose-400 text-[11px] font-semibold transition ml-auto';
    report.textContent = '🛠️ Reportar error';
    actions.appendChild(report);

    // Actualizar URL con enlace compartible directo a este punto
    if (item.rawId && window.history && window.history.replaceState) {
      const paramKey = item.layer === 'landmarks' ? 'landmark' : item.layer === 'businesses' ? 'business' : null;
      if (paramKey) {
        const nextUrl = `${window.location.pathname}?${paramKey}=${encodeURIComponent(item.rawId)}`;
        window.history.replaceState(null, '', nextUrl);
      }
    }

    this.hideTooltip();
    this.closeMobileDrawer();
    card.classList.remove('hidden');
    const vp = document.getElementById('hurlingham-poster-container');
    if (vp) vp.classList.add('has-detail-open');
  }

  showClusterCard(cluster) {
    const card = document.getElementById('pm-detail-card');
    const listEl = document.getElementById('pm-cluster-list');
    if (!card || !listEl) return;

    document.getElementById('pm-detail-title').textContent = `${cluster.items.length} elementos en esta zona`;
    document.getElementById('pm-detail-sub').textContent = `Elegí uno para ver su detalle completo`;
    const addrEl = document.getElementById('pm-detail-address');
    if (addrEl) addrEl.classList.add('hidden');
    document.getElementById('pm-detail-desc').classList.add('hidden');
    document.getElementById('pm-detail-meta').classList.add('hidden');
    document.getElementById('pm-detail-actions').innerHTML = '';

    listEl.innerHTML = '';
    cluster.items.forEach((it) => {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className =
        'w-full text-left px-2.5 py-2 rounded-xl bg-slate-100/80 dark:bg-slate-800/80 hover:bg-emerald-50 dark:hover:bg-emerald-950/60 border border-transparent hover:border-emerald-400 transition flex flex-col gap-0.5';
      const detailLine =
        it.layer === 'messages'
          ? `“${it.description}”`
          : it.address
          ? `📍 ${it.address}`
          : it.subtitle || '';
      btn.innerHTML = `
        <span class="text-xs font-bold text-slate-900 dark:text-white truncate">${this.getItemEmoji(it)} ${this.escapeHtml(it.name)}</span>
        <span class="text-[10.5px] text-slate-600 dark:text-slate-300 leading-snug">${this.escapeHtml(detailLine)}</span>
      `;
      btn.addEventListener('click', () => {
        this.selectedItem = it;
        this.showDetailCard(it);
        this.flyToLatLng(it.lat, it.lng, 8);
        this.renderSidebar();
        if (this.leafletMap) this.syncLeafletMarkers();
      });
      listEl.appendChild(btn);
    });
    listEl.classList.remove('hidden');
    this.hideTooltip();
    this.closeMobileDrawer();
    card.classList.remove('hidden');
    const vp = document.getElementById('hurlingham-poster-container');
    if (vp) vp.classList.add('has-detail-open');
  }

  hideDetailCard() {
    const card = document.getElementById('pm-detail-card');
    if (card) card.classList.add('hidden');
    const vp = document.getElementById('hurlingham-poster-container');
    if (vp) vp.classList.remove('has-detail-open');
  }

  openMessageModal() {
    const modal = document.getElementById('pm-msg-modal');
    const errEl = document.getElementById('pm-msg-error');
    const targetEl = document.getElementById('hx-msg-target-cell');
    if (errEl) errEl.classList.add('hidden');
    if (targetEl) {
      const loc = inferLocalityName(this.centerGeo.lat, this.centerGeo.lng);
      targetEl.textContent = `#${this.activeGeohash} · ${loc} (${this.centerGeo.lat.toFixed(4)}, ${this.centerGeo.lng.toFixed(4)})`;
    }
    if (modal) modal.classList.remove('hidden');
  }

  getCsrfToken() {
    const m = document.cookie.match(/csrftoken=([^;]+)/);
    return m ? m[1] : '';
  }

  async handleMessageSubmit(e) {
    e.preventDefault();
    const author = document.getElementById('pm-msg-author').value.trim();
    const category = document.getElementById('pm-msg-category').value;
    const message = document.getElementById('pm-msg-text').value.trim();
    const errEl = document.getElementById('pm-msg-error');

    try {
      const resp = await fetch('/mapa/api/message/', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-CSRFToken': this.getCsrfToken(),
        },
        body: JSON.stringify({
          author_name: author,
          category,
          message,
          latitude: this.centerGeo.lat,
          longitude: this.centerGeo.lng,
        }),
      });
      const data = await resp.json();
      if (!resp.ok || data.status !== 'success') {
        errEl.textContent = data.message || 'No se pudo guardar el mensaje.';
        errEl.classList.remove('hidden');
        return;
      }

      document.getElementById('pm-msg-form').reset();
      document.getElementById('pm-msg-modal').classList.add('hidden');
      await this.loadMapData();
    } catch {
      errEl.textContent = 'Error de conexión al enviar el mensaje.';
      errEl.classList.remove('hidden');
    }
  }

  /* ==========================================================================
     9. Renderizado Canvas (Pixel Art + Geohash Grid + Beacons + Crosshair)
     ========================================================================== */
  drawHaloedText(ctx, text, x, y, color, haloColor, haloWidth = 3) {
    ctx.save();
    ctx.lineJoin = 'round';
    ctx.lineWidth = haloWidth;
    ctx.strokeStyle = haloColor;
    ctx.strokeText(text, x, y);
    ctx.fillStyle = color;
    ctx.fillText(text, x, y);
    ctx.restore();
  }

  drawLocalityBoundaryOverlay(ctx) {
    if (!this.activeLocalitySlug || !LOCALITY_POLYGONS || !this.meta) return;
    const info = LOCALITY_POLYGONS[this.activeLocalitySlug];
    if (!info || !Array.isArray(info.rings) || info.rings.length === 0) return;

    const color = this.getLocalityAccent(this.activeLocalitySlug);
    const isDark = this.isDarkCanvas();

    ctx.save();

    // 1. Sombreado sutil por fuera de la localidad para destacarla con claridad
    ctx.beginPath();
    ctx.rect(0, 0, this.viewW, this.viewH);
    info.rings.forEach((ring) => {
      ring.forEach(([lat, lng], idx) => {
        const px = this.latLngToPixel(lat, lng);
        const sp = this.mapToScreen(px.x, px.y);
        if (idx === 0) ctx.moveTo(sp.x, sp.y);
        else ctx.lineTo(sp.x, sp.y);
      });
      ctx.closePath();
    });
    ctx.fillStyle = isDark ? 'rgba(2, 6, 23, 0.42)' : 'rgba(15, 23, 42, 0.22)';
    ctx.fill('evenodd');

    // 2. Relleno translúcido + borde brillante del polígono oficial de la localidad
    info.rings.forEach((ring) => {
      ctx.beginPath();
      ring.forEach(([lat, lng], idx) => {
        const px = this.latLngToPixel(lat, lng);
        const sp = this.mapToScreen(px.x, px.y);
        if (idx === 0) ctx.moveTo(sp.x, sp.y);
        else ctx.lineTo(sp.x, sp.y);
      });
      ctx.closePath();

      ctx.save();
      ctx.globalAlpha = isDark ? 0.14 : 0.11;
      ctx.fillStyle = color;
      ctx.fill();
      ctx.restore();

      // Halo suave
      ctx.save();
      ctx.globalAlpha = 0.34;
      ctx.strokeStyle = color;
      ctx.lineWidth = 7;
      ctx.lineJoin = 'round';
      ctx.stroke();
      ctx.restore();

      // Perímetro nítido
      ctx.save();
      ctx.strokeStyle = color;
      ctx.lineWidth = 2.6;
      ctx.lineJoin = 'round';
      ctx.setLineDash([8, 4]);
      ctx.stroke();
      ctx.restore();
    });

    ctx.restore();
  }

  drawGeohashOverlay(ctx) {
    if (!this.showGeohashGrid || !this.meta) return;
    const isMatrix = this.visualStyle === 'matrix_radar';
    const isDark = this.isDarkCanvas();

    const accent = isMatrix ? '#22c55e' : isDark ? '#38bdf8' : '#059669';
    const gridStroke = isMatrix
      ? 'rgba(34, 197, 94, 0.35)'
      : isDark
      ? 'rgba(148, 163, 184, 0.30)'
      : 'rgba(15, 23, 42, 0.22)';
    const selFill = isMatrix
      ? 'rgba(34, 197, 94, 0.14)'
      : isDark
      ? 'rgba(56, 189, 248, 0.14)'
      : 'rgba(5, 150, 105, 0.12)';
    const halo = isMatrix ? '#020503' : isDark ? '#0f172a' : '#f8fafc';

    // Solo cuadrantes que tocan el límite oficial de Hurlingham (nunca celdas externas como #69y77)
    let cells = [];
    if (this.activePrecision === 5 && this.meta.validGeohashes && this.meta.validGeohashes['5']) {
      cells = this.meta.validGeohashes['5'];
    } else if (this.activePrecision === 6 && this.meta.validGeohashes && this.meta.validGeohashes['6']) {
      cells = this.meta.validGeohashes['6'];
    } else {
      cells = getGeohashNeighborhood(this.activeGeohash).filter((gh) =>
        this.geohashTouchesHurlingham(gh)
      );
    }

    ctx.save();
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';

    // Celdas vecinas válidas dentro/tocando Hurlingham
    cells.forEach((gh) => {
      if (gh === this.activeGeohash) return;
      const b = decodeGeohashBounds(gh);
      const tl = this.latLngToPixel(b.maxLat, b.minLon);
      const br = this.latLngToPixel(b.minLat, b.maxLon);
      const sTL = this.mapToScreen(tl.x, tl.y);
      const sBR = this.mapToScreen(br.x, br.y);
      const w = sBR.x - sTL.x;
      const h = sBR.y - sTL.y;

      // Culling rápido de viewport
      if (sBR.x < 0 || sTL.x > this.viewW || sBR.y < 0 || sTL.y > this.viewH) return;

      ctx.strokeStyle = gridStroke;
      ctx.lineWidth = 1;
      ctx.strokeRect(sTL.x, sTL.y, w, h);

      if (w > 56 && h > 28) {
        ctx.font = '500 10px ui-monospace, SFMono-Regular, Menlo, monospace';
        this.drawHaloedText(
          ctx,
          `#${gh}`,
          sTL.x + w / 2,
          sTL.y + h / 2,
          isDark ? 'rgba(203, 213, 225, 0.65)' : 'rgba(30, 41, 59, 0.65)',
          halo,
          2.6
        );
      }
    });

    // Celda seleccionada (solo si toca Hurlingham)
    if (this.geohashTouchesHurlingham(this.activeGeohash)) {
      const sb = decodeGeohashBounds(this.activeGeohash);
      const sTLp = this.latLngToPixel(sb.maxLat, sb.minLon);
      const sBRp = this.latLngToPixel(sb.minLat, sb.maxLon);
      const sTL = this.mapToScreen(sTLp.x, sTLp.y);
      const sBR = this.mapToScreen(sBRp.x, sBRp.y);
      const sw = sBR.x - sTL.x;
      const sh = sBR.y - sTL.y;

      ctx.fillStyle = selFill;
      ctx.fillRect(sTL.x, sTL.y, sw, sh);

      ctx.save();
      ctx.globalAlpha = 0.34;
      ctx.strokeStyle = accent;
      ctx.lineWidth = 4.5;
      ctx.strokeRect(sTL.x, sTL.y, sw, sh);
      ctx.restore();

      ctx.strokeStyle = accent;
      ctx.lineWidth = 2;
      ctx.strokeRect(sTL.x, sTL.y, sw, sh);

      if (sw > 44) {
        ctx.font = '700 11.5px ui-monospace, SFMono-Regular, Menlo, monospace';
        this.drawHaloedText(ctx, `#${this.activeGeohash}`, sTL.x + sw / 2, sTL.y + sh / 2 + 20, accent, halo, 3.5);
      }
    }

    ctx.restore();
  }

  samplePolyline(pts, t) {
    if (!pts || pts.length < 2) return null;
    let totalLen = 0;
    const segLens = [];
    for (let i = 0; i < pts.length - 1; i++) {
      const len = Math.hypot(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]);
      segLens.push(len);
      totalLen += len;
    }
    if (totalLen <= 0) return null;
    let dist = Math.max(0, Math.min(1, t)) * totalLen;
    for (let i = 0; i < segLens.length; i++) {
      if (dist <= segLens[i] || i === segLens.length - 1) {
        const f = segLens[i] > 0 ? dist / segLens[i] : 0;
        return {
          x: pts[i][0] + (pts[i + 1][0] - pts[i][0]) * f,
          y: pts[i][1] + (pts[i + 1][1] - pts[i][1]) * f,
          angle: Math.atan2(pts[i + 1][1] - pts[i][1], pts[i + 1][0] - pts[i][0]),
        };
      }
      dist -= segLens[i];
    }
    return null;
  }

  drawAnimatedTrains(ctx, dt) {
    if (!this.meta || !this.meta.railTracks) return;
    const isDark = this.isDarkCanvas();

    this.trains.forEach((tr) => {
      const track = this.meta.railTracks[tr.key];
      if (!track || track.length < 2) return;

      if (this.animateWorld) {
        if (tr.pause > 0) {
          tr.pause = Math.max(0, tr.pause - dt);
        } else {
          const prevProg = tr.progress;
          tr.progress += tr.speed * tr.dir * dt;

          // Breve parada en estaciones reales (W. C. Morris, Hurlingham, Rubén Darío)
          (tr.stops || []).forEach((stopT, sIdx) => {
            const crossed =
              (tr.dir > 0 && prevProg < stopT && tr.progress >= stopT) ||
              (tr.dir < 0 && prevProg > stopT && tr.progress <= stopT);
            if (crossed && tr.lastStop !== sIdx) {
              tr.progress = stopT;
              tr.pause = 1.35;
              tr.lastStop = sIdx;
            }
          });

          if (tr.progress >= 0.98) {
            tr.progress = 0.98;
            tr.dir = -1;
            tr.lastStop = -1;
          } else if (tr.progress <= 0.02) {
            tr.progress = 0.02;
            tr.dir = 1;
            tr.lastStop = -1;
          }
        }
      }

      // Locomotora + 3 vagones articulados pixel art
      const offsets = [0, -0.017 * tr.dir, -0.034 * tr.dir, -0.051 * tr.dir];
      const carLen = Math.max(7, Math.round(9.5 * this.zoom));
      const carW = Math.max(3.5, Math.round(4.6 * this.zoom));

      offsets.forEach((off, idx) => {
        const sample = this.samplePolyline(track, tr.progress + off);
        if (!sample) return;
        const sp = this.mapToScreen(sample.x, sample.y);
        if (sp.x < -30 || sp.x > this.viewW + 30 || sp.y < -30 || sp.y > this.viewH + 30) return;

        ctx.save();
        ctx.translate(Math.round(sp.x), Math.round(sp.y));
        ctx.rotate(sample.angle);

        // Sombra proyectada
        ctx.fillStyle = 'rgba(0, 0, 0, 0.42)';
        ctx.fillRect(-carLen / 2 + 1, -carW / 2 + 2, carLen, carW);

        // Carrocería principal
        ctx.fillStyle = idx === 0 ? tr.colorLoco : tr.colorCar;
        ctx.fillRect(-carLen / 2, -carW / 2, carLen, carW);

        // Techo claro central pixel art
        if (carW >= 4) {
          ctx.fillStyle = tr.colorRoof;
          ctx.fillRect(-carLen / 2 + 1, -carW / 2 + 1, carLen - 2, Math.max(1, Math.floor(carW * 0.35)));
        }

        // Ventanitas iluminadas (especialmente visibles de noche o con zoom)
        if (carLen >= 9) {
          ctx.fillStyle = isDark ? '#fde047' : '#e0f2fe';
          const winCount = idx === 0 ? 1 : 2;
          for (let w = 0; w < winCount; w++) {
            const wx = -carLen / 2 + 2 + w * Math.floor(carLen / 2.4);
            ctx.fillRect(wx, 0, 2, 1.5);
          }
        }

        // Borde nítido 1px
        ctx.strokeStyle = '#0f172a';
        ctx.lineWidth = 1;
        ctx.strokeRect(-carLen / 2, -carW / 2, carLen, carW);

        // Faro delantero + haz de luz suave
        if (idx === 0) {
          const frontX = tr.dir > 0 ? carLen / 2 : -carLen / 2;
          ctx.fillStyle = isDark ? 'rgba(253, 224, 71, 0.85)' : 'rgba(254, 240, 138, 0.85)';
          ctx.fillRect(tr.dir > 0 ? frontX : frontX - 2, -1.5, 2, 3);
          if (isDark) {
            ctx.fillStyle = 'rgba(253, 224, 71, 0.22)';
            ctx.beginPath();
            ctx.moveTo(frontX, -1.5);
            ctx.lineTo(frontX + tr.dir * (carLen * 1.4), -carW * 1.1);
            ctx.lineTo(frontX + tr.dir * (carLen * 1.4), carW * 1.1);
            ctx.lineTo(frontX, 1.5);
            ctx.closePath();
            ctx.fill();
          }
        }
        ctx.restore();
      });

      // Indicador sutil de parada en estación
      if (tr.pause > 0) {
        const head = this.samplePolyline(track, tr.progress);
        if (head) {
          const sp = this.mapToScreen(head.x, head.y);
          ctx.save();
          ctx.strokeStyle = 'rgba(250, 204, 21, 0.85)';
          ctx.lineWidth = 1.5;
          ctx.beginPath();
          ctx.arc(sp.x, sp.y, 7 + (1.35 - tr.pause) * 4, 0, Math.PI * 2);
          ctx.stroke();
          ctx.restore();
        }
      }
    });
  }

  drawClouds(ctx, dt) {
    if (!this.meta || !this.animateWorld || this.visualStyle === 'matrix_radar') return;
    ctx.save();
    ctx.fillStyle = this.isDarkCanvas() ? 'rgba(148, 163, 184, 0.05)' : 'rgba(255, 255, 255, 0.26)';
    this.clouds.forEach((cl) => {
      cl.x += cl.speed * dt;
      if (cl.x > this.meta.width + 120) cl.x = -120;
      const sp = this.mapToScreen(cl.x, cl.y);
      const u = Math.max(2, Math.round(this.zoom * 3.2));
      const rx = Math.round(sp.x);
      const ry = Math.round(sp.y);
      ctx.fillRect(rx + u * 2, ry, u * 6, u * 2);
      ctx.fillRect(rx + u, ry + u * 2, u * 9, u * 2);
      ctx.fillRect(rx, ry + u * 4, u * 11, u * 2);
    });
    ctx.restore();
  }

  drawLocalityLabels(ctx) {
    if (!this.meta) return;
    const isMatrix = this.visualStyle === 'matrix_radar';
    const isDark = this.isDarkCanvas();
    const halo = isMatrix ? '#020503' : isDark ? '#0f172a' : '#f8fafc';
    const placedBoxes = [];

    const canPlace = (x, y, w, h) => {
      const box = { x1: x - w / 2 - 4, y1: y - h / 2 - 2, x2: x + w / 2 + 4, y2: y + h / 2 + 2 };
      const overlaps = placedBoxes.some(
        (b) => !(box.x2 < b.x1 || box.x1 > b.x2 || box.y2 < b.y1 || box.y1 > b.y2)
      );
      if (!overlaps) placedBoxes.push(box);
      return !overlaps;
    };

    // 1. Etiquetas de las 3 Localidades Canónicas (siempre visibles a zoom bajo/medio)
    if (this.zoom < 2.9) {
      (this.meta.localities || []).forEach((loc) => {
        const sp = this.mapToScreen(loc.px[0], loc.px[1]);
        if (sp.x < -80 || sp.x > this.viewW + 80 || sp.y < -40 || sp.y > this.viewH + 40) return;
        ctx.save();
        ctx.font = isMatrix
          ? '700 12px ui-monospace, SFMono-Regular, Menlo, monospace'
          : '700 11px "Silkscreen", ui-monospace, monospace';
        ctx.textAlign = 'center';
        ctx.textBaseline = 'middle';
        const tw = ctx.measureText(loc.name).width;
        canPlace(sp.x, sp.y - 22, tw, 16);
        this.drawHaloedText(
          ctx,
          loc.name,
          Math.round(sp.x),
          Math.round(sp.y - 22),
          isMatrix ? '#86efac' : isDark ? '#f8fafc' : '#0f172a',
          halo,
          3.8
        );
        ctx.restore();
      });
    }

    // 2. Plazas, Clubes, Ríos e INTA (visibilidad progresiva por rank)
    const maxPlaceRank = this.zoom < 0.85 ? 1 : this.zoom < 1.6 ? 2 : 3;
    (this.labelsData.places || []).forEach((pl) => {
      if (pl.rank > maxPlaceRank) return;
      const sp = this.mapToScreen(pl.px[0], pl.px[1]);
      if (sp.x < 10 || sp.x > this.viewW - 10 || sp.y < 52 || sp.y > this.viewH - 80) return;

      ctx.save();
      ctx.font = pl.rank === 1
        ? '700 10.5px system-ui, -apple-system, sans-serif'
        : '600 9.5px system-ui, -apple-system, sans-serif';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      const tw = ctx.measureText(pl.name).width;
      if (!canPlace(sp.x, sp.y, tw, 13)) {
        ctx.restore();
        return;
      }

      const color =
        pl.kind === 'water'
          ? isDark ? '#7dd3fc' : '#0369a1'
          : pl.kind === 'park'
          ? isDark ? '#86efac' : '#166534'
          : isDark ? '#fde68a' : '#78350f';

      this.drawHaloedText(ctx, pl.name, Math.round(sp.x), Math.round(sp.y), isMatrix ? '#4ade80' : color, halo, 3.0);
      ctx.restore();
    });

    // 3. Nombres Reales de Calles y Avenidas (446+ calles de OSM, alineadas al ángulo real!)
    const maxStreetRank =
      this.zoom < 0.72 ? 1 : this.zoom < 1.45 ? 2 : this.zoom < 2.15 ? 3 : 4;
    const streets = this.labelsData.streets || [];
    let streetDrawn = 0;
    const maxDrawn = this.zoom >= 2.2 ? 65 : 28;

    for (let rank = 1; rank <= maxStreetRank; rank++) {
      for (let i = 0; i < streets.length; i++) {
        if (streetDrawn >= maxDrawn) break;
        const st = streets[i];
        if (st.rank !== rank) continue;

        const sp = this.mapToScreen(st.px[0], st.px[1]);
        if (sp.x < 16 || sp.x > this.viewW - 16 || sp.y < 54 || sp.y > this.viewH - 84) continue;

        ctx.save();
        const fontSize = rank === 1 ? 10.5 : rank === 2 ? 10 : rank === 3 ? 9.5 : 9;
        const weight = rank <= 2 ? 700 : 600;
        ctx.font = `${weight} ${fontSize}px system-ui, -apple-system, sans-serif`;
        const tw = ctx.measureText(st.name).width;

        // Caja de colisión proyectada con el ángulo real de la calle
        const cosA = Math.abs(Math.cos(st.angle));
        const sinA = Math.abs(Math.sin(st.angle));
        const effW = Math.max(24, tw * cosA + fontSize * sinA);
        const effH = Math.max(14, tw * sinA + fontSize * cosA);
        if (!canPlace(sp.x, sp.y, effW * 0.85, effH * 0.85)) {
          ctx.restore();
          continue;
        }

        ctx.translate(Math.round(sp.x), Math.round(sp.y));
        ctx.rotate(st.angle);
        ctx.textAlign = 'center';
        ctx.textBaseline = 'middle';

        const textColor = isMatrix
          ? rank <= 2 ? '#86efac' : 'rgba(134, 239, 172, 0.78)'
          : rank === 1
          ? isDark ? '#fdba74' : '#9a3412'
          : rank === 2
          ? isDark ? '#fef08a' : '#1e293b'
          : isDark ? '#e2e8f0' : '#334155';

        this.drawHaloedText(ctx, st.name, 0, 0, textColor, halo, rank <= 2 ? 3.2 : 2.6);
        ctx.restore();
        streetDrawn++;
      }
    }
  }

  drawPixelPointer(ctx, cx, tipY, nowSec) {
    // Puntero RPG 16-bit dorado ▼ encima del elemento seleccionado (sin animación debajo)
    const bob = this.animateWorld ? Math.round(Math.sin(nowSec * 4.2) * 2) : 0;
    const p = 2; // tamaño de cada bloque pixel
    const tip = Math.round(tipY + bob);
    const x0 = Math.round(cx);

    // 5 filas escalonadas de abajo hacia arriba (ancho en bloques impares: 1, 3, 5, 7, 9)
    const rows = [
      { half: 0, fill: '#eab308' },
      { half: 1, fill: '#facc15' },
      { half: 2, fill: '#facc15' },
      { half: 3, fill: '#fde047' },
      { half: 4, fill: '#fef9c3' },
    ];

    ctx.save();
    // Sombra/contorno oscuro pixelado
    ctx.fillStyle = '#0f172a';
    // Tapa superior del contorno
    ctx.fillRect(x0 - 5 * p, tip - 6 * p, 10 * p, p);
    rows.forEach((row, i) => {
      const y = tip - (i + 1) * p;
      const w = (row.half * 2 + 1) * p;
      ctx.fillRect(x0 - Math.floor(w / 2) - p, y, w + 2 * p, p);
    });
    // Punta inferior del contorno
    ctx.fillRect(x0 - Math.floor(p / 2), tip, p, p);

    // Relleno dorado con brillo superior 16-bit
    rows.forEach((row, i) => {
      const y = tip - (i + 1) * p;
      const w = (row.half * 2 + 1) * p;
      ctx.fillStyle = row.fill;
      ctx.fillRect(x0 - Math.floor(w / 2), y, w, p);
    });
    ctx.restore();
  }

  drawSelectedPillLabel(ctx, text, cx, topY) {
    ctx.save();
    ctx.font = '700 12px system-ui, -apple-system, sans-serif';
    const label = text.length > 36 ? `${text.slice(0, 35)}…` : text;
    const padX = 10;
    const h = 24;
    const w = Math.ceil(ctx.measureText(label).width) + padX * 2;
    const x = Math.round(Math.max(8, Math.min(this.viewW - w - 8, cx - w / 2)));
    const y = Math.round(Math.min(this.viewH - h - 8, topY));
    const r = 12;

    ctx.beginPath();
    ctx.moveTo(x + r, y);
    ctx.lineTo(x + w - r, y);
    ctx.quadraticCurveTo(x + w, y, x + w, y + r);
    ctx.lineTo(x + w, y + h - r);
    ctx.quadraticCurveTo(x + w, y + h, x + w - r, y + h);
    ctx.lineTo(x + r, y + h);
    ctx.quadraticCurveTo(x, y + h, x, y + h - r);
    ctx.lineTo(x, y + r);
    ctx.quadraticCurveTo(x, y, x + r, y);
    ctx.closePath();

    ctx.shadowColor = 'rgba(2, 6, 23, 0.45)';
    ctx.shadowBlur = 10;
    ctx.shadowOffsetY = 2;
    ctx.fillStyle = 'rgba(15, 23, 42, 0.94)';
    ctx.fill();

    ctx.shadowBlur = 0;
    ctx.shadowOffsetY = 0;
    ctx.strokeStyle = '#facc15';
    ctx.lineWidth = 1.8;
    ctx.stroke();

    ctx.fillStyle = '#fefce8';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(label, x + w / 2, y + h / 2 + 0.5);
    ctx.restore();
  }

  drawBeaconsAndSprites(ctx, nowSec) {
    const clusters = this.computeScreenClusters();
    this.renderedClusters = clusters;

    const isMatrix = this.visualStyle === 'matrix_radar';
    const isDark = this.isDarkCanvas();
    const halo = isMatrix ? '#020503' : isDark ? '#0f172a' : '#f8fafc';

    // Tamaño adaptativo de sprites según nivel de zoom (limpio de lejos, detallado de cerca)
    const spriteSize = this.zoom < 0.95 ? 20 : this.zoom < 1.9 ? 24 : 30;

    // Detectar si el ítem seleccionado está visible en pantalla para activar foco/spotlight
    const selectedCluster = this.selectedItem
      ? clusters.find((cl) => cl.items.some((i) => i.id === this.selectedItem.id)) || null
      : null;

    const drawClusterEntry = (cl, idx, isSelectedPass) => {
      const x = Math.round(cl.sx);
      const y = Math.round(cl.sy);
      const pulse = (Math.sin(nowSec * 3.0 + idx) + 1) * 0.5;

      const containsSelected = Boolean(this.selectedItem && cl.items.some((i) => i.id === this.selectedItem.id));
      const containsSidebarHover = Boolean(
        this.hoveredSidebarItemId && cl.items.some((i) => i.id === this.hoveredSidebarItemId)
      );
      const isHover = Boolean((this.hoverCluster && this.hoverCluster.id === cl.id) || containsSidebarHover);
      const isHighlighted = containsSelected || isHover;
      const dimmed = Boolean(selectedCluster && !isSelectedPass && !isHover);

      // Si el ítem fue micro-separado ("pegadito") en zoom alto, dibujar un sutil hilo a su punto exacto
      if (cl.isOffset && typeof cl.anchorSx === 'number' && typeof cl.anchorSy === 'number') {
        ctx.save();
        ctx.globalAlpha = dimmed ? 0.25 : containsSelected ? 0.9 : 0.55;
        ctx.strokeStyle = containsSelected ? '#facc15' : isDark ? '#94a3b8' : '#475569';
        ctx.lineWidth = containsSelected ? 1.8 : 1.1;
        ctx.setLineDash([3, 2]);
        ctx.beginPath();
        ctx.moveTo(cl.anchorSx, cl.anchorSy);
        ctx.lineTo(x, y);
        ctx.stroke();
        ctx.setLineDash([]);
        ctx.fillStyle = containsSelected ? '#facc15' : isDark ? '#cbd5e1' : '#334155';
        ctx.beginPath();
        ctx.arc(cl.anchorSx, cl.anchorSy, containsSelected ? 3 : 2, 0, Math.PI * 2);
        ctx.fill();
        ctx.restore();
      }

      if (cl.isCluster) {
        // 1. CLUSTER BADGE LIMPIO (sin emojis superpuestos)
        const baseColor = isMatrix ? '#22c55e' : cl.dominantColor;
        const r = containsSelected ? 17 : isHover ? 14 : 12;

        ctx.save();
        if (dimmed) ctx.globalAlpha = 0.45;

        // Anillo pulsante (solo cuando NO está seleccionado; si está seleccionado usa puntero RPG arriba)
        if (!containsSelected) {
          ctx.save();
          ctx.globalAlpha = (dimmed ? 0.45 : 1) * (isHover ? 0.42 : 0.2 + pulse * 0.18);
          ctx.fillStyle = baseColor;
          ctx.beginPath();
          ctx.arc(x, y, r + 5 + pulse * 4, 0, Math.PI * 2);
          ctx.fill();
          ctx.restore();
        }

        // Medalla del cluster
        ctx.fillStyle = isDark ? '#0f172a' : '#ffffff';
        ctx.beginPath();
        ctx.arc(x, y, r, 0, Math.PI * 2);
        ctx.fill();

        ctx.strokeStyle = isHighlighted ? '#facc15' : baseColor;
        ctx.lineWidth = containsSelected ? 3.5 : isHover ? 3 : 2.5;
        ctx.stroke();

        // Número claro y legible dentro del cluster
        ctx.font = containsSelected
          ? '800 12px ui-monospace, SFMono-Regular, Menlo, monospace'
          : '700 10.5px ui-monospace, SFMono-Regular, Menlo, monospace';
        ctx.textAlign = 'center';
        ctx.textBaseline = 'middle';
        ctx.fillStyle = isDark ? '#f8fafc' : '#0f172a';
        ctx.fillText(cl.allMessages ? `💬${cl.items.length}` : `${cl.items.length}`, x, y + 0.5);
        ctx.restore();

        if (containsSelected && this.selectedItem) {
          this.drawPixelPointer(ctx, x, y - r - 6, nowSec);
          this.drawSelectedPillLabel(ctx, this.selectedItem.name, x, y + r + 8);
        }
        return;
      }

      // 2. ÍTEM INDIVIDUAL CON JERARQUÍA PROGRESIVA POR ZOOM + FOCO DE SELECCIÓN
      const it = cl.lead;
      const beaconColor = isMatrix ? (it.layer === 'landmarks' ? '#fbbf24' : '#22c55e') : it.color;

      ctx.save();
      if (dimmed) ctx.globalAlpha = 0.48;

      if (!containsSelected) {
        // Anillo pulsante sutil normal solo para ítems no seleccionados
        ctx.save();
        ctx.globalAlpha = (dimmed ? 0.45 : 1) * (isHover ? 0.48 : 0.18 + pulse * 0.2);
        ctx.fillStyle = beaconColor;
        ctx.beginPath();
        ctx.arc(x, y, (isHover ? 12 : 6.5) + pulse * 4, 0, Math.PI * 2);
        ctx.fill();
        ctx.restore();
      }

      // En modo Radar Matrix O en vista alejada general para ítems secundarios -> pin compacto limpio
      const compactFarView =
        !isHighlighted &&
        this.zoom < 0.95 &&
        this.activeSubtype === 'all' &&
        !this.activeLocalitySlug &&
        (it.layer === 'businesses' || it.layer === 'messages' || (it.layer === 'landmarks' && !it.isMajor));

      let pointerTipY = y - 22;

      if (isMatrix || compactFarView) {
        const dotR = containsSelected ? 10 : isHover ? 6.5 : it.layer === 'businesses' ? 5 : 4.5;
        const dotY = containsSelected ? y - 6 : y;
        ctx.save();
        if (containsSelected) {
          ctx.shadowColor = 'rgba(2, 6, 23, 0.55)';
          ctx.shadowBlur = 10;
        }
        ctx.fillStyle = beaconColor;
        ctx.beginPath();
        ctx.arc(x, dotY, dotR, 0, Math.PI * 2);
        ctx.fill();
        ctx.strokeStyle = isHighlighted ? '#facc15' : isDark ? '#020617' : '#ffffff';
        ctx.lineWidth = containsSelected ? 3.2 : 1.6;
        ctx.stroke();
        ctx.restore();
        pointerTipY = dotY - dotR - 6;
      } else {
        // Sprite Pixel Art limpio — cuando está seleccionado se agranda ~1.55x sobre un medallón fijo
        const drawSize = containsSelected
          ? Math.round(spriteSize * 1.55)
          : isHover
          ? Math.round(spriteSize * 1.18)
          : spriteSize;
        const bob = this.animateWorld && !containsSelected ? Math.round(Math.sin(nowSec * 3.1 + idx * 0.9) * 1.4) : 0;
        const sy = Math.round(y + bob);

        if (containsSelected) {
          const medR = Math.round(drawSize * 0.56);
          const medY = sy - Math.round(drawSize * 0.42);
          ctx.save();
          ctx.shadowColor = 'rgba(2, 6, 23, 0.55)';
          ctx.shadowBlur = 14;
          ctx.shadowOffsetY = 4;
          ctx.fillStyle = isDark ? '#0f172a' : '#ffffff';
          ctx.beginPath();
          ctx.arc(x, medY, medR, 0, Math.PI * 2);
          ctx.fill();
          ctx.shadowBlur = 0;
          ctx.shadowOffsetY = 0;
          ctx.strokeStyle = '#facc15';
          ctx.lineWidth = 3.5;
          ctx.stroke();
          ctx.restore();
          pointerTipY = medY - medR - 6;
        } else if (isHover) {
          ctx.save();
          ctx.strokeStyle = '#10b981';
          ctx.lineWidth = 2;
          ctx.beginPath();
          ctx.arc(x, sy - Math.round(drawSize * 0.42), Math.round(drawSize * 0.55), 0, Math.PI * 2);
          ctx.stroke();
          ctx.restore();
        }

        const sprite = this.spriteCache[it.spriteKey] || this.spriteCache.park;
        ctx.imageSmoothingEnabled = false;
        ctx.drawImage(
          sprite,
          Math.round(x - drawSize / 2),
          Math.round(sy - drawSize + (containsSelected ? 2 : 4)),
          drawSize,
          drawSize
        );
      }

      ctx.restore();

      // Puntero RPG 16-bit arriba + etiqueta píldora abajo cuando está seleccionado
      if (containsSelected) {
        this.drawPixelPointer(ctx, x, pointerTipY, nowSec);
        this.drawSelectedPillLabel(ctx, it.name, x, y + 10);
      } else if (isHover) {
        ctx.save();
        ctx.font = '700 11px system-ui, -apple-system, sans-serif';
        ctx.textAlign = 'center';
        ctx.textBaseline = 'top';
        this.drawHaloedText(ctx, it.name, x, y + 7, isDark ? '#fef08a' : '#0f172a', halo, 3.2);
        ctx.restore();
      }
    };

    // Pasada 1: todos los elementos no seleccionados
    clusters.forEach((cl, idx) => {
      if (cl === selectedCluster) return;
      drawClusterEntry(cl, idx, false);
    });

    // Pasada 2: velo suave gris/oscuro con reflector circular sobre el elemento seleccionado
    if (selectedCluster) {
      const fx = Math.round(selectedCluster.sx);
      const fy = Math.round(selectedCluster.sy - 8);
      const innerR = 46;
      const outerR = Math.max(150, Math.min(230, Math.round(Math.min(this.viewW, this.viewH) * 0.28)));
      const dimRgba = isDark || isMatrix ? 'rgba(2, 6, 23, 0.46)' : 'rgba(15, 23, 42, 0.34)';

      ctx.save();
      const grad = ctx.createRadialGradient(fx, fy, innerR, fx, fy, outerR);
      grad.addColorStop(0, 'rgba(15, 23, 42, 0)');
      grad.addColorStop(0.65, isDark || isMatrix ? 'rgba(2, 6, 23, 0.28)' : 'rgba(15, 23, 42, 0.18)');
      grad.addColorStop(1, dimRgba);
      ctx.fillStyle = grad;
      ctx.fillRect(0, 0, this.viewW, this.viewH);
      ctx.restore();

      // Pasada 3: elemento seleccionado arriba de todo, agrandado y con etiqueta píldora
      drawClusterEntry(selectedCluster, clusters.indexOf(selectedCluster), true);
    }

    // Beacon de usuario (si compartió GPS)
    if (this.userGeo) {
      const up = this.latLngToPixel(this.userGeo.lat, this.userGeo.lng);
      const sp = this.mapToScreen(up.x, up.y);
      const r = 6 + Math.sin(nowSec * 3) * 2;
      ctx.save();
      ctx.strokeStyle = '#38bdf8';
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.arc(sp.x, sp.y, r, 0, Math.PI * 2);
      ctx.stroke();
      ctx.fillStyle = '#38bdf8';
      ctx.beginPath();
      ctx.arc(sp.x, sp.y, 3, 0, Math.PI * 2);
      ctx.fill();
      ctx.restore();
    }
  }

  drawCenterCrosshair(ctx) {
    // Mira central fija idéntica a Handshake ZeroTileGlobe
    const cx = this.viewW / 2;
    const cy = this.viewH / 2;
    const color =
      this.visualStyle === 'matrix_radar'
        ? 'rgba(34, 197, 94, 0.92)'
        : this.isDarkCanvas()
        ? 'rgba(248, 250, 252, 0.88)'
        : 'rgba(15, 23, 42, 0.82)';

    ctx.save();
    ctx.strokeStyle = color;
    ctx.lineWidth = 1.5;
    const gap = 5;
    const arm = 13;

    ctx.beginPath();
    ctx.moveTo(cx - arm, cy);
    ctx.lineTo(cx - gap, cy);
    ctx.moveTo(cx + gap, cy);
    ctx.lineTo(cx + arm, cy);
    ctx.moveTo(cx, cy - arm);
    ctx.lineTo(cx, cy - gap);
    ctx.moveTo(cx, cy + gap);
    ctx.lineTo(cx, cy + arm);
    ctx.stroke();

    ctx.fillStyle = color;
    ctx.beginPath();
    ctx.arc(cx, cy, 2, 0, Math.PI * 2);
    ctx.fill();
    ctx.restore();
  }

  loop(now) {
    const dt = Math.min((now - this.lastFrameTime) / 1000, 0.1);
    this.lastFrameTime = now;

    if (!this.isLeafletMode()) {
      // Animación suave de vuelo
      if (this.isAnimatingCamera) {
        const k = Math.min(1, dt * 8.5);
        this.zoom += (this.targetZoom - this.zoom) * k;
        this.panX += (this.targetPanX - this.panX) * k;
        this.panY += (this.targetPanY - this.panY) * k;
        this.syncCenterFromCamera(false);
        if (
          Math.abs(this.targetZoom - this.zoom) < 0.005 &&
          Math.abs(this.targetPanX - this.panX) < 0.5 &&
          Math.abs(this.targetPanY - this.panY) < 0.5
        ) {
          this.zoom = this.targetZoom;
          this.panX = this.targetPanX;
          this.panY = this.targetPanY;
          this.isAnimatingCamera = false;
          this.syncCenterFromCamera(true);
        }
      } else if (!this.isDragging && (Math.abs(this.velX) > 0.15 || Math.abs(this.velY) > 0.15)) {
        // Inercia suave post-arrastre (estilo Handshake), contenida en Hurlingham
        this.panX += this.velX;
        this.panY += this.velY;
        const decay = Math.pow(0.88, dt * 60);
        this.velX *= decay;
        this.velY *= decay;
        this.clampCameraToHurlingham();
        this.syncCenterFromCamera(false);
      }

      const ctx = this.ctx;
      ctx.save();
      ctx.scale(this.dpr, this.dpr);
      ctx.imageSmoothingEnabled = false;

      const isMatrix = this.visualStyle === 'matrix_radar';
      const isDark = this.isDarkCanvas();
      ctx.fillStyle = isMatrix ? '#020503' : isDark ? '#101624' : '#d6e0ce';
      ctx.fillRect(0, 0, this.viewW, this.viewH);

      const useNightImg = isDark;
      const activeImg = useNightImg ? this.nightImg : this.dayImg;
      const isLoaded = useNightImg ? this.imagesLoaded.night : this.imagesLoaded.day;

      if (isLoaded && this.meta) {
        ctx.save();
        if (isMatrix) {
          // Filtro Matrix terminal verde sobre el mapa nocturno
          ctx.filter = 'grayscale(100%) sepia(100%) hue-rotate(85deg) saturate(260%) brightness(0.68) contrast(1.25)';
        }
        ctx.drawImage(
          activeImg,
          Math.round(this.panX),
          Math.round(this.panY),
          Math.round(this.meta.width * this.zoom),
          Math.round(this.meta.height * this.zoom)
        );
        ctx.restore();

        // Demarcación oficial de localidad seleccionada (Hurlingham / Villa Tesei / W. C. Morris)
        this.drawLocalityBoundaryOverlay(ctx);

        // Grilla Geohash interactiva (Handshake)
        this.drawGeohashOverlay(ctx);

        // Trencitos y nubes
        this.drawAnimatedTrains(ctx, dt);
        this.drawClouds(ctx, dt);

        // Etiquetas de localidades y avenidas
        this.drawLocalityLabels(ctx);

        // Beacons pulsantes + Sprites Pixel Art
        this.drawBeaconsAndSprites(ctx, now / 1000);
      }

      // Mira central fija
      this.drawCenterCrosshair(ctx);
      ctx.restore();
    }

    requestAnimationFrame((t) => this.loop(t));
  }
}

document.addEventListener('DOMContentLoaded', () => {
  if (document.getElementById('hurlingham-pixel-canvas')) {
    window.hurlinghamSpatialMap = new HurlinghamSpatialMap('hurlingham-pixel-canvas');
  }
});
