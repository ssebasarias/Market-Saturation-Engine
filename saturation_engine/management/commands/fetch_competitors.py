r"""Competidores reales en el mercado (``comp-v0``): tiendas que ya venden el producto en Colombia, su precio y un
precio sugerido con margen (agente-competencia; H-680…H-689, D-660…D-669; ``docs/evidencia/2026-10-05-competencia.md``).

    # los 50 primeros del orden «éxito» de cv2.9, guardando la lista
    py manage.py fetch_competitors --build cv2.9 --top 50 --orden exito \
        --save-candidates docs/evidencia/competencia/candidatos.json
    # la misma lista sin volver a pedirla a la API
    py manage.py fetch_competitors --candidates-file docs/evidencia/competencia/candidatos.json
    # qué se buscaría, sin red
    py manage.py fetch_competitors --build cv2.9 --top 10 --orden exito --dry-run
    # con Brave (cuando el dueño ponga BRAVE_SEARCH_API_KEY en el .env)
    py manage.py fetch_competitors --build cv2.9 --top 50 --orden exito --engine brave

Candidatos: la misma lista que da ``/api/v2/winners/`` (la vista se llama en el proceso, sin servidor), con
``--orden exito`` y solo conceptos no saturados (``--concept-levels low,mid,high,unknown``) por defecto: la cola de
candidatos con potencial de venta que pidió el dueño (5 oct). Relanzarla cada día busca solo los candidatos nuevos (los
ya buscados en ``--max-age-days`` se saltan). En cada tienda hallada se leen también los píxeles de Meta y TikTok del
HTML público (señal de pauta). Ritmo: 8–12 s entre búsquedas, 2–4 s entre peticiones a tiendas, ``robots.txt`` de
cada tienda respetado y User-Agent honesto. Un bloqueo del buscador (reto anti-bots, 403/429) se guarda como
``bloqueado``, espera ``--cooldown`` segundos y sigue; **dos bloqueos seguidos detienen la corrida**. Cada producto se
guarda al terminarlo: cortar no pierde lo hecho y volver a lanzar salta los ya buscados (``--max-age-days``).

Escribe solo ``market_scans`` y ``market_competitors``; no toca ganadores, builds ni el orden. bge-m3 se descarga de
la GPU al terminar.
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from types import SimpleNamespace

from django.core.management.base import BaseCommand, CommandError

from saturation_engine.services.competition import service as cs
from saturation_engine.services.competition.config import COMP_V0
from saturation_engine.services.competition.matching import CachedEmbedder, ollama_unload
from saturation_engine.services.competition.search import Blocked, MissingKey, make_client
from saturation_engine.services.competition.stores import StoreFetcher


def api_cards(build: str | None, top: int, orden: str | None, concept_levels: str | None = None) -> list[dict]:
    """Tarjetas de ``/api/v2/winners/`` llamando a la vista en el proceso (sin servidor HTTP)."""
    from rest_framework.test import APIRequestFactory, force_authenticate

    from saturation_engine.views.v2.winners import WinnersV2View

    view = WinnersV2View.as_view()
    factory = APIRequestFactory()
    staff = SimpleNamespace(is_authenticated=True, is_staff=True, is_active=True, pk=0, id=0)
    cards, page = [], 1
    while len(cards) < top:
        params = {"page_size": str(min(96, top)), "page": str(page)}
        if build:
            params["build"] = build
        if orden:
            params["orden"] = orden
        if concept_levels:
            params["concept_level"] = concept_levels
        req = factory.get("/api/v2/winners/", params)
        force_authenticate(req, user=staff)
        resp = view(req)
        if resp.status_code != 200:
            raise CommandError(f"API {resp.status_code}: {str(resp.data)[:300]}")
        results = resp.data.get("results") or []
        cards.extend(results)
        if not resp.data.get("next") or not results:
            break
        page += 1
    return cards[:top]


def candidates_from_cards(cards: list[dict]) -> list[dict]:
    """Añade el producto representativo y los pHash de las fotos del clúster (``image_hashes``)."""
    from django.db import connection

    ids = [c["cluster_id"] for c in cards]
    with connection.cursor() as cur:
        cur.execute("SELECT cluster_id, representative_product_id FROM clusters_v2 WHERE cluster_id = ANY(%s)", [ids])
        rep = dict(cur.fetchall())
        cur.execute("""
            SELECT m.cluster_id, array_agg(DISTINCT h.phash) FROM cluster_membership_v2 m
            JOIN image_hashes h ON h.product_id = m.product_id AND h.status = 'OK' AND h.phash IS NOT NULL
            WHERE m.cluster_id = ANY(%s) GROUP BY m.cluster_id""", [ids])
        hashes = {cid: [h for h in hs if h][:40] for cid, hs in cur.fetchall()}
    out = []
    for i, c in enumerate(cards, 1):
        xp = c.get("explorer") or {}
        conc = (c.get("concept_competition") or {}).get("queries") or []
        out.append({
            "rank": i, "cluster_id": c["cluster_id"], "product_id": rep.get(c["cluster_id"]),
            "build_version": c.get("build_version"), "title": c.get("canonical_title") or "",
            "concept": conc[0] if conc else None, "category": c.get("category_primary"),
            "brand": (c.get("brand_competition") or {}).get("phrase"),
            "concept_level": (c.get("concept_competition") or {}).get("level"),
            "cost": xp.get("sale_price"), "exito": (c.get("exito") or {}).get("score"),
            "image": c.get("image"), "cluster_hashes": hashes.get(c["cluster_id"], []),
        })
    return out


class Command(BaseCommand):
    help = "Tiendas (sobre todo Shopify) que ya venden en Colombia los mejores candidatos, con precio y precio " \
           "sugerido con margen; caché en market_scans / market_competitors."

    def add_arguments(self, parser):
        parser.add_argument("--build", default=None, help="build (defecto: el publicado)")
        parser.add_argument("--top", type=int, default=50)
        parser.add_argument("--orden", default="exito", help="exito | exito_puro | '' (orden por defecto)")
        parser.add_argument("--concept-levels", default="low,mid,high,unknown",
                            help="cola por defecto (pedido del dueño, 5 oct): solo conceptos no saturados "
                                 "(?concept_level=…); '' = sin filtro")
        parser.add_argument("--engine", default=COMP_V0["engine"], choices=("ddg", "brave", "file"))
        parser.add_argument("--serp-file", default=None,
                            help="con --engine file: JSON {engine, queries: {consulta: [{url, title}]}}")
        parser.add_argument("--candidates-file", default=None)
        parser.add_argument("--save-candidates", default=None)
        parser.add_argument("--max-age-days", type=float, default=None)
        parser.add_argument("--cooldown", type=float, default=180.0, help="espera tras un bloqueo (s)")
        parser.add_argument("--ollama-url", default=os.environ.get("OLLAMA_BASE_URL") or "http://localhost:11434")
        parser.add_argument("--refine-photos", action="store_true",
                            help="sin buscar: compara las fotos de los competidores ya guardados en la franja dudosa y "
                                 "reclasifica con los umbrales actuales")
        parser.add_argument("--dry-run", action="store_true", help="lista las consultas; no sale a la red")

    def handle(self, *args, **o):
        cfg = COMP_V0
        if o["candidates_file"]:
            data = json.loads(Path(o["candidates_file"]).read_text(encoding="utf-8"))
            cands = data["candidates"] if isinstance(data, dict) else data
        else:
            self.stdout.write(f"pidiendo {o['top']} candidatos a la vista de ganadores (build {o['build'] or 'publicado'},"
                              f" orden {o['orden'] or 'defecto'}, concepto {o['concept_levels'] or 'todos'})…")
            cands = candidates_from_cards(api_cards(o["build"], o["top"], o["orden"] or None,
                                                    o["concept_levels"] or None))
            if o["save_candidates"]:
                Path(o["save_candidates"]).parent.mkdir(parents=True, exist_ok=True)
                Path(o["save_candidates"]).write_text(json.dumps({
                    "build": o["build"], "top": o["top"], "orden": o["orden"], "concept_levels": o["concept_levels"],
                    "saved_at": time.strftime("%Y-%m-%d %H:%M"), "candidates": cands},
                    ensure_ascii=False, indent=1), encoding="utf-8")
        cands = [c for c in cands if c.get("product_id")]
        if not cands:
            raise CommandError("sin candidatos")
        fresh = cs.fresh_product_ids([c["product_id"] for c in cands], cfg, o["max_age_days"])
        self.stdout.write(f"{len(cands)} candidatos · {cfg['version']} · buscador {o['engine']} · "
                          f"{len(fresh)} ya buscados (se saltan)")
        if o["dry_run"]:
            for c in cands:
                tag = "(caché)" if c["product_id"] in fresh else ""
                self.stdout.write(f"  {c['rank']:3d} {c['title'][:50]:50s} costo {c.get('cost')} "
                                  f"{cs.build_queries(c['title'], c.get('concept'), cfg)} {tag}")
            return

        def log(msg):
            self.stdout.write(f"{time.strftime('%H:%M:%S')} {msg}")
            self.stdout.flush()

        if o["refine_photos"]:
            fetcher = StoreFetcher(pause_s=tuple(cfg["store_pause_s"]), timeout=tuple(cfg["timeout"]))
            n = cs.refine_photos(cands, fetcher, cfg, log)
            self.stdout.write(self.style.SUCCESS(f"{n} filas reclasificadas · {fetcher.n_requests} fotos pedidas"))
            return

        from saturation_engine.services.title_embeddings import OllamaEmbedder

        search = make_client(o["engine"], cfg, serp_file=o["serp_file"])
        fetcher = StoreFetcher(pause_s=tuple(cfg["store_pause_s"]), timeout=tuple(cfg["timeout"]),
                               lexical_top=cfg["lexical_top"])
        embedder = CachedEmbedder(OllamaEmbedder(base_url=o["ollama_url"], keep_alive="2m").embed)
        t0 = time.time()
        stats = {"ok": 0, "bloqueado": 0, "fallido": 0, "con_competidores": 0}
        blocks_in_row, stopped = 0, None
        try:
            for i, cand in enumerate(cands, 1):
                if cand["product_id"] in fresh:
                    continue
                log(f"[{i}/{len(cands)}] {cand['title'][:60]} (costo {cand.get('cost')})")
                try:
                    scan, comps = cs.scan_product(cand, search, fetcher, embedder, cfg, log)
                except Blocked as e:
                    blocks_in_row += 1
                    stats["bloqueado"] += 1
                    cs.persist_failure(cand, "bloqueado", str(e), o["engine"], cfg)
                    log(f"  BLOQUEO {blocks_in_row}/{cfg['max_blocks_in_row']}: {e}")
                    if blocks_in_row >= cfg["max_blocks_in_row"]:
                        stopped = f"{blocks_in_row} bloqueos seguidos del buscador"
                        log(f"ALTO: {stopped}; quedan {len(cands) - i} candidatos sin buscar")
                        break
                    time.sleep(o["cooldown"])
                    continue
                except MissingKey as e:
                    raise CommandError(str(e)) from e
                except Exception as e:  # noqa: BLE001 — un producto que falla no tumba la corrida
                    stats["fallido"] += 1
                    cs.persist_failure(cand, "fallido", f"{type(e).__name__}: {e}", o["engine"], cfg)
                    log(f"  FALLO: {type(e).__name__}: {e}")
                    continue
                blocks_in_row = 0
                try:
                    cs.persist(scan, comps)
                except Exception as e:  # noqa: BLE001 — no perder la corrida por una fila
                    stats["fallido"] += 1
                    log(f"  FALLO al guardar: {type(e).__name__}: {e}")
                    continue
                stats["ok"] += 1
                stats["con_competidores"] += bool(scan["n_competitors"])
                log(f"  → {scan['n_competitors']} competidores ({scan['n_shopify']} Shopify, píxel Meta "
                    f"{scan['n_meta_pixel']}, TikTok {scan['n_tiktok_pixel']}), "
                    f"{scan['n_candidates']} tiendas vistas, {scan['n_requests']} peticiones")
        finally:
            unloaded = ollama_unload(o["ollama_url"])
            dt = (time.time() - t0) / 60
            self.stdout.write(self.style.SUCCESS(
                f"{stats} · búsquedas {search.n_requests} (bloqueos {search.n_blocked}) · peticiones a tiendas "
                f"{fetcher.n_requests} (robots {fetcher.n_robots_denied}) · embeddings {embedder.n_calls} lotes · "
                f"bge-m3 descargado {unloaded} · {dt:.1f} min" + (f" · detenida: {stopped}" if stopped else "")))
