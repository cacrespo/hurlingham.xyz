/**
 * Hurlingham.xyz — Plano Turístico y Vecinal Artesanal (Estilo Póster Años 90)
 *
 * Renderiza el Partido de Hurlingham de forma 100% autónoma (SIN Google Maps ni OpenStreetMap).
 * Cuadrícula de manzanas, avenidas principales, ferrocarriles San Martín y Urquiza,
 * Río Reconquista, hitos ilustrados, rosa de los vientos, y chinchetas interactivas.
 */

// Bounding box geográfico para proyección matemática precisa
const GEO = {
  minLng: -58.6750, // Límite oeste (Morris / Buen Ayre)
  maxLng: -58.6080, // Límite este (Tesei / Combate Pavón)
  minLat: -34.6260, // Límite sur (Límite con Morón / Acceso Oeste)
  maxLat: -34.5640, // Límite norte (Río Reconquista)
  width: 2200,      // Ancho del lienzo del póster
  height: 1650,     // Alto del lienzo del póster
};

// Convierte coordenadas GPS (lat, lng) a coordenadas de píxeles (x, y) en el póster
function geoToCanvas(lat, lng) {
  const x = ((lng - GEO.minLng) / (GEO.maxLng - GEO.minLng)) * (GEO.width - 240) + 120;
  const y = ((GEO.maxLat - lat) / (GEO.maxLat - GEO.minLat)) * (GEO.height - 240) + 120;
  return { x, y };
}

// Convierte píxeles (x, y) del póster a coordenadas GPS aproximadas
function canvasToGeo(x, y) {
  const lng = ((x - 120) / (GEO.width - 240)) * (GEO.maxLng - GEO.minLng) + GEO.minLng;
  const lat = GEO.maxLat - ((y - 120) / (GEO.height - 240)) * (GEO.maxLat - GEO.minLat);
  return { lat, lng };
}

class ArtisanalPosterMap {
  constructor(containerId) {
    this.container = document.getElementById(containerId);
    if (!this.container) return;

    this.scale = 0.65;
    this.panX = 0;
    this.panY = 0;
    this.isDragging = false;
    this.startX = 0;
    this.startY = 0;
    this.pinsData = { landmarks: [], businesses: [], messages: [] };
    this.activeFilter = 'all';

    this.init();
  }

  init() {
    this.container.innerHTML = '';
    this.container.className = 'relative w-full h-[680px] overflow-hidden select-none bg-[#f4eee1] rounded-3xl border-4 border-[#8c6b48]/60 shadow-2xl';

    // Crear capa SVG principal
    this.viewport = document.createElement('div');
    this.viewport.className = 'absolute top-0 left-0 w-full h-full cursor-grab active:cursor-grabbing origin-top-left';
    this.container.appendChild(this.viewport);

    // Contenedor SVG
    this.svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    this.svg.setAttribute('viewBox', `0 0 ${GEO.width} ${GEO.height}`);
    this.svg.setAttribute('width', `${GEO.width}px`);
    this.svg.setAttribute('height', `${GEO.height}px`);
    this.svg.style.backgroundColor = '#faf6ed';
    this.viewport.appendChild(this.svg);

    // Centrar inicialmente el póster
    this.centerPoster();

    // Dibujar elementos del póster
    this.drawDefs();
    this.drawBackgroundAndWater();
    this.drawManzanasAndZones();
    this.drawAvenuesAndRailways();
    this.drawIllustratedLandmarks();
    this.drawPosterFrameAndBadges();

    // Capa para chinchetas/pins interactivos
    this.pinsGroup = document.createElementNS('http://www.w3.org/2000/svg', 'g');
    this.pinsGroup.setAttribute('id', 'interactive-pins-group');
    this.svg.appendChild(this.pinsGroup);

    // Setup interacción
    this.setupEvents();
    this.loadData();
  }

  centerPoster() {
    const rect = this.container.getBoundingClientRect();
    this.scale = rect.width / (GEO.width * 0.95);
    if (this.scale > 0.8) this.scale = 0.8;
    if (this.scale < 0.35) this.scale = 0.35;

    this.panX = (rect.width - GEO.width * this.scale) / 2;
    this.panY = (rect.height - GEO.height * this.scale) / 2;
    this.updateTransform();
  }

  updateTransform() {
    this.viewport.style.transform = `translate(${this.panX}px, ${this.panY}px) scale(${this.scale})`;
  }

  drawDefs() {
    const defs = document.createElementNS('http://www.w3.org/2000/svg', 'defs');
    defs.innerHTML = `
      <!-- Sombra para chinchetas y póster -->
      <filter id="retro-shadow" x="-20%" y="-20%" width="150%" height="150%">
        <feDropShadow dx="3" dy="4" stdDeviation="3" flood-color="#4a3b2c" flood-opacity="0.35"/>
      </filter>
      <!-- Patrón de vías ferroviarias -->
      <pattern id="rail-track" width="12" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
        <line x1="0" y1="3" x2="12" y2="3" stroke="#2b2d2f" stroke-width="2"/>
        <line x1="6" y1="0" x2="6" y2="6" stroke="#2b2d2f" stroke-width="2.5"/>
      </pattern>
      <!-- Patrón de arboledas -->
      <pattern id="park-trees" width="24" height="24" patternUnits="userSpaceOnUse">
        <circle cx="8" cy="8" r="4" fill="#608050" opacity="0.4"/>
        <circle cx="16" cy="16" r="5" fill="#4d6f3e" opacity="0.35"/>
      </pattern>
    `;
    this.svg.appendChild(defs);
  }

  drawBackgroundAndWater() {
    const g = document.createElementNS('http://www.w3.org/2000/svg', 'g');
    g.innerHTML = `
      <!-- Fondo papel pergamino -->
      <rect width="${GEO.width}" height="${GEO.height}" fill="#faf5ea"/>
      
      <!-- Límite norte: Río Reconquista con olas celestes -->
      <path d="M 50,220 Q 400,160 800,240 T 1600,180 Q 1900,150 2150,190 L 2150,50 L 50,50 Z" fill="#b8d8d8" opacity="0.7"/>
      <path d="M 50,220 Q 400,160 800,240 T 1600,180 Q 1900,150 2150,190" stroke="#6898a0" stroke-width="12" fill="none"/>
      <text x="450" y="140" font-family="'Playfair Display', serif" font-size="20" font-style="italic" fill="#446870" letter-spacing="4">~ RÍO RECONQUISTA (LÍMITE NORTE) ~</text>

      <!-- Camino del Buen Ayre bordeando el río -->
      <path d="M 60,260 Q 420,190 820,270 T 1620,210 Q 1920,180 2140,220" stroke="#788868" stroke-width="8" stroke-dasharray="14,6" fill="none"/>
      <text x="1100" y="245" font-family="Outfit, sans-serif" font-size="13" font-weight="bold" fill="#405030">AUTOPISTA CAMINO DEL BUEN AYRE</text>

      <!-- Arroyo Morón en el este -->
      <path d="M 1950,230 Q 1850,600 1920,1100 T 1880,1550" stroke="#88b0b8" stroke-width="7" fill="none" opacity="0.8"/>
      <text x="1890" y="850" font-family="'Playfair Display', serif" font-size="14" font-style="italic" fill="#507880" transform="rotate(82, 1890, 850)">~ Arroyo Morón ~</text>
    `;
    this.svg.appendChild(g);
  }

  drawManzanasAndZones() {
    const g = document.createElementNS('http://www.w3.org/2000/svg', 'g');

    // 1. ZONA WILLIAM MORRIS
    g.innerHTML += `
      <!-- Fondo y manzanas de William Morris -->
      <rect x="180" y="320" width="600" height="750" rx="20" fill="#f4ebd9" stroke="#d5c2a3" stroke-width="2"/>
      <rect x="220" y="360" width="520" height="670" fill="#ede1cb" opacity="0.6"/>
      
      <!-- Cuadrícula de manzanas William Morris -->
      <g stroke="#ffffff" stroke-width="4" fill="#e4d5bc">
        <!-- Manzanas Morris Norte -->
        <rect x="240" y="380" width="70" height="60" rx="4"/>
        <rect x="330" y="380" width="70" height="60" rx="4"/>
        <rect x="420" y="380" width="70" height="60" rx="4"/>
        <rect x="510" y="380" width="80" height="60" rx="4"/>
        <rect x="610" y="380" width="90" height="60" rx="4"/>

        <!-- Manzanas Centro Morris -->
        <rect x="240" y="460" width="70" height="70" rx="4"/>
        <rect x="330" y="460" width="70" height="70" rx="4"/>
        <rect x="420" y="460" width="70" height="70" rx="4"/>
        <rect x="510" y="460" width="80" height="70" rx="4"/>
        <rect x="610" y="460" width="90" height="70" rx="4"/>

        <!-- Manzanas Morris Sur / San Damián -->
        <rect x="240" y="550" width="70" height="80" rx="4"/>
        <rect x="330" y="550" width="70" height="80" rx="4"/>
        <rect x="420" y="550" width="70" height="80" rx="4"/>
        <rect x="510" y="550" width="80" height="80" rx="4"/>
        <rect x="610" y="550" width="90" height="80" rx="4"/>
      </g>
      <!-- Cinta Localidad: William Morris -->
      <g transform="translate(280, 310)">
        <rect x="0" y="0" width="280" height="42" rx="10" fill="#b45309" filter="url(#retro-shadow)"/>
        <text x="140" y="27" font-family="'Playfair Display', serif" font-weight="bold" font-size="20" fill="#fff9ed" text-anchor="middle" letter-spacing="2">WILLIAM MORRIS</text>
      </g>
    `;

    // 2. ZONA HURLINGHAM CENTRO & BARRIO INGLÉS
    g.innerHTML += `
      <!-- Fondo Hurlingham Centro -->
      <rect x="820" y="300" width="620" height="820" rx="20" fill="#f3ede0" stroke="#ccb999" stroke-width="2"/>
      
      <!-- Cuadrícula de manzanas Hurlingham -->
      <g stroke="#ffffff" stroke-width="4" fill="#dfcfb5">
        <rect x="850" y="370" width="80" height="65" rx="4"/>
        <rect x="950" y="370" width="80" height="65" rx="4"/>
        <rect x="1050" y="370" width="80" height="65" rx="4"/>
        <rect x="1150" y="370" width="80" height="65" rx="4"/>
        <rect x="1250" y="370" width="80" height="65" rx="4"/>

        <!-- Eje Jauretche y Plaza -->
        <rect x="850" y="460" width="80" height="75" rx="4"/>
        <rect x="950" y="460" width="80" height="75" rx="4"/>
        <!-- Plaza Ravenscroft (Área Verde) -->
        <rect x="1050" y="460" width="90" height="75" rx="8" fill="#4d7c0f" stroke="#365314" stroke-width="3"/>
        <text x="1095" y="505" font-family="Outfit, sans-serif" font-weight="bold" font-size="11" fill="#ffffff" text-anchor="middle">PLAZA</text>
        <text x="1095" y="519" font-family="Outfit, sans-serif" font-size="9" fill="#ecfccb" text-anchor="middle">RAVENSCROFT</text>
        
        <rect x="1160" y="460" width="80" height="75" rx="4"/>
        <rect x="1260" y="460" width="80" height="75" rx="4"/>
      </g>

      <!-- El gran predio verde del HURLINGHAM CLUB -->
      <g transform="translate(850, 680)">
        <rect x="0" y="0" width="340" height="320" rx="16" fill="#3b6928" stroke="#254617" stroke-width="4" filter="url(#retro-shadow)"/>
        <rect x="15" y="15" width="310" height="290" rx="10" fill="url(#park-trees)"/>
        <!-- Cancha de Polo / Golf -->
        <ellipse cx="170" cy="160" rx="120" ry="85" fill="#4a7c34" stroke="#ffffff" stroke-width="2" stroke-dasharray="6,4"/>
        <text x="170" y="145" font-family="'Playfair Display', serif" font-weight="bold" font-size="20" fill="#ffffff" text-anchor="middle" letter-spacing="2">HURLINGHAM CLUB</text>
        <text x="170" y="170" font-family="Outfit, sans-serif" font-size="12" font-weight="600" fill="#d9f99d" text-anchor="middle">CUNA DEL POLO Y GOLF • FUNDADO 1888</text>
        <text x="170" y="195" font-family="Outfit, sans-serif" font-size="11" fill="#ffffff" text-anchor="middle">🏇 Polo • ⛳ Golf • 🎾 Tenis</text>
      </g>

      <!-- Cinta Localidad: Hurlingham Centro -->
      <g transform="translate(940, 290)">
        <rect x="0" y="0" width="360" height="46" rx="10" fill="#047857" filter="url(#retro-shadow)"/>
        <text x="180" y="29" font-family="'Playfair Display', serif" font-weight="bold" font-size="22" fill="#fff9ed" text-anchor="middle" letter-spacing="2">HURLINGHAM CENTRO</text>
      </g>
    `;

    // 3. ZONA VILLA TESEI
    g.innerHTML += `
      <!-- Fondo y manzanas Villa Tesei -->
      <rect x="1100" y="980" width="900" height="580" rx="20" fill="#f4ecdf" stroke="#d5c4a8" stroke-width="2"/>
      
      <!-- Cuadrícula Tesei -->
      <g stroke="#ffffff" stroke-width="4" fill="#dfd0b7">
        <rect x="1140" y="1060" width="80" height="70" rx="4"/>
        <rect x="1240" y="1060" width="80" height="70" rx="4"/>
        <rect x="1340" y="1060" width="80" height="70" rx="4"/>
        <rect x="1440" y="1060" width="80" height="70" rx="4"/>
        <rect x="1540" y="1060" width="80" height="70" rx="4"/>
        <rect x="1640" y="1060" width="80" height="70" rx="4"/>

        <!-- Manzanas Tesei Sur -->
        <rect x="1140" y="1150" width="80" height="80" rx="4"/>
        <rect x="1240" y="1150" width="80" height="80" rx="4"/>
        <rect x="1340" y="1150" width="80" height="80" rx="4"/>
        <rect x="1440" y="1150" width="80" height="80" rx="4"/>
        <rect x="1540" y="1150" width="80" height="80" rx="4"/>
        <rect x="1640" y="1150" width="80" height="80" rx="4"/>
      </g>

      <!-- Cinta Localidad: Villa Tesei -->
      <g transform="translate(1380, 960)">
        <rect x="0" y="0" width="280" height="42" rx="10" fill="#0369a1" filter="url(#retro-shadow)"/>
        <text x="140" y="27" font-family="'Playfair Display', serif" font-weight="bold" font-size="20" fill="#fff9ed" text-anchor="middle" letter-spacing="2">VILLA TESEI</text>
      </g>
    `;

    this.svg.appendChild(g);
  }

  drawAvenuesAndRailways() {
    const g = document.createElementNS('http://www.w3.org/2000/svg', 'g');

    g.innerHTML += `
      <!-- FERROCARRIL SAN MARTÍN (Línea transversal con rayado blanco y negro) -->
      <!-- Trazado de vías desde El Palomar / Caseros hasta Morris y Bella Vista -->
      <path d="M 1750,920 L 1380,720 L 1050,560 L 680,480 L 150,420" stroke="#1e293b" stroke-width="8" fill="none"/>
      <path d="M 1750,920 L 1380,720 L 1050,560 L 680,480 L 150,420" stroke="#ffffff" stroke-width="6" stroke-dasharray="8,6" fill="none"/>
      
      <!-- Cartel identificador de tren -->
      <g transform="translate(420, 440) rotate(-10)">
        <rect x="0" y="0" width="210" height="24" rx="4" fill="#0f172a" stroke="#f8fafc" stroke-width="1.5"/>
        <text x="105" y="16" font-family="Outfit, sans-serif" font-size="11" font-weight="bold" fill="#ffffff" text-anchor="middle">🚂 F.C. GENERAL SAN MARTÍN</text>
      </g>

      <!-- FERROCARRIL URQUIZA -->
      <path d="M 1480,1400 L 1320,800 L 1180,450 L 1120,240" stroke="#1e293b" stroke-width="7" fill="none"/>
      <path d="M 1480,1400 L 1320,800 L 1180,450 L 1120,240" stroke="#ffffff" stroke-width="5" stroke-dasharray="7,5" fill="none"/>
      
      <g transform="translate(1310, 600) rotate(70)">
        <rect x="0" y="0" width="180" height="22" rx="4" fill="#0f172a" stroke="#f8fafc" stroke-width="1.5"/>
        <text x="90" y="15" font-family="Outfit, sans-serif" font-size="10" font-weight="bold" fill="#ffffff" text-anchor="middle">🚂 F.C. URQUIZA</text>
      </g>

      <!-- AVENIDAS PRINCIPALES (Rotuladas con estética retro de plano) -->
      
      <!-- 1. Av. Gobernador Vergara (Eje comercial Tesei - Hurlingham) -->
      <path d="M 1520,1580 L 1400,1050 L 1260,550 L 1150,260" stroke="#ca8a04" stroke-width="14" fill="none" opacity="0.9"/>
      <path d="M 1520,1580 L 1400,1050 L 1260,550 L 1150,260" stroke="#fef08a" stroke-width="8" fill="none"/>
      <g transform="translate(1420, 1250) rotate(78)">
        <rect x="-10" y="-12" width="230" height="24" rx="6" fill="#713f12" stroke="#ffffff" stroke-width="1.5"/>
        <text x="105" y="4" font-family="Outfit, sans-serif" font-size="11" font-weight="bold" fill="#ffffff" text-anchor="middle">AV. GOBERNADOR VERGARA</text>
      </g>

      <!-- 2. Av. Julio A. Roca (Hurlingham Centro - Estación) -->
      <path d="M 850,560 L 1250,560" stroke="#ea580c" stroke-width="12" fill="none"/>
      <path d="M 850,560 L 1250,560" stroke="#ffedd5" stroke-width="7" fill="none"/>
      <g transform="translate(860, 535)">
        <rect x="0" y="0" width="160" height="20" rx="4" fill="#9a3412" stroke="#ffffff" stroke-width="1.5"/>
        <text x="80" y="14" font-family="Outfit, sans-serif" font-size="10" font-weight="bold" fill="#ffffff" text-anchor="middle">AV. JULIO A. ROCA</text>
      </g>

      <!-- 3. Av. Arturo Jauretche (Centro comercial y gastronómico) -->
      <path d="M 980,420 L 1080,720" stroke="#ea580c" stroke-width="12" fill="none"/>
      <path d="M 980,420 L 1080,720" stroke="#ffedd5" stroke-width="7" fill="none"/>
      <g transform="translate(985, 580) rotate(70)">
        <rect x="-10" y="-10" width="160" height="20" rx="4" fill="#9a3412" stroke="#ffffff" stroke-width="1.5"/>
        <text x="70" y="4" font-family="Outfit, sans-serif" font-size="10" font-weight="bold" fill="#ffffff" text-anchor="middle">AV. ARTURO JAURETCHE</text>
      </g>

      <!-- 4. Av. General Villegas (Morris) -->
      <path d="M 220,530 L 760,530" stroke="#ea580c" stroke-width="12" fill="none"/>
      <path d="M 220,530 L 760,530" stroke="#ffedd5" stroke-width="7" fill="none"/>
      <g transform="translate(380, 505)">
        <rect x="0" y="0" width="170" height="20" rx="4" fill="#9a3412" stroke="#ffffff" stroke-width="1.5"/>
        <text x="85" y="14" font-family="Outfit, sans-serif" font-size="10" font-weight="bold" fill="#ffffff" text-anchor="middle">AV. GENERAL VILLEGAS</text>
      </g>

      <!-- 5. Av. Pedro Díaz -->
      <path d="M 720,260 L 740,650 L 1050,1150 L 1100,1550" stroke="#b45309" stroke-width="10" fill="none"/>
      <path d="M 720,260 L 740,650 L 1050,1150 L 1100,1550" stroke="#fef3c7" stroke-width="6" fill="none"/>
      <g transform="translate(730, 360) rotate(85)">
        <rect x="0" y="0" width="140" height="20" rx="4" fill="#78350f" stroke="#ffffff" stroke-width="1.5"/>
        <text x="70" y="14" font-family="Outfit, sans-serif" font-size="10" font-weight="bold" fill="#ffffff" text-anchor="middle">AV. PEDRO DÍAZ</text>
      </g>
    `;

    this.svg.appendChild(g);
  }

  drawIllustratedLandmarks() {
    const g = document.createElementNS('http://www.w3.org/2000/svg', 'g');

    // 1. ESTACIÓN HURLINGHAM (San Martín)
    g.innerHTML += `
      <g transform="translate(1020, 520)" class="cursor-pointer group">
        <!-- Caseta / Edificio inglés de ladrillo -->
        <rect x="0" y="0" width="70" height="40" rx="4" fill="#991b1b" stroke="#450a0a" stroke-width="2" filter="url(#retro-shadow)"/>
        <!-- Techo a dos aguas estilo victoriano -->
        <polygon points="-5,0 35,-20 75,0" fill="#7f1d1d" stroke="#450a0a" stroke-width="2"/>
        <!-- Reloj inglés -->
        <circle cx="35" cy="-6" r="6" fill="#ffffff" stroke="#450a0a" stroke-width="1.5"/>
        <!-- Rótulo estación -->
        <rect x="-10" y="44" width="90" height="18" rx="4" fill="#0f172a"/>
        <text x="35" y="56" font-family="Outfit, sans-serif" font-weight="bold" font-size="9" fill="#ffffff" text-anchor="middle">EST. HURLINGHAM</text>
      </g>
    `;

    // 2. ESTACIÓN WILLIAM MORRIS
    g.innerHTML += `
      <g transform="translate(480, 440)" class="cursor-pointer group">
        <rect x="0" y="0" width="65" height="35" rx="4" fill="#991b1b" stroke="#450a0a" stroke-width="2" filter="url(#retro-shadow)"/>
        <polygon points="-4,0 32,-18 69,0" fill="#7f1d1d" stroke="#450a0a" stroke-width="2"/>
        <rect x="-10" y="39" width="85" height="18" rx="4" fill="#0f172a"/>
        <text x="32" y="51" font-family="Outfit, sans-serif" font-weight="bold" font-size="9" fill="#ffffff" text-anchor="middle">EST. W. MORRIS</text>
      </g>
    `;

    // 3. UNAHUR (Universidad Nacional de Hurlingham)
    g.innerHTML += `
      <g transform="translate(1220, 700)" class="cursor-pointer group">
        <!-- Nave central universitaria con chimenea histórica -->
        <rect x="0" y="10" width="110" height="55" rx="6" fill="#0284c7" stroke="#0369a1" stroke-width="2" filter="url(#retro-shadow)"/>
        <!-- Chimenea de ladrillos tradicional -->
        <rect x="85" y="-20" width="14" height="35" fill="#b91c1c" stroke="#450a0a" stroke-width="1.5"/>
        <text x="92" y="-25" font-size="12" text-anchor="middle">☁️</text>
        <!-- Ventanas de aulas -->
        <rect x="15" y="22" width="18" height="18" rx="2" fill="#e0f2fe"/>
        <rect x="45" y="22" width="18" height="18" rx="2" fill="#e0f2fe"/>
        <rect x="75" y="22" width="18" height="18" rx="2" fill="#e0f2fe"/>
        <!-- Rótulo -->
        <rect x="5" y="70" width="100" height="20" rx="4" fill="#0c4a6e"/>
        <text x="55" y="84" font-family="Outfit, sans-serif" font-weight="bold" font-size="10" fill="#ffffff" text-anchor="middle">🎓 UNAHUR</text>
      </g>
    `;

    // 4. CENTRO CULTURAL LEOPOLDO MARECHAL
    g.innerHTML += `
      <g transform="translate(1330, 1140)" class="cursor-pointer group">
        <rect x="0" y="0" width="90" height="45" rx="6" fill="#7c3aed" stroke="#4c1d95" stroke-width="2" filter="url(#retro-shadow)"/>
        <!-- Máscaras teatrales -->
        <text x="45" y="28" font-size="20" text-anchor="middle">🎭</text>
        <rect x="-5" y="50" width="100" height="18" rx="4" fill="#2e1065"/>
        <text x="45" y="62" font-family="Outfit, sans-serif" font-weight="bold" font-size="9" fill="#ffffff" text-anchor="middle">C. C. MARECHAL</text>
      </g>
    `;

    this.svg.appendChild(g);
  }

  drawPosterFrameAndBadges() {
    const g = document.createElementNS('http://www.w3.org/2000/svg', 'g');

    g.innerHTML += `
      <!-- Marco exterior clásico de póster -->
      <rect x="25" y="25" width="${GEO.width - 50}" height="${GEO.height - 50}" fill="none" stroke="#654321" stroke-width="6"/>
      <rect x="35" y="35" width="${GEO.width - 70}" height="${GEO.height - 70}" fill="none" stroke="#8c6b48" stroke-width="2"/>
      
      <!-- Esquinas ornamentadas estilo vintage -->
      <circle cx="35" cy="35" r="8" fill="#654321"/>
      <circle cx="${GEO.width - 35}" cy="35" r="8" fill="#654321"/>
      <circle cx="35" cy="${GEO.height - 35}" r="8" fill="#654321"/>
      <circle cx="${GEO.width - 35}" cy="${GEO.height - 35}" r="8" fill="#654321"/>

      <!-- CABECERA PRINCIPAL ESTILO PÓSTER AÑOS 90 -->
      <g transform="translate(${GEO.width / 2 - 450}, 30)">
        <!-- Fondo de la placa del título -->
        <rect x="0" y="0" width="900" height="90" rx="16" fill="#fffaf0" stroke="#785028" stroke-width="4" filter="url(#retro-shadow)"/>
        <!-- Cinta interna dorada -->
        <rect x="12" y="10" width="876" height="70" rx="10" fill="#fef3c7" stroke="#d97706" stroke-width="1.5"/>
        <!-- Título principal -->
        <text x="450" y="46" font-family="'Playfair Display', serif" font-weight="bold" font-size="30" fill="#451a03" text-anchor="middle" letter-spacing="3">
          PARTIDO DE HURLINGHAM
        </text>
        <text x="450" y="68" font-family="Outfit, sans-serif" font-weight="bold" font-size="12" fill="#78350f" text-anchor="middle" letter-spacing="4">
          ★ PLANO TURÍSTICO & GUÍA COMERCIAL • HURLINGHAM • VILLA TESEI • WILLIAM MORRIS ★
        </text>
      </g>

      <!-- ROSA DE LOS VIENTOS NÁUTICA / VINTAGE (Esquina superior derecha) -->
      <g transform="translate(${GEO.width - 240}, 160)" filter="url(#retro-shadow)">
        <circle cx="70" cy="70" r="60" fill="#fffaf0" stroke="#785028" stroke-width="3"/>
        <circle cx="70" cy="70" r="54" fill="none" stroke="#d97706" stroke-width="1" stroke-dasharray="3,3"/>
        
        <!-- Puntas de la estrella -->
        <polygon points="70,18 78,62 70,70 62,62" fill="#991b1b"/>
        <polygon points="70,18 70,70 62,62" fill="#dc2626"/>
        <polygon points="70,122 78,78 70,70 62,78" fill="#1e293b"/>
        <polygon points="122,70 78,78 70,70 78,62" fill="#d97706"/>
        <polygon points="18,70 62,78 70,70 62,62" fill="#d97706"/>
        
        <circle cx="70" cy="70" r="8" fill="#451a03"/>
        <!-- Letras de orientación -->
        <text x="70" y="32" font-family="'Playfair Display', serif" font-weight="bold" font-size="14" fill="#991b1b" text-anchor="middle">N</text>
        <text x="70" y="118" font-family="'Playfair Display', serif" font-weight="bold" font-size="13" fill="#1e293b" text-anchor="middle">S</text>
        <text x="115" y="75" font-family="'Playfair Display', serif" font-weight="bold" font-size="13" fill="#451a03" text-anchor="middle">E</text>
        <text x="25" y="75" font-family="'Playfair Display', serif" font-weight="bold" font-size="13" fill="#451a03" text-anchor="middle">O</text>
      </g>

      <!-- CUADRO DE REFERENCIAS / LEYENDA (Esquina inferior izquierda) -->
      <g transform="translate(60, ${GEO.height - 300})" filter="url(#retro-shadow)">
        <rect x="0" y="0" width="360" height="230" rx="14" fill="#fffaf0" stroke="#785028" stroke-width="3"/>
        <rect x="8" y="8" width="344" height="32" rx="8" fill="#78350f"/>
        <text x="180" y="29" font-family="'Playfair Display', serif" font-weight="bold" font-size="15" fill="#fef3c7" text-anchor="middle" letter-spacing="1">REFERENCIAS DEL PLANO</text>
        
        <g font-family="Outfit, sans-serif" font-size="12" fill="#451a03" transform="translate(20, 60)">
          <text x="0" y="15">🏇 <strong>Hurlingham Club:</strong> Av. Roca 1411 (1888)</text>
          <text x="0" y="40">🎓 <strong>UNAHUR:</strong> Tte. Origone 151</text>
          <text x="0" y="65">🌳 <strong>Plaza Ravenscroft:</strong> Av. Roca y O'Higgins</text>
          <text x="0" y="90">🚂 <strong>Estación Hurlingham:</strong> Línea San Martín</text>
          <text x="0" y="115">🚂 <strong>Estación Rubén Darío:</strong> Línea Urquiza</text>
          <text x="0" y="140">🚂 <strong>Estación William Morris:</strong> Línea San Martín</text>
          <text x="0" y="165">🎭 <strong>C. C. Marechal:</strong> Av. Vergara 2396 (Tesei)</text>
        </g>
      </g>

      <!-- Rótulo de Escala y Derechos al pie -->
      <g transform="translate(${GEO.width / 2}, ${GEO.height - 60})">
        <text x="0" y="0" font-family="'Playfair Display', serif" font-size="13" font-style="italic" fill="#785028" text-anchor="middle">
          ★ Edición Especial • Partido de Hurlingham, Provincia de Buenos Aires • Hurlingham.xyz ★
        </text>
      </g>
    `;

    this.svg.appendChild(g);
  }

  loadData() {
    fetch('/mapa/api/data/')
      .then(res => res.json())
      .then(data => {
        if (data.status !== 'success') return;
        this.pinsData = data;
        this.renderPins();
      })
      .catch(err => console.error('Error cargando chinchetas:', err));
  }

  renderPins() {
    this.pinsGroup.innerHTML = '';

    // 1. Mensajes Vecinales (Estilo chincheta con nota adhesiva vintage)
    if (this.activeFilter === 'all' || this.activeFilter === 'messages') {
      this.pinsData.messages.forEach(m => {
        const pt = geoToCanvas(m.lat, m.lng);
        const pin = document.createElementNS('http://www.w3.org/2000/svg', 'g');
        pin.setAttribute('transform', `translate(${pt.x}, ${pt.y})`);
        pin.setAttribute('class', 'cursor-pointer hover:scale-125 transition-transform');
        pin.innerHTML = `
          <!-- Chincheta roja -->
          <circle cx="0" cy="0" r="10" fill="#dc2626" stroke="#991b1b" stroke-width="2" filter="url(#retro-shadow)"/>
          <circle cx="-3" cy="-3" r="3" fill="#ffffff" opacity="0.6"/>
          <!-- Globlito con el nombre del autor -->
          <g transform="translate(12, -10)">
            <rect x="0" y="0" width="${Math.min(m.author.length * 8 + 30, 160)}" height="22" rx="6" fill="#fffbeb" stroke="#b45309" stroke-width="1.5" filter="url(#retro-shadow)"/>
            <text x="6" y="15" font-family="Outfit, sans-serif" font-weight="bold" font-size="10" fill="#78350f">💬 ${m.author}</text>
          </g>
        `;
        pin.addEventListener('click', (e) => {
          e.stopPropagation();
          this.showPopup(m, pt.x, pt.y, 'message');
        });
        this.pinsGroup.appendChild(pin);
      });
    }

    // 2. Comercios Locales (Estilo sello comercial dorado/verde)
    if (this.activeFilter === 'all' || this.activeFilter === 'businesses') {
      this.pinsData.businesses.forEach(b => {
        const pt = geoToCanvas(b.lat, b.lng);
        const pin = document.createElementNS('http://www.w3.org/2000/svg', 'g');
        pin.setAttribute('transform', `translate(${pt.x}, ${pt.y})`);
        pin.setAttribute('class', 'cursor-pointer hover:scale-125 transition-transform');
        
        const pinColor = b.is_featured ? '#d97706' : '#059669';
        pin.innerHTML = `
          <!-- Chincheta comercial -->
          <circle cx="0" cy="0" r="11" fill="${pinColor}" stroke="#ffffff" stroke-width="2.5" filter="url(#retro-shadow)"/>
          <text x="0" y="4" font-size="11" text-anchor="middle" fill="#ffffff">${b.is_featured ? '⭐' : '🛍️'}</text>
          <!-- Etiqueta del comercio -->
          <g transform="translate(14, -12)">
            <rect x="0" y="0" width="${Math.min(b.name.length * 7 + 20, 180)}" height="22" rx="6" fill="#ffffff" stroke="${pinColor}" stroke-width="1.5" filter="url(#retro-shadow)"/>
            <text x="6" y="15" font-family="Outfit, sans-serif" font-weight="bold" font-size="10" fill="#1e293b">${b.name}</text>
          </g>
        `;
        pin.addEventListener('click', (e) => {
          e.stopPropagation();
          this.showPopup(b, pt.x, pt.y, 'business');
        });
        this.pinsGroup.appendChild(pin);
      });
    }
  }

  showPopup(item, canvasX, canvasY, type) {
    // Eliminar popup existente si hay
    const existing = document.getElementById('poster-popup');
    if (existing) existing.remove();

    const popup = document.createElement('div');
    popup.id = 'poster-popup';
    popup.className = 'absolute z-50 bg-[#fffdf9] p-4 rounded-2xl border-2 border-[#8c6b48] shadow-2xl max-w-xs animate-in fade-in zoom-in duration-150';
    
    // Calcular posición en pantalla
    const screenX = this.panX + canvasX * this.scale;
    const screenY = this.panY + canvasY * this.scale;
    popup.style.left = `${screenX + 15}px`;
    popup.style.top = `${screenY - 30}px`;

    if (type === 'message') {
      popup.innerHTML = `
        <div class="flex items-center justify-between mb-2">
          <span class="text-[10px] font-bold text-amber-800 uppercase px-2 py-0.5 rounded bg-amber-100">${item.category_display}</span>
          <button onclick="document.getElementById('poster-popup').remove()" class="text-slate-400 hover:text-slate-700 text-sm">✕</button>
        </div>
        <p class="text-xs text-slate-800 italic leading-relaxed">"${item.message}"</p>
        <p class="text-[11px] font-bold text-slate-600 mt-2 text-right">— ${item.author}</p>
      `;
    } else if (type === 'business') {
      let waButton = '';
      if (item.whatsapp_url) {
        waButton = `
          <a href="${item.whatsapp_url}" target="_blank" rel="noopener" class="mt-2.5 w-full bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold py-1.5 px-3 rounded-lg flex items-center justify-center gap-1">
            <span>💬</span> Pedir por WhatsApp
          </a>`;
      }
      popup.innerHTML = `
        <div class="flex items-center justify-between mb-1.5">
          <span class="text-[10px] font-bold text-emerald-800 uppercase px-2 py-0.5 rounded bg-emerald-100">${item.category}</span>
          <button onclick="document.getElementById('poster-popup').remove()" class="text-slate-400 hover:text-slate-700 text-sm">✕</button>
        </div>
        <h4 class="font-bold text-sm text-slate-900">${item.name}</h4>
        <p class="text-xs text-slate-600 mt-1">${item.description || ''}</p>
        <p class="text-[11px] text-slate-400 mt-1">📍 ${item.address}</p>
        ${waButton}
      `;
    }

    this.container.appendChild(popup);
  }

  setupEvents() {
    // Mouse drag (Pan)
    this.container.addEventListener('mousedown', (e) => {
      if (e.target.closest('#poster-popup')) return;
      this.isDragging = true;
      this.startX = e.clientX - this.panX;
      this.startY = e.clientY - this.panY;
    });

    window.addEventListener('mousemove', (e) => {
      if (!this.isDragging) return;
      this.panX = e.clientX - this.startX;
      this.panY = e.clientY - this.startY;
      this.updateTransform();
      // Ocultar popup durante arrastre
      const pop = document.getElementById('poster-popup');
      if (pop) pop.remove();
    });

    window.addEventListener('mouseup', () => {
      this.isDragging = false;
    });

    // Zoom con rueda de mouse
    this.container.addEventListener('wheel', (e) => {
      e.preventDefault();
      const zoomFactor = e.deltaY < 0 ? 1.15 : 0.87;
      const newScale = Math.min(Math.max(this.scale * zoomFactor, 0.25), 1.8);
      
      const rect = this.container.getBoundingClientRect();
      const mouseX = e.clientX - rect.left;
      const mouseY = e.clientY - rect.top;

      this.panX = mouseX - (mouseX - this.panX) * (newScale / this.scale);
      this.panY = mouseY - (mouseY - this.panY) * (newScale / this.scale);
      this.scale = newScale;
      this.updateTransform();
      const pop = document.getElementById('poster-popup');
      if (pop) pop.remove();
    }, { passive: false });

    // Clic sobre el póster para clavar chincheta
    this.svg.addEventListener('click', (e) => {
      if (e.target.closest('g[class*="cursor-pointer"]')) return;
      const rect = this.svg.getBoundingClientRect();
      const clickX = (e.clientX - rect.left) / this.scale;
      const clickY = (e.clientY - rect.top) / this.scale;

      const geo = canvasToGeo(clickX, clickY);

      // Abrir modal con coordenadas
      document.getElementById('pin-lat').value = geo.lat.toFixed(6);
      document.getElementById('pin-lng').value = geo.lng.toFixed(6);
      document.getElementById('coords-preview').innerText = `${geo.lat.toFixed(4)}, ${geo.lng.toFixed(4)}`;

      const modal = document.getElementById('pin-message-modal');
      if (modal) {
        modal.classList.remove('hidden');
        modal.classList.add('flex');
      }
    });
  }

  zoomIn() {
    this.scale = Math.min(this.scale * 1.25, 1.8);
    this.updateTransform();
  }

  zoomOut() {
    this.scale = Math.max(this.scale * 0.8, 0.25);
    this.updateTransform();
  }

  resetView() {
    this.centerPoster();
  }

  filterPins(type) {
    this.activeFilter = type;
    this.renderPins();
  }
}

// Inicialización global
let posterMapInstance;
document.addEventListener('DOMContentLoaded', () => {
  if (document.getElementById('hurlingham-poster-container')) {
    posterMapInstance = new ArtisanalPosterMap('hurlingham-poster-container');
  }
});
