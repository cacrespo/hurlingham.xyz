"""
Seeds realistic Hurlingham data for zones, categories, landmarks, businesses, messages, news, and events.
Usage:
    python manage.py seed_hurlingham_data
"""

from datetime import timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.directory.models import Business, Category, Zone
from apps.map_hub.models import Landmark, MapMessage
from apps.news.models import ActivityEvent, NewsArticle


class Command(BaseCommand):
    help = "Carga datos iniciales reales y detallados del partido de Hurlingham"

    def handle(self, *args, **options):
        self.stdout.write(self.style.NOTICE("🌱 Iniciando carga de datos detallados de Hurlingham..."))

        # 1. Zonas / Barrios
        zones_data = [
            {
                "name": "Hurlingham Centro",
                "slug": "hurlingham-centro",
                "locality": "hurlingham",
                "description": "Centro comercial y cívico del partido, eje comercial de Av. Jauretche y Av. Roca.",
                "center_lat": Decimal("-34.588500"),
                "center_lng": Decimal("-58.638500"),
            },
            {
                "name": "Barrio Inglés",
                "slug": "barrio-ingles",
                "locality": "hurlingham",
                "description": "Barrio histórico residencial fundado por ingenieros y empleados de ferrocarriles británicos.",
                "center_lat": Decimal("-34.591000"),
                "center_lng": Decimal("-58.641000"),
            },
            {
                "name": "Parque Johnston",
                "slug": "parque-johnston",
                "locality": "hurlingham",
                "description": "Zona residencial tranquila y arbolada en las inmediaciones del Hurlingham Club.",
                "center_lat": Decimal("-34.596000"),
                "center_lng": Decimal("-58.646000"),
            },
            {
                "name": "Villa Tesei (Centro Comercial Av. Vergara)",
                "slug": "villa-tesei",
                "locality": "tesei",
                "description": "Gran polo industrial y comercial del partido sobre la Avenida Gobernador Vergara.",
                "center_lat": Decimal("-34.612000"),
                "center_lng": Decimal("-58.634000"),
            },
            {
                "name": "William Morris (Estación y Centro)",
                "slug": "william-morris",
                "locality": "morris",
                "description": "Localidad obrera e histórica nacida alrededor del ferrocarril San Martín y Av. Villegas.",
                "center_lat": Decimal("-34.577000"),
                "center_lng": Decimal("-58.658000"),
            },
        ]

        zones_map = {}
        for z in zones_data:
            obj, _ = Zone.objects.update_or_create(slug=z["slug"], defaults=z)
            zones_map[z["slug"]] = obj

        self.stdout.write(self.style.SUCCESS(f"  ✓ {len(zones_data)} zonas y barrios cargados."))

        # 2. Categorías
        cats_data = [
            {"name": "Café & Pastelería", "slug": "cafe-pasteleria", "icon": "coffee", "badge_color": "amber", "order": 1},
            {"name": "Gastronomía & Bares", "slug": "gastronomia", "icon": "utensils", "badge_color": "rose", "order": 2},
            {"name": "Salud & Farmacias", "slug": "salud", "icon": "heart-pulse", "badge_color": "emerald", "order": 3},
            {"name": "Indumentaria & Calzado", "slug": "indumentaria", "icon": "shirt", "badge_color": "indigo", "order": 4},
            {"name": "Mascotas & Veterinaria", "slug": "mascotas", "icon": "dog", "badge_color": "cyan", "order": 5},
            {"name": "Servicios & Oficios", "slug": "servicios", "icon": "wrench", "badge_color": "slate", "order": 6},
            {"name": "Educación & Cursos", "slug": "educacion", "icon": "graduation-cap", "badge_color": "violet", "order": 7},
        ]

        cats_map = {}
        for c in cats_data:
            obj, _ = Category.objects.update_or_create(slug=c["slug"], defaults=c)
            cats_map[c["slug"]] = obj

        self.stdout.write(self.style.SUCCESS(f"  ✓ {len(cats_data)} categorías creadas."))

        # 3. Hitos Emblemáticos
        landmarks_data = [
            {
                "name": "Hurlingham Club",
                "slug": "hurlingham-club",
                "landmark_type": "deporte",
                "zone": zones_map["barrio-ingles"],
                "address": "Av. Julio A. Roca 1411, Hurlingham",
                "latitude": Decimal("-34.593600"),
                "longitude": Decimal("-58.643800"),
                "description": "Fundado en 1888. Club emblemático británico cuna del polo y el golf en Argentina, de donde toma nombre la ciudad.",
                "year_established": 1888,
                "icon_name": "trophy",
                "order": 1,
            },
            {
                "name": "Universidad Nacional de Hurlingham (UNAHUR)",
                "slug": "unahur",
                "landmark_type": "educacion",
                "zone": zones_map["hurlingham-centro"],
                "address": "Tte. Manuel Origone 151, Hurlingham",
                "latitude": Decimal("-34.594800"),
                "longitude": Decimal("-58.632200"),
                "description": "Universidad pública nacional creada en 2014. Motor educativo y de innovación con más de 30.000 estudiantes.",
                "year_established": 2014,
                "icon_name": "graduation-cap",
                "order": 2,
            },
            {
                "name": "Plaza John Ravenscroft",
                "slug": "plaza-ravenscroft",
                "landmark_type": "plaza",
                "zone": zones_map["hurlingham-centro"],
                "address": "Av. Julio A. Roca y Gral. O'Higgins, Hurlingham",
                "latitude": Decimal("-34.587800"),
                "longitude": Decimal("-58.638900"),
                "description": "La plaza central por excelencia de Hurlingham. Punto de encuentro vecinal, ferias de artesanos y actividades culturales.",
                "year_established": 1890,
                "icon_name": "trees",
                "order": 3,
            },
            {
                "name": "Estación Hurlingham (Línea San Martín)",
                "slug": "estacion-hurlingham-san-martin",
                "landmark_type": "transporte",
                "zone": zones_map["hurlingham-centro"],
                "address": "Av. Arturo Jauretche y Remedios de Escalada",
                "latitude": Decimal("-34.588800"),
                "longitude": Decimal("-58.637200"),
                "description": "Inaugurada en 1888 por el Ferrocarril Buenos Aires al Pacífico. Eje fundacional de la vida comercial urbana.",
                "year_established": 1888,
                "icon_name": "train",
                "order": 4,
            },
            {
                "name": "Estación Rubén Darío (Línea Urquiza)",
                "slug": "estacion-ruben-dario-urquiza",
                "landmark_type": "transporte",
                "zone": zones_map["hurlingham-centro"],
                "address": "Av. Vergara y Crucero General Belgrano",
                "latitude": Decimal("-34.583900"),
                "longitude": Decimal("-58.636000"),
                "description": "Estación nodal del Ferrocarril Urquiza que conecta Hurlingham con Federico Lacroze (Chacarita) y Campo de Mayo.",
                "year_established": 1908,
                "icon_name": "train",
                "order": 5,
            },
            {
                "name": "Estación William Morris (Línea San Martín)",
                "slug": "estacion-william-morris",
                "landmark_type": "transporte",
                "zone": zones_map["william-morris"],
                "address": "Av. Gral. Villegas y Potosí",
                "latitude": Decimal("-34.576800"),
                "longitude": Decimal("-58.657500"),
                "description": "Estación que da identidad y vida cotidiana a la localidad de William Morris en el noroeste del distrito.",
                "year_established": 1958,
                "icon_name": "train",
                "order": 6,
            },
            {
                "name": "Centro Cultural Leopoldo Marechal",
                "slug": "centro-cultural-marechal",
                "landmark_type": "cultural",
                "zone": zones_map["villa-tesei"],
                "address": "Av. Gobernador Vergara 2396, Villa Tesei",
                "latitude": Decimal("-34.611000"),
                "longitude": Decimal("-58.633800"),
                "description": "Principal espacio municipal de teatro, exposiciones de arte, cine y talleres artísticos para la comunidad.",
                "year_established": 1995,
                "icon_name": "theater",
                "order": 7,
            },
        ]

        for landmark_item in landmarks_data:
            Landmark.objects.update_or_create(slug=landmark_item["slug"], defaults=landmark_item)

        self.stdout.write(self.style.SUCCESS(f"  ✓ {len(landmarks_data)} hitos históricos cargados."))

        # 4. Negocios destacados
        businesses_data = [
            {
                "name": "Facu Juárez Downes Pastelería",
                "slug": "facu-pasteleria-artesanal",
                "category": cats_map["cafe-pasteleria"],
                "zone": zones_map["hurlingham-centro"],
                "address": "Av. Jauretche y O'Higgins, Hurlingham",
                "latitude": Decimal("-34.587500"),
                "longitude": Decimal("-58.638200"),
                "phone": "+54 11 5555-1234",
                "whatsapp": "5491155551234",
                "instagram": "facu.tortas",
                "subsite_url": "https://facu.hurlingham.xyz",
                "description": "Más de 20 años de repostería casera tradicional en Hurlingham. Rogel clásico con merengue italiano, tarta de coco con dulce de leche, ricota y más.",
                "hours_text": "Martes a Sábados 9:30 a 19:30 hs",
                "has_delivery": True,
                "is_featured": True,
                "is_verified": True,
                "is_active": True,
            },
            {
                "name": "Cervecería & Grill Ravenscroft",
                "slug": "cerveceria-ravenscroft",
                "category": cats_map["gastronomia"],
                "zone": zones_map["hurlingham-centro"],
                "address": "Av. Julio A. Roca 1230, Hurlingham",
                "latitude": Decimal("-34.589200"),
                "longitude": Decimal("-58.639800"),
                "phone": "+54 11 4665-9876",
                "whatsapp": "5491146659876",
                "instagram": "ravenscroft.beer",
                "description": "Cerveza artesanal tirada, hamburguesas caseras, papas con cheddar y mesas al aire libre frente a la arboleda.",
                "hours_text": "Miércoles a Domingos desde las 18:00 hs",
                "has_delivery": True,
                "is_featured": True,
                "is_verified": True,
                "is_active": True,
            },
            {
                "name": "Farmacia Central Jauretche",
                "slug": "farmacia-central-jauretche",
                "category": cats_map["salud"],
                "zone": zones_map["hurlingham-centro"],
                "address": "Av. Arturo Jauretche 1150, Hurlingham",
                "latitude": Decimal("-34.588100"),
                "longitude": Decimal("-58.637000"),
                "phone": "+54 11 4665-0101",
                "whatsapp": "5491146650101",
                "description": "Atención farmacéutica profesional, obras sociales, perfumería y turnos rotativos.",
                "hours_text": "Lunes a Sábados 8:30 a 20:30 hs",
                "has_delivery": True,
                "is_featured": False,
                "is_verified": True,
                "is_active": True,
            },
            {
                "name": "Pizzería La Parada Morris",
                "slug": "pizzeria-la-parada-morris",
                "category": cats_map["gastronomia"],
                "zone": zones_map["william-morris"],
                "address": "Av. Villegas 2100, William Morris",
                "latitude": Decimal("-34.577200"),
                "longitude": Decimal("-58.657000"),
                "whatsapp": "5491133334444",
                "description": "Pizzas a la piedra y al molde, empanadas caseras salteñas y fainá rellena.",
                "hours_text": "Todos los días 19:30 a 23:30 hs",
                "has_delivery": True,
                "is_featured": True,
                "is_verified": True,
                "is_active": True,
            },
            {
                "name": "Veterinaria & Pet Shop Tesei",
                "slug": "veterinaria-pet-shop-tesei",
                "category": cats_map["mascotas"],
                "zone": zones_map["villa-tesei"],
                "address": "Av. Gobernador Vergara 2840, Villa Tesei",
                "latitude": Decimal("-34.614000"),
                "longitude": Decimal("-58.633500"),
                "whatsapp": "5491188887777",
                "description": "Clínica veterinaria, vacunación, ecografías, peluquería canina y alimentos balanceados.",
                "hours_text": "Lunes a Viernes 9:00 a 19:00 hs",
                "has_delivery": True,
                "is_featured": False,
                "is_verified": True,
                "is_active": True,
            },
        ]

        for b in businesses_data:
            Business.objects.update_or_create(slug=b["slug"], defaults=b)

        self.stdout.write(self.style.SUCCESS(f"  ✓ {len(businesses_data)} comercios y servicios cargados."))

        # 5. Mensajes en el Mapa (Comunidad)
        messages_data = [
            {
                "author_name": "Martín de Jauretche",
                "category": "recuerdo",
                "message": "¡Acá en la Plaza Ravenscroft nos juntábamos todas las tardes después del cole en los 90 a tomar helado!",
                "latitude": Decimal("-34.587900"),
                "longitude": Decimal("-58.639100"),
                "zone": zones_map["hurlingham-centro"],
                "is_approved": True,
            },
            {
                "author_name": "Carla V.",
                "category": "recomendacion",
                "message": "Si pasan por Jauretche no dejen de probar las tortas de Facu, el Rogel es simplemente de otra galaxia.",
                "latitude": Decimal("-34.587600"),
                "longitude": Decimal("-58.638400"),
                "zone": zones_map["hurlingham-centro"],
                "is_approved": True,
            },
            {
                "author_name": "Sofi - Estudiante UNAHUR",
                "category": "historia",
                "message": "¡Primera graduada universitaria de mi familia gracias a la UNAHUR! Orgullo enorme por nuestra universidad pública.",
                "latitude": Decimal("-34.594600"),
                "longitude": Decimal("-58.632500"),
                "zone": zones_map["hurlingham-centro"],
                "is_approved": True,
            },
            {
                "author_name": "Vecinos de Morris",
                "category": "saludo",
                "message": "¡Aguante William Morris! El barrio con más corazón de zona oeste.",
                "latitude": Decimal("-34.576500"),
                "longitude": Decimal("-58.657800"),
                "zone": zones_map["william-morris"],
                "is_approved": True,
            },
        ]

        for m in messages_data:
            MapMessage.objects.get_or_create(
                author_name=m["author_name"],
                latitude=m["latitude"],
                longitude=m["longitude"],
                defaults=m,
            )

        self.stdout.write(self.style.SUCCESS(f"  ✓ {len(messages_data)} mensajes comunitarios anclados en el mapa."))

        # 6. Noticias Locales
        now = timezone.now()
        news_data = [
            {
                "title": "Feria de Productores y Artesanos Locales este fin de semana en Plaza Ravenscroft",
                "slug": "feria-productores-artesanos-plaza-ravenscroft",
                "summary": "Más de 40 emprendedores de Hurlingham, Morris y Tesei se reunirán con puestos de diseño, gastronomía típica, plantas y música acústica.",
                "content": "Este sábado y domingo la tradicional Plaza John Ravenscroft de Hurlingham se vestirá de fiesta con una nueva edición de la Feria Comunitaria. Habrá espectáculos para chicos a partir de las 16 hs y cierre musical a las 20 hs. Entrada libre y gratuita para toda la familia.",
                "source_name": "Cultura Hurlingham",
                "published_at": now - timedelta(hours=5),
                "is_published": True,
                "is_event": True,
                "zone": zones_map["hurlingham-centro"],
            },
            {
                "title": "La UNAHUR inauguró nuevos laboratorios de biotecnología e investigación",
                "slug": "unahur-inaugura-laboratorios-biotecnologia",
                "summary": "El rectorado presentó nuevo equipamiento de última generación destinado a proyectos de estudiantes de biotecnología e ingeniería ambiental.",
                "content": "Con la presencia de autoridades académicas y de la comunidad educativa, la Universidad Nacional de Hurlingham cortó las cintas de sus nuevos espacios de investigación en el predio Origone.",
                "source_name": "Prensa UNAHUR",
                "published_at": now - timedelta(days=1),
                "is_published": True,
                "zone": zones_map["hurlingham-centro"],
            },
            {
                "title": "Avanzan las obras de pavimentación y nuevas luminarias LED en William Morris",
                "slug": "obras-pavimentacion-luminarias-led-william-morris",
                "summary": "Los trabajos se concentran sobre los corredores principales para mejorar la seguridad vial y el tránsito del transporte público de pasajeros.",
                "content": "El plan integral de mejora urbana completó una nueva etapa en las calles de acceso a la estación William Morris, incorporando luminarias LED de bajo consumo.",
                "source_name": "Hurlingham Al Día",
                "published_at": now - timedelta(days=2),
                "is_published": True,
                "zone": zones_map["william-morris"],
            },
        ]

        for n in news_data:
            NewsArticle.objects.update_or_create(slug=n["slug"], defaults=n)

        self.stdout.write(self.style.SUCCESS(f"  ✓ {len(news_data)} noticias locales creadas."))

        # 7. Agenda de Actividades
        today = timezone.now().date()
        events_data = [
            {
                "title": "Feria de Artesanos & Shows Acústicos",
                "slug": "feria-artesanos-shows-acusticos",
                "date_start": today + timedelta(days=2),
                "time_str": "16:00 a 21:00 hs",
                "location_name": "Plaza Ravenscroft",
                "address": "Av. Julio A. Roca y Gral. O'Higgins",
                "zone": zones_map["hurlingham-centro"],
                "price_type": "gratis",
                "price_detail": "Entrada libre y gratuita",
                "description": "Paseo de compras al aire libre, foodtrucks y música en vivo con bandas locales.",
                "organizer": "Colectivo de Emprendedores de Hurlingham",
                "is_published": True,
            },
            {
                "title": "Noche de Teatro: 'Crónicas de Barrio'",
                "slug": "teatro-cronicas-de-barrio-marechal",
                "date_start": today + timedelta(days=5),
                "time_str": "20:30 hs",
                "location_name": "Centro Cultural Leopoldo Marechal",
                "address": "Av. Vergara 2396, Villa Tesei",
                "zone": zones_map["villa-tesei"],
                "price_type": "gratis",
                "price_detail": "Entrada gratuita (retirar 1h antes)",
                "description": "Obra teatral interpretada por el elenco municipal que recorre historias y mitos del Gran Buenos Aires.",
                "organizer": "Dirección de Cultura",
                "is_published": True,
            },
            {
                "title": "Taller Abierto de Huerta Comunitaria y Compostaje",
                "slug": "taller-huerta-comunitaria-unahur",
                "date_start": today + timedelta(days=7),
                "time_str": "10:00 a 13:00 hs",
                "location_name": "UNAHUR (Sede Origone)",
                "address": "Tte. Manuel Origone 151, Hurlingham",
                "zone": zones_map["hurlingham-centro"],
                "price_type": "gratis",
                "price_detail": "Gratuito con inscripción previa",
                "description": "Capacitación práctica para armar huertas urbanas en balcones y jardines.",
                "organizer": "UNAHUR Verde",
                "is_published": True,
            },
        ]

        for e in events_data:
            ActivityEvent.objects.update_or_create(slug=e["slug"], defaults=e)

        self.stdout.write(self.style.SUCCESS(f"  ✓ {len(events_data)} eventos de agenda creados."))

        self.stdout.write(self.style.SUCCESS("✨ ¡Carga inicial completa con éxito! Hurlingham.xyz listo con datos reales y detallados."))
