# 🗺️ Hurlingham.xyz — Blueprint & Documento de Especificación

> **Visión:** Hub digital comunitario, guía comercial y portal de actualidad para el partido de Hurlingham (Hurlingham Centro, Villa Tesei y William Morris), con un mapa interactivo estilizado y participativo como eje central, y un ecosistema de subdominios (`facu.hurlingham.xyz`).

---

## 1. El Mapa Estilizado de Hurlingham (Eje Central)

A diferencia del típico mapa de Google Maps (plano, saturado de información corporativa y sin personalidad), el mapa de **hurlingham.xyz** tendrá una identidad visual propia, cuidada y de alto impacto.

### 1.1 Estética Visual & Motor Cartográfico
* **Motor:** **Leaflet.js** (ligero, ultra rápido, compatible con mobile).
* **Capa base (Tiles estilizados):**
  * Opción recomendada: **CartoDB Positron / Stadia Alidade Smooth** para modo diurno (estilo editorial blanco/gris suave que resalta los puntos clave y zonas) y **CartoDB Dark Matter** para modo nocturno.
  * Paleta de colores personalizada con la identidad del sitio (tonos verde bosque, acentos dorados/ámbar).
* **Capas poligonales (GeoJSON):**
  * División por localidades y barrios históricos: **Hurlingham Centro**, **Villa Tesei**, **William Morris**, **Barrio Mitre**, **Parque Johnston**, **San Alberto**, **El Trébol**.
  * Al hacer *hover* o clic sobre un barrio: contorno sutilmente iluminado y resumen rápido de comercios y novedades de esa zona.
* **Hitos e ilustraciones:**
  * Pines especiales ilustrados para sitios emblemáticos: *UNAHUR, Estación Hurlingham (San Martín), Estación Hurlingham (Urquiza), Hurlingham Club, Plaza Ravenscroft, Centro Leopoldo Marechal, Estación William Morris*.

### 1.2 Capas Interactivas
1. **Capa Comercios:** Pines clasificados por categoría (Gastronomía, Indumentaria, Salud, Servicios) con popup interactivo y botón directo a WhatsApp.
2. **Capa "El Muro del Mapa" (Mensajes Comunitarios):**
   * Cualquier vecino o visitante puede hacer clic en una esquina o plaza y dejar un mensaje anclado.
   * Tipos de pines: 💬 Mensaje/Saludo, 💡 Recomendación, 📜 Historia/Anécdota, 🐶 Aviso barrial.
   * Visualización con avatares o globitos de diálogo flotantes.

---

## 2. Directorio Comercial y Servicios Locales

### 2.1 Estructura de Ficha de Negocio
* Nombre comercial y categoría/subcategoría.
* Dirección, barrio y coordenadas en el mapa.
* Botón de contacto directo por **WhatsApp** (con mensaje preconfigurado).
* Enlaces a redes sociales (Instagram, web, menú digital).
* Horarios de atención y disponibilidad de delivery.
* Galería de fotos o productos destacados.

### 2.2 Estrategia de Onboarding
* Carga administrativa propia desde el backoffice.
* Formulario simple para comerciantes ("Sumá tu negocio").
* **Asistencia por IA:** El comerciante o admin solo ingresa el link de Instagram o Google Maps y la IA autocompleta la ficha comercial.

---

## 3. Portal de Noticias y Agenda de Actividades

### 3.1 Noticias Locales
* Curaduría de noticias del partido clasificadas por localidad (Hurlingham, Tesei, Morris) y temática (Cultura, Obras, Seguridad, Sociedad, Deportes).
* Formato ágil de lectura (resumen claro de 2 o 3 párrafos + link a la fuente original).

### 3.2 Agenda Cultural y de Eventos
* Calendario interactivo y vista feed: *"Hoy"*, *"Este fin de semana"*, *"Gratis"*, *"Con chicos"*.
* Filtro por lugar/espacio (plazas, UNAHUR, centros culturales, teatros).

---

## 4. El Rol de la Inteligencia Artificial (IA)

| Área | Aplicación de IA | Beneficio |
| :--- | :--- | :--- |
| **Crawler de Noticias** | Scraping periódico de medios de la zona (RSS/HTML) + procesamiento con LLM para extraer título, resumen, barrio y detectar eventos con fecha y lugar. | Carga automática de borradores listos para publicar sin redactar todo a mano. |
| **Moderación del Mapa** | Análisis en tiempo real de los mensajes enviados por visitantes (filtro de spam, insultos, contenido tóxico) y clasificación temática automática. | Publicación instantánea y segura para el visitante sin riesgo de vandalismo. |
| **Onboarding de Comercios** | Extracción estructurada de perfiles a partir de bio de Instagram o URLs públicas. | Fichas completadas en 5 segundos. |
| **Resumen Semanal** | Generación automática semanal de *"Qué hacer este finde en Hurlingham"* para newsletter o canal de WhatsApp. | Difusión recurrente sin esfuerzo manual. |

---

## 5. Modelo de Negocio y Monetización

1. **Directorio Freemium:**
   * Ficha básica gratuita (asegura que el directorio siempre esté poblado).
   * Plan destacado (abono mensual accesible vía Mercado Pago): pin dorado en el mapa, botón WhatsApp destacado, primeros lugares en búsquedas.
2. **Micrositios en Subdominios (Modelo "Facu"):**
   * Desarrollo y hosting de landings mobile-first para negocios sin web (ej. `veterinaria.hurlingham.xyz`).
3. **Auspicios & Espacios Patrocinados:**
   * Empresas consolidadas de la zona (inmobiliarias, clínicas, concesionarias, colegios) auspiciando secciones fijas como la agenda de fin de semana.

---

## 6. Arquitectura Técnica Propuesta

* **Lenguaje & Entorno:** Python 3.11+ gestionado con **`uv`**.
* **Framework Backend:** **Django 5**
  * *Django Admin:* Gestión inmediata de comercios, noticias, eventos y moderación de mensajes del mapa.
  * *Django ORM:* Manejo de modelos relacionales (SQLite para desarrollo local, PostgreSQL para producción).
  * *Management Commands:* Tareas programadas del crawler (`python manage.py run_crawler`).
* **Frontend:**
  * **Tailwind CSS** (idéntico al look & feel moderno, rápido y mobile-first de `facu_site`).
  * **Leaflet.js + CartoDB tiles** para la vista cartográfica estilizada.
* **Integración IA:**
  * Llamadas a API (Gemini / Claude / OpenAI) vía cliente liviano o **Pydantic-AI** para parsing estructurado de noticias y moderación.
* **Infraestructura:**
  * Docker & Docker Compose (alineado con `cacrespo.xyz` y `facu_site`).

---

## 7. Fases de Desarrollo

* [ ] **Fase 1 (MVP - Cimientos & Mapa Estilizado):**
  * Inicialización del proyecto Django con `uv`, Tailwind y templates base.
  * Modelo de datos: Comercios, Zonas/Barrios, Categorías y Mensajes del Mapa.
  * Implementación de la vista interactiva con el mapa estilizado de Hurlingham y formulario para anclar mensajes.
  * Filtro automático básico de moderación para mensajes.
* [ ] **Fase 2 (Directorio Comercial & Noticias):**
  * Vistas de directorio con buscador y filtros por barrio/rubro.
  * Sección de noticias locales y agenda de actividades.
  * Integración con subdominios (`facu.hurlingham.xyz`).
* [ ] **Fase 3 (Automatización con IA & Crawler):**
  * Script/comando de crawler de noticias locales con extracción estructurada por IA.
  * Generador de agendas para canales de difusión.
