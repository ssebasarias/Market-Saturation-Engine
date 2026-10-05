"""Cola diaria de la sonda de pauta en Meta (``meta-v0``; D-671, propuesta).

    py manage.py meta_queue                 # arma/mantiene la cola: 20 pendientes (orden «éxito», concepto no saturado)
    py manage.py meta_queue --n 30 --csv cola.csv
    py manage.py meta_queue --list          # solo muestra la cola actual

Pensado para correr una vez al día (programador de tareas de Windows o el paso final del refresco). Lee la lista dentro del
proceso, sin servidor, y **no llama a Meta**: la persona abre cada URL con «abrir siguiente» en ``/v2/ganadores``.
"""

from __future__ import annotations

import csv

from django.core.management.base import BaseCommand

from saturation_engine.services.meta import queue as mq


class Command(BaseCommand):
    help = "Arma y mantiene la cola diaria de la sonda de pauta en Meta (sin tocar Meta)."

    def add_arguments(self, parser):
        parser.add_argument("--n", type=int, default=mq.DEFAULT_N, help="pendientes que debe haber (por defecto 20)")
        parser.add_argument("--list", action="store_true", help="no arma nada; muestra la cola actual")
        parser.add_argument("--csv", default=None, help="escribe la cola pendiente en un CSV (UTF-8 con BOM, ;)")
        parser.add_argument("--param", action="append", default=[], metavar="k=v", help="filtro extra de la API")

    def handle(self, *args, **o):
        if not o["list"]:
            extra = dict(p.split("=", 1) for p in o["param"] if "=" in p)
            r = mq.refresh_queue(max(1, o["n"]), params=extra)
            self.stdout.write(f"cola: {r['pending']} pendientes (+{r['added']} nuevos, {r['done']} hechos, "
                              f"{r['scanned']} tarjetas leídas)")
        items = mq.pending_items(500)
        if o["csv"]:
            cols = ["position", "category", "title", "query", "url", "concept_level", "exito_score", "cluster_id",
                    "winner_id", "build_version", "queued_on"]
            with open(o["csv"], "w", newline="", encoding="utf-8-sig") as f:
                w = csv.DictWriter(f, fieldnames=cols, delimiter=";", extrasaction="ignore")
                w.writeheader()
                w.writerows(items)
            self.stdout.write(f"→ {o['csv']}")
        else:
            for it in items:
                self.stdout.write(f"#{it['position'] or '-':<5} {it['query'][:36]:<36} {it['url']}")
