"""Read-only in-memory simulation (D-468): effect of the ranking-v3 demand tie_break on cv2.7's CURRENT top-100
(persisted ranking_version=ranking-v2m; the order formula -- band, margin_bucket, established, margin_fraction -- is
byte-for-byte identical across ranking-v2/v2m/v3, so this isolates just the tie_break change). Nothing is written.
Run from anywhere inside the checkout/worktree; only SELECTs are issued (mse_dev). See
docs/evidencia/2026-09-28-ranking-v3-demanda.md §3 for the method and docs/evidencia/ranking-v3-demanda/salida-cv2.7.txt
for the exact output of the run cited there (2026-09-28, rama feat/ranking-v3-demanda, commit 7184e3e).

    py docs/evidencia/ranking-v3-demanda/ranking_v3_demand_sim.py
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]  # docs/evidencia/ranking-v3-demanda/<this file> -> repo root
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
import django  # noqa: E402

django.setup()

from django.db import connection  # noqa: E402

from saturation_engine.services.winners_v2 import ranking as rk  # noqa: E402

BUILD = "cv2.7"


def rows(sql, params=None):
    with connection.cursor() as cur:
        cur.execute(sql, params or [])
        cols = [c.name for c in cur.description]
        return [dict(zip(cols, r)) for r in cur.fetchall()]


def main():
    top = rows(
        "SELECT cluster_id, rank_v2, winner_score_v2, p_low_saturation FROM winners_v2 "
        "WHERE build_version = %s AND is_deliverable AND rank_v2 BETWEEN 1 AND 160 ORDER BY rank_v2", [BUILD])
    assert len(top) == 160
    old_top100_ids = [r["cluster_id"] for r in top if r["rank_v2"] <= 100]
    fixed_ids = [r["cluster_id"] for r in top if r["rank_v2"] <= 20]
    tie_group = [r for r in top if r["rank_v2"] > 20]
    tie_ids = [r["cluster_id"] for r in tie_group]
    assert len({r["winner_score_v2"] for r in tie_group}) == 1

    all_ids = fixed_ids + tie_ids
    pid_rows = rows(
        "SELECT m.cluster_id, MIN(p.product_id) AS min_pid FROM cluster_membership_v2 m "
        "JOIN products p ON p.product_id = m.product_id "
        "WHERE m.build_version = %s AND m.level = 'PRODUCT' AND m.cluster_id = ANY(%s) "
        "AND p.is_active AND p.listing_kind = 'PRODUCT' AND p.supplier_id IS NOT NULL "
        "GROUP BY m.cluster_id", [BUILD, all_ids])
    min_pid = {r["cluster_id"]: r["min_pid"] for r in pid_rows}

    demand = rk.load_demand_features(BUILD, all_ids)

    def key(r):
        inv = demand.get(r["cluster_id"])
        rotation = float(inv.rotation) if inv else 0.0
        n_users = int(inv.n_users) if inv else 0
        p_low = float(r["p_low_saturation"] or 0.0)
        pid = min_pid.get(r["cluster_id"]) or 0
        return (-rotation, -n_users, -p_low, pid, r["cluster_id"])

    new_tie_sorted = sorted(tie_group, key=key)
    new_top100_ids = fixed_ids + [r["cluster_id"] for r in new_tie_sorted[:80]]
    assert len(new_top100_ids) == 100 and len(set(new_top100_ids)) == 100

    changed_out = sorted(set(old_top100_ids) - set(new_top100_ids))
    changed_in = sorted(set(new_top100_ids) - set(old_top100_ids))
    kept = set(old_top100_ids) & set(new_top100_ids)

    def n_with_rotation(ids):
        return sum(1 for c in ids if demand.get(c) and demand[c].rotation > 0)

    def n_with_entries(ids):
        return sum(1 for c in ids if demand.get(c) and demand[c].entries > 0)

    out = []
    out.append("=== D-468 ranking-v3 demand tie_break: simulacion en memoria sobre cv2.7 (solo lectura) ===")
    out.append(f"build={BUILD} ranking_version persistido=ranking-v2m (formula de orden identica a ranking-v3)")
    out.append(f"grupo de empate en el limite del top-100: score={tie_group[0]['winner_score_v2']}, "
              f"{len(tie_group)} filas (rangos 21..160)")
    out.append(f"top-100 actual vs nuevo: {len(changed_out)} salen, {len(changed_in)} entran, {len(kept)} se "
              f"mantienen ({len(changed_out)}/100 = {len(changed_out) / 100:.1%} cambia)")
    out.append(f"clusters con rotacion>0 -- actual top-100: {n_with_rotation(old_top100_ids)}  "
              f"nuevo top-100: {n_with_rotation(new_top100_ids)}")
    out.append(f"clusters con alguna entrada de inventario privado (entries>0) -- actual top-100: "
              f"{n_with_entries(old_top100_ids)}  nuevo top-100: {n_with_entries(new_top100_ids)}")
    out.append(f"clusters del grupo de 140 con rotacion>0: {n_with_rotation(tie_ids)}/{len(tie_ids)}; "
              f"con alguna entrada: {n_with_entries(tie_ids)}/{len(tie_ids)}")
    out.append(f"cluster_id que salen del top-100: {changed_out}")
    entered_detail = [(c, demand[c].entries, demand[c].n_users, demand[c].rotation) if demand.get(c) else (c, 0, 0, 0.0)
                      for c in changed_in]
    out.append(f"cluster_id que entran al top-100 (entries, n_users, rotation): {entered_detail}")
    any_demand = {c: inv for c, inv in demand.items() if inv.entries}
    out.append(f"las {len(any_demand)} filas con alguna entrada de inventario privado en el rango 1..160 "
              "(rank_v2 actual, entries, n_users, stock, rotation):")
    by_rank = {r["cluster_id"]: r["rank_v2"] for r in top}
    for cid, inv in sorted(any_demand.items(), key=lambda kv: -kv[1].rotation):
        out.append(f"  cluster={cid} rank_v2_actual={by_rank[cid]} entries={inv.entries} n_users={inv.n_users} "
                  f"stock={inv.stock} rotation={inv.rotation}")
    text = "\n".join(out)
    print(text)
    out_path = Path(__file__).resolve().parent / "salida-cv2.7.txt"
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write(text + "\n")


if __name__ == "__main__":
    main()
