/**
 * Hurlingham.xyz — Visor Interactivo del Plano Catastral Oficial (Vista Cenital 2D)
 *
 * 100% Autónomo: SIN OpenStreetMap ni Google Maps.
 * Vista 100% Cenital (Top-Down / Ortogonal Plana) con las más de 2.100 manzanas
 * catastrales reales de Hurlingham, Villa Tesei y William Morris.
 */

// Parámetros de proyección matemática idénticos al generador del SVG
const CADASTRAL_GEO = {
  minLng: -58.695798065,
  maxLng: -58.614098035,
  minLat: -34.634513999,
  maxLat: -34.560904101,
  width: 3800,
  height: 2850,
  marginX: 180,
  marginY: 220,
  canvasW: 3440,
  canvasH: 2410,
};

class ArtisanalPosterMap {
  constructor(containerId) {
    this.container = document.getElementById(containerId);
    if (!this.container) return;

    this.currentMode = 'cadastral'; // Vista Cenital Catastral por defecto
    this.scale = 0.32;
    this.panX = 0;
    this.panY = 0;
    this.isDragging = false;
    this.startX = 0;
    this.startY = 0;
    this.pinsData = { landmarks: [], businesses: [], messages: [] };
    this.activeFilter = 'all';

    // Dimensiones de la lámina ilustrada opcional
    this.posterWidth = 896;
    this.posterHeight = 1200;

    this.init();
  }

  init() {
    this.container.innerHTML = '';
    this.container.className = 'relative w-full h-[750px] overflow-hidden select-none bg-[#fcf9f2] rounded-3xl border-4 border-[#3e2714]/80 shadow-2xl';

    this.viewport = document.createElement('div');
    this.viewport.className = 'absolute top-0 left-0 w-full h-full cursor-grab active:cursor-grabbing origin-top-left';
    this.container.appendChild(this.viewport);

    this.loadCurrentMode();
    this.setupEvents();
    this.loadData();
  }

  loadCurrentMode() {
    this.viewport.innerHTML = '';

    if (this.currentMode === 'cadastral') {
      // 1. MODO PLANO CATASTRAL CENITAL VECTORIAL (POR DEFECTO)
      fetch('/static/img/hurlingham_detailed_map.svg')
        .then(res => res.text())
        .then(svgText => {
          const parser = new DOMParser();
          const doc = parser.parseFromString(svgText, 'image/svg+xml');
          this.svg = doc.documentElement;
          this.svg.style.width = `${CADASTRAL_GEO.width}px`;
          this.svg.style.height = `${CADASTRAL_GEO.height}px`;

          this.pinsGroup = document.createElementNS('http://www.w3.org/2000/svg', 'g');
          this.pinsGroup.setAttribute('id', 'interactive-pins-group');
          this.svg.appendChild(this.pinsGroup);

          this.viewport.appendChild(this.svg);
          this.centerView(CADASTRAL_GEO.width, CADASTRAL_GEO.height);
          this.renderPins();
        })
        .catch(err => console.error('Error cargando plano catastral:', err));
    } else {
      // 2. MODO LÁMINA ILUSTRADA
      this.posterWrapper = document.createElement('div');
      this.posterWrapper.style.width = `${this.posterWidth}px`;
      this.posterWrapper.style.height = `${this.posterHeight}px`;
      this.posterWrapper.style.position = 'relative';

      const img = document.createElement('img');
      img.src = '/static/img/hurlingham_poster_90s.jpg';
      img.alt = 'Plano Ilustrado de Hurlingham';
      img.className = 'w-full h-full object-contain pointer-events-none rounded-xl shadow-lg';
      this.posterWrapper.appendChild(img);

      this.pinsSvg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
      this.pinsSvg.setAttribute('viewBox', `0 0 ${this.posterWidth} ${this.posterHeight}`);
      this.pinsSvg.style.position = 'absolute';
      this.pinsSvg.style.top = '0';
      this.pinsSvg.style.left = '0';
      this.pinsSvg.style.width = '100%';
      this.pinsSvg.style.height = '100%';

      this.pinsGroup = document.createElementNS('http://www.w3.org/2000/svg', 'g');
      this.pinsGroup.setAttribute('id', 'interactive-pins-group');
      this.pinsSvg.appendChild(this.pinsGroup);

      this.posterWrapper.appendChild(this.pinsSvg);
      this.viewport.appendChild(this.posterWrapper);

      this.centerView(this.posterWidth, this.posterHeight);
      this.renderPins();
    }
  }

  setMode(mode) {
    if (this.currentMode === mode) return;
    this.currentMode = mode;
    this.loadCurrentMode();
  }

  centerView(contentW, contentH) {
    const rect = this.container.getBoundingClientRect();
    this.scale = rect.height / (contentH * 1.05);
    if (this.scale < 0.22) this.scale = 0.22;
    if (this.scale > 0.8) this.scale = 0.8;

    this.panX = (rect.width - contentW * this.scale) / 2;
    this.panY = (rect.height - contentH * this.scale) / 2;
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
      .catch(err => console.error('Error cargando chinchetas:', err));
  }

  projectToCoords(lat, lng) {
    if (this.currentMode === 'cadastral') {
      // Proyección matemática ortogonal sobre el Plano Catastral Cenital (3800 x 2850)
      const normX = (lng - CADASTRAL_GEO.minLng) / (CADASTRAL_GEO.maxLng - CADASTRAL_GEO.minLng);
      const normY = (CADASTRAL_GEO.maxLat - lat) / (CADASTRAL_GEO.maxLat - CADASTRAL_GEO.minLat);
      const x = CADASTRAL_GEO.marginX + normX * CADASTRAL_GEO.canvasW;
      const y = CADASTRAL_GEO.marginY + normY * CADASTRAL_GEO.canvasH;
      return { x: Math.round(x), y: Math.round(y) };
    } else {
      const minLng = -58.685;
      const maxLng = -58.615;
      const minLat = -34.625;
      const maxLat = -34.568;
      const x = ((lng - minLng) / (maxLng - minLng)) * (this.posterWidth - 140) + 70;
      const y = ((maxLat - lat) / (maxLat - minLat)) * (this.posterHeight - 200) + 120;
      return { x: Math.round(x), y: Math.round(y) };
    }
  }

  canvasToGeo(x, y) {
    if (this.currentMode === 'cadastral') {
      const normX = (x - CADASTRAL_GEO.marginX) / CADASTRAL_GEO.canvasW;
      const normY = (y - CADASTRAL_GEO.marginY) / CADASTRAL_GEO.canvasH;
      const lng = CADASTRAL_GEO.minLng + normX * (CADASTRAL_GEO.maxLng - CADASTRAL_GEO.minLng);
      const lat = CADASTRAL_GEO.maxLat - normY * (CADASTRAL_GEO.maxLat - CADASTRAL_GEO.minLat);
      return { lat, lng };
    } else {
      const minLng = -58.685;
      const maxLng = -58.615;
      const minLat = -34.625;
      const maxLat = -34.568;
      const lng = minLng + ((x - 70) / (this.posterWidth - 140)) * (maxLng - minLng);
      const lat = maxLat - ((y - 120) / (this.posterHeight - 200)) * (maxLat - minLat);
      return { lat, lng };
    }
  }

  renderPins() {
    if (!this.pinsGroup) return;
    this.pinsGroup.innerHTML = '';

    const isCadastral = this.currentMode === 'cadastral';
    const pinRadius = isCadastral ? 15 : 10;
    const fontSize = isCadastral ? 13 : 10;

    // 1. Mensajes Vecinales (Chincheta roja)
    if (this.activeFilter === 'all' || this.activeFilter === 'messages') {
      this.pinsData.messages.forEach(m => {
        const pt = this.projectToCoords(m.lat, m.lng);
        const pin = document.createElementNS('http://www.w3.org/2000/svg', 'g');
        pin.setAttribute('transform', `translate(${pt.x}, ${pt.y})`);
        pin.setAttribute('class', 'cursor-pointer hover:scale-125 transition-transform');
        pin.innerHTML = `
          <circle cx="0" cy="0" r="${pinRadius}" fill="#dc2626" stroke="#ffffff" stroke-width="3" filter="url(#plaque-shadow)"/>
          <circle cx="-4" cy="-4" r="4" fill="#ffffff" opacity="0.6"/>
          <g transform="translate(18, -14)">
            <rect x="0" y="0" width="${Math.min(m.author.length * 10 + 40, 220)}" height="28" rx="8" fill="#fffbeb" stroke="#b45309" stroke-width="2" filter="url(#plaque-shadow)"/>
            <text x="10" y="19" font-family="'Outfit', sans-serif" font-weight="bold" font-size="${fontSize}" fill="#78350f">💬 ${m.author}</text>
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
        const pt = this.projectToCoords(b.lat, b.lng);
        const pin = document.createElementNS('http://www.w3.org/2000/svg', 'g');
        pin.setAttribute('transform', `translate(${pt.x}, ${pt.y})`);
        pin.setAttribute('class', 'cursor-pointer hover:scale-125 transition-transform');
        
        const pinColor = b.is_featured ? '#d97706' : '#059669';
        pin.innerHTML = `
          <circle cx="0" cy="0" r="${pinRadius}" fill="${pinColor}" stroke="#ffffff" stroke-width="3" filter="url(#plaque-shadow)"/>
          <text x="0" y="5" font-size="${fontSize}" text-anchor="middle" fill="#ffffff">${b.is_featured ? '⭐' : '🛍️'}</text>
          <g transform="translate(18, -14)">
            <rect x="0" y="0" width="${Math.min(b.name.length * 10 + 30, 240)}" height="28" rx="8" fill="#ffffff" stroke="${pinColor}" stroke-width="2" filter="url(#plaque-shadow)"/>
            <text x="10" y="19" font-family="'Outfit', sans-serif" font-weight="bold" font-size="${fontSize}" fill="#1e293b">${b.name}</text>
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
    popup.className = 'absolute z-50 bg-[#fffdf9] p-4 rounded-2xl border-2 border-[#3e2714] shadow-2xl max-w-xs animate-in fade-in zoom-in duration-150';
    
    const screenX = this.panX + canvasX * this.scale;
    const screenY = this.panY + canvasY * this.scale;
    popup.style.left = `${screenX + 20}px`;
    popup.style.top = `${screenY - 35}px`;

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

    this.container.addEventListener('wheel', (e) => {
      e.preventDefault();
      const zoomFactor = e.deltaY < 0 ? 1.15 : 0.87;
      const newScale = Math.min(Math.max(this.scale * zoomFactor, 0.15), 1.8);
      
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

    this.viewport.addEventListener('click', (e) => {
      if (e.target.closest('g[class*="cursor-pointer"]') || e.target.closest('#poster-popup')) return;

      const rect = this.viewport.getBoundingClientRect();
      const clickX = (e.clientX - rect.left) / this.scale;
      const clickY = (e.clientY - rect.top) / this.scale;

      const geo = this.canvasToGeo(clickX, clickY);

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
    this.scale = Math.min(this.scale * 1.3, 1.8);
    this.updateTransform();
  }

  zoomOut() {
    this.scale = Math.max(this.scale * 0.75, 0.15);
    this.updateTransform();
  }

  resetView() {
    const contentW = this.currentMode === 'cadastral' ? CADASTRAL_GEO.width : this.posterWidth;
    const contentH = this.currentMode === 'cadastral' ? CADASTRAL_GEO.height : this.posterHeight;
    this.centerView(contentW, contentH);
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
