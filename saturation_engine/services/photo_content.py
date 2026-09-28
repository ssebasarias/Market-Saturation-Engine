"""Foto válida sin descarga (H-537, H-565…H-569; D-545…D-549 propuestas): ¿la foto muestra el producto?

Problema (H-537): «ganadores» del top-100 de ``cv2.8`` cuya única foto es un logo («OUTLET IMPORTADORA»), un letrero
«PRODUCTO PRIVADO» o una captura de pantalla de un panel de ventas. La compuerta ``sin_foto`` solo ve los marcadores
por pHash repetido (D-331/D-332): no ve un logo único ni una captura. Y sin foto un listado no se empareja con nada,
así que parece único y sube.

Detector (versión en ``photo_detectors/<versión>.json``, ajustado por ``fit_photo_detector``): el embedding visual
SigLIP ``so400m-patch14-384`` que el vectorizador ya guardó por imagen (``image_embeddings``, L2-normalizado, salida de
``get_image_features``) vive en el mismo espacio que ``get_text_features`` de la torre de texto de SigLIP; su coseno con
frases («a company logo», «the words PRODUCTO PRIVADO», «a screenshot of a sales dashboard», «a photo of a physical
product», …) es la similitud texto-imagen del modelo. Una regresión logística sobre esas similitudes (escaladas por
``exp(logit_scale)``), ajustada con fotos etiquetadas a mano, es lineal en el embedding:

    score(img) = Σ_k w_k · scale · cos(img, t_k) + b = img · v + b,    v = scale · Σ_k w_k t_k

así que el detector entero es un vector ``v`` de 1152 números y un sesgo: se aplica en PostgreSQL con pgvector
(``-(embedding <#> v) + b``) sobre las 240k imágenes en ≈ 1–2 min, sin descargar nada ni cargar el modelo.
``score ≥ threshold`` = la foto no muestra el producto.

Por producto: un listado «no tiene foto real» si tiene al menos una imagen clasificada y **ninguna** es foto del
producto (:func:`products_without_real_photo`). Sin imágenes clasificadas no se decide (no se excluye por esto).

Limitación medida (H-566): el vectorizador no vuelve a vectorizar un producto cuyo gallery cambió; el loader reescribe
``product_images.url`` por posición, así que el embedding de una imagen puede describir la foto que había en esa
posición al vectorizar, no la de hoy. La validación del detector se hizo contra la foto de hoy (lo que ve el
dropshipper), con ese ruido incluido.
"""

from __future__ import annotations

import json
import math
import time
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from django.db import connection, transaction

DETECTOR_DIR = Path(__file__).with_name("photo_detectors")
#: the detector version the ranking gate uses by default (ranking-v4f)
DEFAULT_DETECTOR = "foto-siglip-lr-v1"
EMBED_DIM = 1152


@dataclass(frozen=True)
class PhotoDetector:
    """A fitted detector: ``score = v · embedding + intercept``; ``score >= threshold`` = not a product photo."""

    version: str
    embedding_model_version: str
    direction: tuple[float, ...]
    intercept: float
    threshold: float
    prompts: tuple[tuple[str, str, float], ...] = ()  # (class, text, weight)
    meta: dict = field(default_factory=dict, compare=False, hash=False)

    def __post_init__(self):
        if len(self.direction) != EMBED_DIM:
            raise ValueError(f"direction must have {EMBED_DIM} numbers, got {len(self.direction)}")
        if not all(math.isfinite(x) for x in self.direction) or not math.isfinite(self.intercept):
            raise ValueError("direction/intercept must be finite")

    def score(self, embedding: Sequence[float]) -> float:
        """Decision value for one L2-normalised image embedding (pure; the same number the SQL computes)."""
        if len(embedding) != EMBED_DIM:
            raise ValueError(f"embedding must have {EMBED_DIM} numbers")
        return float(sum(a * b for a, b in zip(self.direction, embedding)) + self.intercept)

    def is_product_photo(self, score: float) -> bool:
        return score < self.threshold

    @property
    def vector_literal(self) -> str:
        return vector_literal(self.direction)

    @classmethod
    def from_dict(cls, d: dict) -> "PhotoDetector":
        return cls(version=str(d["version"]), embedding_model_version=str(d["embedding_model_version"]),
                   direction=tuple(float(x) for x in d["direction"]), intercept=float(d["intercept"]),
                   threshold=float(d["threshold"]),
                   prompts=tuple((str(p["class"]), str(p["text"]), float(p["weight"])) for p in d.get("prompts", [])),
                   meta={k: v for k, v in d.items() if k not in {"version", "embedding_model_version", "direction",
                                                                  "intercept", "threshold", "prompts"}})

    def to_dict(self) -> dict:
        return {"version": self.version, "embedding_model_version": self.embedding_model_version,
                "threshold": self.threshold, "intercept": self.intercept,
                "prompts": [{"class": c, "text": t, "weight": w} for c, t, w in self.prompts],
                **self.meta, "direction": list(self.direction)}


def vector_literal(values: Iterable[float]) -> str:
    """pgvector text literal (``'[x,y,…]'``), 9 significant digits (float32 round trip)."""
    return "[" + ",".join(f"{float(x):.9g}" for x in values) + "]"


def available_detectors() -> list[str]:
    return sorted(p.stem for p in DETECTOR_DIR.glob("*.json"))


def load_detector(version: str | None = None) -> PhotoDetector:
    """The detector ``version`` (default :data:`DEFAULT_DETECTOR`) from ``photo_detectors/<version>.json``."""
    name = (version or DEFAULT_DETECTOR).strip()
    path = DETECTOR_DIR / f"{name}.json"
    if not path.is_file():
        raise ValueError(f"detector de foto desconocido {name!r}; hay {available_detectors()}")
    det = PhotoDetector.from_dict(json.loads(path.read_text(encoding="utf-8")))
    if det.version != name:
        raise ValueError(f"{path.name} declara la versión {det.version!r}")
    return det


def table_available() -> bool:
    with connection.cursor() as cur:
        cur.execute("SELECT to_regclass('photo_content') IS NOT NULL AND to_regclass('image_embeddings') IS NOT NULL")
        return bool(cur.fetchone()[0])


# ── marking (the only writes: table photo_content) ───────────────────────────
_MARK_SQL = """
    INSERT INTO photo_content (image_id, product_id, detector_version, score, is_product_photo,
                               embedding_model_version, embedding_processed_at, classified_at)
    SELECT e.image_id, e.product_id, %(ver)s, s.score, s.score < %(thr)s, e.model_version, e.processed_at, now()
    FROM image_embeddings e
    CROSS JOIN LATERAL (SELECT (-(e.embedding_visual <#> %(v)s::vector)) + %(b)s AS score) s
    LEFT JOIN photo_content pc ON pc.image_id = e.image_id AND pc.detector_version = %(ver)s
    WHERE e.embedding_visual IS NOT NULL AND e.model_version = %(mv)s
      AND e.image_id >= %(lo)s AND e.image_id < %(hi)s
      AND (%(rescore)s OR pc.id IS NULL OR pc.embedding_processed_at IS DISTINCT FROM e.processed_at)
    ON CONFLICT (image_id, detector_version) DO UPDATE SET
        product_id = EXCLUDED.product_id, score = EXCLUDED.score, is_product_photo = EXCLUDED.is_product_photo,
        embedding_model_version = EXCLUDED.embedding_model_version,
        embedding_processed_at = EXCLUDED.embedding_processed_at, classified_at = EXCLUDED.classified_at
"""

_PENDING_SQL = """
    SELECT count(*) FROM image_embeddings e
    LEFT JOIN photo_content pc ON pc.image_id = e.image_id AND pc.detector_version = %(ver)s
    WHERE e.embedding_visual IS NOT NULL AND e.model_version = %(mv)s
      AND (%(rescore)s OR pc.id IS NULL OR pc.embedding_processed_at IS DISTINCT FROM e.processed_at)
"""

# rows whose image lost its embedding of the detector's model (a re-vectorisation with another model)
_ORPHANS_SQL = """
    DELETE FROM photo_content pc
    WHERE pc.detector_version = %(ver)s AND NOT EXISTS (
        SELECT 1 FROM image_embeddings e WHERE e.image_id = pc.image_id AND e.model_version = %(mv)s
          AND e.embedding_visual IS NOT NULL)
"""


def mark_images(det: PhotoDetector, *, rescore: bool = False, chunk: int = 50000, dry_run: bool = False,
                log: Callable[[str], None] | None = None) -> dict:
    """Classify every stored image embedding of ``det.embedding_model_version`` that has no row of ``det.version``
    in ``photo_content`` or whose embedding changed since (``processed_at``); ``rescore`` = every image again (a new
    threshold). Idempotent: a second run writes nothing. The score is computed in PostgreSQL, ``chunk`` image ids per
    statement and transaction. ``dry_run`` only counts what would be written."""
    t0 = time.monotonic()
    params = {"ver": det.version, "thr": det.threshold, "v": det.vector_literal, "b": det.intercept,
              "mv": det.embedding_model_version, "rescore": bool(rescore)}
    with connection.cursor() as cur:
        cur.execute(_PENDING_SQL, params)
        pending = int(cur.fetchone()[0])
        cur.execute("SELECT min(image_id), max(image_id) FROM image_embeddings WHERE model_version = %s",
                    [det.embedding_model_version])
        lo, hi = cur.fetchone()
    out = {"detector": det.version, "pending": pending, "written": 0, "orphans_deleted": 0, "dry_run": dry_run}
    if dry_run:
        out["seconds"] = round(time.monotonic() - t0, 1)
        return out
    if pending and lo is not None:
        for start in range(int(lo), int(hi) + 1, chunk):
            with transaction.atomic(), connection.cursor() as cur:
                cur.execute(_MARK_SQL, {**params, "lo": start, "hi": start + chunk})
                out["written"] += max(cur.rowcount, 0)
            if log:
                log(f"  image_id < {start + chunk:,}: {out['written']:,} filas ({time.monotonic() - t0:.0f} s)")
    with transaction.atomic(), connection.cursor() as cur:
        cur.execute(_ORPHANS_SQL, params)
        out["orphans_deleted"] = max(cur.rowcount, 0)
    out["seconds"] = round(time.monotonic() - t0, 1)
    return out


def summary(version: str | None = None) -> dict:
    """Counts of one detector version: images, non-product images, products, products without a real photo."""
    ver = (version or DEFAULT_DETECTOR).strip()
    with connection.cursor() as cur:
        cur.execute(
            """SELECT count(*), count(*) FILTER (WHERE NOT is_product_photo), count(DISTINCT product_id)
               FROM photo_content WHERE detector_version = %s""", [ver])
        n_img, n_non, n_prod = cur.fetchone()
        cur.execute(
            """SELECT count(*) FROM (SELECT product_id FROM photo_content WHERE detector_version = %s
               GROUP BY product_id HAVING NOT bool_or(is_product_photo)) x""", [ver])
        n_none = cur.fetchone()[0]
    return {"detector": ver, "images": int(n_img), "images_not_product": int(n_non), "products": int(n_prod),
            "products_without_real_photo": int(n_none)}


# ── reading (ranking gate, reports) ──────────────────────────────────────────
def products_without_real_photo(product_ids: Iterable[int], version: str | None = None,
                                chunk: int = 20000) -> set[int]:
    """The subset of ``product_ids`` with at least one image classified by ``version`` and none that shows the
    product. A product with no classified image is not in the result (nothing is decided about it). Read-only."""
    ids = sorted({int(p) for p in product_ids})
    if not ids or not table_available():
        return set()
    ver = (version or DEFAULT_DETECTOR).strip()
    out: set[int] = set()
    with connection.cursor() as cur:
        for k in range(0, len(ids), chunk):
            cur.execute(
                """SELECT product_id FROM photo_content WHERE detector_version = %s AND product_id = ANY(%s)
                   GROUP BY product_id HAVING NOT bool_or(is_product_photo)""", [ver, ids[k:k + chunk]])
            out.update(int(r[0]) for r in cur.fetchall())
    return out
