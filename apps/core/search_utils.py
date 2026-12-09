"""Utilidades de búsqueda inteligente en español (sin acentos, plurales y sinónimos locales)."""

from __future__ import annotations

import unicodedata

SEARCH_STOPWORDS = {
    "de", "del", "la", "las", "el", "los", "en", "y", "a", "con", "para", "por", "un", "una",
}

# Familias de sinónimos y raíces morfológicas frecuentes en búsquedas de vecinos de Hurlingham.
# Si alguna palabra del query coincide con cualquier trigger de una familia, expande a sus raíces.
SYNONYM_FAMILIES: list[tuple[tuple[str, ...], tuple[str, ...]]] = [
    (
        ("odontologo", "odontologa", "odontologos", "odontologas", "odontologia", "odontologico", "dentista", "dentistas", "dental", "ortodoncia", "ortodoncista", "muela", "muelas"),
        ("odontolog", "dentist", "dental", "ortodon"),
    ),
    (
        ("carniceria", "carnicerias", "carnicero", "carniceros", "carne", "carnes", "frigorifico", "frigorificos", "polleria", "pollerias", "granja", "asado"),
        ("carnic", "frigorif", "poller", "granja", "carne"),
    ),
    (
        ("verduleria", "verdulerias", "verdulero", "verduleros", "fruteria", "fruterias", "verdura", "verduras", "fruta", "frutas"),
        ("verdul", "fruter", "huerta"),
    ),
    (
        ("veterinaria", "veterinarias", "veterinario", "veterinarios", "vet", "mascota", "mascotas", "perro", "perros", "gato", "gatos"),
        ("veterin", "mascot", "pet shop"),
    ),
    (
        ("ferreteria", "ferreterias", "ferretero", "ferreteros", "bulonera", "bulonerias", "herramientas", "tornillos"),
        ("ferret", "buloner", "herramient"),
    ),
    (
        ("cerrajeria", "cerrajerias", "cerrajero", "cerrajeros", "llave", "llaves", "cerradura", "cerraduras"),
        ("cerraj", "llave"),
    ),
    (
        ("farmacia", "farmacias", "remedio", "remedios", "medicamento", "medicamentos"),
        ("farmac",),
    ),
    (
        ("peluqueria", "peluquerias", "peluquero", "peluquera", "barberia", "barberias", "barbero", "corte"),
        ("peluquer", "barber"),
    ),
    (
        ("panaderia", "panaderias", "panadero", "facturas", "confiteria", "pasteleria", "torta", "tortas"),
        ("panader", "confiter", "pastel"),
    ),
    (
        ("pizzeria", "pizzerias", "pizza", "pizzas", "empanada", "empanadas"),
        ("pizz", "empanad"),
    ),
    (
        ("heladeria", "heladerias", "helado", "helados"),
        ("helad",),
    ),
    (
        ("cafeteria", "cafeterias", "cafe", "cafes", "merienda"),
        ("cafe", "pastel"),
    ),
    (
        ("restaurante", "restaurantes", "resto", "parrilla", "parrillas", "bodegon", "comida", "cenar", "almorzar"),
        ("restaur", "gastronom", "parrill", "bodegon"),
    ),
    (
        ("mecanico", "mecanica", "mecanicos", "taller", "talleres", "gomeria", "gomerias", "neumaticos", "lavadero", "automotor", "auto", "autos"),
        ("mecanic", "taller", "automot", "gomer", "lavadero"),
    ),
    (
        ("gimnasio", "gimnasios", "gym", "entrenar", "fitness", "pilates", "crossfit"),
        ("gimnas", "gym", "fitness", "pilates", "crossfit"),
    ),
    (
        ("libreria", "librerias", "papeleria", "utiles", "fotocopia", "fotocopias"),
        ("librer", "papeler"),
    ),
    (
        ("optica", "opticas", "anteojos", "lentes"),
        ("optic", "lentes"),
    ),
    (
        ("kinesiologo", "kinesiologa", "kinesiologia", "kinesiologos", "fisioterapia", "fisio", "osteopatia"),
        ("kines", "fisioter", "rehabilit"),
    ),
    (
        ("supermercado", "supermercados", "super", "almacen", "almacenes", "autoservicio"),
        ("supermerc", "almacen", "autoservicio"),
    ),
    (
        ("dietetica", "dieteticas", "celiaco", "celiaca", "natural"),
        ("dietet", "almacen natural", "sin tacc"),
    ),
    (
        ("inmobiliaria", "inmobiliarias", "alquiler", "propiedades", "departamentos"),
        ("inmobiliar", "propiedad"),
    ),
    (
        ("pintureria", "pinturerias", "pintura", "pinturas"),
        ("pintur",),
    ),
    (
        ("corralon", "corralones", "construccion", "materiales"),
        ("corralon", "construcc"),
    ),
    (
        ("electricista", "electricidad", "iluminacion"),
        ("electric", "iluminac"),
    ),
    (
        ("ropa", "indumentaria", "pilcha", "calzado", "zapateria"),
        ("indumentar", "ropa", "calzad", "zapater"),
    ),
    (
        ("jugueteria", "jugueterias", "juguete", "juguetes"),
        ("jugueter", "infancia"),
    ),
    (
        ("danza", "danzas", "baile", "bailar", "ballet", "folklore", "folclore", "tango"),
        ("danza", "bail", "ballet", "folkl", "folcl", "tango"),
    ),
]


def strip_accents(text: str) -> str:
    if not text:
        return ""
    return "".join(
        c for c in unicodedata.normalize("NFD", str(text)) if unicodedata.category(c) != "Mn"
    ).lower()


def _light_spanish_stem(word: str) -> str:
    """Stem liviano para plurales y terminaciones comunes en español."""
    if len(word) <= 4:
        return word
    if word.endswith("ces") and len(word) > 5:
        return word[:-3] + "z"
    if word.endswith("es") and len(word) > 5 and word[-3] not in "aeiou":
        return word[:-2]
    if word.endswith("s") and len(word) > 4:
        return word[:-1]
    return word


def expand_search_terms(query: str) -> tuple[str, list[str], list[str]]:
    """
    Devuelve:
      - norm_query: query completo sin acentos en minúsculas
      - norm_words: palabras relevantes del query (sin stopwords)
      - expanded_roots: raíces/sinónimos expandidos (incluyendo stems livianos)
    """
    norm_query = strip_accents(query).strip()
    if not norm_query:
        return "", [], []

    raw_words = [w for w in norm_query.split() if w]
    norm_words = [w for w in raw_words if w not in SEARCH_STOPWORDS] or raw_words

    roots: list[str] = []
    seen: set[str] = set()

    def add_root(r: str):
        if r and r not in seen:
            seen.add(r)
            roots.append(r)

    for w in norm_words:
        add_root(w)
        stem = _light_spanish_stem(w)
        if stem != w:
            add_root(stem)
        for triggers, expansions in SYNONYM_FAMILIES:
            if w in triggers or stem in triggers or any(
                len(w) >= 5 and (w.startswith(t) or t.startswith(w)) for t in triggers if len(t) >= 5
            ):
                for exp in expansions:
                    add_root(exp)

    return norm_query, norm_words, roots


def score_business_for_query(business, norm_query: str, norm_words: list[str], expanded_roots: list[str]) -> int:
    """Calcula puntaje de relevancia de un Business para un query (0 = no coincide)."""
    if not norm_query:
        return 70 if business.is_featured else 60

    b_norm_name = strip_accents(business.name)
    b_norm_desc = strip_accents(business.description)
    b_norm_addr = strip_accents(business.address)
    b_norm_cat = strip_accents(business.category.name if business.category else "")
    b_norm_tags = [strip_accents(t.name) for t in business.tags.all()]

    score = 0

    # 1. Coincidencia directa (mayor peso)
    if norm_query in b_norm_name:
        score += 80 if norm_query == b_norm_name else 55
    elif any(w in b_norm_name for w in norm_words):
        score += 35
    elif any(r in b_norm_name for r in expanded_roots):
        score += 30

    if norm_query in b_norm_cat:
        score += 45
    elif any(w in b_norm_cat for w in norm_words):
        score += 30
    elif any(r in b_norm_cat for r in expanded_roots):
        score += 35

    if any(norm_query in t for t in b_norm_tags):
        score += 50
    elif any(any(w in t for t in b_norm_tags) for w in norm_words):
        score += 35
    elif any(any(r in t for t in b_norm_tags) for r in expanded_roots):
        score += 30

    if norm_query in b_norm_desc or any(w in b_norm_desc for w in norm_words):
        score += 20
    elif any(r in b_norm_desc for r in expanded_roots):
        score += 18

    if norm_query in b_norm_addr:
        score += 15

    if score > 0 and business.is_featured:
        score += 10

    return score


def build_page_window(page_obj, window_size: int = 5) -> list[int]:
    """Devuelve hasta `window_size` números de página centrados alrededor de la página actual."""
    total = page_obj.paginator.num_pages
    current = page_obj.number
    if total <= window_size:
        return list(range(1, total + 1))
    half = window_size // 2
    start = max(1, current - half)
    end = start + window_size - 1
    if end > total:
        end = total
        start = max(1, end - window_size + 1)
    return list(range(start, end + 1))

