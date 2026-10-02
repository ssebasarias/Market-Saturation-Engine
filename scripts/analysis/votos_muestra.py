"""Muestra de ≈ 200 productos para el «Tinder de productos» multiusuario (agente-muestra-votos, 2026-09-30).

Varias personas (el dueño y dropshippers) votan si cada producto es interesante para vender en dropshipping
(sí / no / duda). Todas votan los mismos productos; esta muestra es esa lista. Luego ``votos_analisis.py`` mide el
acuerdo y entrena un primer modelo con los votos.

Qué hace (solo lectura de ``mse_dev``; la sesión es ``READ ONLY``):

1. **Universo:** clústeres del build publicado (``cv2.8``) con ``vigencia = 'vista'``. De cada clúster se muestra
   un listado: el representante si cumple, si no otro miembro. El listado debe estar activo, ser ``PRODUCT``, haberse
   visto en el censo (``last_seen_at`` ≥ 2026-09-25 00:00 −05, D-566) y tener precio de proveedor ≥ 1.000 COP. Su foto
   principal (``product_images.position = 0``) debe ser una foto real: ``photo_content`` con el detector
   ``foto-siglip-lr-v1`` y ``is_product_photo``, sobre un embedding vigente (``stale_since`` nulo, H-566). Se
   excluyen las categorías de contenido adulto (la página es compartida).
2. **Grupos a propósito:**
   - ``dueno_bueno``: los únicos confirmados y los héroes rescatados de la página «Verificación en Dropi»
     (``scripts/exp/dropi_probe_page.py``: CUIDADO, GADGETS, RESCATADOS salvo el «probable») y el caso fijo de D-555
     que no está en esas listas (bolsa térmica peluche, 1941117). Se muestra el propio listado verificado.
   - ``variedades``: ≈ 20 «de tienda de variedades»; el título **empieza** por balde, cable, control remoto,
     repuesto, cuaderno o planeador.
3. **Resto estratificado:** selección voraz con semilla fija. En cada paso se sortea un lote de candidatos y se
   elige el que más reduce el déficit frente a las metas de cinco estratos: categoría (reparto por raíz del tamaño),
   banda de costo (3), ``type_kind`` (4), nivel de saturación de la API (5) y demanda (con / sin). Restricciones:
   ≤ 2 por identidad de proveedor, un solo clúster por grupo de tipo (``type_group``; ≤ 5 por grupo de insumo) y
   por ``title_core``.
4. **Fotos:** se descarga la foto principal (dominio de relleno → CloudFront), se reduce a 480 px de lado mayor
   (JPEG calidad 80) y se comprueba que cargue, que no sea diminuta ni plana, y que no repita otra foto ya elegida
   (pHash ≤ 8 o coseno SigLIP ≥ 0.93 entre las fotos principales). Una foto que falla descarta el candidato y la
   selección sigue con el siguiente. ``REVISION_VISUAL`` rechaza los listados cuya foto se vio mala en la revisión a
   ojo de las hojas de contacto (logo, caja cerrada) aunque el detector la aceptara.

La muestra publicada es el JSON: el script la reproduce con la misma semilla solo sobre el mismo estado de la BD
(``photo_content``, ``supplier_groups`` y ``last_seen_at`` cambian con cada refresco).

Uso (desde el worktree o el checkout; lee el ``.env``):

    OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 py scripts/analysis/votos_muestra.py            # muestra + fotos
    ... --dry-run                                                                            # sin descargar

Salidas en ``docs/evidencia/muestra-votos/``: ``muestra-200.json``, ``fotos/<product_id>.jpg``,
``composicion.md`` (tablas por estrato generadas aquí) y ``seleccion-log.json`` (descartes y motivos).
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import math
import random
import re
import sys
import time
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from saturation_engine.console import utf8_stdio  # noqa: E402
from saturation_engine.services.image_urls import image_url_candidates  # noqa: E402

utf8_stdio()

OUT_DIR = ROOT / "docs" / "evidencia" / "muestra-votos"
BUILD = "cv2.8"
SEEN_CUTOFF = "2026-09-25T00:00:00-05:00"   # corte del censo deep (D-566)
DETECTOR = "foto-siglip-lr-v1"               # agente-foto (D-545…D-549)
IDENTITY_VERSION = "sg-v3"                   # cv2.8 usaba sg-v2, reemplazada por sg-v3 a las 15:27 (H-619)
SEED = 20260930
N_TOTAL = 200
N_VARIEDADES = 20
PHOTO_SIDE = 480
PHOTO_QUALITY = 80
PHASH_MAX = 8          # distancia de Hamming ≤ 8 (pHash 64 bits) = la misma foto
SIGLIP_DUP = 0.93      # coseno SigLIP ≥ 0.93 entre fotos principales = misma foto o mismo producto (H-311)
BATCH = 400            # candidatos sorteados por paso de la selección voraz
MAX_PER_SUPPLIER = 2
# Revisión a ojo de las hojas de contacto (agente-muestra-votos, 2026-09-30): el detector aceptó como foto real el
# logo de la tienda. Se rechaza al elegirlo (no se quita del universo, así el sorteo previo no cambia).
REVISION_VISUAL = {
    1343241: "la foto principal es el logo de Zococio, no el producto",
    2187998: "la foto muestra solo una caja negra cerrada en la mano, no el reloj",
}
INSUMO_PER_GROUP = 5
MIN_COST_COP = 1_000   # precios de relleno (1 COP, «envío gratis» a 500) fuera

# Únicos confirmados y rescatados (página «Verificación en Dropi», scripts/exp/dropi_probe_page.py, versión 3:
# CUIDADO + GADGETS + RESCATADOS sin el «probable» 1924860; los CORREGIDOS por b10 ya no están en esas listas) y el
# caso fijo de D-555 que falta (1941117). Veredictos del orquestador con sesión real (H-540, H-541, H-577, H-595).
DUENO_BUENO = {
    256322: "Mammoth (Unmerco)", 2137858: "umex bálsamo", 2222301: "sérum NAD+", 1891878: "faja Vitality",
    2023726: "DermaMag", 2098795: "Alpha Bites", 2151741: "Glizen", 973647: "gorra Travel Hair", 1084719: "KE-MA",
    2103724: "Colvid", 2217542: "gomitas de guanábana", 1744080: "Base Serum 10",
    1944096: "filtro silencioso de acuario", 932016: "lector de código de barras", 1929226: "extensión multicarga",
    2054923: "tirador de mano con cable", 1671237: "arepera 6 puestos", 1723556: "pato dispensador de palillos",
    1342992: "rompecabezas de metal", 2004308: "masilla de hierro", 618148: "espejo joyero LED",
    2039946: "spray de algas", 494596: "Peti Poop", 1829898: "chaleco moldeador de brazos",
    1941117: "bolsa térmica peluche para cólicos (D-555)",
}
# «Tienda de variedades» según el dueño: el título empieza por el sustantivo (el producto ES un balde, un cable…).
VARIEDADES = [
    ("balde", r"^baldes?\b"), ("cable", r"^cables?\b"), ("control remoto", r"^control(es)? remotos?\b"),
    ("repuesto", r"^repuestos?\b"), ("cuaderno", r"^cuadernos?\b"), ("planeador", r"^planeador(es)?\b"),
]

# Categorías de Dropi (sin tildes, minúsculas) → grupo del estrato.
CAT_GROUPS = {
    "belleza": ["belleza", "capilar", "perfumes", "perfumeria", "belleza y cuidado personal", "corporal"],
    "bienestar": ["bienestar", "salud y bienestar", "suplementos", "aceites para masajes"],
    "salud": ["salud", "cuidado personal y salud", "salud y nutricion", "salud y belleza"],
    "hogar": ["hogar", "cocina", "aseo", "navidad", "halloween", "decoracion", "decoracion para el hogar",
              "hogar y accesorios", "higiene y limpieza", "limpieza y aseo", "electrodomesticos", "natural home",
              "textiles"],
    "tecnologia": ["tecnologia", "electronica", "electronicos", "gadgets", "tecnologia (tg)"],
    "herramientas": ["herramientas", "ferreteria y cacharro"],
    "vehiculos": ["vehiculos", "automovil", "accesorios para vehiculos", "automotriz", "motos", "lubricantes"],
    "jugueteria": ["jugueteria", "juguetes", "juguetes para ninos", "juegos", "piñateria", "pinateria"],
    "mascotas": ["mascotas"],
    "bebe": ["bebe", "bebes", "infantil"],
    "deportes": ["deportes", "ropa deportiva", "camping", "pesca", "fitness", "defensa personal"],
    "moda": ["moda", "bisuteria", "ropa", "calzado", "tenis", "gorras", "bolsos", "accesorios", "camisetas",
             "casual", "sandalias", "mocasines", "botines", "moda funcional", "accesorios de moda", "cadenas",
             "zapatos casuales mujer", "billeteras"],
}
EXCLUDED_CATS = {"sex shop", "cosmetologia erotica", "bienestar sexual"}
# Contenido adulto fuera de esas categorías (la página es compartida). No se aplica a los buenos del dueño.
ADULT_TITLE_RE = re.compile(r"\b(erotic[oa]s?|sexual(es)?|sex|sexy|vibrador(es)?|consolador(es)?|dildo|lubricante "
                            r"intimo|retardante|preservativos?|condon(es)?|lenceria)\b")
CAT_OF = {name: g for g, names in CAT_GROUPS.items() for name in names}

COST_BANDS = [("baja", 0, 25_000), ("media", 25_000, 60_000), ("alta", 60_000, float("inf"))]
TYPE_VALUES = ["hero", "catalog", "insumo", "sin_medir"]
LEVELS = ["muy_baja", "baja", "media", "alta", "descartable"]
DEMAND_VALUES = ["con_demanda", "sin_demanda"]
BRAND_FLOOR_MEDIA, BRAND_FLOOR_ALTA = 3, 5   # marca-v1 (D-561), como views/v2/builders.py

TARGET_SHARES = {
    "banda_costo": {"baja": 1 / 3, "media": 1 / 3, "alta": 1 / 3},
    "tipo": {"hero": 0.40, "catalog": 0.25, "insumo": 0.10, "sin_medir": 0.25},
    "saturacion": {lv: 0.20 for lv in LEVELS},
    "demanda": {"con_demanda": 0.35, "sin_demanda": 0.65},
}
DIM_WEIGHT = {"categoria": 1.5, "banda_costo": 1.0, "tipo": 1.0, "saturacion": 1.0, "demanda": 1.0}
DIMS = list(DIM_WEIGHT)

POOL_SQL = """
WITH w AS (
    SELECT w.cluster_id, w.n_suppliers, w.gate_passed, w.sat_view_m, w.brand_suppliers, w.type_kind, w.type_group,
           w.demand_units, w.demand_users, w.concept_level, w.type_level, c.category_primary AS cat_cluster,
           c.representative_product_id AS rep, c.n_listings
    FROM winners_v2 w JOIN clusters_v2 c ON c.cluster_id = w.cluster_id
    WHERE w.build_version = %(build)s AND w.vigencia = 'vista'
), pick AS (
    SELECT DISTINCT ON (w.cluster_id)
           w.*, p.product_id, p.title, p.title_clean, p.title_core, p.sale_price, p.suggested_price, p.supplier_id,
           p.category_primary AS cat_product, pi.id AS image_id, pi.url AS image_url, pc.score AS photo_score
    FROM w
    JOIN cluster_membership_v2 cm ON cm.cluster_id = w.cluster_id AND cm.build_version = %(build)s
    JOIN products p ON p.product_id = cm.product_id
    JOIN product_images pi ON pi.product_id = p.product_id AND pi.position = 0
    JOIN image_embeddings ie ON ie.image_id = pi.id AND ie.stale_since IS NULL
    JOIN photo_content pc ON pc.image_id = pi.id AND pc.detector_version = %(detector)s AND pc.is_product_photo
    WHERE p.is_active AND p.listing_kind = 'PRODUCT' AND p.last_seen_at >= %(cutoff)s
      AND p.sale_price >= %(min_cost)s
    ORDER BY w.cluster_id, (p.product_id = w.rep) DESC, p.last_seen_at DESC, p.product_id
)
SELECT pick.*, s.name AS supplier_name, s.store_name, sg.group_id
FROM pick
LEFT JOIN suppliers s ON s.supplier_id = pick.supplier_id
LEFT JOIN supplier_groups sg ON sg.supplier_id = pick.supplier_id AND sg.version = %(sg)s
"""

# Los listados del dueño se muestran tal cual (no el representante de su clúster): mismas condiciones, por product_id.
OWNER_SQL = """
SELECT DISTINCT ON (p.product_id)
       w.cluster_id, w.n_suppliers, w.gate_passed, w.sat_view_m, w.brand_suppliers, w.type_kind, w.type_group,
       w.demand_units, w.demand_users, w.concept_level, w.type_level, c.category_primary AS cat_cluster,
       c.representative_product_id AS rep, c.n_listings, w.vigencia,
       p.product_id, p.title, p.title_clean, p.title_core, p.sale_price, p.suggested_price, p.supplier_id,
       p.category_primary AS cat_product, p.is_active, p.listing_kind, p.last_seen_at,
       pi.id AS image_id, pi.url AS image_url, pc.score AS photo_score, pc.is_product_photo,
       (ie.image_id IS NOT NULL AND ie.stale_since IS NULL) AS emb_fresh,
       s.name AS supplier_name, s.store_name, sg.group_id
FROM products p
LEFT JOIN cluster_membership_v2 cm ON cm.product_id = p.product_id AND cm.build_version = %(build)s
LEFT JOIN clusters_v2 c ON c.cluster_id = cm.cluster_id AND c.level = 'PRODUCT'
LEFT JOIN winners_v2 w ON w.cluster_id = c.cluster_id
LEFT JOIN product_images pi ON pi.product_id = p.product_id AND pi.position = 0
LEFT JOIN image_embeddings ie ON ie.image_id = pi.id
LEFT JOIN photo_content pc ON pc.image_id = pi.id AND pc.detector_version = %(detector)s
LEFT JOIN suppliers s ON s.supplier_id = p.supplier_id
LEFT JOIN supplier_groups sg ON sg.supplier_id = p.supplier_id AND sg.version = %(sg)s
WHERE p.product_id = ANY(%(pids)s)
ORDER BY p.product_id, (w.cluster_id IS NULL), c.cluster_id
"""


# ── utilidades puras ──────────────────────────────────────────────────────────────────────────────────────────────
def fold(s: str | None) -> str:
    """Minúsculas sin tildes (``Vehículos`` → ``vehiculos``)."""
    s = unicodedata.normalize("NFKD", (s or "").strip().lower())
    return "".join(ch for ch in s if not unicodedata.combining(ch))


def category_group(cat: str | None) -> str | None:
    """Grupo del estrato para una categoría de Dropi; ``None`` = excluida (adulto); ``otros`` = el resto."""
    f = fold(cat)
    if f in EXCLUDED_CATS:
        return None
    return CAT_OF.get(f, "otros")


def cost_band(cost: float) -> str:
    for name, lo, hi in COST_BANDS:
        if lo <= cost < hi:
            return name
    return COST_BANDS[-1][0]


def saturation_level(gate_passed, sat_view_m, brand_suppliers) -> str:
    """El nivel de la vista «todos» de la API (``views/v2/builders.saturation_level``: sat-v1 + piso de marca)."""
    if gate_passed:
        lvl = ("muy_baja" if sat_view_m == 1 else "baja" if sat_view_m == 2
               else "media" if sat_view_m in (3, 4) else "alta")
    else:
        lvl = "descartable"
    if gate_passed and brand_suppliers is not None:
        floor = "alta" if brand_suppliers >= BRAND_FLOOR_ALTA else "media" if brand_suppliers >= BRAND_FLOOR_MEDIA \
            else None
        if floor and LEVELS.index(floor) > LEVELS.index(lvl):
            lvl = floor
    return lvl


_EMOJI_RE = re.compile("[\U0001F000-\U0001FAFF☀-➿⬀-⯿️‍←-⇿⌀-⏿]")
_CODE_RE = re.compile(r"[\(\[]\s*(?:ref|cod|sku|código|codigo)?[\s.:#-]*[A-Z0-9-]{3,}\s*[\)\]]", re.IGNORECASE)
_REF_RE = re.compile(r"\b(?:ref|cod|sku)\b[\s.:#-]*[A-Z0-9-]*\d[A-Z0-9-]*", re.IGNORECASE)


def clean_title(title: str | None, max_len: int = 90) -> str:
    """Título para la tarjeta: sin emojis ni códigos de referencia, espacios normales, y en tipo oración si venía
    todo en mayúsculas. No cambia palabras (las marcas y los modelos quedan)."""
    t = unicodedata.normalize("NFKC", title or "")
    t = _EMOJI_RE.sub(" ", t)
    t = "".join(ch for ch in t if unicodedata.category(ch)[0] != "C" and unicodedata.category(ch) != "So")
    t = _CODE_RE.sub(" ", t)
    t = _REF_RE.sub(" ", t)
    t = re.sub(r"^\s*\d{4,}\s*[-–:.]\s*", "", t)        # «135099- base de maquillaje»
    t = re.sub(r"\s*[-–]\s*\d{5,}\s*$", "", t)           # «Camiseta OVERSIZE - 1673792»
    t = re.sub(r"\s*[-|/]\s*$", "", t)
    t = re.sub(r"\s+", " ", t).strip(" -_|/*.,;:")
    letters = [c for c in t if c.isalpha()]
    if letters and sum(c.isupper() for c in letters) / len(letters) > 0.7:
        t = t.lower()
        t = t[:1].upper() + t[1:]
    if len(t) > max_len:
        cut = t[:max_len].rsplit(" ", 1)[0]
        t = cut.rstrip(" -,;:") + "…"
    return t


def category_targets(pool_sizes: dict[str, int], total: int, min_per: int = 6) -> dict[str, int]:
    """Metas por grupo de categoría: reparto proporcional a la raíz del tamaño del universo (los grandes pesan más,
    los pequeños no desaparecen), con un mínimo; redondeo por restos mayores para sumar ``total``."""
    roots = {g: math.sqrt(n) for g, n in pool_sizes.items() if n > 0}
    s = sum(roots.values())
    raw = {g: max(min_per, total * r / s) for g, r in roots.items()}
    scale = total / sum(raw.values())
    raw = {g: v * scale for g, v in raw.items()}
    out = {g: int(v) for g, v in raw.items()}
    for g in sorted(raw, key=lambda g: raw[g] - out[g], reverse=True)[: total - sum(out.values())]:
        out[g] += 1
    return out


def share_targets(shares: dict[str, float], total: int) -> dict[str, int]:
    out = {k: int(v * total) for k, v in shares.items()}
    for k in sorted(shares, key=lambda k: shares[k] * total - out[k], reverse=True)[: total - sum(out.values())]:
        out[k] += 1
    return out


def term_quotas(available: dict[str, int], total: int) -> dict[str, int]:
    """Cupo por término de «variedades»: parejo, sin pasar de los candidatos que hay; lo que sobra va a los términos
    con más candidatos."""
    terms = [t for t, _ in VARIEDADES]
    q = share_targets({t: 1 / len(terms) for t in terms}, total)
    q = {t: min(q[t], available.get(t, 0)) for t in terms}
    while sum(q.values()) < total:
        spare = [t for t in terms if available.get(t, 0) > q[t]]
        if not spare:
            break
        t = max(spare, key=lambda t: (available[t] - q[t], -q[t]))
        q[t] += 1
    return q


def deficit_score(row: dict, counts: dict, targets: dict) -> float:
    """Cuánto reduce el déficit elegir ``row``: suma ponderada de (meta − actual)/meta en cada estrato (≥ 0)."""
    s = 0.0
    for d in DIMS:
        v = row[d]
        t = targets[d].get(v, 0)
        if t > 0:
            s += DIM_WEIGHT[d] * max(0.0, (t - counts[d][v]) / t)
    return s


# ── BD ────────────────────────────────────────────────────────────────────────────────────────────────────────────
def read_env(path: Path) -> dict:
    vals = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            vals[k.strip()] = v.strip().strip('"').strip("'")
    return vals


def connect():
    import psycopg

    env = read_env(ROOT / ".env")
    return psycopg.connect(host=env.get("POSTGRES_HOST", "localhost"), port=env.get("POSTGRES_PORT", "5434"),
                           dbname=env.get("POSTGRES_DB", "mse_dev"), user=env.get("POSTGRES_USER"),
                           password=env.get("POSTGRES_PASSWORD"),
                           options="-c default_transaction_read_only=on -c statement_timeout=900000")


def fetch_dicts(conn, sql: str, params: dict) -> list[dict]:
    with conn.cursor() as cur:
        cur.execute(sql, params)
        cols = [c.name for c in cur.description]
        return [dict(zip(cols, r)) for r in cur.fetchall()]


def image_vectors(conn, image_ids: list[int]) -> dict[int, np.ndarray]:
    """Embedding SigLIP (L2-normalizado) de cada imagen, leído como texto de pgvector."""
    if not image_ids:
        return {}
    with conn.cursor() as cur:
        cur.execute("SELECT image_id, embedding_visual::text FROM image_embeddings WHERE image_id = ANY(%s)",
                    (list(image_ids),))
        out = {}
        for iid, txt in cur.fetchall():
            if txt:
                v = np.asarray(json.loads(txt), dtype=np.float32)
                n = float(np.linalg.norm(v))
                out[iid] = v / n if n else v
        return out


# ── fotos ─────────────────────────────────────────────────────────────────────────────────────────────────────────
class PhotoChecker:
    """Descarga, reduce y compara las fotos elegidas (misma foto = pHash ≤ 8 o coseno SigLIP ≥ 0.93)."""

    def __init__(self, conn, photo_dir: Path, dry_run: bool):
        import requests

        self.conn, self.dir, self.dry = conn, photo_dir, dry_run
        self.session = requests.Session()
        self.session.headers["User-Agent"] = "Mozilla/5.0 (MSE muestra-votos)"
        self.hashes: dict[int, object] = {}
        self.vecs: dict[int, np.ndarray] = {}
        self.bytes: dict[int, int] = {}
        self.digests: dict[int, str] = {}

    def check(self, row: dict) -> tuple[bool, str]:
        import imagehash
        from PIL import Image, ImageOps

        pid = int(row["product_id"])
        vec = image_vectors(self.conn, [int(row["image_id"])]).get(int(row["image_id"]))
        if vec is not None:
            for other, ov in self.vecs.items():
                cos = float(vec @ ov)
                if cos >= SIGLIP_DUP:
                    return False, f"duplicado_siglip:{other}:{cos:.3f}"
        if self.dry:
            if vec is not None:
                self.vecs[pid] = vec
            return True, "ok_sin_descarga"
        content, last_err = None, "sin_url"
        for url in image_url_candidates(row["image_url"], "https://d39ru7awumhhs2.cloudfront.net/"):
            try:
                r = self.session.get(url, timeout=25)
                if r.status_code == 200 and r.content:
                    content = r.content
                    break
                last_err = f"http_{r.status_code}"
            except Exception as exc:  # red
                last_err = f"red:{type(exc).__name__}"
        if content is None:
            return False, last_err
        try:
            im = Image.open(io.BytesIO(content))
            im.load()
            im = ImageOps.exif_transpose(im).convert("RGB")
        except Exception as exc:
            return False, f"no_carga:{type(exc).__name__}"
        if max(im.size) < 200:
            return False, f"diminuta:{im.size[0]}x{im.size[1]}"
        gray = np.asarray(im.convert("L"), dtype=np.float32)
        if float(gray.std()) < 8.0:
            return False, f"plana:std={gray.std():.1f}"
        im.thumbnail((PHOTO_SIDE, PHOTO_SIDE), Image.LANCZOS)
        h = imagehash.phash(im)
        for other, oh in self.hashes.items():
            if h - oh <= PHASH_MAX:
                return False, f"duplicado_phash:{other}:{h - oh}"
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=PHOTO_QUALITY, optimize=True, progressive=True)
        data = buf.getvalue()
        (self.dir / f"{pid}.jpg").write_bytes(data)
        self.hashes[pid] = h
        if vec is not None:
            self.vecs[pid] = vec
        self.bytes[pid] = len(data)
        self.digests[pid] = hashlib.sha1(data).hexdigest()
        row["_foto_px"] = list(im.size)
        row["_foto_phash"] = str(h)
        return True, "ok"


# ── selección ─────────────────────────────────────────────────────────────────────────────────────────────────────
def enrich(row: dict) -> dict | None:
    """Estratos de una fila; ``None`` si la categoría queda excluida o falta el costo."""
    cat = row.get("cat_cluster") or row.get("cat_product")
    grp = category_group(cat)
    if grp is None or row.get("sale_price") is None:
        return None
    cost = float(row["sale_price"])
    row["categoria"] = grp
    row["categoria_dropi"] = cat
    row["costo_cop"] = int(round(cost))
    row["banda_costo"] = cost_band(cost)
    row["tipo"] = row.get("type_kind") or "sin_medir"
    row["saturacion"] = saturation_level(row.get("gate_passed"), row.get("sat_view_m"), row.get("brand_suppliers"))
    row["demanda"] = "con_demanda" if (row.get("demand_units") or 0) > 0 else "sin_demanda"
    row["identidad"] = f"g{row['group_id']}" if row.get("group_id") is not None else f"s{row.get('supplier_id')}"
    return row


class Selector:
    def __init__(self, targets: dict, checker: PhotoChecker, log: list):
        self.targets, self.checker, self.log = targets, checker, log
        self.counts = {d: Counter() for d in DIMS}
        self.chosen: list[dict] = []
        self.by_identity: Counter = Counter()
        self.type_groups: Counter = Counter()
        self.cores: set = set()
        self.clusters: set = set()

    def allowed(self, row: dict, strict: bool = True) -> str | None:
        if int(row["product_id"]) in REVISION_VISUAL:
            return "revision_visual"
        if row["cluster_id"] in self.clusters:
            return "cluster_repetido"
        if strict and self.by_identity[row["identidad"]] >= MAX_PER_SUPPLIER:
            return "tope_proveedor"
        if strict and row.get("type_group") is not None:
            # Héroe y catálogo: un clúster por grupo de tipo (el grupo ya es «el mismo tipo de producto»). Insumo:
            # tipo-v2 solo tiene 5 grupos muy amplios (repuestos, agro…): hasta INSUMO_PER_GROUP por grupo.
            key = (row["tipo"], row["type_group"])
            cap = INSUMO_PER_GROUP if row["tipo"] == "insumo" else 1
            if self.type_groups[key] >= cap:
                return "grupo_tipo_repetido"
        core = (row.get("title_core") or "").strip()
        if core and core in self.cores:
            return "title_core_repetido"
        return None

    def take(self, row: dict, grupo: str, strict: bool = True) -> bool:
        why = self.allowed(row, strict)
        if why is None:
            ok, why = self.checker.check(row)
            if ok:
                row["grupo"] = grupo
                self.chosen.append(row)
                for d in DIMS:
                    self.counts[d][row[d]] += 1
                self.by_identity[row["identidad"]] += 1
                if row.get("type_group") is not None:
                    self.type_groups[(row["tipo"], row["type_group"])] += 1
                if row.get("title_core"):
                    self.cores.add(row["title_core"].strip())
                self.clusters.add(row["cluster_id"])
                return True
        self.log.append({"product_id": int(row["product_id"]), "cluster_id": row.get("cluster_id"), "grupo": grupo,
                         "motivo": why})
        return False

    def greedy(self, pool: list[dict], n: int, grupo: str, rng: random.Random, quota_key=None, quotas=None):
        """Elige ``n`` filas de ``pool`` por déficit de estratos; ``quota_key``/``quotas`` limitan un subgrupo."""
        remaining = list(pool)
        got = Counter()
        added = 0
        while added < n and remaining:
            batch = rng.sample(remaining, min(BATCH, len(remaining)))
            if quota_key:
                batch = [r for r in batch if got[r[quota_key]] < quotas[r[quota_key]]] or batch
            best = max(batch, key=lambda r: (deficit_score(r, self.counts, self.targets), rng.random()))
            remaining.remove(best)
            if quota_key and got[best[quota_key]] >= quotas[best[quota_key]]:
                continue
            if self.take(best, grupo):
                added += 1
                if quota_key:
                    got[best[quota_key]] += 1
        return added


def md_table(title: str, rows: list[tuple], head: tuple) -> str:
    out = [f"### {title}", "", "| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    out += ["| " + " | ".join(str(x) for x in r) + " |" for r in rows]
    return "\n".join(out) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--build", default=BUILD)
    ap.add_argument("--seed", type=int, default=SEED)
    ap.add_argument("--n", type=int, default=N_TOTAL)
    ap.add_argument("--out-dir", default=str(OUT_DIR))
    ap.add_argument("--dry-run", action="store_true", help="sin descargar fotos ni escribir la muestra")
    args = ap.parse_args(argv)

    t0 = time.time()
    out_dir = Path(args.out_dir)
    photo_dir = out_dir / "fotos"
    if not args.dry_run:
        photo_dir.mkdir(parents=True, exist_ok=True)
        for old in photo_dir.glob("*.jpg"):
            old.unlink()
    rng = random.Random(args.seed)
    conn = connect()
    params = {"build": args.build, "detector": DETECTOR, "cutoff": SEEN_CUTOFF, "sg": IDENTITY_VERSION,
              "min_cost": MIN_COST_COP}

    pool_raw = fetch_dicts(conn, POOL_SQL, params)
    pool = [r for r in (enrich(r) for r in pool_raw)
            if r is not None and not ADULT_TITLE_RE.search(fold(r.get("title")))]
    pool.sort(key=lambda r: r["cluster_id"])   # orden estable antes de sortear
    print(f"universo: {len(pool_raw)} clústeres elegibles, {len(pool)} tras excluir categorías ({time.time()-t0:.0f} s)")

    sizes = Counter(r["categoria"] for r in pool)
    targets = {"categoria": category_targets(dict(sizes), args.n)}
    for d, shares in TARGET_SHARES.items():
        targets[d] = share_targets(shares, args.n)

    log: list[dict] = []
    checker = PhotoChecker(conn, photo_dir, args.dry_run)
    sel = Selector(targets, checker, log)

    # 1. Los buenos del dueño (listado propio, mismas condiciones).
    owner_rows = fetch_dicts(conn, OWNER_SQL, {**params, "pids": list(DUENO_BUENO)})
    owner_excluded = []
    cutoff_dt = datetime.fromisoformat(SEEN_CUTOFF)
    for r in sorted(owner_rows, key=lambda r: r["product_id"]):
        why = None
        if r.get("cluster_id") is None:
            why = f"sin clúster PRODUCT en {args.build}"
        elif r.get("vigencia") != "vista":
            why = f"vigencia={r.get('vigencia')}"
        elif not r.get("is_active") or r.get("listing_kind") != "PRODUCT":
            why = f"activo={r.get('is_active')} listing_kind={r.get('listing_kind')}"
        elif r.get("last_seen_at") is None or r["last_seen_at"] < cutoff_dt:
            why = f"last_seen_at={r.get('last_seen_at')}"
        elif not r.get("image_id"):
            why = "sin foto en posición 0"
        elif not r.get("is_product_photo"):
            why = f"foto no real ({DETECTOR}: {r.get('is_product_photo')})"
        elif not r.get("emb_fresh"):
            why = "embedding de la foto desactualizado"
        er = enrich(r) if why is None else None
        if why is None and er is None:
            why = "categoría excluida o sin costo"
        if why is None and not sel.take(er, "dueno_bueno", strict=False):
            why = log[-1]["motivo"]
        if why:
            owner_excluded.append({"product_id": r["product_id"], "nombre": DUENO_BUENO[r["product_id"]],
                                   "motivo": why})
    missing = set(DUENO_BUENO) - {r["product_id"] for r in owner_rows}
    owner_excluded += [{"product_id": p, "nombre": DUENO_BUENO[p], "motivo": "no está en products"} for p in missing]
    n_owner = sum(1 for r in sel.chosen if r["grupo"] == "dueno_bueno")
    print(f"dueño bueno: {n_owner}/{len(DUENO_BUENO)} (excluidos: {owner_excluded})")

    # 2. Tienda de variedades: el título empieza por el sustantivo; cupo parejo por término.
    var_pool = []
    for r in pool:
        t = fold(r.get("title_clean") or r.get("title"))
        for term, rx in VARIEDADES:
            if re.search(rx, t):
                var_pool.append({**r, "termino": term})
                break
    per_term = Counter(r["termino"] for r in var_pool)
    quotas = term_quotas(dict(per_term), N_VARIEDADES)
    n_var = sel.greedy(var_pool, N_VARIEDADES, "variedades", rng, quota_key="termino", quotas=quotas)
    print(f"variedades: {n_var} (candidatos por término: {dict(per_term)})")

    # 3. Resto estratificado.
    var_ids = {r["cluster_id"] for r in var_pool}
    rest = [r for r in pool if r["cluster_id"] not in var_ids]
    n_rest = sel.greedy(rest, args.n - len(sel.chosen), "estratificado", rng)
    print(f"estratificado: {n_rest}; total {len(sel.chosen)} ({time.time()-t0:.0f} s)")

    # Orden de la página: barajado con la semilla (los grupos no van juntos).
    chosen = list(sel.chosen)
    order = list(range(len(chosen)))
    random.Random(args.seed + 1).shuffle(order)
    items = []
    for pos, idx in enumerate(order, 1):
        r = chosen[idx]
        items.append({
            "id": f"v{pos:03d}",
            "product_id": int(r["product_id"]),
            "cluster_id": int(r["cluster_id"]),
            "titulo": clean_title(r["title"]),
            "titulo_original": r["title"],
            "categoria": r["categoria"],
            "categoria_dropi": r["categoria_dropi"],
            "costo_cop": r["costo_cop"],
            "foto": f"fotos/{int(r['product_id'])}.jpg",
            "foto_url": image_url_candidates(r["image_url"], "https://d39ru7awumhhs2.cloudfront.net/")[0],
            "estrato": {
                "grupo": r["grupo"],
                "categoria": r["categoria"],
                "banda_costo": r["banda_costo"],
                "tipo": r["tipo"],
                "saturacion": r["saturacion"],
                "demanda": r["demanda"],
                **({"termino": r["termino"]} if r.get("termino") else {}),
                **({"nota_dueno": DUENO_BUENO[int(r["product_id"])]} if r["grupo"] == "dueno_bueno" else {}),
            },
            "senales": {
                "n_proveedores": r.get("n_suppliers"),
                "demand_units": r.get("demand_units"),
                "demand_users": r.get("demand_users"),
                "concept_level": r.get("concept_level"),
                "type_level": r.get("type_level"),
                "type_group": r.get("type_group"),
                "brand_suppliers": r.get("brand_suppliers"),
                "gate_passed": r.get("gate_passed"),
                "sat_view_m": r.get("sat_view_m"),
                "precio_sugerido_cop": None if r.get("suggested_price") is None else int(r["suggested_price"]),
                "foto_score_no_producto": round(float(r["photo_score"]), 4) if r.get("photo_score") is not None
                else None,
            },
            "proveedor": r.get("store_name") or r.get("supplier_name"),
            "supplier_id": r.get("supplier_id"),
        })

    # Tablas de composición (generadas aquí).
    def tab(key, values, label):
        c = Counter(it["estrato"][key] for it in items)
        rows = [(v, c.get(v, 0), targets.get(key, {}).get(v, "—")) for v in values]
        return md_table(label, rows, ("valor", "n", "meta"))

    cats = sorted(targets["categoria"], key=lambda g: -targets["categoria"][g])
    grupo_c = Counter(it["estrato"]["grupo"] for it in items)
    cross = defaultdict(Counter)
    for it in items:
        cross[it["estrato"]["categoria"]][it["estrato"]["grupo"]] += 1
    md = [f"# Composición de la muestra de votos (generado por `scripts/analysis/votos_muestra.py`)", "",
          f"- Build `{args.build}`, semilla {args.seed}, {datetime.now().strftime('%Y-%m-%d %H:%M')} (hora local).",
          f"- Universo elegible: {len(pool_raw)} clústeres; {len(pool)} tras excluir contenido adulto.",
          f"- Elegidos: {len(items)} ({', '.join(f'{k} {v}' for k, v in grupo_c.items())}).",
          f"- Descartes durante la selección: {len(log)} ({dict(Counter(e['motivo'].split(':')[0] for e in log))}).",
          ""]
    md.append(md_table("Grupo", sorted(grupo_c.items(), key=lambda kv: -kv[1]), ("grupo", "n")))
    md.append(md_table("Categoría × grupo",
                       [(g, sum(cross[g].values()), targets["categoria"][g], cross[g]["dueno_bueno"],
                         cross[g]["variedades"], cross[g]["estratificado"], sizes[g]) for g in cats],
                       ("categoría", "n", "meta", "dueño", "variedades", "estratificado", "universo")))
    md.append(tab("banda_costo", [b for b, *_ in COST_BANDS], "Banda de costo (baja < 25.000; media 25.000–60.000; "
                                                              "alta ≥ 60.000 COP, precio del proveedor)"))
    md.append(tab("tipo", TYPE_VALUES, "Tipo (`type_kind`, tipo-v2; sin_medir = nulo)"))
    md.append(tab("saturacion", LEVELS, "Nivel de saturación (regla de la API: sat-v1 + piso de marca)"))
    md.append(tab("demanda", DEMAND_VALUES, "Demanda (`demand_units` > 0)"))
    tv = Counter(it["estrato"]["termino"] for it in items if it["estrato"].get("termino"))
    md.append(md_table("Variedades por término", sorted(tv.items()), ("término", "n")))
    md.append(md_table("Buenos del dueño excluidos por los filtros",
                       [(e["product_id"], e["nombre"], e["motivo"]) for e in owner_excluded] or [("—", "—", "—")],
                       ("product_id", "nombre", "motivo")))
    costs = sorted(it["costo_cop"] for it in items)
    total_bytes = sum(checker.bytes.values())
    md += [f"- Costo: mínimo {costs[0]:,}, mediana {costs[len(costs)//2]:,}, máximo {costs[-1]:,} COP.".replace(",", "."),
           f"- Fotos: {len(checker.bytes)} archivos, {total_bytes/1024/1024:.2f} MB en total "
           f"(media {total_bytes/max(1,len(checker.bytes))/1024:.0f} KB); lado mayor {PHOTO_SIDE} px, JPEG calidad "
           f"{PHOTO_QUALITY}.",
           f"- Duplicados visuales: ninguna pareja elegida con pHash ≤ {PHASH_MAX} ni coseno SigLIP ≥ {SIGLIP_DUP} "
           f"(se comprueba al elegir; verificación final abajo).", ""]

    # Verificación final: todas las fotos cargan, no hay dos iguales (sha1, pHash, SigLIP).
    verif = {"fotos_ok": 0, "fotos_faltan": [], "sha1_repetidos": 0, "phash_min": None, "siglip_max": None}
    if not args.dry_run:
        import imagehash
        from PIL import Image

        hs = {}
        for it in items:
            p = out_dir / it["foto"]
            try:
                with Image.open(p) as im:
                    im.load()
                    hs[it["product_id"]] = imagehash.phash(im.convert("RGB"))
                verif["fotos_ok"] += 1
            except Exception:
                verif["fotos_faltan"].append(it["product_id"])
        ids = list(hs)
        dmin = min((hs[a] - hs[b] for i, a in enumerate(ids) for b in ids[i + 1:]), default=None)
        verif["phash_min"] = dmin
        verif["sha1_repetidos"] = len(checker.digests) - len(set(checker.digests.values()))
    vecs = checker.vecs
    if len(vecs) > 1:
        m = np.stack(list(vecs.values()))
        sim = m @ m.T
        np.fill_diagonal(sim, -1)
        verif["siglip_max"] = round(float(sim.max()), 4)
        verif["siglip_con_vector"] = len(vecs)
    md.append(md_table("Verificación final de fotos", sorted(verif.items()), ("comprobación", "valor")))

    meta = {
        "generado": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "script": "scripts/analysis/votos_muestra.py",
        "build": args.build, "semilla": args.seed, "n": len(items),
        "filtros": {"vigencia": "vista", "last_seen_desde": SEEN_CUTOFF, "listing_kind": "PRODUCT",
                    "activo": True, "costo_min_cop": MIN_COST_COP, "foto_real": f"photo_content {DETECTOR} is_product_photo (posición 0)",
                    "categorias_excluidas": sorted(EXCLUDED_CATS)},
        "estratos": {"banda_costo_cop": {b: [lo, None if hi == float('inf') else hi] for b, lo, hi in COST_BANDS},
                     "metas": targets},
        "foto": {"lado_mayor_px": PHOTO_SIDE, "calidad_jpeg": PHOTO_QUALITY, "dup_phash_max": PHASH_MAX,
                 "dup_siglip_min": SIGLIP_DUP, "bytes_total": total_bytes},
        "verificacion": verif,
        "aviso_pagina": "No mostrar 'estrato' ni 'senales' a los votantes: sesgan el voto. La tarjeta lleva foto, "
                        "título y costo; el orden de la lista es el de 'id' (ya barajado).",
    }
    if args.dry_run:
        for it in items:
            e = it["estrato"]
            print(f"{it['id']} {e['grupo'][:6]:6} {e['categoria'][:8]:8} {it['costo_cop']:>7} {e['tipo'][:7]:7} "
                  f"{e['saturacion'][:8]:8} {e['demanda'][:3]} {it['titulo']}")
    print("\n".join(md))
    if not args.dry_run:
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "muestra-200.json").write_text(
            json.dumps({"meta": meta, "productos": items}, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
        (out_dir / "composicion.md").write_text("\n".join(md), encoding="utf-8")
        (out_dir / "seleccion-log.json").write_text(
            json.dumps({"descartes": log, "dueno_excluidos": owner_excluded}, ensure_ascii=False, indent=1,
                       default=str), encoding="utf-8")
    print(f"listo en {time.time()-t0:.0f} s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
