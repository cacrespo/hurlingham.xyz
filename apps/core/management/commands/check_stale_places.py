"""Detecta comercios cerrados o inactivos re-consultando Google Places API (New).

Uso típico (por lotes, para cuidar la cuota gratuita mensual):
    uv run --env-file .env python manage.py check_stale_places --limit 150
    uv run --env-file .env python manage.py check_stale_places --limit 150 --apply

- CLOSED_PERMANENTLY / CLOSED_TEMPORARILY -> se agrega a data/staging/deprecations.json (con --apply).
- Sin reseñas hace más de --stale-months, o sin match en Google -> sólo se informa para revisión manual.
El estado queda en data/quality/stale_check.json (fuera de data/staging para no disparar el sync).
"""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.core.management.commands.harvest_google_places import haversine_meters, normalize_text

PLACES_TEXT_SEARCH_URL = "https://places.googleapis.com/v1/places:searchText"
NON_BUSINESS_FILES = {"ubicaciones_importantes.json", "noticias_locales.json", "deprecations.json"}
CLOSED = {"CLOSED_PERMANENTLY", "CLOSED_TEMPORARILY"}


def match_place(name: str, lat: float, lon: float, places: list[dict[str, Any]], max_m: float = 80.0):
    """Devuelve el lugar de Google que corresponde al comercio (nombre compartido y cercanía)."""
    words = {w for w in normalize_text(name).split() if len(w) >= 4}
    best, best_d = None, 1e9
    for pl in places:
        loc = pl.get("location") or {}
        if "latitude" not in loc:
            continue
        d = haversine_meters(lat, lon, loc["latitude"], loc["longitude"])
        pname = normalize_text((pl.get("displayName") or {}).get("text") or "")
        pwords = {w for w in pname.split() if len(w) >= 4}
        if d <= max_m and (pname == normalize_text(name) or (words & pwords)) and d < best_d:
            best, best_d = pl, d
    return best


def classify_place(place: dict[str, Any] | None, now: datetime, stale_months: int = 24) -> tuple[str, str]:
    """-> (veredicto, detalle). Veredictos: closed | stale | not_found | ok."""
    if place is None:
        return "not_found", "Sin coincidencia en Google Places"
    status = place.get("businessStatus") or "OPERATIONAL"
    if status in CLOSED:
        return "closed", status
    dates = []
    for rv in place.get("reviews") or []:
        raw = rv.get("publishTime")
        if raw:
            dates.append(datetime.fromisoformat(raw.replace("Z", "+00:00")))
    if dates and max(dates) < now - timedelta(days=30 * stale_months):
        return "stale", f"Última reseña {max(dates):%Y-%m-%d}"
    return "ok", ""


def query_place(api_key: str, name: str, lat: float, lon: float) -> list[dict[str, Any]]:
    fields = (
        "places.id,places.displayName,places.location,places.businessStatus,"
        "places.userRatingCount,places.reviews.publishTime"
    )
    payload = {
        "textQuery": name,
        "languageCode": "es",
        "regionCode": "AR",
        "pageSize": 5,
        "locationBias": {"circle": {"center": {"latitude": lat, "longitude": lon}, "radius": 100.0}},
    }
    req = urllib.request.Request(
        PLACES_TEXT_SEARCH_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "X-Goog-Api-Key": api_key,
            "X-Goog-FieldMask": fields,
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return json.loads(resp.read().decode("utf-8")).get("places", [])
    except urllib.error.HTTPError as exc:
        raise CommandError(f"HTTP {exc.code}: {exc.read().decode('utf-8', errors='ignore')[:300]}") from exc


class Command(BaseCommand):
    help = "Re-verifica en Google Places si los comercios siguen abiertos (por lotes)."

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=150, help="Máximo de comercios a consultar en esta corrida")
        parser.add_argument("--stale-months", type=int, default=24)
        parser.add_argument("--apply", action="store_true", help="Agrega los cerrados a deprecations.json")

    def handle(self, *args, **opts):
        api_key = os.environ.get("GOOGLE_MAPS_API_KEY", "").strip()
        if not api_key:
            raise CommandError("Falta GOOGLE_MAPS_API_KEY (usá --env-file .env).")

        base = Path(settings.BASE_DIR)
        staging = base / "data" / "staging"
        state_path = base / "data" / "quality" / "stale_check.json"
        state_path.parent.mkdir(parents=True, exist_ok=True)
        state = json.loads(state_path.read_text("utf-8")) if state_path.exists() else {}

        rows = []
        for p in sorted(staging.glob("*.json")):
            if p.name in NON_BUSINESS_FILES:
                continue
            for r in json.loads(p.read_text("utf-8")):
                if r.get("latitude") is not None and r.get("verification_status") != "owner":
                    rows.append(r)

        # Los nunca chequeados primero, luego los chequeados hace más tiempo.
        rows.sort(key=lambda r: state.get(r["name"], {}).get("checked_at", ""))
        now = datetime.now(timezone.utc)
        calls = 0
        for r in rows[: opts["limit"]]:
            places = query_place(api_key, r["name"], float(r["latitude"]), float(r["longitude"]))
            calls += 1
            verdict, detail = classify_place(match_place(r["name"], float(r["latitude"]), float(r["longitude"]), places), now, opts["stale_months"])
            state[r["name"]] = {"verdict": verdict, "detail": detail, "checked_at": now.isoformat(timespec="seconds")}
            time.sleep(0.1)

        state_path.write_text(json.dumps(state, ensure_ascii=False, indent=2, sort_keys=True) + "\n", "utf-8")
        counts: dict[str, int] = {}
        for v in state.values():
            counts[v["verdict"]] = counts.get(v["verdict"], 0) + 1
        closed = sorted(n for n, v in state.items() if v["verdict"] == "closed")

        if opts["apply"] and closed:
            dep_path = staging / "deprecations.json"
            dep = json.loads(dep_path.read_text("utf-8"))
            current = set(dep.get("businesses", []))
            new = [n for n in closed if n not in current]
            dep["businesses"] = dep.get("businesses", []) + new
            dep_path.write_text(json.dumps(dep, ensure_ascii=False, indent=2) + "\n", "utf-8")
            self.stdout.write(self.style.WARNING(f"{len(new)} cerrados agregados a deprecations.json"))

        self.stdout.write(
            self.style.SUCCESS(f"✓ {calls} consultas | Estado acumulado: {counts} | Cerrados: {len(closed)}")
        )
        for n, v in sorted(state.items()):
            if v["verdict"] in ("closed", "stale"):
                self.stdout.write(f"  [{v['verdict']}] {n} — {v['detail']}")
