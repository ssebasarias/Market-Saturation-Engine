"""Explicit, atomic publication of v2 builds (D-125, D-170; H-135, H-149).

``build_registry`` (model :class:`~saturation_engine.models.BuildRegistry`) holds one row per
build with a status:

* ``building`` — ``build_clusters_v2`` started (committed *before* the heavy work, so a crash
  leaves the build hidden, never half-shown);
* ``ready`` — the build finished (its rows are committed in one transaction by ``persist``);
* ``published`` — chosen by ``publish_build``; at most one per ``kind`` (partial unique index);
* ``failed`` — ``build_clusters_v2`` raised.

``score_winners_v2`` records in ``summary["winners"]`` that the build's winners were scored.
The v2 API shows the published build; without one, the most recent ``ready`` build with
winners; never a ``building`` or ``failed`` one (``views/v2/common.latest_build``).

Every helper tolerates a database where migration 0022 is not applied yet: it logs a warning
and does nothing (D-112 style), so the CLI contracts of ``build_clusters_v2`` and
``score_winners_v2`` do not change.
"""

from __future__ import annotations

import logging

from django.db import connection, transaction
from django.db.models import Max
from django.utils import timezone

log = logging.getLogger(__name__)

KIND_CLUSTERS = "clusters"


class PublishError(ValueError):
    """The build cannot be published (missing, building, failed or without winners)."""


def registry_available() -> bool:
    with connection.cursor() as cur:
        cur.execute("SELECT to_regclass('build_registry') IS NOT NULL")
        return bool(cur.fetchone()[0])


def _model():
    from saturation_engine.models import BuildRegistry

    return BuildRegistry


def _unavailable(action: str, build_version: str) -> None:
    log.warning("build_registry no existe (¿migración 0022 sin aplicar?): no se registra %s de %s",
                action, build_version)


def cluster_counts(build_version: str) -> dict:
    """PRODUCT / FAMILY clusters and winners of a build (for ``summary``)."""
    from saturation_engine.models import ClusterV2, WinnerV2

    by_level = {lvl: 0 for lvl in (ClusterV2.LEVEL_PRODUCT, ClusterV2.LEVEL_FAMILY)}
    for lvl in by_level:
        by_level[lvl] = ClusterV2.objects.filter(build_version=build_version, level=lvl).count()
    winners = WinnerV2.objects.filter(cluster__build_version=build_version)
    return {"PRODUCT": by_level[ClusterV2.LEVEL_PRODUCT], "FAMILY": by_level[ClusterV2.LEVEL_FAMILY],
            "winners": winners.count(), "candidates": winners.filter(is_candidate=True).count()}


def get(build_version: str):
    if not registry_available():
        return None
    return _model().objects.filter(pk=build_version).first()


def mark_building(build_version: str, *, kind: str = KIND_CLUSTERS, notes: str = "") -> dict:
    """Status ``building`` (own committed transaction). Returns ``{"registered", "was_published"}``.

    Rebuilding the published build un-publishes it: its winners are deleted by the rebuild
    (H-194), so it must be re-scored and published again (``publish_build``).
    """
    if not registry_available():
        _unavailable("el inicio", build_version)
        return {"registered": False, "was_published": False}
    BR = _model()
    now = timezone.now()
    with transaction.atomic():
        row = BR.objects.select_for_update().filter(pk=build_version).first()
        was_published = bool(row and row.status == BR.STATUS_PUBLISHED)
        if row is None:
            row = BR(build_version=build_version, kind=kind)
        row.status = BR.STATUS_BUILDING
        row.kind = kind
        row.started_at = now
        row.finished_at = None
        row.summary = {}
        row.notes = notes or ""
        row.save()
    return {"registered": True, "was_published": was_published}


def mark_ready(build_version: str, summary: dict | None = None) -> bool:
    """Status ``ready`` with ``summary["clusters"]`` (counts + the build summary given)."""
    if not registry_available():
        _unavailable("el final", build_version)
        return False
    BR = _model()
    with transaction.atomic():
        row = BR.objects.select_for_update().filter(pk=build_version).first() or BR(build_version=build_version)
        row.status = BR.STATUS_READY
        row.finished_at = timezone.now()
        data = dict(row.summary or {})
        data["clusters"] = {**cluster_counts(build_version), **(summary or {})}
        row.summary = data
        row.save()
    return True


def mark_failed(build_version: str, error: str) -> bool:
    if not registry_available():
        _unavailable("el fallo", build_version)
        return False
    BR = _model()
    with transaction.atomic():
        row = BR.objects.select_for_update().filter(pk=build_version).first() or BR(build_version=build_version)
        row.status = BR.STATUS_FAILED
        row.finished_at = timezone.now()
        row.notes = str(error)[:2000]
        row.save()
    return True


def record_winners(build_version: str, info: dict) -> dict:
    """``summary["winners"] = info`` (``score_winners_v2``). Registers a build built by older code.

    Returns ``{"registered", "status"}``; the status is not changed (a ``building`` build stays
    hidden; the caller warns).
    """
    if not registry_available():
        _unavailable("la puntuación de ganadores", build_version)
        return {"registered": False, "status": None}
    from saturation_engine.models import ClusterV2

    BR = _model()
    with transaction.atomic():
        row = BR.objects.select_for_update().filter(pk=build_version).first()
        if row is None:
            last = ClusterV2.objects.filter(build_version=build_version).aggregate(m=Max("created_at"))["m"]
            row = BR(build_version=build_version, kind=KIND_CLUSTERS, status=BR.STATUS_READY, finished_at=last,
                     summary={"clusters": cluster_counts(build_version)},
                     notes="registrado por score_winners_v2 (build sin fila en build_registry)")
        data = dict(row.summary or {})
        data["winners"] = {**info, "scored_at": timezone.now().isoformat(timespec="seconds")}
        row.summary = data
        row.save()
    return {"registered": True, "status": row.status}


def record_explorer(build_version: str, info: dict) -> bool:
    """``summary["explorer"] = info`` (saturation explorer, ``score_winners_v2 --explorer-only``; D-420). Only on a
    registered build; the status is not changed. Returns whether it was recorded."""
    if not registry_available():
        return False
    BR = _model()
    with transaction.atomic():
        row = BR.objects.select_for_update().filter(pk=build_version).first()
        if row is None:
            return False
        data = dict(row.summary or {})
        data["explorer"] = {**info, "scored_at": timezone.now().isoformat(timespec="seconds")}
        row.summary = data
        row.save(update_fields=["summary"])
    return True


def publish(build_version: str, *, kind: str = KIND_CLUSTERS, force: bool = False, notes: str = "") -> dict:
    """Publish ``build_version`` and un-publish the previous one, in one transaction.

    Refuses (``PublishError``) a build without PRODUCT clusters, and — unless ``force`` — the
    demo seed, a ``building``/``failed`` build and a build without scored winners. A build
    written by older code (no row) is registered on the way.
    """
    from saturation_engine.models import ClusterV2

    if not registry_available():
        raise PublishError("build_registry no existe: aplique la migración 0022 (py manage.py migrate)")
    BR = _model()
    counts = cluster_counts(build_version)
    if not counts["PRODUCT"]:
        raise PublishError(f"el build {build_version!r} no tiene clústeres PRODUCT en clusters_v2")
    if build_version == "demo" and not force:
        raise PublishError("'demo' es la semilla de demostración: no se publica (use --force si de verdad quiere)")
    now = timezone.now()
    with transaction.atomic():
        row = BR.objects.select_for_update().filter(pk=build_version).first()
        if row is not None and row.status in BR.HIDDEN_STATUSES and not force:
            raise PublishError(f"el build {build_version!r} está '{row.status}': no se publica (use --force)")
        if not counts["winners"] and not force:
            raise PublishError(f"el build {build_version!r} no tiene ganadores puntuados: corra "
                               f"score_winners_v2 --build {build_version} antes (o use --force)")
        previous = list(BR.objects.select_for_update().filter(kind=kind, status=BR.STATUS_PUBLISHED)
                        .exclude(pk=build_version).values_list("build_version", flat=True))
        BR.objects.filter(pk__in=previous).update(status=BR.STATUS_READY)
        if row is None:
            last = ClusterV2.objects.filter(build_version=build_version).aggregate(m=Max("created_at"))["m"]
            row = BR(build_version=build_version, kind=kind, finished_at=last, summary={"clusters": counts},
                     notes="registrado por publish_build (build sin fila en build_registry)")
        row.kind = kind
        row.status = BR.STATUS_PUBLISHED
        row.published_at = now
        if notes:
            row.notes = (row.notes + "\n" if row.notes else "") + notes
        row.save()
    return {"published": build_version, "unpublished": previous, "published_at": now.isoformat(timespec="seconds"),
            "counts": counts}


def registry_map(kind: str = KIND_CLUSTERS) -> dict[str, dict]:
    """``{build_version: {status, started_at, finished_at, published_at, summary, notes}}``; {} if absent."""
    if not registry_available():
        return {}
    rows = _model().objects.filter(kind=kind).values(
        "build_version", "status", "started_at", "finished_at", "published_at", "summary", "notes")
    return {r["build_version"]: r for r in rows}
