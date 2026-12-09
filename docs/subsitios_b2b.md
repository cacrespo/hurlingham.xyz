# Guía Operativa — Subsitios `*.hurlingham.xyz` y Métricas B2B

Estándar de alta y seguimiento de valor para comercios, emprendimientos y profesionales que contratan presencia digital oficial en `hurlingham.xyz` (siguiendo el caso de referencia `https://facu.hurlingham.xyz/`).

## 1. Alta rápida de un nuevo subsitio `<negocio>.hurlingham.xyz`

1. **DNS en Cloudflare:**
   - Crear registro `A` (o `CNAME`) `<negocio>` → IP del VPS (Proxied ON).
   - Configurar Origin Rule / puerto dedicado en el VPS (siguiendo el esquema de puertos de producción).
2. **Ficha en `hurlingham.xyz` (Django Admin → Comercios y Negocios):**
   - `subsite_url`: `https://<negocio>.hurlingham.xyz/`
   - `verification_status`: `Confirmado por el titular` (`owner`)
   - `verified_at`: fecha actual
   - `is_featured`: `True` (si corresponde al plan contratado)
   - `whatsapp`: formato `54911XXXXXXXX`
   - `instagram`: sin `@`
3. **Qué activa automáticamente en el portal:**
   - Badge **`✨ Sitio .hurlingham.xyz`** en `/buscar/`, `/guia/<slug>/` y `/mapa/`.
   - Botón destacado **`✨ Visitar Sitio Oficial`** en la ficha y en el mapa.
   - Inclusión en `/sitemap.xml` y datos estructurados `JSON-LD` (`LocalBusiness` con `sameAs`).

## 2. Cómo consultar y compartir métricas mensuales con el comerciante

Todos los botones de contacto salientes (`/ir/<slug>/<canal>/` y ping `tel:`) se contabilizan de forma agregada en **`BusinessClickMetric`** (sin cookies, sin IPs y filtrando bots conocidos como Googlebot):

- **En Django Admin → Comercios y Negocios:** la columna **`Clics este mes`** muestra el total acumulado del mes vigente; al abrir la ficha del comercio se ve el desglose mensual por canal (`💬 WhatsApp`, `📞 Teléfono`, `🌐 Sitio web / Subsitio`, `📸 Instagram`).
- **En Django Admin → Métricas mensuales de clics (B2B):** permite filtrar por mes, canal, localidad o rubro para armar un reporte simple para el titular (*"En diciembre Hurlingham.xyz derivó X clics a tu WhatsApp, Y llamadas y Z visitas a tu sitio"*).
