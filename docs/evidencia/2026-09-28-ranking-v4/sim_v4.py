"""Simulación de ranking-v4 frente a ranking-v2m (persistido) y ranking-v3 (simulado) sobre un build puntuado.

Solo lectura (la sesión se pone READ ONLY antes de la primera consulta). No repuntúa ni llama a score_winners_v2:

1. Candidatos del build con su ``ranking_breakdown`` de ranking-v2m ya guardado (compuerta, valores y señales).
2. ranking-v3 simulado como en docs/evidencia/2026-09-28-ranking-v3/01-v3-vs-v2m-cv2.7.sql (sin ``precio_bajo``,
   con ``margen_absoluto_bajo`` si el margen absoluto conocido es < 20,000).
3. ranking-v4: las reglas de v2m que no leen precios (listing_kind, sin_stock, titulo_generico, sin_foto) tal como se
   guardaron + ``ranking.cost_gate`` con el costo guardado y los pares de hoy (``ranking.load_price_peers``, el mismo
   código que usará ``score_winners_v2 --ranking ranking-v4``); orden con ``ranking.order_key`` sobre unos
   ``ValueFeatures`` armados con los valores guardados y la demanda de hoy (``ranking.load_demand_features``).
   Desempate como rank_build de v4, salvo el ``product_id`` más antiguo (no guardado): se usa ``cluster_id``.

Uso (desde el worktree, con el .env de mse_dev; con un hilo de BLAS el proceso compromete ≈ 0.1 GB en vez de ≈ 1 GB):
    OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 py docs/evidencia/2026-09-28-ranking-v4/sim_v4.py --build cv2.7         --out <scratch>/sim-v4-cv2.7.csv
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

from django.db import connection  # noqa: E402

from saturation_engine.services.winners_v2 import ranking as rk  # noqa: E402

PRICE_FREE_RULES = {rk.REASON_KIND, rk.REASON_STOCK, rk.REASON_GENERIC, rk.REASON_PHOTO}

# the 792 clusters of H-415/H-466: k = 1 and private-inventory rotation >= 50 (docs/evidencia/2026-09-28-ranking-v3/
# 02-rotacion792-conteo.sql, same CTE)
SQL_792 = """
WITH pe AS (
  SELECT m.cluster_id,
    GREATEST(COALESCE(NULLIF(e->>'last_quantity_separed','')::numeric,0) - COALESCE(NULLIF(e->>'stock','')::numeric,0), 0) AS rot
  FROM cluster_membership_v2 m
  JOIN clusters_v2 c ON c.cluster_id = m.cluster_id AND c.build_version = %s AND c.level = 'PRODUCT' AND c.n_suppliers = 1
  JOIN products p ON p.product_id = m.product_id
  CROSS JOIN LATERAL jsonb_array_elements(CASE WHEN jsonb_typeof(p.raw_data->'private_product_inventories')='array' THEN p.raw_data->'private_product_inventories' ELSE '[]'::jsonb END) e
  WHERE m.level='PRODUCT' AND m.build_version=%s AND COALESCE((e->>'user_id')::bigint,-1) <> COALESCE(p.supplier_id,-2)
)
SELECT cluster_id FROM pe GROUP BY 1 HAVING sum(rot) >= 50
"""


def private_mb() -> int | None:
    try:
        import psutil

        return psutil.Process().memory_info().private // 2**20
    except Exception:  # noqa: BLE001 (only a progress figure)
        return None


def rows(sql, params):
    with connection.cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchall()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", default="cv2.7")
    ap.add_argument("--out", required=True)
    ap.add_argument("--chunk", type=int, default=1000)
    args = ap.parse_args()
    with connection.cursor() as cur:
        cur.execute("SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY")
    t0 = time.monotonic()
    cand = rows(
        """SELECT w.cluster_id, w.p_low_saturation, w.is_deliverable, w.ranking_version, c.canonical_title,
                  w.ranking_breakdown->'gate'->'failed', w.ranking_breakdown->'gate'->'values',
                  w.ranking_breakdown->'order'->'signals', w.rank_v2
           FROM winners_v2 w JOIN clusters_v2 c ON c.cluster_id = w.cluster_id
           WHERE w.build_version = %s AND w.is_candidate ORDER BY w.cluster_id""", [args.build])
    js = (lambda x: json.loads(x) if isinstance(x, (str, bytes)) else x)
    data = {}
    keep = ("sale_price", "suggested_price", "margin_abs", "markup", "product_types", "max_variations", "max_photos",
            "supplier_verified", "stock_total")
    for cid, p_low, deliv, version, title, failed, vals, signals, rank_v2 in cand:
        vals = js(vals) or {}
        data[int(cid)] = {"p_low": p_low, "v2m": bool(deliv), "version": version, "title": title,
                          "failed": list(js(failed) or []), "vals": {k: vals.get(k) for k in keep},
                          "rank_v2m": rank_v2}
    del cand
    versions = {d["version"] for d in data.values()}
    print(f"{len(data):,} candidatos de {args.build} (ranking_version {versions}) en {time.monotonic() - t0:.1f} s",
          flush=True)
    ids = list(data)
    cfg = rk.get_ranking(rk.RANKING_V4)
    peers = {}
    t1 = time.monotonic()
    group_of = rk.si.load_group_map(rk._peer_identity_version(args.build, "auto"))
    for i in range(0, len(ids), args.chunk):
        part = ids[i: i + args.chunk]
        peers.update(rk.load_price_peers(
            args.build, part, own_cost={c: data[c]["vals"].get("sale_price") for c in part}, chunk=args.chunk,
            group_of=group_of))
        print(f"  pares de precio: {min(i + args.chunk, len(ids)):,}/{len(ids):,} ({time.monotonic() - t1:.0f} s, "
              f"{private_mb()} MB)", flush=True)
    demand = rk.load_demand_features(args.build, ids)
    set792 = {int(r[0]) for r in rows(SQL_792, [args.build, args.build])}
    print(f"demanda: {len(demand):,} clústeres con inventario privado; conjunto de alta rotación: {len(set792):,}",
          flush=True)
    out = []
    for cid, d in data.items():
        v = d["vals"]
        failed = d["failed"]
        v3_failed = [r for r in failed if r != rk.REASON_PRICE]
        if v.get("margin_abs") is not None and float(v["margin_abs"]) < 20000 and rk.REASON_MARGIN_ABS not in v3_failed:
            v3_failed.append(rk.REASON_MARGIN_ABS)
        pp = peers.get(cid, rk.PricePeers(n=0, own_cost=v.get("sale_price")))
        cost = v.get("sale_price")
        v4_failed = [r for r in failed if r in PRICE_FREE_RULES] + rk.cost_gate(
            None if cost is None else float(cost), pp, cfg["gate"]["cost"])
        inv = demand.get(cid)
        f = rk.ValueFeatures(cluster_id=cid, canonical_title=d["title"], representative_product_id=None)
        f.product_types = tuple(v.get("product_types") or ())
        f.max_variations = int(v.get("max_variations") or 0)
        f.max_photos = int(v.get("max_photos") or 0)
        f.any_verified = bool(v.get("supplier_verified"))
        f.stock_total = float(v.get("stock_total") or 0.0)
        f.sale_price = None if cost is None else float(cost)
        f.peers = pp
        f.demand_rotation = 0.0 if inv is None else float(inv.rotation)
        f.demand_users = 0 if inv is None else int(inv.n_users)
        score, parts = rk.order_key(d["p_low"], f, cfg)
        out.append({
            "cluster_id": cid, "title": d["title"], "cost": cost, "suggested": v.get("suggested_price"),
            "margin_abs": v.get("margin_abs"), "markup": v.get("markup"), "n_peers": pp.n,
            "peer_median": None if pp.median is None else round(pp.median, 2),
            "position": None if pp.position is None or pp.n < rk.MIN_PEERS_POSITION else round(pp.position, 4),
            "ratio": None if pp.ratio is None else round(pp.ratio, 4),
            "rotation": f.demand_rotation, "users": f.demand_users, "in792": int(cid in set792),
            "p_low": d["p_low"], "v2m": int(d["v2m"]), "rank_v2m": d["rank_v2m"], "v2m_failed": "|".join(failed),
            "v3": int(not v3_failed), "v3_failed": "|".join(v3_failed),
            "v4": int(not v4_failed), "v4_failed": "|".join(v4_failed),
            "v4_score": score, "v4_band": parts["band"], "v4_bucket": parts["position_bucket"],
            "v4_established": parts["established"],
        })
    deliv = sorted((r for r in out if r["v4"]), key=lambda r: (-r["v4_score"], -r["rotation"], -r["users"],
                                                               -(r["p_low"] or 0.0), r["cluster_id"]))
    for i, r in enumerate(deliv, 1):
        r["v4_rank"] = i
    with open(args.out, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=[*out[0].keys(), "v4_rank"])
        w.writeheader()
        for r in out:
            w.writerow(r)
    print(f"escrito {args.out}: v2m {sum(r['v2m'] for r in out):,} · v3 {sum(r['v3'] for r in out):,} · "
          f"v4 {sum(r['v4'] for r in out):,} entregables; {time.monotonic() - t0:.0f} s", flush=True)


if __name__ == "__main__":
    main()
