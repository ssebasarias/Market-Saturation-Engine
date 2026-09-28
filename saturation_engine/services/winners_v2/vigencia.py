"""Señal de vigencia del censo ``vig-v1`` (agente-vigencia; H-544, D-565…D-569, docs/winners-v2.md §18).

El scraper ``deep`` de Dropi (DropTools) empezó sus pasadas el 2026-09-25; antes había una importación vieja, de
mayo y junio. En ``cv2.8`` hay 1,461 entregables cuyo representante nadie vio desde antes de esa fecha (26 en el
top-1000, H-544). Una muestra por ID en Dropi de 20 de ellos mostró que 12 ya no existen y 8 siguen publicados (5
con stock): no se pueden excluir a ciegas (≈ 40 % sigue vivo) ni mostrar como buenos (≈ 60 % ya no existe).

``last_seen_max`` (por clúster PRODUCT de un build): el mayor ``products.last_seen_at`` entre sus miembros
**activos** (``cluster_membership_v2`` del mismo build, ``p.is_active``). No se restringe a ``listing_kind``
vendible (propuesta, D-565): la señal es «¿el censo vio algo de este clúster recientemente?», no «¿tiene hoy un
listado vendible?» — una fila de flete o servicio del mismo clúster también prueba que el scraper pasó por ahí.

``vigencia``: ``vista`` si ``last_seen_max`` está en el corte del censo ``deep`` (``DEFAULT_CUTOFF``, 2026-09-25
00:00 hora de Bogotá) o después; ``sin_ver_censo`` si es anterior **o** el clúster no tiene ningún miembro activo,
o ninguno tiene ``last_seen_at`` (sin evidencia de vigencia: tratado como lo más conservador). ``vigencia_version``
= :data:`VIGENCIA_VERSION` (``vig-v1``).

Solo lectura del catálogo; :func:`persist` escribe únicamente ``last_seen_max``, ``vigencia`` y ``vigencia_version``
de ``winners_v2`` (migración 0031), un único ``UPDATE`` por lote (agregación en SQL sobre ``cluster_membership_v2``
+ ``products``, no fila por fila) sobre las filas del build pedido. Idempotente: cada corrida recalcula desde el
catálogo de hoy, no depende de la marca anterior — dos corridas seguidas dan el mismo resultado y el mismo conteo de
filas tocadas.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone as _tz

from django.db.models import Q

VIGENCIA_VERSION = "vig-v1"
VISTA = "vista"
SIN_VER = "sin_ver_censo"
VIGENCIA_VALUES = (VISTA, SIN_VER)

#: Cuándo empezaron las pasadas ``deep`` del scraper (H-544, docs/bitacora/cronologia.md 2026-09-25): corte por
#: defecto de ``mark_vigencia`` (hora de Bogotá, UTC-5).
DEFAULT_CUTOFF = datetime(2026, 9, 25, 0, 0, tzinfo=_tz(timedelta(hours=-5)))

#: UPDATE por lote (batch de cluster_id de winners_v2): agrega ``last_seen_max`` con un LEFT JOIN desde el propio
#: lote (UNNEST), así un clúster sin miembros activos también recibe una fila de ``agg`` (max_seen NULL ->
#: sin_ver_censo) en el mismo UPDATE, sin una segunda sentencia. Params posicionales: cutoff, vista, sin_ver,
#: version, batch, build (del LEFT JOIN), build (del WHERE).
_UPDATE_SQL = """
UPDATE winners_v2 w
SET last_seen_max = agg.max_seen,
    vigencia = CASE WHEN agg.max_seen >= %s THEN %s ELSE %s END,
    vigencia_version = %s
FROM (
    SELECT b.cid AS cluster_id, MAX(p.last_seen_at) AS max_seen
    FROM UNNEST(%s::bigint[]) AS b(cid)
    LEFT JOIN cluster_membership_v2 m
        ON m.cluster_id = b.cid AND m.build_version = %s AND m.level = 'PRODUCT'
    LEFT JOIN products p ON p.product_id = m.product_id AND p.is_active
    GROUP BY b.cid
) agg
WHERE w.cluster_id = agg.cluster_id AND w.build_version = %s
"""


def classify(last_seen_max: datetime | None, cutoff: datetime) -> str:
    """``vista`` / ``sin_ver_censo`` de un ``last_seen_max`` (None cuenta como ``sin_ver_censo``: sin evidencia de
    vigencia). Pure; la misma regla que el ``CASE`` de :data:`_UPDATE_SQL`."""
    return VISTA if last_seen_max is not None and last_seen_max >= cutoff else SIN_VER


def keep_q(field: str = "vigencia") -> Q:
    """Filtro «ocultar los ``sin_ver_censo``» (``?vigentes=1`` de la API, ``export_winners_for_tester``): conserva
    las filas ``vista`` y las que el build no ha medido (``vigencia`` NULL) — nunca oculta lo que no se ha medido."""
    return Q(**{f"{field}__isnull": True}) | Q(**{field: VISTA})


def parse_cutoff(raw: str) -> datetime:
    """ISO-8601 con offset (como ``--created-before``, D-240): ``--cutoff`` de ``mark_vigencia``. Lanza ValueError
    si el formato no es válido o falta la zona horaria (una hora local sin zona sería ambigua: TIME_ZONE es UTC)."""
    from django.utils import timezone as djtz
    from django.utils.dateparse import parse_datetime

    dt = parse_datetime(raw.strip())
    if dt is None:
        raise ValueError(f"no es una fecha/hora ISO: {raw!r}")
    if djtz.is_naive(dt):
        raise ValueError("--cutoff necesita zona horaria, p. ej. 2026-09-25T00:00:00-05:00")
    return dt


@dataclass(frozen=True)
class VigenciaRow:
    cluster_id: int
    last_seen_max: datetime | None
    vigencia: str


def compute(build: str, cutoff: datetime) -> list[VigenciaRow]:
    """``last_seen_max`` y ``vigencia`` por clúster PRODUCT del build, leídos directamente del catálogo (miembros
    activos de ``cluster_membership_v2``); solo lectura, para ``--dry-run`` e informes. No lo usa :func:`persist`
    (que agrega en SQL dentro del propio UPDATE)."""
    from django.db import connection

    with connection.cursor() as cur:
        cur.execute(
            """SELECT m.cluster_id, MAX(p.last_seen_at)
               FROM cluster_membership_v2 m JOIN products p ON p.product_id = m.product_id
               WHERE m.build_version = %s AND m.level = 'PRODUCT' AND p.is_active
               GROUP BY m.cluster_id""",
            [build],
        )
        seen = dict(cur.fetchall())
    cluster_ids = cluster_ids_of_build(build)
    return [VigenciaRow(cid, seen.get(cid), classify(seen.get(cid), cutoff)) for cid in cluster_ids]


def cluster_ids_of_build(build: str) -> list[int]:
    from saturation_engine.models import WinnerV2

    return list(WinnerV2.objects.filter(build_version=build).order_by("cluster_id")
                .values_list("cluster_id", flat=True))


def _by_vigencia(items: list[tuple[str | None, bool | None, int | None]]) -> dict:
    """``items``: ``(vigencia, is_deliverable, rank_v2)`` por clúster. Cuenta ``total`` / ``entregables`` /
    ``top_1000`` por valor de vigencia (``none`` = no medido)."""

    def scope(pred) -> dict:
        c = Counter((v or "none") for v, deliv, rank in items if pred(deliv, rank))
        out = {k: c.get(k, 0) for k in (*VIGENCIA_VALUES, "none")}
        out["total"] = sum(out.values())
        return out

    return {"total": scope(lambda d, r: True), "entregables": scope(lambda d, r: d is True),
            "top_1000": scope(lambda d, r: r is not None and r <= 1000)}


def dry_run_counts(build: str, cutoff: datetime) -> dict:
    """Lo que :func:`persist` escribiría, sin escribir: cruza :func:`compute` con ``is_deliverable`` / ``rank_v2``
    ya persistidos."""
    from saturation_engine.models import WinnerV2

    rows = compute(build, cutoff)
    meta = {w.cluster_id: (w.is_deliverable, w.rank_v2) for w in
            WinnerV2.objects.filter(build_version=build).only("cluster_id", "is_deliverable", "rank_v2")}
    items = [(r.vigencia, *meta.get(r.cluster_id, (None, None))) for r in rows]
    return _by_vigencia(items)


def counts(build: str) -> dict:
    """Filas del build por ``vigencia`` ya persistida (total, entregables ``is_deliverable``, top-1000 ``rank_v2``);
    usado por :func:`persist` tras escribir."""
    from saturation_engine.models import WinnerV2

    items = list(WinnerV2.objects.filter(build_version=build)
                 .values_list("vigencia", "is_deliverable", "rank_v2"))
    return _by_vigencia(items)


def persist(build: str, cutoff: datetime, *, batch_size: int = 5000, progress=None) -> dict:
    """Un ``UPDATE`` por lote de ``batch_size`` cluster_id de ``winners_v2`` del build. Idempotente: cada lote
    recalcula ``last_seen_max`` desde el catálogo de hoy dentro del propio UPDATE, no lee la marca anterior."""
    from django.db import connection, transaction

    say = progress or (lambda msg: None)
    ids = cluster_ids_of_build(build)
    written = 0
    with connection.cursor() as cur:
        for start in range(0, len(ids), batch_size):
            batch = ids[start:start + batch_size]
            with transaction.atomic():
                cur.execute(_UPDATE_SQL, [cutoff, VISTA, SIN_VER, VIGENCIA_VERSION, batch, build, build])
                written += cur.rowcount
            say(f"vigencia: {min(start + batch_size, len(ids)):,}/{len(ids):,} clústeres")
    return {"build": build, "cutoff": cutoff.isoformat(), "version": VIGENCIA_VERSION,
            "clusters_total": len(ids), "written": written, **counts(build)}


def clear(build: str) -> int:
    from saturation_engine.models import WinnerV2

    return WinnerV2.objects.filter(build_version=build).exclude(vigencia_version=None).update(
        last_seen_max=None, vigencia=None, vigencia_version=None)
