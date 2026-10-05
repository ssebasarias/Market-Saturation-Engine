"""Lista de trabajo de la sonda de pauta en Meta (``meta-v0``; agente-meta-2, D-670…D-674, propuestas).

Da los ``--n`` primeros de la lista «éxito» (``?orden=exito``, la vista por defecto del explorador) cuya consulta
todavía no tiene ninguna sonda en ``ad_probes``, para que el dueño o un ayudante los revise en tandas
(``--n 20 --tanda 2`` = los puestos 21–40 de los pendientes). Escribe un CSV con la URL de la Biblioteca de anuncios ya
armada y las columnas vacías que hay que llenar; **no llama a Meta**. Las columnas se copian después al formulario de la
tarjeta (o se anotan directo ahí).

    py manage.py meta_worklist --api http://localhost:5187 --n 20 --tanda 1 --csv lista-meta-1.csv

Lee la API v2 (como ``fetch_trends``), así que el orden y los filtros son exactamente los del explorador y el bloque
``meta`` de cada tarjeta dice si ya fue consultada. Una consulta repetida entre tarjetas aparece una sola vez.
"""

from __future__ import annotations

import csv

import requests
from django.core.management.base import BaseCommand

from saturation_engine.services.meta import probe as mp

COLUMNS = ("puesto", "categoria", "titulo", "consulta", "url_biblioteca", "cluster_id", "winner_id", "build",
           "anuncios_activos", "anunciantes", "anuncio_mas_antiguo", "usa_video", "notas")


def pending_cards(api: str, *, n: int, skip: int = 0, params: dict | None = None, per_page: int = 96,
                  max_pages: int = 40, timeout: float = 180, session=requests) -> list[dict]:
    """Los ``n`` primeros ganadores de ``?orden=exito`` sin sonda (tras saltar ``skip`` pendientes), sin repetir
    consulta. ``puesto`` es la posición en la lista «éxito» completa, no entre los pendientes."""
    base = {"orden": "exito", "scope": "todos", "exclude_catalog": "1", "deliverable": "1",
            "page_size": str(per_page)}
    base.update(params or {})
    url = api.rstrip("/") + "/api/v2/winners/"
    out: list[dict] = []
    seen: set[str] = set()
    pos = 0
    skipped = 0
    for page in range(1, max_pages + 1):
        r = session.get(url, params={**base, "page": page}, timeout=timeout)
        r.raise_for_status()
        results = r.json().get("results") or []
        if not results:
            break
        for card in results:
            pos += 1
            m = card.get("meta") or {}
            q = m.get("query")
            if not q or m.get("consulted") or q in seen:
                continue
            seen.add(q)
            if skipped < skip:
                skipped += 1
                continue
            out.append({"puesto": pos, "categoria": card.get("category_primary"), "titulo": card.get("canonical_title"),
                        "consulta": q, "url_biblioteca": m.get("url") or mp.library_url(q),
                        "cluster_id": card.get("cluster_id"), "winner_id": card.get("winner_id"),
                        "build": card.get("build_version")})
            if len(out) >= n:
                return out
    return out


class Command(BaseCommand):
    help = "Lista de trabajo de la sonda de pauta en Meta: los primeros de la lista «éxito» sin consultar (CSV)."

    def add_arguments(self, parser):
        parser.add_argument("--api", default="http://localhost:8013", help="API v2 de donde sale el orden «éxito»")
        parser.add_argument("--n", type=int, default=20, help="tamaño de la tanda (por defecto 20)")
        parser.add_argument("--tanda", type=int, default=1, help="número de tanda: 1 = los n primeros pendientes")
        parser.add_argument("--csv", default=None, help="archivo CSV de salida (UTF-8 con BOM, para Excel); sin él, tabla")
        parser.add_argument("--param", action="append", default=[], metavar="k=v",
                            help="filtro extra de la API, p. ej. --param categoria=Belleza (repetible)")

    def handle(self, *args, **o):
        extra = dict(p.split("=", 1) for p in o["param"] if "=" in p)
        n, tanda = max(1, o["n"]), max(1, o["tanda"])
        rows = pending_cards(o["api"], n=n, skip=(tanda - 1) * n, params=extra)
        if o["csv"]:
            with open(o["csv"], "w", newline="", encoding="utf-8-sig") as f:
                w = csv.DictWriter(f, fieldnames=COLUMNS, delimiter=";")
                w.writeheader()
                for r in rows:
                    w.writerow({c: r.get(c, "") for c in COLUMNS})
            self.stdout.write(f"{len(rows)} pendientes (tanda {tanda} de {n}) → {o['csv']}")
        else:
            for r in rows:
                self.stdout.write(f"#{r['puesto']:<4} {r['consulta'][:40]:<40} {r['url_biblioteca']}")
            self.stdout.write(f"{len(rows)} pendientes (tanda {tanda} de {n})")
        if len(rows) < n:
            self.stderr.write(f"aviso: solo {len(rows)} de {n}; no quedan más pendientes en la lista")
