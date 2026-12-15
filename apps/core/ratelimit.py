"""Rate limiting liviano en memoria (cero escrituras en PostgreSQL) para proteger costos y recursos."""

from __future__ import annotations

import ipaddress
import time
from dataclasses import dataclass
from functools import wraps

from django.conf import settings
from django.core.cache import cache
from django.http import HttpRequest, HttpResponse, JsonResponse


def _is_valid_ip(raw: str) -> str | None:
    candidate = (raw or "").strip()
    if not candidate:
        return None
    try:
        return str(ipaddress.ip_address(candidate))
    except ValueError:
        return None


TRUSTED_LOCAL_NETWORKS = (
    ipaddress.ip_network("127.0.0.0/8"),
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.168.0.0/16"),
    ipaddress.ip_network("::1/128"),
    ipaddress.ip_network("fc00::/7"),
)


def _is_trusted_proxy(raw_ip: str) -> bool:
    """Confía en headers de proxy (Cloudflare/Nginx) sólo si la conexión directa viene de loopback o red Docker/LAN."""
    if not raw_ip:
        return True
    try:
        addr = ipaddress.ip_address(raw_ip)
        return any(addr in net for net in TRUSTED_LOCAL_NETWORKS)
    except ValueError:
        return False


def get_client_ip(request: HttpRequest) -> str:
    """Obtiene la IP real del cliente detrás de Cloudflare + proxy local sin permitir spoofing directo."""
    remote_addr = (request.META.get("REMOTE_ADDR") or "").strip()
    if _is_trusted_proxy(remote_addr):
        cf_ip = _is_valid_ip(request.META.get("HTTP_CF_CONNECTING_IP") or "")
        if cf_ip:
            return cf_ip
        real_ip = _is_valid_ip(request.META.get("HTTP_X_REAL_IP") or "")
        if real_ip:
            return real_ip
        xff = request.META.get("HTTP_X_FORWARDED_FOR") or ""
        if xff:
            first = _is_valid_ip(xff.split(",")[0])
            if first:
                return first
    return _is_valid_ip(remote_addr) or "unknown"


@dataclass(frozen=True)
class RateLimitResult:
    allowed: bool
    limit: int
    remaining: int
    reset_seconds: int
    scope: str


def _increment_window(key_prefix: str, window_seconds: int, limit: int) -> tuple[bool, int, int]:
    """Contador por ventana fija en LocMemCache (O(1), sin tocar disco ni base de datos)."""
    now = int(time.time())
    bucket = now // window_seconds
    reset_seconds = max(1, (bucket + 1) * window_seconds - now)
    cache_key = f"rl:{key_prefix}:{bucket}"

    if cache.add(cache_key, 1, timeout=reset_seconds + 2):
        count = 1
    else:
        try:
            count = cache.incr(cache_key)
        except ValueError:
            cache.set(cache_key, 1, timeout=reset_seconds + 2)
            count = 1

    allowed = count <= limit
    remaining = max(0, limit - count)
    return allowed, remaining, reset_seconds


def check_api_rate_limit(request: HttpRequest, *, scope: str = "read") -> RateLimitResult:
    """
    Evalúa tres barreras complementarias:
      1. Freno global por minuto (anti-botnet distribuida).
      2. Límite anti-ráfaga por IP cada 10 segundos (o ventana de escritura de 10 minutos).
      3. Límite sostenido por IP por minuto.
    """
    client_ip = get_client_ip(request)
    global_limit = int(getattr(settings, "API_GLOBAL_RATE_LIMIT_PER_MIN", 600))
    g_ok, g_rem, g_reset = _increment_window("global:60s", 60, global_limit)
    if not g_ok:
        return RateLimitResult(False, global_limit, g_rem, g_reset, "global")

    if scope == "write":
        write_limit = int(getattr(settings, "API_WRITE_RATE_LIMIT_10M", 5))
        w_ok, w_rem, w_reset = _increment_window(f"write:{client_ip}:600s", 600, write_limit)
        return RateLimitResult(w_ok, write_limit, w_rem, w_reset, "ip_write")

    burst_limit = int(getattr(settings, "API_RATE_BURST_10S", 20))
    b_ok, b_rem, b_reset = _increment_window(f"burst:{client_ip}:10s", 10, burst_limit)
    if not b_ok:
        return RateLimitResult(False, burst_limit, b_rem, b_reset, "ip_burst")

    min_limit = int(getattr(settings, "API_RATE_LIMIT_PER_MIN", 60))
    m_ok, m_rem, m_reset = _increment_window(f"min:{client_ip}:60s", 60, min_limit)
    return RateLimitResult(m_ok, min_limit, m_rem, m_reset, "ip_minute")


def attach_rate_limit_headers(response: HttpResponse, rl: RateLimitResult) -> HttpResponse:
    response["X-RateLimit-Limit"] = str(rl.limit)
    response["X-RateLimit-Remaining"] = str(rl.remaining)
    response["X-RateLimit-Reset"] = str(rl.reset_seconds)
    if not rl.allowed:
        response["Retry-After"] = str(rl.reset_seconds)
        response["Cache-Control"] = "no-store"
    return response


def build_rate_limit_exceeded_response(rl: RateLimitResult) -> JsonResponse:
    resp = JsonResponse(
        {
            "error": "rate_limit_exceeded",
            "scope": rl.scope,
            "detail": (
                f"Límite de consultas superado ({rl.limit} solicitudes). "
                f"Reintentá en {rl.reset_seconds} segundos."
            ),
            "retry_after_seconds": rl.reset_seconds,
        },
        status=429,
    )
    resp["Access-Control-Allow-Origin"] = "*"
    return attach_rate_limit_headers(resp, rl)


def api_rate_limited(scope: str = "read"):
    """Decorador para vistas públicas de API / agentes con CORS y cabeceras X-RateLimit-*."""

    def decorator(view_func):
        @wraps(view_func)
        def _wrapped(request: HttpRequest, *args, **kwargs):
            if request.method == "OPTIONS":
                resp = HttpResponse(status=204)
                resp["Access-Control-Allow-Origin"] = "*"
                resp["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
                resp["Access-Control-Allow-Headers"] = "Content-Type, Accept, MCP-Protocol-Version"
                resp["Access-Control-Max-Age"] = "86400"
                return resp

            rl = check_api_rate_limit(request, scope=scope)
            if not rl.allowed:
                return build_rate_limit_exceeded_response(rl)

            resp = view_func(request, *args, **kwargs)
            resp["Access-Control-Allow-Origin"] = "*"
            return attach_rate_limit_headers(resp, rl)

        return _wrapped

    return decorator
