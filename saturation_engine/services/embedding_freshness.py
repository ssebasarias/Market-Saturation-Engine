"""¿El embedding visual de una imagen es el de la foto que tiene hoy? (H-566, H-570…H-574, D-550…D-554)

Causa (H-570): el loader hace *upsert* de ``product_images`` por ``(product_id, position)`` y reescribe ``url`` cuando
el proveedor cambia o reordena su galería (o cuando el scraper profundo, que solo trae la foto principal, vuelve a
cargar un producto con la galería completa de mayo–junio); ``image_embeddings`` es por ``image_id`` y el vectorizador
solo procesaba productos **sin** centroide. El embedding de la fila quedaba con la foto anterior para siempre, y con
él el centroide de ``product_embeddings``, el emparejamiento visual y ``photo_content``.

Una sola regla para «es la misma foto»: :func:`saturation_engine.services.image_urls.same_image_url` (misma clave de
URL, sin dominio ni codificación). Tres fuentes la aplican:

1. **``image_embeddings.source_url``** (migración 0029): la URL de la fila leída al vectorizar.
   :func:`scan_source_url_changes` marca las filas cuya URL de hoy ya no es esa (el vectorizador lo corre al arrancar
   y cada ``VECTORIZER_STALE_SCAN_EVERY`` ciclos).
2. **El loader**: antes de reescribir la galería de un producto, :func:`mark_gallery_url_changes` marca las imágenes
   cuya URL cambia (también las anteriores a 0029, que no tienen ``source_url``).
3. **El historial de JSONL archivados** (``raw_data/processed``, desde el 2026-09-25 12:38 UTC): para los embeddings
   anteriores a 0029, :func:`classify` reconstruye qué URL tenía la fila al vectorizar con los archivos que cargó el
   loader (:func:`build_url_history`). Lo usa ``mark_stale_embeddings`` (arreglo de datos, idempotente).

«Marcar» = ``image_embeddings.stale_since = now()`` (nunca se borra un embedding). El vectorizador vuelve a vectorizar
las imágenes marcadas de un producto junto con las elegidas por ``image_selector``, recalcula el centroide y limpia
la marca (:mod:`saturation_engine.workers.vectorizer`).
"""

from __future__ import annotations

import gzip
import json
import logging
import re
from collections import Counter
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path

from saturation_engine.services.image_urls import image_url_key, same_image_url

logger = logging.getLogger(__name__)

# --------------------------------------------------------------------------------------------------- veredictos
FRESH_SOURCE_URL = "fresh:source_url"  # source_url guardada = URL de hoy
STALE_SOURCE_URL = "stale:source_url"  # source_url guardada ≠ URL de hoy
FRESH_HISTORY = "fresh:history"  # URL al vectorizar (historial) = URL de hoy
STALE_HISTORY = "stale:history"  # URL al vectorizar (historial) ≠ URL de hoy
STALE_AMBIGUOUS = "stale:ambiguous"  # una carga cambió la URL justo alrededor de la vectorización
STALE_CHANGED_AFTER = "stale:changed_after"  # vectorizada antes del historial; su URL cambió dentro de él
FRESH_NO_WRITES = "fresh:no_writes"  # vectorizada dentro del historial y ninguna carga tocó la fila
UNKNOWN_BEFORE_HISTORY = "unknown:before_history"  # vectorizada antes del historial; URL constante dentro de él
UNKNOWN_NO_HISTORY = "unknown:no_history"  # vectorizada antes del historial y ninguna carga tocó la fila
UNKNOWN_MISMATCH = "unknown:mismatch"  # la última URL del historial no es la de hoy (escritura fuera del historial)

VERDICTS = (FRESH_SOURCE_URL, STALE_SOURCE_URL, FRESH_HISTORY, STALE_HISTORY, STALE_AMBIGUOUS, STALE_CHANGED_AFTER,
            FRESH_NO_WRITES, UNKNOWN_BEFORE_HISTORY, UNKNOWN_NO_HISTORY, UNKNOWN_MISMATCH)
#: Veredictos que ``mark_stale_embeddings`` marca por defecto (medidos con la muestra re-vectorizada, H-571).
DEFAULT_MARK = (STALE_SOURCE_URL, STALE_HISTORY, STALE_AMBIGUOUS, STALE_CHANGED_AFTER)

#: El vectorizador lee ``product_images.url`` al empezar el ciclo y escribe el embedding al terminarlo; la carga de
#: un archivo hace commit antes de archivarlo (el nombre lleva la hora de archivo). Una carga cuya hora de archivo cae
#: en ``[processed_at − READ_BEFORE, processed_at + COMMIT_AFTER]`` pudo llegar antes o después de la lectura.
READ_BEFORE = timedelta(seconds=300)
COMMIT_AFTER = timedelta(seconds=60)
#: Una fila creada hasta este margen antes de su primera carga del historial la creó esa carga (no hay URL previa).
CREATED_SLACK = timedelta(seconds=120)

_ARCHIVED_RE = re.compile(r"_(\d{8})_(\d{6})\.jsonl(?:\.gz)?$")


# --------------------------------------------------------------------------------------------------- historial
def archived_at(path: str | Path) -> datetime | None:
    """Hora (UTC) en que el loader archivó el archivo: el último ``_AAAAMMDD_HHMMSS`` del nombre."""
    m = _ARCHIVED_RE.search(Path(path).name)
    if not m:
        return None
    return datetime.strptime(m.group(1) + m.group(2), "%Y%m%d%H%M%S").replace(tzinfo=timezone.utc)


def archived_files(history_dir: str | Path) -> list[tuple[datetime, Path]]:
    """Archivos de ``raw_data/processed`` con su hora de archivo, en el orden en que se cargaron."""
    out = []
    for p in Path(history_dir).glob("*.jsonl*"):
        at = archived_at(p)
        if at is not None:
            out.append((at, p))
    return sorted(out, key=lambda t: (t[0], t[1].name))


def gallery_keys(record: dict) -> list[tuple[int, str]]:
    """``[(position, clave)]`` que el loader escribe para un registro del scraper (``loader._gallery_image_rows``):
    la posición es el índice en ``gallery``; se saltan entradas que no son dict o sin URL."""
    gallery = record.get("gallery")
    if not isinstance(gallery, list):
        return []
    out = []
    for pos, img in enumerate(gallery):
        if not isinstance(img, dict):
            continue
        raw = img.get("urlS3") or img.get("url")
        key = image_url_key(raw) if isinstance(raw, str) else None
        if key:
            out.append((pos, key))
    return out


def _loader_accepts(record: dict) -> bool:
    """Las validaciones bloqueantes del loader (``process_file_complete``): ``id`` y (imagen o título)."""
    if not record.get("id"):
        return False
    has_image = bool(record.get("image_url")) or bool(gallery_keys(record))
    return has_image or bool((record.get("name") or "").strip())


def iter_records(path: Path) -> Iterator[dict]:
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            if not line.strip():
                continue
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                continue


@dataclass
class UrlHistory:
    """Cambios de clave por fila ``(product_id, position)``: ``[(hora de archivo, clave)]``, solo cuando cambia."""

    changes: dict[tuple[int, int], list[tuple[datetime, str]]] = field(default_factory=dict)
    start: datetime | None = None  # hora de archivo del primer archivo
    files: int = 0
    records: int = 0

    def add(self, at: datetime, product_id: int, keys: Iterable[tuple[int, str]]) -> None:
        for pos, key in keys:
            lst = self.changes.setdefault((product_id, pos), [])
            if not lst or lst[-1][1] != key:
                lst.append((at, key))


def build_url_history(files: Sequence[tuple[datetime, Path]], progress_every: int = 100) -> UrlHistory:
    """Reproduce las escrituras de galería del loader con los archivos archivados (en orden de carga).

    Dentro de un archivo el loader se queda con la primera aparición de cada producto (``unique_combinations``).
    """
    hist = UrlHistory()
    for i, (at, path) in enumerate(files, 1):
        if hist.start is None:
            hist.start = at
        seen: set[int] = set()
        for rec in iter_records(path):
            if not _loader_accepts(rec):
                continue
            try:
                pid = int(rec["id"])
            except (TypeError, ValueError):
                continue
            if pid in seen:
                continue
            seen.add(pid)
            hist.records += 1
            hist.add(at, pid, gallery_keys(rec))
        hist.files += 1
        if progress_every and i % progress_every == 0:
            logger.info("historial: %s/%s archivos, %s filas", i, len(files), len(hist.changes))
    return hist


# --------------------------------------------------------------------------------------------------- clasificación
@dataclass(frozen=True)
class EmbeddingRow:
    image_id: int
    product_id: int
    position: int
    url: str | None  # product_images.url de hoy
    row_created_at: datetime | None  # product_images.created_at
    processed_at: datetime | None  # image_embeddings.processed_at
    source_url: str | None = None  # image_embeddings.source_url (desde 0029)


def classify(row: EmbeddingRow, changes: Sequence[tuple[datetime, str]] | None,
             history_start: datetime | None) -> str:
    """Veredicto de un embedding (ver las constantes del módulo). Pura."""
    current = image_url_key(row.url)
    if row.source_url:
        return FRESH_SOURCE_URL if same_image_url(row.source_url, row.url) else STALE_SOURCE_URL
    p = row.processed_at
    if not changes:
        if history_start is not None and p is not None and p >= history_start:
            return FRESH_NO_WRITES
        return UNKNOWN_NO_HISTORY
    if changes[-1][1] != current:
        return UNKNOWN_MISMATCH
    if p is None:
        return UNKNOWN_BEFORE_HISTORY
    lo, hi = p - READ_BEFORE, p + COMMIT_AFTER
    created_by_first_load = (row.row_created_at is not None
                             and row.row_created_at >= changes[0][0] - CREATED_SLACK)
    before = [k for t, k in changes if t < lo]
    window = [k for t, k in changes if lo <= t <= hi]
    # Claves que pudo leer el vectorizador: la vigente al empezar la ventana y las que llegaron dentro de ella.
    possible: list[str | None] = []
    if before:
        possible.append(before[-1])
    elif created_by_first_load:
        if not window:
            possible.append(changes[0][1])  # la fila nació con esa clave (su carga archivó después)
    else:
        possible.append(None)  # URL anterior al historial: desconocida
    possible.extend(window)
    known = [k for k in possible if k is not None]
    if possible == [None]:
        # vectorizada antes de la primera carga de la fila en el historial: si dentro del historial la fila tuvo
        # otra clave que la de hoy, cambió después de vectorizarla; si no, la de entonces es desconocida.
        return STALE_CHANGED_AFTER if len(changes) >= 2 else UNKNOWN_BEFORE_HISTORY
    if any(k != current for k in known):
        return STALE_AMBIGUOUS if len(set(possible)) > 1 else STALE_HISTORY
    if None in possible:  # una carga dentro de la ventana y una URL previa desconocida
        return STALE_AMBIGUOUS
    return FRESH_HISTORY


# --------------------------------------------------------------------------------------------------- BD
_ROWS_SQL = """
SELECT ie.image_id, ie.product_id, pi.position, pi.url, pi.created_at, ie.processed_at, {source_url}
FROM image_embeddings ie
JOIN product_images pi ON pi.id = ie.image_id
{where}
ORDER BY ie.product_id, pi.position
"""


def has_freshness_columns(cursor) -> bool:
    """¿Está aplicada la migración 0029 (``source_url`` y ``stale_since``) en esta BD?"""
    cursor.execute("""SELECT count(*) FROM information_schema.columns
                      WHERE table_name = 'image_embeddings' AND column_name IN ('source_url', 'stale_since')""")
    return cursor.fetchone()[0] == 2


def fetch_embedding_rows(cursor, *, with_freshness: bool = True, only_unmarked: bool = True) -> list[EmbeddingRow]:
    """Todas las filas de ``image_embeddings`` con su fila de ``product_images`` (solo lectura)."""
    where = "WHERE ie.stale_since IS NULL" if (with_freshness and only_unmarked) else ""
    cursor.execute(_ROWS_SQL.format(source_url="ie.source_url" if with_freshness else "NULL", where=where))
    return [EmbeddingRow(int(a), int(b), int(c), d, e, f, g) for a, b, c, d, e, f, g in cursor.fetchall()]


def mark_stale(cursor, image_ids: Iterable[int], now: datetime | None = None, batch: int = 5000) -> int:
    """``stale_since = now`` en las filas sin marca (idempotente); devuelve las filas marcadas. Nunca borra."""
    ids = sorted({int(i) for i in image_ids})
    now = now or datetime.now(timezone.utc)
    marked = 0
    for i in range(0, len(ids), batch):
        cursor.execute("UPDATE image_embeddings SET stale_since = %s "
                       "WHERE image_id = ANY(%s) AND stale_since IS NULL", (now, ids[i:i + batch]))
        marked += cursor.rowcount or 0
    return marked


_SOURCE_URL_CANDIDATES_SQL = """
SELECT ie.image_id, ie.source_url, pi.url
FROM image_embeddings ie
JOIN product_images pi ON pi.id = ie.image_id
WHERE ie.source_url IS NOT NULL AND ie.stale_since IS NULL AND ie.source_url <> pi.url
"""


def source_url_changes(cursor) -> list[int]:
    """Imágenes cuya URL de hoy no es la foto vectorizada (``source_url``); el texto distinto con la misma clave
    (otra base del CDN, otra codificación) no cuenta. Solo lectura."""
    cursor.execute(_SOURCE_URL_CANDIDATES_SQL)
    return [int(iid) for iid, src, url in cursor.fetchall() if not same_image_url(src, url)]


def scan_source_url_changes(conn, now: datetime | None = None) -> int:
    """Marca (y hace commit) las imágenes de :func:`source_url_changes`. Lo corre el vectorizador."""
    with conn.cursor() as cur:
        ids = source_url_changes(cur)
        n = mark_stale(cur, ids, now) if ids else 0
    conn.commit()
    return n


def changed_gallery_image_ids(existing: Iterable[tuple[int, int, int, str | None]],
                              new_rows: Iterable[dict]) -> list[int]:
    """Ids de ``product_images`` cuya URL va a cambiar de foto (pura).

    ``existing``: ``(id, product_id, position, url)`` de hoy; ``new_rows``: filas que el loader va a escribir
    (``product_id``, ``position``, ``url``). Una posición nueva o una URL con la misma clave no cuenta.
    """
    new_url = {(int(r["product_id"]), int(r["position"])): r.get("url") for r in new_rows}
    out = []
    for iid, pid, pos, url in existing:
        k = (int(pid), int(pos))
        if k in new_url and not same_image_url(url, new_url[k]):
            out.append(int(iid))
    return out


def mark_gallery_url_changes(execute, new_rows: Sequence[dict], now: datetime) -> int:
    """Lo llama el loader antes del *upsert* de la galería: marca los embeddings de las filas cuya URL cambia.

    ``execute(sql, params)`` devuelve un resultado con ``fetchall()`` / ``rowcount`` (``session.execute`` con
    ``sqlalchemy.text`` en el loader; ver ``loader._mark_changed_image_embeddings``).
    """
    pids = sorted({int(r["product_id"]) for r in new_rows})
    if not pids:
        return 0
    existing = execute("SELECT id, product_id, position, url FROM product_images WHERE product_id = ANY(:pids)",
                       {"pids": pids}).fetchall()
    ids = changed_gallery_image_ids(existing, new_rows)
    if not ids:
        return 0
    res = execute("UPDATE image_embeddings SET stale_since = :now WHERE image_id = ANY(:ids) AND stale_since IS NULL",
                  {"now": now, "ids": ids})
    return int(getattr(res, "rowcount", 0) or 0)


def product_url_keys(cursor) -> dict[int, Counter]:
    """``{product_id: Counter(clave de URL de hoy)}`` de todas las filas de ``product_images`` (solo lectura)."""
    cursor.execute("SELECT product_id, url FROM product_images")
    out: dict[int, Counter] = {}
    for pid, url in cursor.fetchall():
        out.setdefault(int(pid), Counter())[image_url_key(url)] += 1
    return out


def stratum(verdict: str, row: EmbeddingRow, keys_of_product: Counter | None) -> str:
    """Estrato de un veredicto desconocido (H-571):

    * ``unknown:before_history|dup`` / ``|nodup``: la URL de hoy de la fila está (o no) también en otra posición del
      producto. En los productos de mayo–junio con galería completa, el scraper profundo (solo la foto principal)
      reescribe la posición 0 con una foto que ya estaba en otra posición: la foto vieja de la posición 0 queda en su
      embedding (reordenación, H-365).
    * ``unknown:no_history|pos0`` / ``|pos>0``: posición 0 o no (las ``pos>0`` son casi todas filas que la galería
      de hoy ya no tiene, H-380).
    """
    if verdict == UNKNOWN_BEFORE_HISTORY:
        dup = bool(keys_of_product) and keys_of_product[image_url_key(row.url)] > 1
        return verdict + ("|dup" if dup else "|nodup")
    if verdict == UNKNOWN_NO_HISTORY:
        return verdict + ("|pos0" if row.position == 0 else "|pos>0")
    return verdict


STRATA = (FRESH_SOURCE_URL, STALE_SOURCE_URL, FRESH_HISTORY, STALE_HISTORY, STALE_AMBIGUOUS, STALE_CHANGED_AFTER,
          FRESH_NO_WRITES, UNKNOWN_BEFORE_HISTORY + "|dup", UNKNOWN_BEFORE_HISTORY + "|nodup",
          UNKNOWN_NO_HISTORY + "|pos0", UNKNOWN_NO_HISTORY + "|pos>0", UNKNOWN_MISMATCH)
#: Estratos que ``mark_stale_embeddings`` marca por defecto: los ``stale:*`` y los desconocidos que la muestra
#: re-vectorizada en CPU mostró desactualizados (H-571; ``docs/evidencia/2026-09-28-reembed.md`` §3).
DEFAULT_MARK_STRATA = DEFAULT_MARK + (UNKNOWN_BEFORE_HISTORY + "|dup",)


def summarize(verdicts: dict[int, str], rows: Sequence[EmbeddingRow]) -> dict:
    """Conteos por veredicto: imágenes y productos (y cuántas son la posición 0)."""
    by_v: Counter = Counter()
    prods: dict[str, set] = {}
    pos0: Counter = Counter()
    for r in rows:
        v = verdicts[r.image_id]
        by_v[v] += 1
        prods.setdefault(v, set()).add(r.product_id)
        if r.position == 0:
            pos0[v] += 1
    return {v: {"images": by_v[v], "products": len(prods.get(v, ())), "position0": pos0[v]}
            for v in VERDICTS if by_v[v]}
