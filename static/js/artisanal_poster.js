/**
 * Hurlingham.xyz — Visor Interactivo de la Cartografía Oficial Vectorial (SVG)
 *
 * Utiliza el SVG ultra detallado generado a partir de la geometría real de Hurlingham:
 * 1.842 calles residenciales, todas las arterias principales, ferrocarriles San Martín y Urquiza,
 * Río Reconquista, y los predios del Hurlingham Club, UNAHUR y plazas.
 */

// Parámetros de calibración cartográfica idénticos al generador del SVG
const GEO_CALIB = {
  minLng: -58.6964858,
  maxLng: -58.6134103,
  minLat: -34.6354307,
  maxLat: -34.5599874,
  width: 3600,
  height: 2700,
  marginX: 180,
  marginY: 200,
  canvasW: 3240,
  canvasH: 2300,
};

function geoToCanvas(lat, lng) {
  const normX = (lng - GEO_CALIB.minLng) / (GEO_CALIB.maxLng - GEO_CALIB.minLng);
  const normY = (GEO_CALIB.maxLat - lat) / (GEO_CALIB.maxLat - GEO_CALIB.minLat);
  const x = GEO_CALIB.marginX + normX * GEO_CALIB.canvasW;
  const y = GEO_CALIB.marginY + normY * GEO_CALIB.canvasH;
  return { x: Math.round(x), y: Math.round(y) };
}

function canvasToGeo(x, y) {
  const normX = (x - GEO_CALIB.marginX) / GEO_CALIB.canvasW;
  const normY = (y - GEO_CALIB.marginY) / GEO_CALIB.canvasH;
  const lng = GEO_CALIB.minLng + normX * (GEO_CALIB.maxLng - GEO_CALIB.minLng);
  const lat = GEO_CALIB.maxLat - normY * (GEO_CALIB.maxLat - GEO_CALIB.minLat);
  return { lat, lng };
}

class ArtisanalPosterMap {
  constructor(containerId) {
    this.container = document.getElementById(containerId);
    if (!this.container) return;

    this.scale = 0.35;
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
    this.container.innerHTML = `
      <div id="poster-loading" class="absolute inset-0 flex flex-col items-center justify-center bg-[#f6f0e2] z-50 transition-opacity duration-300">
        <span class="text-3xl animate-spin mb-3">🧭</span>
        <span class="font-serif font-bold text-lg text-[#654321]">Cargando Plano Oficial de Hurlingham...</span>
        <span class="text-xs text-[#8c6b48] mt-1">Renderizando más de 1.800 calles, ferrocarriles e hitos vectoriales</span>
      </div>
    `;
    this.container.className = 'relative w-full h-[720px] overflow-hidden select-none bg-[#f6f0e2] rounded-3xl border-4 border-[#654321]/80 shadow-2xl';

    this.viewport = document.createElement('div');
    this.viewport.className = 'absolute top-0 left-0 w-full h-full cursor-grab active:cursor-grabbing origin-top-left';
    this.container.appendChild(this.viewport);

    // Cargar el SVG vectorial detallado
    fetch('/static/img/hurlingham_detailed_map.svg')
      .then(res => res.text())
      .then(svgText => {
        const parser = new DOMParser();
        const doc = parser.parseFromString(svgText, 'image/svg+xml');
        this.svg = doc.documentElement;
        this.svg.setAttribute('id', 'hurlingham-vector-svg');
        this.svg.style.width = `${GEO_CALIB.width}px`;
        this.svg.style.height = `${GEO_CALIB.height}px`;

        // Capa interactiva de chinchetas
        this.pinsGroup = document.createElementNS('http://www.w3.org/2000/svg', 'g');
        this.pinsGroup.setAttribute('id', 'interactive-pins-group');
        this.svg.appendChild(this.pinsGroup);

        this.viewport.appendChild(this.svg);

        // Ocultar loader
        const loader = document.getElementById('poster-loading');
        if (loader) loader.classList.add('opacity-0', 'pointer-events-none');

        // Configurar centrado y eventos
        this.centerPoster();
        this.setupEvents();
        this.loadData();
      })
      .catch(err => {
        console.error('Error cargando SVG de Hurlingham:', err);
      });
  }

  centerPoster() {
    const rect = this.container.getBoundingClientRect();
    // Ajustar escala para que todo el partido sea visible inicialmente
    this.scale = rect.width / GEO_CALIB.width;
    if (this.scale < 0.22) this.scale = 0.22;
    if (this.scale > 0.45) this.scale = 0.45;

    this.panX = (rect.width - GEO_CALIB.width * this.scale) / 2;
    this.panY = (rect.height - GEO_CALIB.height * this.scale) / 2;
    this.updateTransform();
  }

  updateTransform() {
    this.viewport.style.transform = `translate(${this.panX}px, ${this.panY}px) scale(${this.scale})`;
  }

  loadData() {
    fetch('/mapa/api/data/')
      .then(res => res.json())
      .then(data => {
        if (data.status !== 'success') return;
        this.pinsData = data;
        this.renderPins();
      })
      .catch(err => console.error('Error cargando datos:', err));
  }

  renderPins() {
    if (!this.pinsGroup) return;
    this.pinsGroup.innerHTML = '';

    // 1. Mensajes Vecinales (Chincheta roja con globito de autor)
    if (this.activeFilter === 'all' || this.activeFilter === 'messages') {
      this.pinsData.messages.forEach(m => {
        const pt = geoToCanvas(m.lat, m.lng);
        const pin = document.createElementNS('http://www.w3.org/2000/svg', 'g');
        pin.setAttribute('transform', `translate(${pt.x}, ${pt.y})`);
        pin.setAttribute('class', 'cursor-pointer hover:scale-125 transition-transform');
        pin.innerHTML = `
          <!-- Chincheta 3D roja -->
          <circle cx="0" cy="0" r="14" fill="#dc2626" stroke="#991b1b" stroke-width="3" filter="url(#shadow)"/>
          <circle cx="-4" cy="-4" r="4" fill="#ffffff" opacity="0.6"/>
          <!-- Cartel con autor -->
          <g transform="translate(18, -14)">
            <rect x="0" y="0" width="${Math.min(m.author.length * 10 + 40, 220)}" height="28" rx="8" fill="#fffbeb" stroke="#b45309" stroke-width="2" filter="url(#shadow)"/>
            <text x="10" y="19" font-family="'Outfit', sans-serif" font-weight="bold" font-size="12" fill="#78350f">💬 ${m.author}</text>
          </g>
        `;
        pin.addEventListener('click', (e) => {
          e.stopPropagation();
          this.showPopup(m, pt.x, pt.y, 'message');
        });
        this.pinsGroup.appendChild(pin);
      });
    }

    // 2. Comercios Locales (Sello dorado / verde)
    if (this.activeFilter === 'all' || this.activeFilter === 'businesses') {
      this.pinsData.businesses.forEach(b => {
        const pt = geoToCanvas(b.lat, b.lng);
        const pin = document.createElementNS('http://www.w3.org/2000/svg', 'g');
        pin.setAttribute('transform', `translate(${pt.x}, ${pt.y})`);
        pin.setAttribute('class', 'cursor-pointer hover:scale-125 transition-transform');
        
        const pinColor = b.is_featured ? '#d97706' : '#059669';
        pin.innerHTML = `
          <!-- Sello comercial -->
          <circle cx="0" cy="0" r="15" fill="${pinColor}" stroke="#ffffff" stroke-width="3" filter="url(#shadow)"/>
          <text x="0" y="5" font-size="14" text-anchor="middle" fill="#ffffff">${b.is_featured ? '⭐' : '🛍️'}</text>
          <g transform="translate(20, -14)">
            <rect x="0" y="0" width="${Math.min(b.name.length * 9 + 30, 240)}" height="28" rx="8" fill="#ffffff" stroke="${pinColor}" stroke-width="2" filter="url(#shadow)"/>
            <text x="10" y="19" font-family="'Outfit', sans-serif" font-weight="bold" font-size="12" fill="#1e293b">${b.name}</text>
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
    const existing = document.getElementById('poster-popup');
    if (existing) existing.remove();

    const popup = document.createElement('div');
    popup.id = 'poster-popup';
    popup.className = 'absolute z-50 bg-[#fffdf9] p-4 rounded-2xl border-2 border-[#654321] shadow-2xl max-w-xs animate-in fade-in zoom-in duration-150';
    
    const screenX = this.panX + canvasX * this.scale;
    const screenY = this.panY + canvasY * this.scale;
    popup.style.left = `${screenX + 20}px`;
    popup.style.top = `${screenY - 40}px`;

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
      const pop = document.getElementById('poster-popup');
      if (pop) pop.remove();
    });

    window.addEventListener('mouseup', () => {
      this.isDragging = false;
    });

    // Zoom con rueda
    this.container.addEventListener('wheel', (e) => {
      e.preventDefault();
      const zoomFactor = e.deltaY < 0 ? 1.15 : 0.87;
      const newScale = Math.min(Math.max(this.scale * zoomFactor, 0.18), 1.6);
      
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

    // Clic sobre el SVG para clavar chincheta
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
    this.scale = Math.min(this.scale * 1.3, 1.6);
    this.updateTransform();
  }

  zoomOut() {
    this.scale = Math.max(this.scale * 0.75, 0.18);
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

let posterMapInstance;
document.addEventListener('DOMContentLoaded', () => {
  if (document.getElementById('hurlingham-poster-container')) {
    posterMapInstance = new ArtisanalPosterMap('hurlingham-poster-container');
  }
});
