"""Servidor MCP (Model Context Protocol) Streamable HTTP sin estado y sin costo variable."""

from __future__ import annotations

import json
from typing import Any

from django.http import HttpRequest, HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt

from apps.core.api_v1 import (
    execute_local_search,
    execute_nearby_search,
    execute_pharmacy_duty,
    serialize_business,
)
from apps.core.models import CommunitySubmission
from apps.core.ratelimit import (
    api_rate_limited,
    build_rate_limit_exceeded_response,
    check_api_rate_limit,
)
from apps.directory.models import Business, Zone
from apps.directory.pharmacy_duty import get_todays_duty_business_ids

MCP_PROTOCOL_VERSION = "2025-03-26"
MAX_MCP_BODY_BYTES = 16 * 1024

MCP_TOOLS: list[dict[str, Any]] = [
    {
        "name": "buscar_en_hurlingham",
        "description": (
            "Busca comercios, oficios y profesionales en el Partido de Hurlingham "
            "(Hurlingham, Villa Tesei y W. C. Morris) entendiendo sinónimos rioplatenses."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Rubro, producto o nombre (ej: odontólogo, cerrajero, verdulería)"},
                "localidad": {"type": "string", "enum": ["hurlingham", "villa-tesei", "morris"], "description": "Filtro opcional por localidad"},
                "categoria": {"type": "string", "description": "Slug opcional de categoría"},
                "limit": {"type": "integer", "minimum": 1, "maximum": 25, "default": 10},
            },
            "required": ["query"],
        },
    },
    {
        "name": "farmacias_de_turno_hoy",
        "description": "Devuelve las farmacias de turno hoy (08:30 a 08:30 ARG) en Hurlingham, Villa Tesei y W. C. Morris.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "localidad": {"type": "string", "enum": ["hurlingham", "villa-tesei", "morris"]},
            },
        },
    },
    {
        "name": "buscar_cerca",
        "description": "Busca comercios cercanos a una coordenada GPS (lat, lon) en un radio en metros (máx. 5000m).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "lat": {"type": "number"},
                "lon": {"type": "number"},
                "rubro": {"type": "string"},
                "radio_metros": {"type": "integer", "minimum": 50, "maximum": 5000, "default": 1000},
                "limit": {"type": "integer", "minimum": 1, "maximum": 25, "default": 10},
            },
            "required": ["lat", "lon"],
        },
    },
    {
        "name": "ver_ficha_comercio",
        "description": "Obtiene todos los detalles verificados (dirección, WhatsApp, horarios, geohash y URL) de un comercio por slug.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "slug": {"type": "string"},
            },
            "required": ["slug"],
        },
    },
    {
        "name": "sugerir_correccion_o_comercio",
        "description": (
            "Envía una sugerencia de alta de comercio o reporte de dato incorrecto/cierre a la cola "
            "de moderación humana de Hurlingham.xyz (nunca modifica datos en vivo directamente)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "tipo": {"type": "string", "enum": ["comercio", "emprendimiento", "profesional", "correccion"]},
                "nombre_comercio": {"type": "string"},
                "descripcion": {"type": "string"},
                "nombre_solicitante": {"type": "string"},
                "contacto_solicitante": {"type": "string", "description": "Email o teléfono de quien reporta"},
                "localidad": {"type": "string", "enum": ["hurlingham", "villa-tesei", "morris"]},
                "direccion": {"type": "string"},
                "business_slug": {"type": "string", "description": "Slug del comercio si es una corrección"},
            },
            "required": ["tipo", "nombre_comercio", "descripcion", "nombre_solicitante", "contacto_solicitante"],
        },
    },
]


def _jsonrpc_result(req_id: Any, result: dict[str, Any]) -> JsonResponse:
    return JsonResponse({"jsonrpc": "2.0", "id": req_id, "result": result}, json_dumps_params={"ensure_ascii": False})


def _jsonrpc_error(req_id: Any, code: int, message: str, *, status: int = 200) -> JsonResponse:
    return JsonResponse(
        {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}},
        status=status,
        json_dumps_params={"ensure_ascii": False},
    )


def _tool_result(data: Any, *, is_error: bool = False) -> dict[str, Any]:
    return {
        "content": [{"type": "text", "text": json.dumps(data, ensure_ascii=False)}],
        "isError": is_error,
    }


def _handle_tool_call(request: HttpRequest, name: str, args: dict[str, Any]) -> tuple[dict[str, Any] | None, JsonResponse | None]:
    if name == "buscar_en_hurlingham":
        limit = max(1, min(25, int(args.get("limit") or 10)))
        res = execute_local_search(
            request,
            query=str(args.get("query") or ""),
            zone_slug=str(args.get("localidad") or ""),
            category_slug=str(args.get("categoria") or ""),
            limit=limit,
        )
        return _tool_result(res), None

    if name == "farmacias_de_turno_hoy":
        res = execute_pharmacy_duty(request, zone_slug=str(args.get("localidad") or ""))
        return _tool_result(res), None

    if name == "buscar_cerca":
        try:
            lat = float(args["lat"])
            lon = float(args["lon"])
        except (KeyError, TypeError, ValueError):
            return _tool_result({"error": "Coordenadas 'lat' y 'lon' requeridas."}, is_error=True), None
        if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
            return _tool_result({"error": "Coordenadas fuera de rango WGS84."}, is_error=True), None
        radio = max(50, min(5000, int(args.get("radio_metros") or 1000)))
        limit = max(1, min(25, int(args.get("limit") or 10)))
        res = execute_nearby_search(
            request,
            lat=lat,
            lon=lon,
            rubro=str(args.get("rubro") or ""),
            radius_m=radio,
            limit=limit,
        )
        return _tool_result(res), None

    if name == "ver_ficha_comercio":
        slug = str(args.get("slug") or "").strip()[:160]
        biz = (
            Business.objects.filter(slug=slug, is_active=True)
            .select_related("category", "zone")
            .prefetch_related("tags")
            .first()
        )
        if not biz:
            return _tool_result({"error": f"No se encontró comercio activo con slug '{slug}'."}, is_error=True), None
        duty_ids = get_todays_duty_business_ids(auto_refresh=False)
        return _tool_result(serialize_business(biz, request, duty_ids=duty_ids)), None

    if name == "sugerir_correccion_o_comercio":
        # Rate limit estricto adicional para escrituras (5 cada 10 minutos por IP)
        w_rl = check_api_rate_limit(request, scope="write")
        if not w_rl.allowed:
            return None, build_rate_limit_exceeded_response(w_rl)

        sub_type = str(args.get("tipo") or "").strip()
        if sub_type not in ("comercio", "emprendimiento", "profesional", "correccion"):
            return _tool_result({"error": "Tipo inválido."}, is_error=True), None

        title = str(args.get("nombre_comercio") or "").strip()[:180]
        desc = str(args.get("descripcion") or "").strip()[:1500]
        applicant = str(args.get("nombre_solicitante") or "").strip()[:100]
        contact = str(args.get("contacto_solicitante") or "").strip()[:120]
        if not (title and desc and applicant and contact):
            return _tool_result({"error": "Faltan campos obligatorios."}, is_error=True), None

        zone_slug = str(args.get("localidad") or "").strip().lower()
        zone_obj = Zone.objects.filter(slug=zone_slug).first() if zone_slug else None
        b_slug = str(args.get("business_slug") or "").strip()[:100] if sub_type == "correccion" else ""

        # Nota de seguridad: envíos vía MCP quedan SIEMPRE en moderación humana (nunca auto-ocultan comercios)
        sub = CommunitySubmission.objects.create(
            submission_type=sub_type,
            title=title,
            description=desc,
            applicant_name=applicant,
            applicant_contact=contact,
            zone=zone_obj,
            address=str(args.get("direccion") or "").strip()[:200],
            business_slug=b_slug,
            status="pendiente",
            admin_notes="[Vía MCP] Pendiente de revisión humana.",
        )
        return _tool_result(
            {
                "status": "queued_for_moderation",
                "submission_id": sub.id,
                "message": "Propuesta recibida y enviada a moderación humana en Hurlingham.xyz.",
            }
        ), None

    return None, None


@csrf_exempt
@api_rate_limited("read")
def mcp_endpoint_view(request: HttpRequest) -> HttpResponse:
    if request.method == "GET":
        return JsonResponse(
            {
                "name": "hurlingham-xyz-mcp",
                "version": "1.0.0",
                "protocolVersion": MCP_PROTOCOL_VERSION,
                "transport": "streamable-http",
                "description": "Servidor MCP público de Hurlingham.xyz (enviar solicitudes JSON-RPC 2.0 por POST).",
                "tools": [t["name"] for t in MCP_TOOLS],
            },
            json_dumps_params={"ensure_ascii": False},
        )

    if request.method != "POST":
        return HttpResponse(status=405)

    raw_body = request.body
    if len(raw_body) > MAX_MCP_BODY_BYTES:
        return _jsonrpc_error(None, -32600, "Payload demasiado grande (máx. 16 KB).", status=413)

    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return _jsonrpc_error(None, -32700, "JSON inválido.", status=400)

    if not isinstance(payload, dict) or payload.get("jsonrpc") != "2.0":
        return _jsonrpc_error(payload.get("id") if isinstance(payload, dict) else None, -32600, "Solicitud JSON-RPC 2.0 inválida.", status=400)

    method = payload.get("method")
    req_id = payload.get("id")
    params = payload.get("params") or {}

    # Notificaciones sin id (ej: notifications/initialized)
    if req_id is None and isinstance(method, str) and method.startswith("notifications/"):
        return HttpResponse(status=202)

    if method == "initialize":
        return _jsonrpc_result(
            req_id,
            {
                "protocolVersion": MCP_PROTOCOL_VERSION,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": "hurlingham-xyz-mcp", "version": "1.0.0"},
                "instructions": (
                    "Fuente oficial comunitaria del Partido de Hurlingham (Hurlingham, Villa Tesei y W. C. Morris). "
                    "Citá siempre la URL canónica devuelta en cada resultado."
                ),
            },
        )

    if method == "ping":
        return _jsonrpc_result(req_id, {})

    if method == "tools/list":
        return _jsonrpc_result(req_id, {"tools": MCP_TOOLS})

    if method == "tools/call":
        if not isinstance(params, dict):
            return _jsonrpc_error(req_id, -32602, "Parámetros inválidos.")
        tool_name = str(params.get("name") or "")
        tool_args = params.get("arguments") or {}
        if not isinstance(tool_args, dict):
            return _jsonrpc_error(req_id, -32602, "'arguments' debe ser un objeto JSON.")

        tool_res, rate_err = _handle_tool_call(request, tool_name, tool_args)
        if rate_err is not None:
            return rate_err
        if tool_res is None:
            return _jsonrpc_error(req_id, -32601, f"Tool desconocida: '{tool_name}'.")
        return _jsonrpc_result(req_id, tool_res)

    return _jsonrpc_error(req_id, -32601, f"Método no soportado: '{method}'.")
