/**
 * Hurlingham.xyz — Visor Interactivo de la Lámina Ilustrada Años 90 y Plano Catastral
 *
 * 100% Autónomo: SIN OpenStreetMap ni Google Maps.
 * Soporta dos vistas:
 *   1. 'illustrated': La lámina artística estilo póster de los 90 generada con IA.
 *   2. 'cadastral': El plano vectorial SVG de alta precisión con las 1.800+ calles reales.
 */

class ArtisanalPosterMap {
  constructor(containerId) {
    this.container = document.getElementById(containerId);
    if (!this.container) return;

    this.currentMode = 'illustrated'; // 'illustrated' o 'cadastral'
    this.scale = 0.65;
    this.panX = 0;
    this.panY = 0;
    this.isDragging = false;
    this.startX = 0;
    this.startY = 0;
    this.pinsData = { landmarks: [], businesses: [], messages: [] };
    this.activeFilter = 'all';

    // Dimensiones de la lámina ilustrada (896 x 1200)
    this.posterWidth = 896;
    this.posterHeight = 1200;

    this.init();
  }

  init() {
    this.container.innerHTML = '';
    this.container.className = 'relative w-full h-[750px] overflow-hidden select-none bg-[#f4eee1] rounded-3xl border-4 border-[#654321]/80 shadow-2xl';

    this.viewport = document.createElement('div');
    this.viewport.className = 'absolute top-0 left-0 w-full h-full cursor-grab active:cursor-grabbing origin-top-left';
    this.container.appendChild(this.viewport);

    this.loadCurrentMode();
    this.setupEvents();
    this.loadData();
  }

  loadCurrentMode() {
    this.viewport.innerHTML = '';

    if (this.currentMode === 'illustrated') {
      // 1. MODO LÁMINA ILUSTRADA AÑOS 90
      this.posterWrapper = document.createElement('div');
      this.posterWrapper.style.width = `${this.posterWidth}px`;
      this.posterWrapper.style.height = `${this.posterHeight}px`;
      this.posterWrapper.style.position = 'relative';

      // Imagen del póster
      const img = document.createElement('img');
      img.src = '/static/img/hurlingham_poster_90s.jpg';
      img.alt = 'Plano Ilustrado de Hurlingham';
      img.className = 'w-full h-full object-contain pointer-events-none rounded-xl shadow-lg';
      this.posterWrapper.appendChild(img);

      // Capa SVG para chinchetas sobre la imagen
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
    } else {
      // 2. MODO PLANO CATASTRAL VECTORIAL SVG
      fetch('/static/img/hurlingham_detailed_map.svg')
        .then(res => res.text())
        .then(svgText => {
          const parser = new DOMParser();
          const doc = parser.parseFromString(svgText, 'image/svg+xml');
          this.svg = doc.documentElement;
          this.svg.style.width = '3600px';
          this.svg.style.height = '2700px';

          this.pinsGroup = document.createElementNS('http://www.w3.org/2000/svg', 'g');
          this.pinsGroup.setAttribute('id', 'interactive-pins-group');
          this.svg.appendChild(this.pinsGroup);

          this.viewport.appendChild(this.svg);
          this.centerView(3600, 2700);
          this.renderPins();
        });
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
    if (this.currentMode === 'illustrated') {
      // Proyección relativa sobre el póster artístico (896 x 1200)
      const minLng = -58.685;
      const maxLng = -58.615;
      const minLat = -34.625;
      const maxLat = -34.568;
      const x = ((lng - minLng) / (maxLng - minLng)) * (this.posterWidth - 140) + 70;
      const y = ((maxLat - lat) / (maxLat - minLat)) * (this.posterHeight - 200) + 120;
      return { x: Math.round(x), y: Math.round(y) };
    } else {
      // Proyección vectorial exacta sobre el SVG catastral (3600 x 2700)
      const minLng = -58.6964858;
      const maxLng = -58.6134103;
      const minLat = -34.6354307;
      const maxLat = -34.5599874;
      const x = 180 + ((lng - minLng) / (maxLng - minLng)) * 3240;
      const y = 200 + ((maxLat - lat) / (maxLat - minLat)) * 2300;
      return { x: Math.round(x), y: Math.round(y) };
    }
  }

  canvasToGeo(x, y) {
    if (this.currentMode === 'illustrated') {
      const minLng = -58.685;
      const maxLng = -58.615;
      const minLat = -34.625;
      const maxLat = -34.568;
      const lng = minLng + ((x - 70) / (this.posterWidth - 140)) * (maxLng - minLng);
      const lat = maxLat - ((y - 120) / (this.posterHeight - 200)) * (maxLat - minLat);
      return { lat, lng };
    } else {
      const minLng = -58.6964858;
      const maxLng = -58.6134103;
      const minLat = -34.6354307;
      const maxLat = -34.5599874;
      const lng = minLng + ((x - 180) / 3240) * (maxLng - minLng);
      const lat = maxLat - ((y - 200) / 2300) * (maxLat - minLat);
      return { lat, lng };
    }
  }

  renderPins() {
    if (!this.pinsGroup) return;
    this.pinsGroup.innerHTML = '';

    const isIll = this.currentMode === 'illustrated';
    const pinRadius = isIll ? 9 : 14;
    const fontSize = isIll ? 10 : 12;

    // 1. Mensajes Vecinales (Chincheta roja)
    if (this.activeFilter === 'all' || this.activeFilter === 'messages') {
      this.pinsData.messages.forEach(m => {
        const pt = this.projectToCoords(m.lat, m.lng);
        const pin = document.createElementNS('http://www.w3.org/2000/svg', 'g');
        pin.setAttribute('transform', `translate(${pt.x}, ${pt.y})`);
        pin.setAttribute('class', 'cursor-pointer hover:scale-125 transition-transform');
        pin.innerHTML = `
          <circle cx="0" cy="0" r="${pinRadius}" fill="#dc2626" stroke="#ffffff" stroke-width="2"/>
          <circle cx="-3" cy="-3" r="3" fill="#ffffff" opacity="0.6"/>
          <g transform="translate(14, -10)">
            <rect x="0" y="0" width="${Math.min(m.author.length * 8 + 30, 160)}" height="22" rx="6" fill="#fffbeb" stroke="#b45309" stroke-width="1.5"/>
            <text x="6" y="15" font-family="'Outfit', sans-serif" font-weight="bold" font-size="${fontSize}" fill="#78350f">💬 ${m.author}</text>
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
          <circle cx="0" cy="0" r="${pinRadius}" fill="${pinColor}" stroke="#ffffff" stroke-width="2"/>
          <text x="0" y="4" font-size="${fontSize}" text-anchor="middle" fill="#ffffff">${b.is_featured ? '⭐' : '🛍️'}</text>
          <g transform="translate(14, -10)">
            <rect x="0" y="0" width="${Math.min(b.name.length * 8 + 25, 170)}" height="22" rx="6" fill="#ffffff" stroke="${pinColor}" stroke-width="1.5"/>
            <text x="6" y="15" font-family="'Outfit', sans-serif" font-weight="bold" font-size="${fontSize}" fill="#1e293b">${b.name}</text>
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
      const newScale = Math.min(Math.max(this.scale * zoomFactor, 0.18), 1.8);
      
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
    this.scale = Math.min(this.scale * 1.25, 1.8);
    this.updateTransform();
  }

  zoomOut() {
    this.scale = Math.max(this.scale * 0.8, 0.18);
    this.updateTransform();
  }

  resetView() {
    const contentW = this.currentMode === 'illustrated' ? this.posterWidth : 3600;
    const contentH = this.currentMode === 'illustrated' ? this.posterHeight : 2700;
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
