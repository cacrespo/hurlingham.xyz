/**
 * Hurlingham.xyz — Visor Interactivo del Plano Catastral Oficial (Vista Cenital 2D)
 *
 * 100% Autónomo: SIN OpenStreetMap ni Google Maps.
 * Vista 100% Cenital (Top-Down / Ortogonal Plana) con las más de 2.100 manzanas
 * catastrales reales de Hurlingham, Villa Tesei y William Morris.
 * Proyección Métrica Conforme 1:1 (EPSG:3857): 1 metro horizontal = 1 metro vertical.
 */

// Parámetros de proyección métrica idénticos al generador del SVG (1:1 conforme)
const CADASTRAL_GEO = {
  originShift: 20037508.342789244,
  bboxMinX: -6534078.952,
  bboxMaxX: -6524798.947,
  bboxMinY: -4114391.460,
  bboxMaxY: -4104300.330,
  scale: 0.2774713,
  marginLeft: 150,
  marginTop: 200,
  width: 2875,
  height: 3150,
};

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
    this.container.innerHTML = '';
    this.container.className = 'relative w-full h-[460px] sm:h-[600px] md:h-[750px] overflow-hidden select-none bg-[#fcf9f2] rounded-2xl sm:rounded-3xl border-2 sm:border-4 border-[#3e2714]/80 shadow-2xl touch-none';

    this.viewport = document.createElement('div');
    this.viewport.className = 'absolute top-0 left-0 w-full h-full cursor-grab active:cursor-grabbing origin-top-left';
    this.container.appendChild(this.viewport);

    this.loadCadastralMap();
    this.setupEvents();
    this.loadData();
  }

  loadCadastralMap() {
    this.viewport.innerHTML = '';

    // Carga del plano catastral cenital vectorial SVG
    fetch('/static/img/hurlingham_detailed_map.svg?v=' + Date.now())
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
  }

  centerView(contentW, contentH) {
    const rect = this.container.getBoundingClientRect();
    this.scale = rect.height / (contentH * 1.05);
    if (this.scale < 0.2) this.scale = 0.2;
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
    // Proyección métrica conforme 1:1 EPSG:3857 idéntica al SVG
    const originShift = CADASTRAL_GEO.originShift;
    const xm = (lng * originShift) / 180.0;
    let ym = Math.log(Math.tan(((90.0 + lat) * Math.PI) / 360.0)) / (Math.PI / 180.0);
    ym = (ym * originShift) / 180.0;

    const x = CADASTRAL_GEO.marginLeft + (xm - CADASTRAL_GEO.bboxMinX) * CADASTRAL_GEO.scale;
    const y = CADASTRAL_GEO.marginTop + (CADASTRAL_GEO.bboxMaxY - ym) * CADASTRAL_GEO.scale;
    return { x: Math.round(x), y: Math.round(y) };
  }

  renderPins() {
    if (!this.pinsGroup) return;
    this.pinsGroup.innerHTML = '';

    const pinRadius = 14;
    const fontSize = 12;

    // 1. Mensajes Vecinales (Chincheta roja)
    if (this.activeFilter === 'all' || this.activeFilter === 'messages') {
      this.pinsData.messages.forEach(m => {
        const pt = this.projectToCoords(m.lat, m.lng);
        const pin = document.createElementNS('http://www.w3.org/2000/svg', 'g');
        pin.setAttribute('transform', `translate(${pt.x}, ${pt.y})`);
        pin.setAttribute('class', 'cursor-pointer hover:scale-125 transition-transform');
        pin.innerHTML = `
          <circle cx="0" cy="0" r="${pinRadius}" fill="#dc2626" stroke="#ffffff" stroke-width="2.5" filter="url(#plaque-shadow)"/>
          <circle cx="-3" cy="-3" r="3.5" fill="#ffffff" opacity="0.6"/>
          <g transform="translate(18, -13)">
            <rect x="0" y="0" width="${Math.min(m.author.length * 9 + 36, 220)}" height="26" rx="7" fill="#fffbeb" stroke="#b45309" stroke-width="1.8" filter="url(#plaque-shadow)"/>
            <text x="9" y="17" font-family="'Outfit', sans-serif" font-weight="bold" font-size="${fontSize}" fill="#78350f">💬 ${m.author}</text>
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
          <circle cx="0" cy="0" r="${pinRadius}" fill="${pinColor}" stroke="#ffffff" stroke-width="2.5" filter="url(#plaque-shadow)"/>
          <text x="0" y="4" font-size="${fontSize}" text-anchor="middle" fill="#ffffff">${b.is_featured ? '⭐' : '🛍️'}</text>
          <g transform="translate(18, -13)">
            <rect x="0" y="0" width="${Math.min(b.name.length * 9 + 28, 230)}" height="26" rx="7" fill="#ffffff" stroke="${pinColor}" stroke-width="1.8" filter="url(#plaque-shadow)"/>
            <text x="9" y="17" font-family="'Outfit', sans-serif" font-weight="bold" font-size="${fontSize}" fill="#1e293b">${b.name}</text>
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
    // 1. Arrastre del mapa (Pan con Mouse)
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

    // 2. Zoom con la rueda del ratón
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

    // 3. Soporte Táctil Completo para Mobile (Touch Pan y Pinch-to-Zoom)
    let initialPinchDist = null;
    let initialPinchScale = null;
    let touchStartX = 0;
    let touchStartY = 0;

    this.container.addEventListener('touchstart', (e) => {
      if (e.target.closest('#poster-popup')) return;
      if (e.touches.length === 1) {
        this.isDragging = true;
        touchStartX = e.touches[0].clientX - this.panX;
        touchStartY = e.touches[0].clientY - this.panY;
      } else if (e.touches.length === 2) {
        this.isDragging = false;
        initialPinchDist = Math.hypot(
          e.touches[0].clientX - e.touches[1].clientX,
          e.touches[0].clientY - e.touches[1].clientY
        );
        initialPinchScale = this.scale;
      }
    }, { passive: true });

    this.container.addEventListener('touchmove', (e) => {
      if (e.target.closest('#poster-popup')) return;
      e.preventDefault(); // Evita scroll nativo de la pantalla al interactuar con el plano

      if (e.touches.length === 1 && this.isDragging) {
        this.panX = e.touches[0].clientX - touchStartX;
        this.panY = e.touches[0].clientY - touchStartY;
        this.updateTransform();
        const pop = document.getElementById('poster-popup');
        if (pop) pop.remove();
      } else if (e.touches.length === 2 && initialPinchDist && initialPinchScale) {
        const currentDist = Math.hypot(
          e.touches[0].clientX - e.touches[1].clientX,
          e.touches[0].clientY - e.touches[1].clientY
        );
        const factor = currentDist / initialPinchDist;
        const newScale = Math.min(Math.max(initialPinchScale * factor, 0.15), 1.8);

        const rect = this.container.getBoundingClientRect();
        const midX = (e.touches[0].clientX + e.touches[1].clientX) / 2 - rect.left;
        const midY = (e.touches[0].clientY + e.touches[1].clientY) / 2 - rect.top;

        this.panX = midX - (midX - this.panX) * (newScale / this.scale);
        this.panY = midY - (midY - this.panY) * (newScale / this.scale);
        this.scale = newScale;
        this.updateTransform();
      }
    }, { passive: false });

    this.container.addEventListener('touchend', (e) => {
      if (e.touches.length === 0) {
        this.isDragging = false;
        initialPinchDist = null;
      } else if (e.touches.length === 1) {
        // Vuelve de pinch a drag con el dedo restante
        touchStartX = e.touches[0].clientX - this.panX;
        touchStartY = e.touches[0].clientY - this.panY;
        this.isDragging = true;
        initialPinchDist = null;
      }
    });

    // NOTA: El evento de clic para abrir el modal de crear mensaje fue retirado
    // según instrucción del usuario ("eso de hacer click quitalo por ahora").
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
    this.centerView(CADASTRAL_GEO.width, CADASTRAL_GEO.height);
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
