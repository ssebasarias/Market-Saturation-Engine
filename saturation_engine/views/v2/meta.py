"""Sonda de pauta en Meta ``meta-v0`` (agente-meta-2; D-670…D-674, propuestas): ``/api/v2/meta/probes/``.

* ``GET``: filas de ``ad_probes`` (``?query=``, ``?cluster_id=``, ``?limit=``, de la más nueva a la más vieja).
* ``POST``: una persona anota lo que vio en la Biblioteca (cuerpo en ``services/meta/probe.clean_probe``).
``/api/v2/meta/queue/``: ``GET`` la cola pendiente (``?limit=``); ``POST {query, action: saltar|reabrir}``.
La lista de trabajo (los primeros del orden «éxito» sin consultar) es ``manage.py meta_worklist``.

Nada de aquí llama a Meta; solo guarda lo que escribió la persona (research 08, H-646). No cambia ningún orden ni filtro.
"""

from __future__ import annotations

from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from saturation_engine._compat.permissions import IsAdminRole
from saturation_engine.models import AdProbe
from saturation_engine.services.meta import probe as mp
from saturation_engine.services.meta import queue as mq
from saturation_engine.services.trends.queries import query_key


def _int(v, default, lo, hi):
    try:
        return max(lo, min(hi, int(v)))
    except (TypeError, ValueError):
        return default


class AdProbesView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        p = request.query_params
        qs = AdProbe.objects.all()
        if p.get("query"):
            qs = qs.filter(query=query_key(p["query"]))
        if p.get("cluster_id"):
            qs = qs.filter(cluster_id=_int(p["cluster_id"], -1, -1, 2**31 - 1))
        rows = list(qs.order_by("-probed_at", "-pk")[: _int(p.get("limit"), 50, 1, 500)])
        return Response({"version": mp.META_VERSION, "count": len(rows),
                         "results": [{**mp.probe_dict(r), "query": r.query, "country": r.country} for r in rows]})

    def post(self, request):
        data = dict(request.data) if hasattr(request.data, "items") else {}
        data = {k: (v[0] if isinstance(v, list) and len(v) == 1 else v) for k, v in data.items()}
        clean, errors = mp.clean_probe(data)
        if errors:
            return Response({"errors": errors}, status=status.HTTP_400_BAD_REQUEST)
        if not clean["probed_by"]:
            user = getattr(request, "user", None)
            clean["probed_by"] = (getattr(user, "get_username", lambda: "")() or "")[:80]
        row = AdProbe.objects.create(**clean)
        mq.mark(row.query, "hecha")  # D-675: la consulta anotada sale de la cola
        block = mp.meta_block(row.query, None, mp.probes_by_query([row.query]).get(row.query))
        return Response({**mp.probe_dict(row), "query": row.query, "meta": block}, status=status.HTTP_201_CREATED)


class AdProbeQueueView(APIView):
    """Cola diaria de la sonda (D-675, propuesta): la arma ``manage.py meta_queue``; aquí solo se lee y se salta."""

    permission_classes = [IsAdminRole]

    def get(self, request):
        items = mq.pending_items(_int(request.query_params.get("limit"), 100, 1, 500))
        from saturation_engine.models import AdProbeQueue

        counts = {s: AdProbeQueue.objects.filter(status=s).count() for s, _ in AdProbeQueue.STATUS}
        return Response({"version": mp.META_VERSION, "pending": counts["pendiente"], "counts": counts,
                         "results": items})

    def post(self, request):
        q, action = request.data.get("query"), str(request.data.get("action") or "")
        if not q or action not in ("saltar", "reabrir"):
            return Response({"errors": {"detail": "Hace falta query y action (saltar o reabrir)."}}, status=400)
        n = mq.mark(q, "saltada" if action == "saltar" else "pendiente")
        return Response({"updated": n})
