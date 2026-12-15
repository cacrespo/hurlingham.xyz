"""Sincronización y consulta de Farmacias de Turno desde Colfarma Morón (Hurlingham, Tesei, Morris)."""

from __future__ import annotations

import logging
import os
import re
import unicodedata
import urllib.request
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from bs4 import BeautifulSoup
from django.core.cache import cache
from django.db import transaction
from django.utils import timezone

from .models import Business, PharmacyDuty, Zone

logger = logging.getLogger(__name__)

COLFARMA_DUTY_URL = "https://www.colfarmamoron.org.ar/FarmaciaSearch.aspx?a=2&l=0&t=1"
ARG_TZ = ZoneInfo("America/Argentina/Buenos_Aires")
REFRESH_TTL_HOURS = 4

# Equivalencias entre nombres crudos de Colfarma y los registros curados en Business
COLFARMA_NAME_ALIASES = {
    "williams morris": "farmacia morris",
    "farmacia principal tesei": "farmacia principal de tesei",
    "farmacia 24 dia y noche s c s": "farmacia 24 dia y noche",
    "central tesei s c s": "farmacia central tesei",
    "la trinidad s c s": "farmacia la trinidad",
    "lidia s c s": "farmacia lidia",
}


def _norm(text: str) -> str:
    s = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode("ascii").lower()
    s = re.sub(r"[^a-z0-9\s]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def current_duty_date(now: datetime | None = None) -> date:
    """Devuelve la fecha del turno vigente en Argentina (los turnos corren de 08:30 a 08:30 del día siguiente)."""
    local_now = (now or datetime.now(ARG_TZ)).astimezone(ARG_TZ)
    if local_now.hour < 8 or (local_now.hour == 8 and local_now.minute < 30):
        return (local_now - timedelta(days=1)).date()
    return local_now.date()


def parse_colfarma_duty_html(html: str) -> list[dict]:
    """Extrae las farmacias de turno de HURLINGHAM y VILLA TESEI del HTML público de Colfarma Morón."""
    soup = BeautifulSoup(html, "html.parser")
    entries: list[dict] = []
    seen: set[str] = set()

    for dt in soup.find_all("dt"):
        section = dt.get_text(" ", strip=True).upper()
        if section not in ("HURLINGHAM", "VILLA TESEI"):
            continue
        dd = dt.find_next_sibling("dd")
        if not dd:
            continue
        for card in dd.find_all("div", recursive=False):
            lines = [line.strip() for line in card.get_text("\n").splitlines() if line.strip()]
            # La primera línea suele ser "Ver mapa" (o un resto de etiqueta de link mal cerrado en Colfarma)
            if lines and "ver mapa" in lines[0].lower():
                lines = lines[1:]
            if not lines:
                continue
            raw_name = lines[0].strip()
            if not raw_name or raw_name.upper() in seen:
                continue
            seen.add(raw_name.upper())
            raw_address = lines[1].strip() if len(lines) > 1 else ""
            raw_phone = lines[2].strip() if len(lines) > 2 else ""
            raw_wa_line = lines[3].strip() if len(lines) > 3 else ""
            raw_whatsapp = ""
            if "whatsapp" in raw_wa_line.lower() and "no posee" not in raw_wa_line.lower():
                raw_whatsapp = Business._extract_mobile_whatsapp(raw_wa_line) or ""
            entries.append(
                {
                    "section": section,
                    "raw_name": raw_name,
                    "raw_address": raw_address,
                    "raw_phone": raw_phone,
                    "raw_whatsapp": raw_whatsapp,
                }
            )
    return entries


def match_duty_to_business(raw_name: str, raw_address: str, pharmacies: list[Business]) -> Business | None:
    """Vincula un registro de Colfarma con su Business curado en Salud & Farmacias."""
    norm_raw = _norm(raw_name)
    alias_target = COLFARMA_NAME_ALIASES.get(norm_raw)

    # 1. Coincidencia exacta o con prefijo "farmacia "
    for biz in pharmacies:
        bn = _norm(biz.name)
        if alias_target and bn == alias_target:
            return biz
        if bn == norm_raw or bn == f"farmacia {norm_raw}":
            return biz

    # 2. Coincidencia quitando sufijos societarios (s c s)
    clean_raw = re.sub(r"\bs c s\b", "", norm_raw).strip()
    for biz in pharmacies:
        bn = _norm(biz.name)
        if clean_raw and (bn == clean_raw or bn == f"farmacia {clean_raw}"):
            return biz

    # 3. Coincidencia por tokens clave del nombre + altura de calle
    raw_nums = set(re.findall(r"\d{3,5}", raw_address or ""))
    raw_tokens = {t for t in clean_raw.split() if len(t) >= 4 and t != "farmacia"}
    for biz in pharmacies:
        bn = _norm(biz.name)
        b_nums = set(re.findall(r"\d{3,5}", biz.address or ""))
        if raw_tokens and all(t in bn for t in raw_tokens):
            return biz
        if raw_nums and (raw_nums & b_nums) and any(t in bn for t in raw_tokens):
            return biz

    return None


def fetch_colfarma_duty_html(timeout: int = 8) -> str:
    req = urllib.request.Request(
        COLFARMA_DUTY_URL,
        headers={"User-Agent": "Mozilla/5.0 (compatible; hurlingham.xyz/1.0)"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def sync_colfarma_duty(duty_date: date | None = None, html: str | None = None) -> dict:
    """Sincroniza las farmacias de turno de Colfarma en la tabla PharmacyDuty para duty_date."""
    target_date = duty_date or current_duty_date()
    raw_html = html if html is not None else fetch_colfarma_duty_html()
    parsed = parse_colfarma_duty_html(raw_html)

    zones_map = {z.slug: z for z in Zone.objects.all()}
    pharmacies = list(
        Business.objects.filter(is_active=True, category__slug="salud").select_related("zone")
    )

    saved: list[PharmacyDuty] = []
    matched = 0
    with transaction.atomic():
        # Si Colfarma devolvió datos válidos, reemplazamos el set del día para evitar restos obsoletos
        if parsed:
            PharmacyDuty.objects.filter(duty_date=target_date).delete()
        for item in parsed:
            biz = match_duty_to_business(item["raw_name"], item["raw_address"], pharmacies)
            if biz:
                matched += 1
            fallback_zone = (
                zones_map.get("villa-tesei")
                if item["section"] == "VILLA TESEI"
                else zones_map.get("hurlingham")
            )
            zone = biz.zone if (biz and biz.zone) else fallback_zone
            duty = PharmacyDuty.objects.create(
                duty_date=target_date,
                business=biz,
                zone=zone,
                raw_name=item["raw_name"],
                raw_address=item["raw_address"],
                raw_phone=item["raw_phone"],
                raw_whatsapp=item["raw_whatsapp"],
                source_url=COLFARMA_DUTY_URL,
            )
            saved.append(duty)

    return {
        "duty_date": target_date,
        "total": len(saved),
        "matched": matched,
        "duties": saved,
    }


def _is_test_env() -> bool:
    return bool(os.environ.get("PYTEST_CURRENT_TEST"))


def get_todays_duty_pharmacies(*, auto_refresh: bool = True) -> tuple[date, list[PharmacyDuty]]:
    """Devuelve las farmacias de turno vigentes; si no hay registros hoy (o están vencidos), refresca con fallback seguro."""
    target_date = current_duty_date()
    qs = list(
        PharmacyDuty.objects.filter(duty_date=target_date)
        .select_related("business", "business__zone", "zone")
        .order_by("zone__name", "raw_name")
    )

    stale = False
    if qs:
        latest_sync = max(d.synced_at for d in qs)
        if timezone.now() - latest_sync > timedelta(hours=REFRESH_TTL_HOURS):
            stale = True

    if (not qs or stale) and auto_refresh and not _is_test_env():
        cooldown_key = f"colfarma_refresh_cooldown:{target_date.isoformat()}"
        if cache.add(cooldown_key, 1, timeout=600):
            try:
                res = sync_colfarma_duty(duty_date=target_date)
                if res["duties"]:
                    qs = list(
                        PharmacyDuty.objects.filter(duty_date=target_date)
                        .select_related("business", "business__zone", "zone")
                        .order_by("zone__name", "raw_name")
                    )
            except Exception as exc:
                logger.warning("No se pudo actualizar Farmacias de Turno desde Colfarma: %s", exc)

    return target_date, qs


def get_todays_duty_business_ids(*, auto_refresh: bool = False) -> set[int]:
    """Devuelve el conjunto de IDs de Business actualmente de turno hoy (rápido, sin red por defecto)."""
    target_date = current_duty_date()
    ids = set(
        PharmacyDuty.objects.filter(duty_date=target_date, business_id__isnull=False).values_list(
            "business_id", flat=True
        )
    )
    if not ids and auto_refresh and not _is_test_env():
        _, duties = get_todays_duty_pharmacies(auto_refresh=True)
        ids = {d.business_id for d in duties if d.business_id}
    return ids
