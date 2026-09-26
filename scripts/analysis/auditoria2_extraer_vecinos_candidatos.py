"""Auditoría 2 · extrae los vecinos visuales fuertes (≥ 0.85) de los candidatos a ganador de ``cv2.5``.

    py scripts/analysis/auditoria2_extraer_vecinos_candidatos.py --out <csv>

Solo lectura. Una fila por (clúster candidato, miembro, vecino de otro proveedor) con visual ≥ 0.85 en
``candidate_pairs``, con la decisión del build (``pair_decisions``), el clúster PRODUCT del vecino y las identidades
(``sg-v1``). Lo consume ``auditoria2_candidatos.py``; el CSV es un intermedio (no se versiona).
"""

from __future__ import annotations

import argparse
import sys
import time

import pandas as pd

from auditoria2_common import BUILD, IDENTITY_VERSION, q  # noqa: E402

SQL = f"""
WITH cand AS (
  SELECT w.cluster_id FROM winners_v2 w WHERE w.build_version = '{BUILD}' AND w.is_candidate),
mem AS (
  SELECT m.product_id, m.cluster_id FROM cluster_membership_v2 m JOIN cand USING (cluster_id)
  WHERE m.level = 'PRODUCT' AND m.build_version = '{BUILD}'),
e AS (
  SELECT mem.cluster_id, mem.product_id me, d.pid_b other, d.pid_a, d.pid_b, d.band, d.band_initial, d.reason,
         d.band_source, d.p_same, d.veto
  FROM pair_decisions d JOIN mem ON mem.product_id = d.pid_a
  WHERE d.build_version = '{BUILD}' AND NOT d.same_supplier
  UNION ALL
  SELECT mem.cluster_id, mem.product_id, d.pid_a, d.pid_a, d.pid_b, d.band, d.band_initial, d.reason,
         d.band_source, d.p_same, d.veto
  FROM pair_decisions d JOIN mem ON mem.product_id = d.pid_b
  WHERE d.build_version = '{BUILD}' AND NOT d.same_supplier)
SELECT e.cluster_id, e.me, e.other, cp.visual_cos, cp.visual_max_img, cp.title_cos_minilm, cp.title_cos_bge,
       cp.title_core_equal, cp.token_jaccard, cp.price_ratio, cp.phash_min_hamming, cp.rank_visual, cp.mutual_visual,
       e.band, e.band_initial, e.reason, e.band_source, e.p_same, e.veto,
       mo.cluster_id AS other_cluster,
       COALESCE(gm.group_id, pm.supplier_id) AS me_identity, COALESCE(go.group_id, po.supplier_id) AS other_identity
FROM e
JOIN candidate_pairs cp ON cp.pid_a = e.pid_a AND cp.pid_b = e.pid_b AND cp.visual_cos >= 0.85
JOIN products pm ON pm.product_id = e.me
JOIN products po ON po.product_id = e.other
LEFT JOIN supplier_groups gm ON gm.supplier_id = pm.supplier_id AND gm.version = '{IDENTITY_VERSION}'
LEFT JOIN supplier_groups go ON go.supplier_id = po.supplier_id AND go.version = '{IDENTITY_VERSION}'
LEFT JOIN cluster_membership_v2 mo ON mo.product_id = e.other AND mo.level = 'PRODUCT' AND mo.build_version = '{BUILD}'
"""

COLS = ["cluster_id", "me", "other", "visual_cos", "visual_max_img", "title_cos_minilm", "title_cos_bge",
        "title_core_equal", "token_jaccard", "price_ratio", "phash_min_hamming", "rank_visual", "mutual_visual",
        "band", "band_initial", "reason", "band_source", "p_same", "veto", "other_cluster", "me_identity",
        "other_identity"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    t0 = time.perf_counter()
    rows = q(SQL)
    df = pd.DataFrame(rows, columns=COLS)
    df.to_csv(args.out, index=False)
    print(f"{len(df):,} filas en {time.perf_counter() - t0:.0f} s -> {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
