"""
Seeds verified Hurlingham structural data: canonical zones, base categories, and OSM-verified landmarks.
No simulated messages, fake businesses, or mock events are created.
Usage:
    python manage.py seed_hurlingham_data
"""

from decimal import Decimal

from django.core.management.base import BaseCommand

from apps.directory.models import Category, Zone
from apps.map_hub.models import Landmark


class Command(BaseCommand):
    help = "Carga datos estructurales reales y verificados del partido de Hurlingham (zonas, rubros e hitos OSM)"

    def handle(self, *args, **options):
        self.stdout.write(self.style.NOTICE("🌱 Iniciando carga de datos detallados de Hurlingham..."))

        # 1. Zonas del Partido (Las 3 zonas oficiales para todo el sitio)
        zones_data = [
            {
                "name": "Hurlingham",
                "slug": "hurlingham",
                "locality": "hurlingham",
                "description": "Centro cívico, comercial e histórico del partido. Ejes de Av. Jauretche, Av. Roca, UNAHUR y Hurlingham Club.",
                "center_lat": Decimal("-34.588500"),
                "center_lng": Decimal("-58.638500"),
            },
            {
                "name": "Villa Tesei",
                "slug": "villa-tesei",
                "locality": "tesei",
                "description": "Gran polo comercial, cultural e industrial del partido sobre la Avenida Gobernador Vergara y Centro Cultural Marechal.",
                "center_lat": Decimal("-34.612000"),
                "center_lng": Decimal("-58.634000"),
            },
            {
                "name": "W. C. Morris",
                "slug": "morris",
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

        self.stdout.write(self.style.SUCCESS(f"  ✓ {len(zones_data)} zonas cargadas (Hurlingham, Villa Tesei, W. C. Morris)."))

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
                "zone": zones_map["hurlingham"],
                "address": "Av. Julio A. Roca 1411, Hurlingham",
                "latitude": Decimal("-34.583066"),
                "longitude": Decimal("-58.629034"),
                "description": "Fundado en 1888. Club emblemático británico cuna del polo y el golf en Argentina, de donde toma nombre la ciudad.",
                "year_established": 1888,
                "icon_name": "trophy",
                "order": 1,
            },
            {
                "name": "Universidad Nacional de Hurlingham (UNAHUR)",
                "slug": "unahur",
                "landmark_type": "educacion",
                "zone": zones_map["villa-tesei"],
                "address": "Av. Tte. Manuel Origone 151, Villa Tesei",
                "latitude": Decimal("-34.618578"),
                "longitude": Decimal("-58.638099"),
                "description": "Universidad pública nacional creada en 2014. Motor educativo y de innovación con más de 45.000 estudiantes.",
                "year_established": 2014,
                "icon_name": "graduation-cap",
                "order": 2,
            },
            {
                "name": "Plaza John Ravenscroft",
                "slug": "plaza-ravenscroft",
                "landmark_type": "plaza",
                "zone": zones_map["hurlingham"],
                "address": "Av. Julio A. Roca y O'Brien, Hurlingham",
                "latitude": Decimal("-34.590085"),
                "longitude": Decimal("-58.628063"),
                "description": "La plaza central por excelencia de Hurlingham. Punto de encuentro vecinal, ferias de artesanos y actividades culturales.",
                "year_established": 1890,
                "icon_name": "trees",
                "order": 3,
            },
            {
                "name": "Estación Hurlingham (Línea San Martín)",
                "slug": "estacion-hurlingham-san-martin",
                "landmark_type": "transporte",
                "zone": zones_map["hurlingham"],
                "address": "Av. Arturo Jauretche y Remedios de Escalada, Hurlingham",
                "latitude": Decimal("-34.591119"),
                "longitude": Decimal("-58.632303"),
                "description": "Inaugurada en 1888 por el Ferrocarril Buenos Aires al Pacífico. Eje fundacional de la vida comercial urbana.",
                "year_established": 1888,
                "icon_name": "train",
                "order": 4,
            },
            {
                "name": "Estación Rubén Darío (Línea Urquiza)",
                "slug": "estacion-ruben-dario-urquiza",
                "landmark_type": "transporte",
                "zone": zones_map["hurlingham"],
                "address": "Av. Julio A. Roca y Crucero Gral. Belgrano, Hurlingham",
                "latitude": Decimal("-34.587541"),
                "longitude": Decimal("-58.629851"),
                "description": "Estación nodal del Ferrocarril Urquiza que conecta Hurlingham con Federico Lacroze (Chacarita) y Campo de Mayo.",
                "year_established": 1908,
                "icon_name": "train",
                "order": 5,
            },
            {
                "name": "Estación W. C. Morris (Línea San Martín)",
                "slug": "estacion-william-morris",
                "landmark_type": "transporte",
                "zone": zones_map["morris"],
                "address": "Gral. Conrado Villegas y Potosí, W. C. Morris",
                "latitude": Decimal("-34.578351"),
                "longitude": Decimal("-58.656781"),
                "description": "Estación que da identidad y vida cotidiana a la localidad de W. C. Morris en el noroeste del distrito.",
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
                "latitude": Decimal("-34.614366"),
                "longitude": Decimal("-58.635111"),
                "description": "Principal espacio municipal de teatro, exposiciones de arte, cine y talleres artísticos para la comunidad.",
                "year_established": 1995,
                "icon_name": "theater",
                "order": 7,
            },
            {
                "name": "Estación Ejército de los Andes (Línea Urquiza)",
                "slug": "estacion-ejercito-de-los-andes",
                "landmark_type": "transporte",
                "zone": zones_map["hurlingham"],
                "address": "Av. Julio A. Roca y Av. Gdor. Valentín Vergara, Hurlingham",
                "latitude": Decimal("-34.580218"),
                "longitude": Decimal("-58.640346"),
                "description": "Estación del Ferrocarril Urquiza en el corredor norte de Hurlingham.",
                "year_established": 1912,
                "icon_name": "train",
                "order": 8,
            },
            {
                "name": "Estación Juan B. de La Salle (Línea Urquiza)",
                "slug": "estacion-juan-b-de-la-salle",
                "landmark_type": "transporte",
                "zone": zones_map["morris"],
                "address": "Cno. del Buen Ayre y Av. Roca, W. C. Morris",
                "latitude": Decimal("-34.573301"),
                "longitude": Decimal("-58.645580"),
                "description": "Estación del Ferrocarril Urquiza en el acceso norte del distrito, cercana al límite con Campo de Mayo.",
                "year_established": 1914,
                "icon_name": "train",
                "order": 9,
            },
            {
                "name": "Estación Jorge Newbery (Línea Urquiza)",
                "slug": "estacion-jorge-newbery",
                "landmark_type": "transporte",
                "zone": zones_map["hurlingham"],
                "address": "Av. Roca y Arroyo Morón, Hurlingham",
                "latitude": Decimal("-34.587856"),
                "longitude": Decimal("-58.621030"),
                "description": "Estación del Ferrocarril Urquiza en el límite este de Hurlingham.",
                "year_established": 1914,
                "icon_name": "train",
                "order": 10,
            },
        ]

        for landmark_item in landmarks_data:
            Landmark.objects.update_or_create(slug=landmark_item["slug"], defaults=landmark_item)

        self.stdout.write(self.style.SUCCESS(f"  ✓ {len(landmarks_data)} hitos reales verificados (OSM) cargados."))
        self.stdout.write(self.style.SUCCESS("✨ ¡Carga estructural completada sin datos simulados!"))
