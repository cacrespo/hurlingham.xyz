"""
Command to crawl news and events from local Hurlingham sources.
Usage:
    python manage.py crawl_news [--dry-run]
"""

import httpx
from bs4 import BeautifulSoup
from django.core.management.base import BaseCommand

SAMPLE_LOCAL_FEEDS = [
    {
        "source": "Municipio de Hurlingham",
        "url": "https://www.hurlingham.gob.ar/noticias/",
        "default_zone": "hurlingham",
    },
    {
        "source": "UNAHUR Noticias",
        "url": "https://unahur.edu.ar/noticias/",
        "default_zone": "hurlingham",
    },
]


class Command(BaseCommand):
    help = "Rastrea y estructura noticias y novedades de medios locales de Hurlingham"

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Simula la extracción sin guardar en la base de datos",
        )

    def handle(self, *args, **options):
        dry_run = options["dry_run"]
        if dry_run:
            self.stdout.write(self.style.WARNING("Modo simulación (--dry-run) activado: no se guardarán cambios."))
        self.stdout.write(self.style.NOTICE("🔍 Iniciando rastreo de fuentes locales de Hurlingham..."))

        total_extracted = 0

        # Crawl each feed
        for feed in SAMPLE_LOCAL_FEEDS:
            source_name = feed["source"]
            url = feed["url"]
            self.stdout.write(f"  -> Conectando a {source_name} ({url})...")

            try:
                with httpx.Client(timeout=10.0, follow_redirects=True) as client:
                    resp = client.get(url, headers={"User-Agent": "HurlinghamXYZ-Crawler/1.0"})
                    if resp.status_code == 200:
                        soup = BeautifulSoup(resp.text, "html.parser")
                        # Look for articles or headings
                        articles = soup.find_all(["article", "h2", "h3"])[:5]
                        self.stdout.write(self.style.SUCCESS(f"    ✓ Respuesta OK. Encontrados {len(articles)} elementos candidatos."))
                    else:
                        self.stdout.write(self.style.WARNING(f"    ! Respuesta HTTP {resp.status_code}"))
            except Exception as e:
                self.stdout.write(self.style.WARNING(f"    ! Fuente no accesible en este momento ({e}). Continuando..."))

        self.stdout.write(self.style.SUCCESS(f"✓ Proceso finalizado. Total de novedades procesadas: {total_extracted}"))
