"""Cola diaria de la sonda de pauta en Meta (``meta-v0``, D-671; propuesta). Sin red: lee el orden «éxito» de la propia
API v2 **dentro del proceso** (el mismo código que el explorador, así orden y filtros son idénticos) y guarda las filas en
``ad_probe_queue``. Nunca llama a Meta."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from types import SimpleNamespace

from django.db import transaction
from django.utils import timezone

from saturation_engine.models import AdProbe, AdProbeQueue
from saturation_engine.services.meta import probe as mp

DEFAULT_N = 20
#: «Concepto no saturado»: todo menos ``saturated`` (``unknown`` = medido pero sin determinar, no cuenta como saturado).
UNSATURATED = "low,mid,high,unknown"
BASE_PARAMS = {"orden": "exito", "scope": "todos", "exclude_catalog": "1", "deliverable": "1",
               "concept_level": UNSATURATED, "page_size": "96"}


def inprocess_pages(params: dict, max_pages: int = 30) -> Iterable[list[dict]]:
    """Páginas de tarjetas de ``/api/v2/winners/`` con ``params``, llamando a la vista sin servidor ni red."""
    from rest_framework.test import APIRequestFactory, force_authenticate

    from saturation_engine.views.v2.winners import WinnersV2View

    staff = SimpleNamespace(is_authenticated=True, is_staff=True, is_active=True, pk=0, id=0,
                            get_username=lambda: "meta_queue")
    view = WinnersV2View.as_view()
    for page in range(1, max_pages + 1):
        req = APIRequestFactory().get("/api/v2/winners/", {**params, "page": page})
        force_authenticate(req, user=staff)
        resp = view(req)
        if resp.status_code == 404 and page > 1:  # «Invalid page»: se acabaron las páginas
            return
        if resp.status_code != 200:
            raise RuntimeError(f"winners API {resp.status_code}: {getattr(resp, 'data', '')}")
        results = resp.data.get("results") or []
        if not results:
            return
        yield [dict(c) for c in results]


def card_row(card: dict, pos: int) -> dict | None:
    m = card.get("meta") or {}
    q = m.get("query")
    if not q:
        return None
    cc = card.get("concept_competition") or {}
    ex = card.get("exito") or {}
    return {"query": q, "position": pos, "winner_id": card.get("winner_id"), "cluster_id": card.get("cluster_id"),
            "build_version": card.get("build_version"), "title": (card.get("canonical_title") or "")[:300],
            "category": card.get("category_primary"), "concept_level": cc.get("level"),
            "exito_score": ex.get("score"), "url": m.get("url") or mp.library_url(q), "consulted": bool(m.get("consulted"))}


def refresh_queue(n: int = DEFAULT_N, *, pages: Callable[[dict], Iterable[list[dict]]] = inprocess_pages,
                  params: dict | None = None, today=None) -> dict:
    """Arma y mantiene la cola: (1) marca ``hecha`` lo pendiente que ya tiene sonda; (2) si quedan menos de ``n``
    pendientes, añade de la lista «éxito» (concepto no saturado) los que no tienen sonda ni están ya en la cola
    (cualquier estado: lo saltado no vuelve solo); (3) vuelve a numerar ``position`` con el orden actual. Idempotente en
    el día. Devuelve los conteos."""
    today = today or timezone.localdate()
    pending = {r.query: r for r in AdProbeQueue.objects.filter(status="pendiente")}
    probed = set(AdProbe.objects.filter(query__in=list(pending)).values_list("query", flat=True))
    done = 0
    for q in probed:
        AdProbeQueue.objects.filter(query=q, status="pendiente").update(status="hecha", updated_at=timezone.now())
        pending.pop(q, None)
        done += 1
    known = set(AdProbeQueue.objects.values_list("query", flat=True))
    added = 0
    seen: set[str] = set()
    pos = 0
    cur_positions: dict[str, int] = {}
    for page in pages({**BASE_PARAMS, **(params or {})}):
        for card in page:
            pos += 1
            row = card_row(card, pos)
            if row is None or row["query"] in seen:
                continue
            seen.add(row["query"])
            if row["query"] in pending:
                cur_positions[row["query"]] = pos
                continue
            if row["consulted"] or row["query"] in known or len(pending) >= n:
                continue
            fields = {k: v for k, v in row.items() if k != "consulted"}
            with transaction.atomic():
                obj = AdProbeQueue.objects.create(status="pendiente", queued_on=today, **fields)
            pending[row["query"]] = obj
            known.add(row["query"])
            added += 1
        if len(pending) >= n:
            break
    for q, p in cur_positions.items():
        AdProbeQueue.objects.filter(query=q).update(position=p)
    return {"pending": AdProbeQueue.objects.filter(status="pendiente").count(), "added": added, "done": done,
            "scanned": pos, "n": n}


def queue_item(r: AdProbeQueue) -> dict:
    return {"query": r.query, "url": r.url or mp.library_url(r.query), "title": r.title, "category": r.category,
            "position": r.position, "winner_id": r.winner_id, "cluster_id": r.cluster_id,
            "build_version": r.build_version, "concept_level": r.concept_level, "exito_score": r.exito_score,
            "status": r.status, "queued_on": r.queued_on.isoformat()}


def pending_items(limit: int = 100) -> list[dict]:
    qs = AdProbeQueue.objects.filter(status="pendiente").order_by("position", "pk")[:limit]
    return [queue_item(r) for r in qs]


def mark(query: str, status: str) -> int:
    return AdProbeQueue.objects.filter(query=mp.query_key(query)).exclude(status=status).update(
        status=status, updated_at=timezone.now())
