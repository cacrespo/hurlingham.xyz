# 🗺️ Hurlingham.xyz

Hub digital comunitario, directorio comercial, mapa interactivo estilizado y agenda de actividades para el partido de Hurlingham (Hurlingham Centro, Villa Tesei y William Morris).

---

## 📖 Especificación del Proyecto

La especificación completa, arquitectura, modelos de monetización e integración con IA se encuentran documentados en detalle en:
* [docs/SPECIFICATION.md](file:///home/carlos/Documents/github/hurlingham.xyz/docs/SPECIFICATION.md)

---

## 🎯 Pilares Principales

1. **Mapa Estilizado e Interactivo:** Cartografía limpia (Leaflet + CartoDB tiles) con delimitación de barrios y "Muro Comunitario" donde los vecinos pueden anclar mensajes, anécdotas y recomendaciones.
2. **Guía Comercial y de Servicios:** Directorio categorizado por rubro y localidad, con botones directos a WhatsApp y fichas destacadas.
3. **Noticias y Agenda Cultural:** Actualidad local y eventos de fin de semana con crawler inteligente asistido por IA.
4. **Ecosistema de Subdominios:** Integración con micrositios y catálogos de comercios (ej. `facu.hurlingham.xyz`).

---

## 🛠️ Stack Tecnológico

* **Backend:** Python con `uv`, Django 5 (Django Admin, ORM, comandos del crawler).
* **Frontend:** Tailwind CSS (mobile-first) + Leaflet.js con tiles personalizados.
* **Inteligencia Artificial:** LLMs para extracción estructurada de noticias locales y moderación de mensajes del mapa.
* **Infraestructura:** Docker / Docker Compose.
