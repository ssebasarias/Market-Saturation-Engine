"""E7 (agente-experimentos, H-281 / D-256): el inventario privado en la lista de ganadores de un build. Solo lectura.

Cuenta, con SQL sobre ``products.raw_data->'private_product_inventories'`` de los listados de cada clúster PRODUCT del
build (entradas de usuarios distintos del proveedor del listado), cuántos candidatos y entregables lo tienen y en qué
puestos de ``rank_v2`` caen, y repite la tabla del anexo 05 §B (saturación según haya o no inventario privado). No
cambia el ranking.

    py scripts/exp/private_inventory_report.py --build cv2.5 --out docs/evidencia/exp-fusion-psf2/e7-inventario-privado-cv2.5.md
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from saturation_engine.console import utf8_stdio  # noqa: E402

utf8_stdio()
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

from django.db import connection  # noqa: E402

SQL = r"""
WITH pe AS (   -- one row per private-inventory entry of another user, per listing of the build
  SELECT m.cluster_id, p.product_id, (e->>'user_id') AS uid,
         GREATEST(COALESCE(CASE WHEN jsonb_typeof(e->'stock') = 'number' THEN (e->>'stock')::numeric END, 0), 0) AS stock
  FROM cluster_membership_v2 m
  JOIN clusters_v2 c ON c.cluster_id = m.cluster_id AND c.build_version = %(b)s AND c.level = 'PRODUCT'
  JOIN products p ON p.product_id = m.product_id
  CROSS JOIN LATERAL jsonb_array_elements(
      CASE WHEN jsonb_typeof(p.raw_data->'private_product_inventories') = 'array'
           THEN p.raw_data->'private_product_inventories' ELSE '[]'::jsonb END) e
  WHERE m.level = 'PRODUCT' AND m.build_version = %(b)s
    AND COALESCE((e->>'user_id')::bigint, -1) <> COALESCE(p.supplier_id, -2)
), pc AS (
  SELECT cluster_id, count(*) AS entries, count(DISTINCT uid) AS users, sum(stock) AS units
  FROM pe GROUP BY cluster_id
)
SELECT c.cluster_id, c.n_suppliers, c.n_listings, w.is_candidate, w.is_deliverable, w.rank_v2,
       COALESCE(pc.entries, 0), COALESCE(pc.users, 0), COALESCE(pc.units, 0)
FROM clusters_v2 c
LEFT JOIN winners_v2 w ON w.cluster_id = c.cluster_id
LEFT JOIN pc ON pc.cluster_id = c.cluster_id
WHERE c.build_version = %(b)s AND c.level = 'PRODUCT'
"""


def _git(*args) -> str:
    try:
        return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True).stdout.strip()
    except OSError:
        return "?"


def pct(a, b) -> str:
    return "—" if not b else f"{100 * a / b:.1f} %"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--build", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    t0 = time.monotonic()
    with connection.cursor() as cur:
        cur.execute(SQL, {"b": args.build})
        rows = cur.fetchall()
    L = [f"# E7 · Inventario privado en los ganadores de `{args.build}`", "",
         f"- Generado: {datetime.now():%Y-%m-%d %H:%M} · rama `{_git('rev-parse', '--abbrev-ref', 'HEAD')}` · commit "
         f"`{_git('rev-parse', '--short', 'HEAD')}` · {time.monotonic() - t0:.0f} s · solo lectura",
         f"- Comando: `py scripts/exp/private_inventory_report.py --build {args.build} --out {args.out}`",
         "- Inventario privado de un clúster = entradas de `private_product_inventories` de sus listados (miembros "
         "PRODUCT del build, activos o no) de usuarios distintos del proveedor del listado. `n_suppliers` = identidades "
         "guardadas por el clusterizador. Semántica del campo **no confirmada** (H-281).", ""]
    groups = {"no": [r for r in rows if not r[6]], "sí": [r for r in rows if r[6]]}
    L += ["## 1. Saturación según el inventario privado (réplica del anexo 05 §B)", "",
          "| inventario privado | clústeres | identidades (media) | ≥ 3 identidades | de 1 listado | candidatos | entregables |",
          "|---|---:|---:|---:|---:|---:|---:|"]
    for k, g in groups.items():
        n = len(g)
        L.append(f"| {k} | {n:,} | {sum(r[1] or 0 for r in g) / max(n, 1):.2f} | "
                 f"{pct(sum(1 for r in g if (r[1] or 0) >= 3), n)} | {pct(sum(1 for r in g if r[2] == 1), n)} | "
                 f"{pct(sum(1 for r in g if r[3]), n)} | {pct(sum(1 for r in g if r[4]), n)} |")
    deliv = [r for r in rows if r[4] and r[5] is not None]
    with_priv = [r for r in deliv if r[6]]
    L += ["", "## 2. Entregables con inventario privado por tramo de `rank_v2`", "",
          f"Entregables: {len(deliv):,}; con inventario privado: **{len(with_priv):,}** "
          f"({pct(len(with_priv), len(deliv))}).", "",
          "| tramo de `rank_v2` | entregables | con inventario privado | % | usuarios (mediana) | unidades (mediana) |",
          "|---|---:|---:|---:|---:|---:|"]
    import statistics

    for lo, hi in ((1, 100), (1, 500), (1, 1000), (1, 5000), (1, 10 ** 9)):
        seg = [r for r in deliv if lo <= r[5] <= hi]
        segp = [r for r in seg if r[6]]
        L.append(f"| {lo}–{'todos' if hi == 10 ** 9 else f'{hi:,}'} | {len(seg):,} | {len(segp):,} | "
                 f"{pct(len(segp), len(seg))} | "
                 f"{statistics.median([r[7] for r in segp]) if segp else '—'} | "
                 f"{f'{statistics.median([float(r[8]) for r in segp]):,.0f}' if segp else '—'} |")
    L += ["", "## 3. Los 30 entregables mejor situados con inventario privado", "",
          "| `rank_v2` | cluster_id | identidades | listados | entradas | usuarios | unidades |",
          "|---:|---:|---:|---:|---:|---:|---:|"]
    for r in sorted(with_priv, key=lambda r: r[5])[:30]:
        L.append(f"| {r[5]:,} | {r[0]} | {r[1]} | {r[2]} | {r[6]} | {r[7]} | {float(r[8]):,.0f} |")
    Path(args.out).write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
