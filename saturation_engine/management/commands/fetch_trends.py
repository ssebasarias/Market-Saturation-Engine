r"""Tendencias de Google Trends (``tr-v1``) de los mejores candidatos, con caché en ``concept_trends``
(agente-tendencias; D-620…D-624; ``docs/evidencia/2026-09-30-tendencias.md``).

    # los 60 primeros de la vista por defecto de la API, repartidos por categorías, guardando la lista
    py manage.py fetch_trends --api http://localhost:8013 --n 60 \
        --save-candidates docs/evidencia/tendencias/candidatos.json
    # la misma lista, sin volver a llamar a la API
    py manage.py fetch_trends --candidates-file docs/evidencia/tendencias/candidatos.json
    # consultas sueltas
    py manage.py fetch_trends --query "cepillo alisador" --query "faja colombiana"
    # qué se pediría, sin red hacia Google
    py manage.py fetch_trends --candidates-file c.json --dry-run

Sin credenciales: los endpoints públicos de la web de Trends (``services/trends/client.py``). Ritmo respetuoso: pausa
aleatoria de 10–16 s entre peticiones, esperas de 1, 3 y 7 min ante un 429 y, tras 3 conceptos seguidos fallidos, una
pausa de 15 min (dos como máximo; luego la corrida se detiene y el resto queda sin pedir). Cada consulta se guarda al
terminarla: cortar la corrida no pierde lo pedido, y volver a lanzarla salta lo que ya está (``--max-age-days``).

Solo escribe ``concept_trends``; no toca ganadores, builds ni el orden.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from saturation_engine.services.trends import service as ts
from saturation_engine.services.trends.client import TrendsClient
from saturation_engine.services.trends.config import TRENDS_V1
from saturation_engine.services.trends.queries import fetch_candidates, query_key

DEFAULT_CATEGORIES = ("Moda,Belleza,Bienestar,Vehículos,Tecnologia,Bisutería,Hogar,Ropa Deportiva,Jugueteria,Salud,"
                      "Deportes,Herramientas,Cocina,Bebé,Mascotas,Navidad,Halloween")


class Command(BaseCommand):
    help = "Google Trends (CO) de los mejores candidatos: interés frente a un ancla, pendiente, estacionalidad y " \
           "consultas en ascenso, con caché en concept_trends."

    def add_arguments(self, parser):
        parser.add_argument("--api", default="http://localhost:8013", help="API v2 de donde salen los candidatos")
        parser.add_argument("--n", type=int, default=60)
        parser.add_argument("--categories", default=DEFAULT_CATEGORIES,
                            help="categorías de Dropi separadas por coma, por turnos; vacío = lista global")
        parser.add_argument("--per-page", type=int, default=24, help="candidatos pedidos por categoría")
        parser.add_argument("--candidates-file", default=None, help="JSON con la lista (de --save-candidates)")
        parser.add_argument("--save-candidates", default=None)
        parser.add_argument("--query", action="append", default=[], help="consulta suelta (repetible)")
        parser.add_argument("--max-tries", type=int, default=1,
                            help="consultas por candidato (defecto 1: solo la principal; H-642: el sustantivo suelto "
                                 "es ambiguo en Google)")
        parser.add_argument("--max-age-days", type=float, default=None,
                            help="no volver a pedir filas ok/sin_datos más nuevas "
                                 f"(defecto {TRENDS_V1['max_age_days']})")
        parser.add_argument("--dry-run", action="store_true", help="lista lo que pediría; no llama a Google")

    def handle(self, *args, **o):
        cfg = TRENDS_V1
        cands = self._candidates(o)
        if not cands:
            raise CommandError("sin candidatos")
        self.stdout.write(f"{len(cands)} candidatos · versión {cfg['version']} · geo {cfg['geo']} · "
                          f"ancla «{cfg['anchor']}»")
        all_q = [q for c in cands for q in (c.get("tries") or c.get("queries") or [])[: o["max_tries"]]]
        fresh = ts.fresh_queries(all_q, cfg, o["max_age_days"])
        self.stdout.write(f"{len(fresh)} consultas ya en caché (≤ {o['max_age_days'] or cfg['max_age_days']} días)")
        if o["dry_run"]:
            for c in cands:
                tries = (c.get("tries") or c.get("queries") or [])[: o["max_tries"]]
                cached = "(caché)" if tries and tries[0] in fresh else ""
                self.stdout.write(f"  {c.get('category') or '-':14s} {tries} {cached}")
            return

        def log(msg):
            self.stdout.write(f"{time.strftime('%H:%M:%S')} {msg}")
            self.stdout.flush()

        client = TrendsClient(hl=cfg["hl"], tz=cfg["tz"], geo=cfg["geo"], pause_s=tuple(cfg["pause_s"]),
                              retry_waits_s=tuple(cfg["retry_waits_s"]), log=log)
        t0 = time.time()
        stats = {"ok": 0, "sin_datos": 0, "fallido": 0}
        fails_in_row = cooldowns = 0
        stopped = None
        for i, cand in enumerate(cands, 1):
            log(f"[{i}/{len(cands)}] {cand.get('category') or '-'} · {(cand.get('title') or '')[:60]}")
            rows = ts.fetch_candidate(cand, client, cfg, max_tries=o["max_tries"], skip=fresh, log=log)
            fails_in_row = fails_in_row + 1 if rows and rows[-1]["status"] == "fallido" else 0
            for r in rows:
                stats[r["status"]] = stats.get(r["status"], 0) + 1
            if fails_in_row >= cfg["cooldown_after_failures"]:
                if cooldowns >= cfg["max_cooldowns"]:
                    stopped = f"{fails_in_row} conceptos seguidos fallidos tras {cooldowns} pausas largas"
                    log(f"ALTO: {stopped}; quedan {len(cands) - i} candidatos sin pedir")
                    break
                cooldowns += 1
                log(f"{fails_in_row} fallidos seguidos: pausa de {cfg['cooldown_s']} s "
                    f"({cooldowns}/{cfg['max_cooldowns']})")
                time.sleep(cfg["cooldown_s"])
                client.refresh_cookie()
                fails_in_row = 0
        dt_min = (time.time() - t0) / 60
        self.stdout.write(self.style.SUCCESS(
            f"filas: {stats} · peticiones {client.n_requests} · 429 {client.n_429} · {dt_min:.1f} min"
            + (f" · detenida: {stopped}" if stopped else "")))

    def _candidates(self, o) -> list[dict]:
        if o["query"]:
            return [{"title": q, "queries": [query_key(q)], "tries": [query_key(q)], "category": None}
                    for q in o["query"]]
        if o["candidates_file"]:
            data = json.loads(Path(o["candidates_file"]).read_text(encoding="utf-8"))
            return data["candidates"] if isinstance(data, dict) else data
        cats = [c.strip() for c in (o["categories"] or "").split(",") if c.strip()]
        self.stdout.write(f"pidiendo candidatos a {o['api']} ({len(cats) or 'sin'} categorías)…")
        cands = fetch_candidates(o["api"], n=o["n"], categories=cats or None, per_page=o["per_page"])
        if o["save_candidates"]:
            Path(o["save_candidates"]).write_text(json.dumps({
                "api": o["api"], "params": {"scope": "todos", "exclude_catalog": "1", "deliverable": "1",
                                            "page_size": str(o["per_page"])},
                "categories": cats, "n": o["n"], "saved_at": time.strftime("%Y-%m-%d %H:%M"),
                "candidates": cands}, ensure_ascii=False, indent=1), encoding="utf-8")
        return cands
