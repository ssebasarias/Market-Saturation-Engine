"""Fotos marcador por frecuencia (análisis del agente-bandas-2 para ``bands-v4``; **no** forma parte de ``BANDS_V4``).

Estado (agente-bandas-3, D-382): herramienta de análisis. La revisión a ojo dio 8 de 15 marcadores verdaderos entre los
pHash más frecuentes y 1 de 14 en la cola (H-401): no se usa en las bandas hasta medirla con etiquetas.

Un proveedor que no quiere mostrar su producto sube a Dropi la misma imagen para muchos listados distintos: el banner
«PRODUCTO PRIVADO» de Life & Natura o de Explora Tu Vida, un sello «PRIVADO», un lienzo en blanco. La detección de
``bands-v3`` (``image_duplicates.placeholder_main_images``) los reconoce por el nombre del archivo o por un pHash
**exacto** compartido por ≥ 6 listados con títulos incoherentes. Cuando el banner se vuelve a codificar (WhatsApp,
recortes, «PRIVADO (2).png») el pHash cambia 1–3 bits y cada variante queda con pocos listados; y los banners de un
proveedor pequeño no llegan a 6.

Regla por frecuencia: la **familia** de una foto principal son los listados cuya foto principal está a Hamming ≤ h de
ella (no es transitiva: el vecindario de cada pHash, como ``image_duplicates.find_generic_images``). La foto es un
marcador si su familia tiene ≥ N ``title_core`` distintos **y** títulos incoherentes (coherencia de
``image_duplicates.title_coherence`` < 0.5). La coherencia es la guarda que separa un banner de un producto viral que
muchos proveedores venden con la misma foto de catálogo (esos títulos comparten palabras: «mini aspiradora 3 en 1»,
«aspiradora portátil 3 en 1»).

Todo es de solo lectura y en memoria (≈ 200,000 pHash de fotos principales; segundos). ``placeholder_main_images(...,
frequency=True)`` añade el motivo ``hash_frecuente`` a la detección de siempre, así bandas, ranking y cola de revisión
leen la misma lista sin tabla nueva ni migración.
"""

from __future__ import annotations

import random
from typing import Iterable

import numpy as np
import pandas as pd

from saturation_engine.services import image_duplicates as dup

#: vecindario de una foto: pHash a Hamming ≤ 2 (el banner re-codificado cambia 1–3 bits; 4 ya junta fotos de catálogo
#: distintas de un mismo estudio)
DEFAULT_MAX_HAMMING = 2
#: ≥ 4 ``title_core`` distintos en la familia
DEFAULT_MIN_CORES = 4
#: títulos incoherentes: menos de la mitad de los pares de títulos comparten una palabra (la regla de
#: ``image_duplicates.GENERIC_MAX_TITLE_COHERENCE``)
DEFAULT_MAX_COHERENCE = dup.GENERIC_MAX_TITLE_COHERENCE
#: la coherencia de una familia grande se calcula sobre una muestra fija
COHERENCE_SAMPLE = 200
#: la familia se cuenta dentro de la cuenta del proveedor: un proveedor que usa la misma foto como principal de >= N
#: productos distintos (su banner, su logo, una foto de plantilla) no identifica el producto con ella; entre proveedores
#: distintos, las fotos de producto sobre fondo blanco chocan a Hamming <= 2 sin ser la misma imagen
DEFAULT_PER_SUPPLIER = True


def _hex_to_int(h) -> int | None:
    try:
        v = int(str(h), 16)
    except (TypeError, ValueError):
        return None
    return v - (1 << 64) if v >= (1 << 63) else v  # bigint con signo, como image_hashes.phash_int


def main_images_frame(rows: Iterable[tuple]) -> pd.DataFrame:
    """``DataFrame`` de las fotos principales a partir de filas ``(product_id, supplier_id, title, title_core,
    main_url, phash_hex, n_hash)``. ``n_hash`` > 1 (la misma URL tiene otro pHash en la galería, H-365) anula el hash.
    ``core`` = ``title_core`` o, si está vacío, el título en minúsculas. Pure."""
    df = pd.DataFrame(list(rows), columns=["product_id", "supplier_id", "title", "title_core", "main_url", "phash",
                                           "n_hash"])
    if not len(df):
        df["phash_int"] = pd.Series(dtype="float64")
        df["core"] = pd.Series(dtype="object")
        return df
    stale = pd.to_numeric(df["n_hash"], errors="coerce").fillna(0) > 1
    df.loc[stale, "phash"] = None
    df["phash_int"] = [_hex_to_int(h) if h else None for h in df["phash"]]
    df["core"] = [(c or "").strip() or (t or "").strip().lower() for c, t in zip(df["title_core"], df["title"])]
    return df.reset_index(drop=True)


def load_main_images(product_ids: Iterable[int] | None = None, chunk: int = 50000) -> pd.DataFrame:
    """Foto principal (primera ``product_images`` por ``is_main DESC, position``, la misma elección que
    ``image_duplicates.placeholder_main_images``) y su pHash de cada listado; ``product_ids`` None = los listados
    activos. Solo lectura."""
    from django.db import connection

    with connection.cursor() as cur:
        if product_ids is None:
            cur.execute("SELECT product_id FROM products WHERE is_active ORDER BY product_id")
            ids = [int(r[0]) for r in cur.fetchall()]
        else:
            ids = sorted({int(p) for p in product_ids})
        rows: list[tuple] = []
        for k in range(0, len(ids), chunk):
            part = ids[k:k + chunk]
            cur.execute(
                """
                WITH m AS (
                    SELECT DISTINCT ON (pi.product_id) pi.product_id, pi.id AS image_id, pi.url
                    FROM product_images pi WHERE pi.product_id = ANY(%s)
                    ORDER BY pi.product_id, pi.is_main DESC, pi.position
                ), nh AS (
                    SELECT pi.product_id, pi.url, count(DISTINCT ih.phash) AS n
                    FROM product_images pi JOIN image_hashes ih ON ih.image_id = pi.id AND ih.status = 'OK'
                    WHERE pi.product_id = ANY(%s)
                    GROUP BY pi.product_id, pi.url HAVING count(DISTINCT ih.phash) > 1
                )
                SELECT p.product_id, p.supplier_id, p.title, p.title_core, m.url, ih.phash, COALESCE(nh.n, 1)
                FROM products p
                LEFT JOIN m ON m.product_id = p.product_id
                LEFT JOIN image_hashes ih ON ih.image_id = m.image_id AND ih.status = 'OK'
                LEFT JOIN nh ON nh.product_id = m.product_id AND nh.url = m.url
                WHERE p.product_id = ANY(%s)
                """,
                [part, part, part],
            )
            rows.extend(cur.fetchall())
    return main_images_frame(rows)


def families(mains: pd.DataFrame, max_hamming: int = DEFAULT_MAX_HAMMING,
             per_supplier: bool = DEFAULT_PER_SUPPLIER) -> dict[int, np.ndarray]:
    """``{product_id: filas de mains}``: la familia de la foto principal de cada listado con pHash = los listados cuya
    foto principal está a Hamming ≤ ``max_hamming`` (incluido él); con ``per_supplier`` solo los del mismo proveedor
    (cuenta). No transitiva. Pure."""
    has = mains["phash_int"].notna().to_numpy()
    if not has.any():
        return {}
    rows = np.flatnonzero(has)
    vals = mains["phash_int"].to_numpy()[rows].astype(np.int64)
    uniq, inv = np.unique(vals, return_inverse=True)
    sup = pd.to_numeric(mains["supplier_id"], errors="coerce").fillna(-1).to_numpy(dtype=np.int64)
    members: dict[tuple[int, int], list[int]] = {}
    for r, u in zip(rows.tolist(), inv.tolist()):
        members.setdefault((u, int(sup[r]) if per_supplier else 0), []).append(r)
    neigh: list[set[int]] = [{u} for u in range(len(uniq))]
    if max_hamming > 0 and len(uniq) > 1:
        i, j, _ = dup._candidate_image_pairs(dup._as_uint64(uniq.tolist()), max_hamming)
        for a, b in zip(i.tolist(), j.tolist()):
            neigh[a].add(b)
            neigh[b].add(a)
    cache: dict[tuple[int, int], np.ndarray] = {}
    pids = mains["product_id"].to_numpy()
    out: dict[int, np.ndarray] = {}
    for r, u in zip(rows.tolist(), inv.tolist()):
        key = (u, int(sup[r]) if per_supplier else 0)
        if key not in cache:
            cache[key] = np.array(sorted(x for v in neigh[u] for x in members.get((v, key[1]), ())), dtype=np.int64)
        out[int(pids[r])] = cache[key]
    return out


def _coherence(titles: list[str], sample: int = COHERENCE_SAMPLE) -> float:
    if len(titles) > sample:
        titles = random.Random(0).sample(titles, sample)
    return dup.title_coherence(titles)


def frequency_markers(mains: pd.DataFrame, fam: dict[int, np.ndarray] | None = None, *,
                      max_hamming: int = DEFAULT_MAX_HAMMING, min_cores: int = DEFAULT_MIN_CORES,
                      max_coherence: float | None = DEFAULT_MAX_COHERENCE,
                      per_supplier: bool = DEFAULT_PER_SUPPLIER) -> set[int]:
    """Listados cuya foto principal es un marcador por frecuencia: familia (``families``) con ≥ ``min_cores``
    ``core`` distintos y, si ``max_coherence`` no es None, títulos con coherencia < ``max_coherence``. Pure."""
    if fam is None:
        fam = families(mains, max_hamming, per_supplier)
    cores = mains["core"].to_numpy(dtype=object)
    titles = mains["title"].fillna("").to_numpy(dtype=object)
    cache: dict[bytes, bool] = {}
    out: set[int] = set()
    for pid, rows in fam.items():
        if len(rows) < min_cores:
            continue
        key = rows.tobytes()
        if key not in cache:
            ok = len({cores[r] for r in rows}) >= min_cores
            if ok and max_coherence is not None:
                ok = _coherence([str(titles[r]) for r in rows]) < max_coherence
            cache[key] = ok
        if cache[key]:
            out.add(int(pid))
    return out


def catalog_frequency_markers(product_ids: Iterable[int] | None = None, *, max_hamming: int = DEFAULT_MAX_HAMMING,
                              min_cores: int = DEFAULT_MIN_CORES,
                              max_coherence: float | None = DEFAULT_MAX_COHERENCE,
                              per_supplier: bool = DEFAULT_PER_SUPPLIER) -> set[int]:
    """``frequency_markers`` sobre los listados activos (las familias se miden en todo el catálogo activo) y
    restringido a ``product_ids`` si se dan. Solo lectura."""
    mains = load_main_images(None)
    out = frequency_markers(mains, max_hamming=max_hamming, min_cores=min_cores, max_coherence=max_coherence,
                            per_supplier=per_supplier)
    if product_ids is not None:
        out &= {int(p) for p in product_ids}
    return out
