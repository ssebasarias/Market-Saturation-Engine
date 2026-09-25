"""Comparación de builds de clústeres frente a ``cv2.3`` y a las etiquetas CLAUDE (agente-calibracion, D-213).

    py scripts/calib_build_compare.py --reference cv2.3 --lab cv2.4-lab-v1,cv2.4-lab \
        --oof-csv docs/evidencia/calibracion/scorer-cv-oof.csv --out docs/evidencia/calibracion/builds-lab.md

Solo lee ``mse_dev``. Compara particiones PRODUCT:

* ``cv2.3`` y los builds de laboratorio persistidos (``--lab``; con etiquetas: las etiquetas CLAUDE deciden sus
  propios pares, así que medirlas contra ese build es circular, H-221);
* dos corridas **en memoria** sin etiquetas (``build_clusters_v2`` sin escribir: ``run_build`` con
  ``use_labels=False``, juez solo de caché, sin familias): ``bands-v1`` + ``ps1`` (réplica de ``cv2.3`` con el
  catálogo de hoy) y ``bands-v2`` + ``ps2`` ``psb-v2`` con el ``p_same`` **fuera de fold** para los 600 pares
  etiquetados (el resto, ``pair_scores`` ``ps2``): la medida no circular.

Todo se restringe al universo de ``cv2.3`` (productos con membresía PRODUCT en ``cv2.3`` que siguen en el catálogo):
los productos cargados después no tienen pares en ``rv2.1`` y serían singletons nuevos.
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from saturation_engine.console import utf8_stdio  # noqa: E402

utf8_stdio()
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from django.conf import settings  # noqa: E402
from django.db import connection  # noqa: E402

from saturation_engine.services import label_calibration as lcal  # noqa: E402
from saturation_engine.services.clustering_v2 import data, pipeline  # noqa: E402
from saturation_engine.services.clustering_v2.config import (  # noqa: E402
    ARBITER_V1, BANDS_V1, BANDS_V2, CLUSTER_V1, SCORER_V1, SCORER_V2, merged,
)

OUT: list[str] = []


def w(line: str = "") -> None:
    OUT.append(line)


def lines(ls: list[str]) -> None:
    OUT.extend(ls)
    OUT.append("")


def q(sql, params=None):
    with connection.cursor() as cur:
        cur.execute(sql, params or [])
        return cur.fetchall()


def partition_from_db(build: str) -> dict[int, int]:
    return {int(p): int(c) for p, c in q(
        "SELECT product_id, cluster_id FROM cluster_membership_v2 WHERE build_version = %s AND level = 'PRODUCT'",
        [build])}


def partition_from_result(res) -> dict[int, int]:
    pids = res.catalog.pids
    out = {}
    for k, mem in enumerate(res.clusters.members):
        for node in np.asarray(mem).tolist():
            out[int(pids[node])] = k
    return out


def pair_count(sizes) -> int:
    return int(sum(s * (s - 1) // 2 for s in sizes))


def compare(part: dict[int, int], ref: dict[int, int], universe: set[int], supplier: dict[int, int]) -> dict:
    """Métricas de una partición restringida a ``universe`` frente a la de referencia."""
    members = defaultdict(list)
    for p in universe:
        if p in part:
            members[part[p]].append(p)
    ref_members = defaultdict(list)
    for p in universe:
        ref_members[ref[p]].append(p)
    joint = Counter((part.get(p), ref[p]) for p in universe if p in part)
    n_sup = {c: len({supplier.get(p, -p) for p in m}) for c, m in members.items()}
    multi = [c for c, m in members.items() if len(m) > 1]
    ref_sets = {frozenset(m) for m in ref_members.values() if len(m) > 1}
    same_sets = sum(1 for c in multi if frozenset(members[c]) in ref_sets)
    return {
        "clusters": len(members), "multi": len(multi),
        "sup_hist": Counter(min(n_sup[c], 3) for c in members),
        "multi_le2": sum(1 for c in multi if n_sup[c] <= 2),
        "pairs": pair_count(len(m) for m in members.values()),
        "pairs_ref": pair_count(len(m) for m in ref_members.values()),
        "pairs_common": pair_count(joint.values()),
        "ref_multi": len(ref_sets), "ref_multi_kept": same_sets,
        "n_sup": n_sup, "members": members,
    }


def label_outcome(df: pd.DataFrame, part: dict[int, int]) -> np.ndarray:
    """True si los dos productos del par quedan en el mismo clúster PRODUCT."""
    return np.array([part.get(int(a), -1) == part.get(int(b), -2) and int(a) in part
                     for a, b in zip(df["pid_a"], df["pid_b"])], dtype=bool)


def run_in_memory(name: str, bands_cfg: dict, scorer_cfg: dict, oof: dict | None, say) -> tuple:
    """run_build sin escribir (sin etiquetas, juez de caché, sin familias). ``oof``: p_same fuera de fold."""
    orig = data.load_pair_scores

    def patched(pt, model_version, features_version=None, chunk=200_000, pairs_build=None):
        p, info = orig(pt, model_version, features_version, chunk=chunk, pairs_build=pairs_build)
        if oof:
            idx = pt.index()
            n = 0
            for key, v in oof.items():
                k = idx.get(key)
                if k is not None and np.isfinite(v):
                    p[k] = v
                    n += 1
            info["n_oof_override"] = n
        return p, info

    data.load_pair_scores = patched
    try:
        opts = pipeline.BuildOptions(
            build_version=f"mem-{name}", use_judge=True, judge_cache_only=True, families=False, use_labels=False,
            bands_cfg=merged(bands_cfg), cluster_cfg=merged(CLUSTER_V1), arbiter_cfg=merged(ARBITER_V1),
            scorer_cfg=merged(scorer_cfg))
        t0 = time.perf_counter()
        res = pipeline.run_build(opts, progress=lambda m: None)
        say(f"{name}: {len(res.clusters.members):,} clústeres en {time.perf_counter() - t0:.0f} s; "
            f"scorer {res.summary['scorer'].get('applied')}; oof {res.summary['scorer'].get('n_oof_override')}")
        return res
    finally:
        data.load_pair_scores = orig


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--reference", default="cv2.3")
    ap.add_argument("--lab", default="cv2.4-lab-v1,cv2.4-lab", help="builds persistidos a comparar")
    ap.add_argument("--oof-csv", default=str(ROOT / "docs" / "evidencia" / "calibracion" / "scorer-cv-oof.csv"))
    ap.add_argument("--oof-col", default="p_ps2-w1")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    t0 = time.perf_counter()

    def say(msg):
        print(f"[{time.perf_counter() - t0:6.1f}s] {msg}", flush=True)

    cat = data.load_catalog()
    supplier = {int(p): int(s) for p, s in zip(cat.pids.tolist(), cat.suppliers.tolist())}
    ref = partition_from_db(args.reference)
    universe = set(ref) & set(supplier)
    say(f"{args.reference}: {len(ref):,} productos; universo común con el catálogo de hoy {len(universe):,}")
    df = lcal.load_label_frame()
    df = lcal.attach_decisions(df, args.reference)
    oof_df = pd.read_csv(args.oof_csv)
    oof = {(int(a), int(b)): float(v) for a, b, v in zip(oof_df["pid_a"], oof_df["pid_b"], oof_df[args.oof_col])}
    fa = ((df["d_band"] == "ACCEPT") & (df["label"] == "DIFFERENT")).to_numpy()
    gp = ((df["d_band"] == "GRAY") & (df["y"] == 1)).to_numpy()
    in_u = np.array([int(a) in universe and int(b) in universe for a, b in zip(df["pid_a"], df["pid_b"])])

    runs: list[tuple[str, dict[int, int], str]] = [(f"`{args.reference}` (publicado)", ref, "sin etiquetas (anterior a ellas)")]
    mem1 = run_in_memory("v1-ps1", BANDS_V1, SCORER_V1, None, say)
    runs.append(("réplica `bands-v1` + `ps1` (memoria)", partition_from_result(mem1), "sin etiquetas"))
    del mem1
    mem2b = run_in_memory("v2-ps2-sin-guarda-variantes", dict(BANDS_V2, same_supplier_model_code_guard=False),
                          SCORER_V2, oof, say)
    runs.append(("`bands-v2` sin guarda de variantes (memoria, p fuera de fold)", partition_from_result(mem2b),
                 "sin etiquetas"))
    del mem2b
    mem2c = run_in_memory("v2-ps2-con-visual-title", dict(BANDS_V2, visual_title_enabled=True), SCORER_V2, oof, say)
    runs.append(("`bands-v2` con `VISUAL_TITLE` (memoria, p fuera de fold)", partition_from_result(mem2c),
                 "sin etiquetas"))
    del mem2c
    mem2 = run_in_memory("v2-ps2", BANDS_V2, SCORER_V2, oof, say)
    runs.append(("`bands-v2` + `ps2 · psb-v2` (memoria, p fuera de fold)", partition_from_result(mem2), "sin etiquetas"))
    del mem2
    labs = [b.strip() for b in args.lab.split(",") if b.strip()]
    for b in labs:
        part = partition_from_db(b)
        if part:
            runs.append((f"`{b}` (persistido)", part, "con etiquetas CLAUDE (circular en los pares etiquetados)"))
        else:
            say(f"AVISO: {b} no tiene membresías; se omite")

    db = settings.DATABASES["default"]["NAME"]
    w(f"# Builds de laboratorio frente a `{args.reference}`")
    w()
    w(f"- Generado: {datetime.now():%Y-%m-%d %H:%M} · BD `{db}` · {time.perf_counter() - t0:.0f} s")
    w(f"- Comando: `py scripts/calib_build_compare.py --reference {args.reference} --lab {args.lab}"
      + (f" --out {Path(args.out).as_posix()}" if args.out else "") + "`")
    w(f"- Universo común: {len(universe):,} productos (membresía PRODUCT de `{args.reference}` ∩ catálogo activo de "
      f"hoy, {len(cat):,} listados). Proveedores = `supplier_id` de hoy; «≤ 2» cuenta cuentas, no identidades (H-212).")
    w("- Corridas en memoria: `run_build` sin escribir, juez solo de caché, sin familias, **sin etiquetas**. La de "
      f"`bands-v2` usa `{args.oof_col}` fuera de fold (`{Path(args.oof_csv).name}`) para los pares etiquetados.")
    w()
    w("## 1. Particiones PRODUCT (universo común)")
    w()
    rows = []
    comps = []
    for name, part, lab_note in runs:
        c = compare(part, ref, universe, supplier)
        comps.append((name, c, part, lab_note))
        rows.append([name, lab_note, c["clusters"], c["multi"], c["sup_hist"].get(1, 0), c["sup_hist"].get(2, 0),
                     c["sup_hist"].get(3, 0), c["multi_le2"], c["pairs"], c["pairs_common"],
                     f"{c['ref_multi_kept']}/{c['ref_multi']}"])
    lines(lcal.md_table(["build", "etiquetas", "clústeres", "con ≥ 2 listados", "1 proveedor", "2 proveedores",
                         "≥ 3 proveedores", "≥ 2 listados y ≤ 2 proveedores", "pares co-agrupados",
                         f"… comunes con {args.reference}", f"clústeres multi de {args.reference} idénticos"], rows))

    w("## 2. Pares etiquetados: ¿quedan en el mismo clúster?")
    w()
    w(f"Falsos ACCEPT de `{args.reference}` = pares DIFFERENT que su banda final aceptó ({int(fa.sum())}); positivos GRAY "
      f"= SAME/VARIANT que quedaron GRAY ({int(gp.sum())}). «Co-agrupados» = los dos productos en el mismo clúster "
      f"PRODUCT (una arista ACCEPT no garantiza la fusión: average-linkage). Pares fuera del universo común: "
      f"{int((~in_u).sum())}.")
    w()
    rows = []
    for name, c, part, lab_note in comps:
        co = label_outcome(df, part) & in_u
        pos, neg = (df["y"] == 1).to_numpy() & in_u, (df["y"] == 0).to_numpy() & in_u
        tp, fp = int((co & pos).sum()), int((co & neg).sum())
        rows.append([name, lab_note, tp, fp, lcal.fmt_prop(tp, tp + fp), lcal.fmt_prop(tp, int(pos.sum()), ci=False),
                     f"{int((co & fa).sum())}/{int((fa & in_u).sum())}", f"{int((co & gp).sum())}/{int((gp & in_u).sum())}"])
    lines(lcal.md_table(["build", "etiquetas", "positivos co-agrupados", "DIFFERENT co-agrupados",
                         "precisión de la co-agrupación", "recobrado", f"falsos ACCEPT de {args.reference} aún juntos",
                         f"positivos GRAY de {args.reference} ya juntos"], rows))

    # candidates (persisted builds only)
    w("## 3. Candidatos a ganador (builds persistidos, `score_winners_v2`)")
    w()
    rows = []
    cand_prod = {}
    for b in [args.reference, *labs]:
        r = q("""SELECT count(*) FILTER (WHERE w.is_candidate),
                        count(*) FILTER (WHERE w.is_candidate AND w.n_suppliers = 1),
                        count(*) FILTER (WHERE w.is_candidate AND w.n_suppliers = 2),
                        count(*) FILTER (WHERE w.is_candidate AND w.verification_status = 'VERIFIED'),
                        count(*) FILTER (WHERE w.is_candidate AND w.verification_status = 'PENDING'),
                        count(*) FILTER (WHERE w.is_candidate AND w.verification_status = 'UNVERIFIED'),
                        count(*)
                 FROM winners_v2 w WHERE w.build_version = %s""", [b])[0]
        prods = {int(p) for (p,) in q("""SELECT m.product_id FROM winners_v2 w
                                          JOIN cluster_membership_v2 m ON m.cluster_id = w.cluster_id AND m.level = 'PRODUCT'
                                          WHERE w.build_version = %s AND w.is_candidate""", [b])}
        cand_prod[b] = prods & universe
        rows.append([f"`{b}`", r[6], r[0], r[1], r[2], r[3], r[4], r[5], len(cand_prod[b])])
    lines(lcal.md_table(["build", "clústeres puntuados", "candidatos", "… con 1 proveedor", "… con 2", "VERIFIED",
                         "PENDING", "UNVERIFIED", "productos del universo común en candidatos"], rows))
    for b in labs:
        a, c = cand_prod[args.reference], cand_prod.get(b, set())
        w(f"- `{b}` frente a `{args.reference}`: productos en candidatos en ambos {len(a & c):,}; solo en "
          f"`{args.reference}` {len(a - c):,}; solo en `{b}` {len(c - a):,}.")
    w()
    # top-100 overlap by product of rank-ordered candidates
    w("### 3.1 Top 100 por rank")
    w()
    tops = {}
    for b in [args.reference, *labs]:
        tops[b] = [(int(r), int(cid)) for r, cid in q(
            "SELECT rank, cluster_id FROM winners_v2 WHERE build_version = %s AND is_candidate AND rank <= 100 ORDER BY rank",
            [b])]
    def top_products(b):
        ids = [cid for _, cid in tops[b]]
        if not ids:
            return set()
        return {int(p) for (p,) in q("SELECT product_id FROM cluster_membership_v2 WHERE cluster_id = ANY(%s) AND level = 'PRODUCT'", [ids])}
    ref_top = top_products(args.reference)
    for b in labs:
        t = top_products(b)
        w(f"- `{b}`: {len(t):,} productos en su top 100; {len(t & ref_top):,} también en el top 100 de `{args.reference}` "
          f"({len(ref_top):,}).")
    w()

    text = "\n".join(OUT).rstrip() + "\n"
    if args.out:
        out = Path(args.out)
        out = out if out.is_absolute() else ROOT / out
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
        say(f"informe -> {out}")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
