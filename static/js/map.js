/**
 * Hurlingham.xyz — Stylized Interactive Map
 * Controls Leaflet map, custom CartoDB tiles, GeoJSON zone layers,
 * landmark markers, business cards, and visitor community pins.
 */

let map;
let baseTileLayer;
let zonesLayer;
let landmarksLayer;
let businessesLayer;
let messagesLayer;
let tempPinMarker = null;

// Hurlingham center coordinates and bounds
const HURLINGHAM_CENTER = [-34.5920, -58.6400];
const HURLINGHAM_BOUNDS = [
  [-34.6350, -58.6850], // Sudoeste
  [-34.5600, -58.5950]  // Noreste
];

// CartoDB tile URLs
const TILES_LIGHT = 'https://{s}.basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}{r}.png';
const TILES_DARK = 'https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png';
const TILE_ATTRIB = '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> &copy; <a href="https://carto.com/attributions">CARTO</a>';

function isDarkMode() {
  return document.documentElement.getAttribute('data-bs-theme') === 'dark';
}

function initHurlinghamMap() {
  const mapElement = document.getElementById('hurlingham-map');
  if (!mapElement) return;

  // Initialize Map
  map = L.map('hurlingham-map', {
    center: HURLINGHAM_CENTER,
    zoom: 14,
    minZoom: 13,
    maxZoom: 18,
    maxBounds: HURLINGHAM_BOUNDS,
    maxBoundsViscosity: 0.8,
    zoomControl: false,
  });

  // Zoom control top-right
  L.control.zoom({ position: 'topright' }).addTo(map);

  // Set Base Tile
  updateTileTheme();

  // Create Layer Groups
  zonesLayer = L.layerGroup().addTo(map);
  landmarksLayer = L.layerGroup().addTo(map);
  businessesLayer = L.layerGroup().addTo(map);
  messagesLayer = L.layerGroup().addTo(map);

  // Load Layers
  loadZonePolygons();
  loadMapData();

  // Map Click Event to Drop Community Message Pin
  map.on('click', function (e) {
    onMapClick(e.latlng);
  });
}

function updateTileTheme() {
  if (baseTileLayer) {
    map.removeLayer(baseTileLayer);
  }
  const tileUrl = isDarkMode() ? TILES_DARK : TILES_LIGHT;
  baseTileLayer = L.tileLayer(tileUrl, {
    attribution: TILE_ATTRIB,
    subdomains: 'abcd',
    maxZoom: 19,
  }).addTo(map);
}

// Load GeoJSON Boundaries of Hurlingham, Tesei, and Morris
function loadZonePolygons() {
  fetch('/static/data/hurlingham_zones.geojson')
    .then(res => res.json())
    .then(data => {
      L.geoJSON(data, {
        style: function (feature) {
          const isDark = isDarkMode();
          return {
            color: feature.properties.color || '#059669',
            weight: 2,
            opacity: 0.7,
            fillColor: feature.properties.color || '#059669',
            fillOpacity: isDark ? 0.08 : 0.05,
            dashArray: '4, 4',
          };
        },
        onEachFeature: function (feature, layer) {
          layer.bindTooltip(`<strong>${feature.properties.name}</strong>`, {
            permanent: false,
            direction: 'center',
            className: 'zone-tooltip bg-white/90 dark:bg-slate-900/90 text-xs px-2 py-1 rounded shadow border',
          });

          layer.on('mouseover', function () {
            layer.setStyle({ fillOpacity: 0.18, weight: 3 });
          });
          layer.on('mouseout', function () {
            layer.setStyle({ fillOpacity: isDarkMode() ? 0.08 : 0.05, weight: 2 });
          });
        }
      }).addTo(zonesLayer);
    })
    .catch(err => console.warn('GeoJSON zonas no cargado:', err));
}

// Load all API elements: Landmarks, Businesses, Messages
function loadMapData() {
  fetch('/mapa/api/data/')
    .then(res => res.json())
    .then(data => {
      if (data.status !== 'success') return;

      // 1. Render Landmarks (Hitos)
      data.landmarks.forEach(l => {
        const landmarkIcon = L.divIcon({
          className: 'custom-pin landmark-pin',
          html: `<div class="w-9 h-9 rounded-full bg-emerald-600 text-white flex items-center justify-center border-2 border-white dark:border-slate-800 shadow-md">
                   <span class="text-sm">🏛️</span>
                 </div>`,
          iconSize: [36, 36],
          iconAnchor: [18, 18],
          popupAnchor: [0, -20],
        });

        const marker = L.marker([l.lat, l.lng], { icon: landmarkIcon });
        marker.bindPopup(`
          <div class="p-2 max-w-xs">
            <span class="text-[10px] uppercase font-bold tracking-wider px-2 py-0.5 rounded-full bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300">
              ${l.type_display}
            </span>
            <h4 class="font-bold text-base mt-1.5 text-slate-900 dark:text-white">${l.name}</h4>
            ${l.year ? `<p class="text-xs text-slate-500 mb-1">Fundado en ${l.year}</p>` : ''}
            <p class="text-xs text-slate-600 dark:text-slate-300 mt-1 leading-relaxed">${l.description}</p>
            <p class="text-[11px] text-slate-400 mt-2 flex items-center gap-1">📍 ${l.address}</p>
          </div>
        `, { className: 'custom-leaflet-popup' });

        landmarksLayer.addLayer(marker);
      });

      // 2. Render Businesses
      data.businesses.forEach(b => {
        const isFeatured = b.is_featured;
        const pinBg = isFeatured ? 'bg-amber-500' : 'bg-indigo-600';
        const businessIcon = L.divIcon({
          className: 'custom-pin business-pin',
          html: `<div class="w-8 h-8 rounded-full ${pinBg} text-white flex items-center justify-center border-2 border-white dark:border-slate-800 shadow-md">
                   <span class="text-xs">${isFeatured ? '⭐' : '🛍️'}</span>
                 </div>`,
          iconSize: [32, 32],
          iconAnchor: [16, 16],
          popupAnchor: [0, -18],
        });

        const marker = L.marker([b.lat, b.lng], { icon: businessIcon });
        
        let actionsHtml = '';
        if (b.whatsapp_url) {
          actionsHtml += `
            <a href="${b.whatsapp_url}" target="_blank" rel="noopener" class="inline-flex items-center justify-center gap-1.5 w-full bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold py-1.5 px-3 rounded-lg shadow-sm transition">
              <span>💬</span> Pedir por WhatsApp
            </a>`;
        }
        if (b.subsite_url) {
          actionsHtml += `
            <a href="${b.subsite_url}" target="_blank" rel="noopener" class="inline-flex items-center justify-center gap-1.5 w-full mt-1.5 bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 dark:hover:bg-slate-700 text-slate-800 dark:text-slate-200 text-xs font-semibold py-1.5 px-3 rounded-lg border border-slate-300 dark:border-slate-700 transition">
              <span>🍰</span> Ver Sitio / Catálogo
            </a>`;
        }

        marker.bindPopup(`
          <div class="p-2 max-w-xs">
            <div class="flex items-center justify-between gap-2">
              <span class="text-[10px] uppercase font-bold tracking-wider px-2 py-0.5 rounded-full bg-indigo-100 text-indigo-800 dark:bg-indigo-950 dark:text-indigo-300">
                ${b.category}
              </span>
              ${b.has_delivery ? '<span class="text-[10px] text-emerald-600 font-semibold">🛵 Delivery</span>' : ''}
            </div>
            <h4 class="font-bold text-base mt-1.5 text-slate-900 dark:text-white">${b.name}</h4>
            <p class="text-xs text-slate-600 dark:text-slate-300 mt-1 leading-relaxed">${b.description || ''}</p>
            ${b.hours ? `<p class="text-[11px] text-slate-500 mt-1">🕒 ${b.hours}</p>` : ''}
            <p class="text-[11px] text-slate-400 mt-0.5">📍 ${b.address} (${b.zone})</p>
            <div class="mt-3">
              ${actionsHtml}
            </div>
          </div>
        `, { className: 'custom-leaflet-popup' });

        businessesLayer.addLayer(marker);
      });

      // 3. Render Community Messages
      data.messages.forEach(m => {
        addMessageMarkerToMap(m);
      });
    })
    .catch(err => console.error('Error cargando datos del mapa:', err));
}

function addMessageMarkerToMap(m, animate = false) {
  const iconEmoji = m.category === 'recuerdo' ? '📜' : m.category === 'recomendacion' ? '💡' : m.category === 'aviso' ? '📢' : '💬';
  
  const messageIcon = L.divIcon({
    className: `custom-pin message-pin ${animate ? 'animate-pin-drop' : ''}`,
    html: `<div class="px-2.5 py-1 rounded-full bg-white dark:bg-slate-800 border-2 border-emerald-500 shadow-md text-slate-800 dark:text-slate-100 flex items-center gap-1 text-xs font-medium cursor-pointer">
             <span>${iconEmoji}</span>
             <span class="max-w-[120px] truncate">${m.author}</span>
           </div>`,
    iconSize: [120, 28],
    iconAnchor: [60, 14],
    popupAnchor: [0, -18],
  });

  const marker = L.marker([m.lat, m.lng], { icon: messageIcon });
  marker.bindPopup(`
    <div class="p-2.5 max-w-xs">
      <div class="flex items-center justify-between mb-1">
        <span class="text-[10px] font-bold text-emerald-600 uppercase tracking-wider">${m.category_display}</span>
        <span class="text-[10px] text-slate-400">${m.created_at}</span>
      </div>
      <p class="text-sm text-slate-800 dark:text-slate-100 italic leading-snug">"${m.message}"</p>
      <p class="text-xs font-semibold text-slate-500 dark:text-slate-400 mt-2 text-right">— ${m.author}</p>
    </div>
  `, { className: 'custom-leaflet-popup' });

  messagesLayer.addLayer(marker);
}

// When visitor clicks on map
function onMapClick(latlng) {
  // Set coordinates in modal
  document.getElementById('pin-lat').value = latlng.lat.toFixed(6);
  document.getElementById('pin-lng').value = latlng.lng.toFixed(6);
  document.getElementById('coords-preview').innerText = `${latlng.lat.toFixed(5)}, ${latlng.lng.toFixed(5)}`;

  // Show temporary marker
  if (tempPinMarker) {
    map.removeLayer(tempPinMarker);
  }
  tempPinMarker = L.circleMarker(latlng, {
    radius: 8,
    color: '#059669',
    fillColor: '#10b981',
    fillOpacity: 0.8,
  }).addTo(map);

  // Open modal
  const modal = document.getElementById('pin-message-modal');
  if (modal) {
    modal.classList.remove('hidden');
    modal.classList.add('flex');
  }
}

function closePinModal() {
  const modal = document.getElementById('pin-message-modal');
  if (modal) {
    modal.classList.add('hidden');
    modal.classList.remove('flex');
  }
  if (tempPinMarker) {
    map.removeLayer(tempPinMarker);
    tempPinMarker = null;
  }
}

// Submit community pin via AJAX
function submitCommunityPin(event) {
  event.preventDefault();

  const authorName = document.getElementById('pin-author').value.trim() || 'Vecino/a anónimo/a';
  const category = document.getElementById('pin-category').value;
  const message = document.getElementById('pin-message').value.trim();
  const lat = parseFloat(document.getElementById('pin-lat').value);
  const lng = parseFloat(document.getElementById('pin-lng').value);

  if (!message) {
    alert('Por favor escribí un mensaje para anclar en el mapa.');
    return;
  }

  const payload = {
    author_name: authorName,
    category: category,
    message: message,
    latitude: lat,
    longitude: lng,
  };

  // Get CSRF Token
  const csrfToken = document.querySelector('[name=csrfmiddlewaretoken]')?.value || '';

  fetch('/mapa/api/post-message/', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'X-CSRFToken': csrfToken,
    },
    body: JSON.stringify(payload),
  })
    .then(res => res.json())
    .then(data => {
      if (data.status === 'success') {
        closePinModal();
        document.getElementById('pin-message').value = '';
        addMessageMarkerToMap(data.item, true);
        map.setView([lat, lng], 15, { animate: true });
        showToast('¡Tu mensaje fue anclado con éxito en el mapa de Hurlingham!');
      } else {
        alert(data.message || 'Error al guardar el mensaje.');
      }
    })
    .catch(err => {
      console.error(err);
      alert('Ocurrió un error de conexión al enviar el mensaje.');
    });
}

// Filter layers toggle
function filterMapLayer(layerName, buttonEl) {
  // Update button active state
  document.querySelectorAll('.filter-pill').forEach(btn => {
    btn.classList.remove('bg-emerald-600', 'text-white');
    btn.classList.add('bg-white', 'dark:bg-slate-800', 'text-slate-700', 'dark:text-slate-300');
  });
  if (buttonEl) {
    buttonEl.classList.remove('bg-white', 'dark:bg-slate-800', 'text-slate-700', 'dark:text-slate-300');
    buttonEl.classList.add('bg-emerald-600', 'text-white');
  }

  if (layerName === 'all') {
    map.addLayer(landmarksLayer);
    map.addLayer(businessesLayer);
    map.addLayer(messagesLayer);
  } else if (layerName === 'businesses') {
    map.removeLayer(landmarksLayer);
    map.addLayer(businessesLayer);
    map.removeLayer(messagesLayer);
  } else if (layerName === 'landmarks') {
    map.addLayer(landmarksLayer);
    map.removeLayer(businessesLayer);
    map.removeLayer(messagesLayer);
  } else if (layerName === 'messages') {
    map.removeLayer(landmarksLayer);
    map.removeLayer(businessesLayer);
    map.addLayer(messagesLayer);
  }
}

// Quick jump to zones
function jumpToZone(locality) {
  if (locality === 'hurlingham') {
    map.flyTo([-34.5885, -58.6385], 15, { duration: 1.2 });
  } else if (locality === 'tesei') {
    map.flyTo([-34.6120, -58.6340], 15, { duration: 1.2 });
  } else if (locality === 'morris') {
    map.flyTo([-34.5770, -58.6580], 15, { duration: 1.2 });
  }
}

function showToast(msg) {
  const toast = document.createElement('div');
  toast.className = 'fixed bottom-5 right-5 z-[99999] bg-emerald-600 text-white px-4 py-3 rounded-xl shadow-xl flex items-center gap-2 text-sm font-medium animate-bounce';
  toast.innerHTML = `<span>✨</span> <span>${msg}</span>`;
  document.body.appendChild(toast);
  setTimeout(() => toast.remove(), 4000);
}

document.addEventListener('DOMContentLoaded', () => {
  initHurlinghamMap();
});
