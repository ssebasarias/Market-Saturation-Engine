"""Fotos marcador por frecuencia (agente-bandas-2, ``bands-v4``): una foto principal cuyo pHash (exacto o a Hamming
≤ h) es la foto principal de ≥ N listados con ``title_core`` distintos y títulos incoherentes es un marcador de
proveedor («PRODUCTO PRIVADO», sellos, lienzos en blanco). Se compara con la detección vigente (``bands-v3``,
``image_duplicates.placeholder_main_images``) sobre el universo de un build y se mide qué pares del build toca.

    py scripts/analysis/bands_v4_marcadores.py --build cv2.7 --out-dir docs/evidencia/bands-v4

Solo lectura (sesión ``READ ONLY``). Salidas: ``marcadores-frecuencia.md`` (tablas) y ``marcadores-nuevos.csv`` (los
listados que la regla por frecuencia marca y la vigente no, con su familia y una URL de muestra para revisar a ojo).
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
import django  # noqa: E402

django.setup()
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from django.db import connection  # noqa: E402

from saturation_engine.services import image_duplicates as dup  # noqa: E402
from saturation_engine.services import label_calibration as lcal  # noqa: E402
from saturation_engine.services import placeholder_frequency as pf  # noqa: E402

LABELS = ROOT / "docs" / "evidencia" / "bands-v4" / "etiquetas-senales.csv"


def q(sql: str, params=None) -> list[tuple]:
    with connection.cursor() as cur:
        cur.execute(sql, params or [])
        return cur.fetchall()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--build", default="cv2.7")
    ap.add_argument("--out-dir", default=str(ROOT / "docs" / "evidencia" / "bands-v4"))
    ap.add_argument("--min-cores", type=int, nargs="+", default=[3, 4, 6, 10])
    ap.add_argument("--max-hamming", type=int, nargs="+", default=[0, 2, 4])
    args = ap.parse_args()
    t0 = time.time()
    with connection.cursor() as cur:
        cur.execute("SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY")
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    md: list[str] = []

    # universe of the build and the main photo of each listing (same choice as placeholder_main_images)
    pids = [int(r[0]) for r in q("SELECT product_id FROM cluster_membership_v2 WHERE build_version = %s AND level = 'PRODUCT'",
                                 [args.build])]
    mains = pf.load_main_images(pids)
    print(f"universo {len(pids):,}; con pHash de foto principal fiable {int(mains['phash_int'].notna().sum()):,} "
          f"({time.time() - t0:.0f} s)")
    current = dup.placeholder_main_images(pids, small_files=False)
    print(f"detección vigente: {len(current):,} ({time.time() - t0:.0f} s)")
    mains["vigente"] = mains["product_id"].map(current)

    md += [f"# Fotos marcador por frecuencia · build `{args.build}`", "",
           f"- Universo: {len(pids):,} listados (`cluster_membership_v2`, nivel PRODUCT); con pHash fiable de la foto "
           f"principal: {int(mains['phash_int'].notna().sum()):,} (se descarta el hash si la misma URL tiene otro pHash "
           "en la galería, H-365).",
           f"- Detección vigente (`bands-v3`, `placeholder_main_images(small_files=False)`): **{len(current):,}** "
           f"listados ({', '.join(f'{k} {v}' for k, v in Counter(current.values()).most_common())}).",
           "- Regla por frecuencia (`services/placeholder_frequency.py`): familia de una foto = listados cuya foto "
           "principal está a Hamming ≤ h; es marcador si la familia tiene ≥ N `title_core` distintos **y** títulos "
           f"incoherentes (coherencia < {pf.DEFAULT_MAX_COHERENCE}; la guarda que separa un banner de un producto viral "
           "vendido por muchos con la misma foto).", ""]

    # grid of the frequency rule
    rows = []
    flags: dict[tuple, set[int]] = {}
    cur_set = set(current)
    for per_sup in (False, True):
        for h in args.max_hamming:
            fam = pf.families(mains, max_hamming=h, per_supplier=per_sup)
            for n in args.min_cores:
                for coh in ((None, pf.DEFAULT_MAX_COHERENCE) if not per_sup else (pf.DEFAULT_MAX_COHERENCE,)):
                    marked = pf.frequency_markers(mains, fam, min_cores=n, max_coherence=coh)
                    if coh is not None:
                        flags[(per_sup, h, n)] = marked
                    rows.append(["proveedor" if per_sup else "catálogo", h, n, "—" if coh is None else f"< {coh}",
                                 len(marked), len(marked & cur_set), len(marked - cur_set), len(cur_set - marked)])
            print(f"per_supplier={per_sup} h={h} listo ({time.time() - t0:.0f} s)")
    md += ["## 1. Cuántos listados marca cada variante", "",
           *lcal.md_table(["familia", "Hamming ≤", "≥ N title_core", "coherencia", "marcados", "también vigente",
                           "nuevos", "vigente no marcados"], rows), ""]

    # the proposal (defaults of services/placeholder_frequency.py; chosen with the eye review of the evidence)
    h0, n0, ps0 = pf.DEFAULT_MAX_HAMMING, pf.DEFAULT_MIN_CORES, pf.DEFAULT_PER_SUPPLIER
    prop = flags[(ps0, h0, n0)]
    new = sorted(prop - set(current))
    fam = pf.families(mains, max_hamming=h0, per_supplier=ps0)
    sub = mains[mains["product_id"].isin(new)].copy()
    sub["familia_listados"] = [len(fam.get(int(p), ())) for p in sub["product_id"]]
    sub["familia_cores"] = [len({mains.at[i, "title_core"] for i in fam.get(int(p), ())}) for p in sub["product_id"]]
    sub.sort_values(["familia_listados", "phash"], ascending=[False, True]).to_csv(
        out_dir / "marcadores-nuevos.csv", index=False, encoding="utf-8")
    by_hash = sub.groupby("phash").agg(listados=("product_id", "count"), ejemplo=("title", "first"),
                                        url=("main_url", "first")).sort_values("listados", ascending=False)
    scope = "del mismo proveedor" if ps0 else "del catálogo"
    md += [f"## 2. Propuesta: familia {scope}, Hamming ≤ {h0}, ≥ {n0} `title_core` distintos, títulos incoherentes",
           "",
           f"- Marca **{len(prop):,}** listados; {len(prop & set(current)):,} ya los marcaba la detección vigente y "
           f"**{len(new):,} son nuevos** (lista en `marcadores-nuevos.csv`).",
           f"- pHash distintos entre los nuevos: {len(by_hash):,}. Los 25 con más listados:", "",
           *lcal.md_table(["pHash", "listados nuevos", "título de ejemplo", "URL"],
                          [[f"`{k}`", int(r.listados), str(r.ejemplo)[:50], str(r.url)[-70:]]
                           for k, r in by_hash.head(25).iterrows()]), ""]

    # pairs of the build that the new markers touch
    union = sorted(prop | set(current))
    pair_rows = q(
        """SELECT d.reason, d.band, count(*),
                  count(*) FILTER (WHERE d.pid_a = ANY(%s) AND d.pid_b = ANY(%s))
           FROM pair_decisions d
           WHERE d.build_version = %s AND NOT d.same_supplier AND (d.pid_a = ANY(%s) OR d.pid_b = ANY(%s))
           GROUP BY 1, 2 ORDER BY 3 DESC""",
        [new, new, args.build, new, new],
    )
    md += [f"## 3. Pares de `{args.build}` (entre proveedores) con un lado marcado solo por la regla nueva", "",
           *lcal.md_table(["motivo", "banda", "pares", "los dos lados nuevos"], [list(r) for r in pair_rows[:25]]), ""]
    acc = sum(r[2] for r in pair_rows if r[1] == "ACCEPT")
    md += [f"- ACCEPT que tocan un marcador nuevo: **{acc:,}** (de ellos, por motivo, en la tabla). Con la guarda de "
           "`bands-v4` (marcador en `PHASH`, `VISUAL_HIGH`, `VISUAL_TITLE`, `VISUAL_JACCARD`) dejarían de aceptar los de "
           "esas reglas.", ""]

    # the labelled pairs: UNSURE of b06 and pairs with visual >= 0.93
    if LABELS.exists():
        lab = pd.read_csv(LABELS)
        lab = lab[lab["visual_cos"].fillna(0) >= 0.93]
        pset_prop, pset_cur = prop, set(current)
        rows = []
        for key, g in lab.groupby(["origin", "label"]):
            a, b = g["pid_a"].astype(int), g["pid_b"].astype(int)
            both_cur = sum((x in pset_cur and y in pset_cur) for x, y in zip(a, b))
            any_cur = sum((x in pset_cur or y in pset_cur) for x, y in zip(a, b))
            both_u = sum((x in pset_cur or x in pset_prop) and (y in pset_cur or y in pset_prop) for x, y in zip(a, b))
            any_u = sum((x in pset_cur or x in pset_prop) or (y in pset_cur or y in pset_prop) for x, y in zip(a, b))
            rows.append([key[0], key[1], len(g), any_cur, both_cur, any_u, both_u])
        md += ["## 4. Pares etiquetados con visual ≥ 0.93: ¿los ve la detección?", "",
               "Columnas: pares con algún lado / los dos lados marcados por la detección vigente, y por la vigente ∪ "
               "la regla por frecuencia.", "",
               *lcal.md_table(["cola", "etiqueta", "pares", "algún lado (vigente)", "los dos (vigente)",
                               "algún lado (∪ frecuencia)", "los dos (∪ frecuencia)"], rows), ""]
    md.append(f"Tiempo total: {time.time() - t0:.0f} s.")
    (out_dir / "marcadores-frecuencia.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
