"""Sincroniza las Farmacias de Turno de hoy desde Colfarma Morón (Hurlingham, Villa Tesei, W. C. Morris)."""

from django.core.management.base import BaseCommand

from apps.directory.pharmacy_duty import sync_colfarma_duty


class Command(BaseCommand):
    help = "Sincroniza las farmacias de turno vigentes en Partido de Hurlingham desde Colfarma Morón"

    def handle(self, *args, **options):
        self.stdout.write(self.style.NOTICE("🏥 Consultando Farmacias de Turno en Colfarma Morón..."))
        res = sync_colfarma_duty()
        self.stdout.write(
            self.style.SUCCESS(
                f"✓ Turno {res['duty_date']}: {res['total']} farmacias sincronizadas "
                f"({res['matched']} vinculadas con fichas verificadas)."
            )
        )
        for d in res["duties"]:
            z = d.display_zone.name if d.display_zone else "Hurlingham"
            linked = f"biz#{d.business_id}" if d.business_id else "sin vínculo"
            self.stdout.write(f"  • [{z}] {d.display_name} — {d.display_address} ({linked})")
