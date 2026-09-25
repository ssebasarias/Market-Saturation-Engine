"""Evaluación de ``bands-v2`` + scorer sobre las 600 etiquetas CLAUDE y sobre la población de pares (agente-calibracion).

    py scripts/bands_v2_eval_report.py --build cv2.3 --oof-csv docs/evidencia/calibracion/scorer-cv-oof.csv \
        --out docs/evidencia/calibracion/bands-v2-etiquetas.md

Solo lee ``mse_dev``. Para cada combinación de reglas (``bands-v1``, ``bands-v2`` y ablaciones de v2) y scorer
(``ps1`` guardado con ``psb-v1``; ``ps2`` **fuera de fold** con ``psb-v1`` y ``psb-v2``):

* banda de las reglas sobre las señales (sin etiquetas, sin juez: ningún par etiquetado tiene veredicto del juez
  de confianza, informe de acuerdo §2) y, sobre lo que sigue GRAY entre proveedores, la del scorer (paso 5b);
* precisión de ACCEPT, recobrado de positivos, positivos rechazados, tamaño de GRAY;
* de los 20 falsos ACCEPT de ``cv2.3`` cuántos se corrigen, y de sus 54 positivos GRAY cuántos se aceptan;
* impacto en la población: cambio de motivo de todos los pares candidatos (contexto de catálogo de hoy) y
  decisiones del scorer con ``pair_scores`` ``ps2``.

El ``p_same`` de ``ps2`` de los pares etiquetados sale de la validación cruzada (``calib_scorer_cv.py``): ningún
par se puntúa con un modelo que vio su etiqueta. Las reglas de bands-v2 se diseñaron mirando los errores de
``cv2.3`` (sobre todo del lote b01, evidencia del 2026-09-25): la tabla por lote separa b01 de b02.
"""

from __future__ import annotations

import argparse
import os
import sys
from collections import Counter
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

from saturation_engine.services import label_calibration as lcal  # noqa: E402
from saturation_engine.services.clustering_v2 import bands as bd  # noqa: E402
from saturation_engine.services.clustering_v2 import data  # noqa: E402
from saturation_engine.services.clustering_v2.config import BANDS_V1, BANDS_V2, SCORER_V1, SCORER_V2  # noqa: E402

OUT: list[str] = []

RULES = {
    "bands-v1": BANDS_V1,
    "bands-v2": BANDS_V2,
    "v2 sin guarda de título genérico": dict(BANDS_V2, title_exact_max_core_freq=None),
    "v2 sin guarda de códigos": dict(BANDS_V2, model_code_guard=False),
    "v2 sin guarda de foto pendiente": dict(BANDS_V2, text_only_requires_missing_image=False),
    "v2 con VISUAL_TITLE": dict(BANDS_V2, visual_title_enabled=True),
    "v2 con TITLE_EXACT visual ≥ 0.70": dict(BANDS_V2, title_exact_visual_min=0.70,
                                             visual_jaccard_excludes_title_core_equal=False),
    "v2 + TITLE_EXACT sin visual solo sin foto": dict(BANDS_V2, title_exact_no_visual_requires_missing_image=True),
}
SCORERS = {
    "ps1 · psb-v1": ("p_ps1", SCORER_V1["accept"], SCORER_V1["reject"]),
    "ps2 · psb-v1": ("p_ps2-w1", SCORER_V1["accept"], SCORER_V1["reject"]),
    "ps2 · psb-v2": ("p_ps2-w1", SCORER_V2["accept"], SCORER_V2["reject"]),
    "ps1 · psb-v2": ("p_ps1", SCORER_V2["accept"], SCORER_V2["reject"]),
}


def w(line: str = "") -> None:
    OUT.append(line)


def lines(ls: list[str]) -> None:
    OUT.extend(ls)
    OUT.append("")


def row_metrics(df: pd.DataFrame, band: np.ndarray, fa_mask: np.ndarray, gp_mask: np.ndarray) -> list:
    o = lcal.outcome_row(df["label"], band)
    fixed = int(((band != bd.ACCEPT) & fa_mask).sum())
    merged = int(((band == bd.ACCEPT) & gp_mask).sum())
    return [o["accept"], o["accept_pos"], o["accept_neg"], lcal.fmt_prop(o["accept_pos"], o["accept_pos"] + o["accept_neg"]),
            lcal.fmt_prop(o["accept_pos"], o["pos"], ci=False), o["reject_pos"], o["gray"],
            f"{100 * o['gray_share']:.1f} %", f"{fixed}/{int(fa_mask.sum())}", f"{merged}/{int(gp_mask.sum())}"]


HDR = ["ACCEPT", "correctos", "falsos", "precisión ACCEPT", "recobrado de positivos", "positivos en REJECT", "GRAY",
       "% GRAY", "falsos ACCEPT de cv2.3 corregidos", "positivos GRAY de cv2.3 aceptados"]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--build", default="cv2.3")
    ap.add_argument("--oof-csv", default=str(ROOT / "docs" / "evidencia" / "calibracion" / "scorer-cv-oof.csv"))
    ap.add_argument("--batches-dir", default=str(ROOT / "docs" / "evidencia" / "etiquetas-claude" / "batches"))
    ap.add_argument("--pairs-build", default="rv2.1")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    cat = data.load_catalog()
    df = lcal.load_full_frame(args.build, ["ps1", "ps2"], batches_dir=Path(args.batches_dir), catalog=cat)
    oof = pd.read_csv(args.oof_csv)
    df = df.merge(oof[["pid_a", "pid_b"] + [c for c in oof.columns if c.startswith("p_") and c != "p_ps1"]],
                  on=["pid_a", "pid_b"], how="left")
    same = df["same_supplier"].fillna(False).to_numpy(dtype=bool)
    fa = ((df["d_band"] == bd.ACCEPT) & (df["label"] == "DIFFERENT")).to_numpy()
    gp = ((df["d_band"] == bd.GRAY) & (df["y"] == 1)).to_numpy()

    db = settings.DATABASES["default"]["NAME"]
    w("# `bands-v2` + scorer frente a las etiquetas CLAUDE")
    w()
    w(f"- Generado: {datetime.now():%Y-%m-%d %H:%M} · BD `{db}` · referencia `{args.build}` · catálogo de hoy "
      f"({len(cat):,} listados activos vendibles) para el contexto de bands-v2")
    w(f"- Comando: `py scripts/bands_v2_eval_report.py --build {args.build} --oof-csv {Path(args.oof_csv).relative_to(ROOT).as_posix()}"
      + (f" --out {Path(args.out).as_posix()}" if args.out else "") + "`")
    w(f"- {len(df)} pares ({int((df['y'] == 1).sum())} positivos, {int((df['y'] == 0).sum())} DIFFERENT, "
      f"{int((df['y'] < 0).sum())} UNSURE). `ps2` de los pares etiquetados = `p_ps2-w1` fuera de fold "
      f"(`{Path(args.oof_csv).name}`); `ps1` = `pair_scores` guardado. Sin etiquetas y sin juez (ningún par "
      "etiquetado tiene veredicto de confianza).")
    w(f"- Umbrales: `psb-v1` ACCEPT p ≥ {SCORER_V1['accept']}, REJECT p < {SCORER_V1['reject']}; `psb-v2` ACCEPT "
      f"p ≥ {SCORER_V2['accept']}, REJECT p < {SCORER_V2['reject']} (D-212).")
    w(f"- Referencia: `{args.build}` tiene {int(fa.sum())} falsos ACCEPT y {int(gp.sum())} positivos GRAY entre estos pares.")
    w()

    # 1) rules only ---------------------------------------------------------------------------------
    w("## 1. Solo reglas (banda de las señales)")
    w()
    rows = []
    rule_out = {}
    for name, cfg in RULES.items():
        b, r = lcal.rule_bands(df, cfg)
        rule_out[name] = (b, r)
        rows.append([f"`{name}`", *row_metrics(df, b, fa, gp)])
    lines(lcal.md_table(["reglas", *HDR], rows))

    # 2) rules + scorer -----------------------------------------------------------------------------
    w("## 2. Reglas + scorer (paso 5b del build sobre lo que sigue GRAY entre proveedores)")
    w()
    rows = []
    finals = {}
    for rname in ("bands-v1", "bands-v2", "v2 con VISUAL_TITLE"):
        b, r = rule_out[rname]
        for sname, (col, acc, rej) in SCORERS.items():
            fb, fr, src = lcal.final_bands(b, r, same, df[col].to_numpy(dtype=np.float64), acc, rej)
            finals[(rname, sname)] = (fb, fr, src)
            rows.append([f"`{rname}` + `{sname}`", *row_metrics(df, fb, fa, gp)])
    lines(lcal.md_table(["combinación", *HDR], rows))
    base_key, prop_key = ("bands-v1", "ps1 · psb-v1"), ("bands-v2", "ps2 · psb-v2")

    w("### 2.1 Por cola de origen (base `bands-v1` + `ps1 · psb-v1` → propuesta `bands-v2` + `ps2 · psb-v2`)")
    w()
    rows = []
    for origin, g in df.groupby("origin"):
        idx = g.index.to_numpy()
        ob = lcal.outcome_row(g["label"], finals[base_key][0][idx])
        op = lcal.outcome_row(g["label"], finals[prop_key][0][idx])
        rows.append([f"`{origin}`", len(g), ob["pos"],
                     f"{ob['accept_pos']}/{ob['accept_neg']} → {op['accept_pos']}/{op['accept_neg']}",
                     f"{ob['reject_pos']} → {op['reject_pos']}", f"{ob['gray']} → {op['gray']}"])
    lines(lcal.md_table(["cola", "pares", "positivos", "ACCEPT correctos/falsos", "positivos en REJECT", "GRAY"], rows))

    w("### 2.2 Por lote (las guardas se diseñaron sobre todo con los errores del lote b01)")
    w()
    rows = []
    for batch, g in df.groupby("batch"):
        idx = g.index.to_numpy()
        for key in (base_key, prop_key):
            o = lcal.outcome_row(g["label"], finals[key][0][idx])
            rows.append([batch, f"`{key[0]}` + `{key[1]}`", o["accept_pos"], o["accept_neg"],
                         lcal.fmt_prop(o["accept_pos"], o["accept_pos"] + o["accept_neg"]),
                         lcal.fmt_prop(o["accept_pos"], o["pos"], ci=False), o["reject_pos"], o["gray"]])
    lines(lcal.md_table(["lote", "combinación", "ACCEPT correctos", "falsos", "precisión", "recobrado",
                         "positivos en REJECT", "GRAY"], rows))

    # 3) guards on the labelled pairs ---------------------------------------------------------------
    w("## 3. Qué pares toca cada guarda (etiquetas de los pares que `bands-v1` aceptaba y `bands-v2` no)")
    w()
    b1, r1 = rule_out["bands-v1"]
    b2, r2 = rule_out["bands-v2"]
    rows = []
    for reason in sorted(set(r2[(b1 == bd.ACCEPT) & (b2 != bd.ACCEPT)])):
        m = (b1 == bd.ACCEPT) & (r2 == reason)
        c = Counter(df.loc[m, "label"])
        rows.append([f"`{reason}`", int(m.sum()), c.get("SAME", 0), c.get("VARIANT", 0), c.get("DIFFERENT", 0),
                     c.get("UNSURE", 0), ", ".join(sorted({str(x) for x in r1[m]}))])
    lines(lcal.md_table(["motivo en bands-v2", "pares", "SAME", "VARIANT", "DIFFERENT", "UNSURE",
                         "regla de bands-v1"], rows))
    m = (b1 != bd.ACCEPT) & (b2 == bd.ACCEPT)
    w(f"Pares que `bands-v2` acepta y `bands-v1` no: {int(m.sum())}.")
    w()

    # 4) the 20 false ACCEPTs and the 54 GRAY positives ------------------------------------------------
    w(f"## 4. Los falsos ACCEPT y los positivos GRAY de `{args.build}`, uno por uno (propuesta `bands-v2` + `ps2 · psb-v2`)")
    w()
    fb, fr, _ = finals[prop_key]
    col = SCORERS[prop_key[1]][0]
    rows = []
    for i in np.flatnonzero(fa):
        r = df.iloc[i]
        rows.append([f"{r.pid_a}-{r.pid_b}", r.d_reason, f"{fb[i]} / {fr[i]}", r[col],
                     f"{(r.title_a or '')[:34]} ‖ {(r.title_b or '')[:34]}"])
    w(f"**Falsos ACCEPT de {args.build}** ({int(fa.sum())}): corregidos {int((fb[fa] != bd.ACCEPT).sum())}.")
    w()
    lines(lcal.md_table(["par", f"motivo en {args.build}", "banda / motivo propuesta", "p ps2 (fuera de fold)",
                         "títulos"], rows))
    rows = []
    for i in np.flatnonzero(gp):
        r = df.iloc[i]
        rows.append([f"{r.pid_a}-{r.pid_b}", r.label, r.origin.split(":")[-1], f"{fb[i]} / {fr[i]}", r[col], r.p_ps1,
                     f"{(r.title_a or '')[:34]} ‖ {(r.title_b or '')[:34]}"])
    w(f"**Positivos GRAY de {args.build}** ({int(gp.sum())}): aceptados {int((fb[gp] == bd.ACCEPT).sum())}, "
      f"rechazados {int((fb[gp] == bd.REJECT).sum())}, siguen GRAY {int((fb[gp] == bd.GRAY).sum())}.")
    w()
    lines(lcal.md_table(["par", "etiqueta", "cola", "banda / motivo propuesta", "p ps2 (fuera de fold)", "p ps1",
                         "títulos"], sorted(rows, key=lambda x: -(x[4] if isinstance(x[4], float) else 0))))

    # 5) population -----------------------------------------------------------------------------------
    w("## 5. Impacto en la población de pares candidatos (catálogo de hoy)")
    w()
    pt, info = data.load_pair_table(cat, build_version=args.pairs_build)
    na, nb = cat.node_of(pt.pid_a), cat.node_of(pt.pid_b)
    with np.errstate(invalid="ignore"):
        pt.price_lo = np.fmin(cat.price[np.clip(na, 0, None)], cat.price[np.clip(nb, 0, None)])
    bd.attach_catalog_context(pt, cat)
    d1 = bd.classify_pairs(pt, BANDS_V1)
    d2 = bd.classify_pairs(pt, BANDS_V2)
    cross = ~pt.same_supplier
    w(f"`candidate_pairs` {args.pairs_build} dentro del catálogo de hoy: {len(pt):,} pares ({int(cross.sum()):,} entre "
      "proveedores).")
    w()
    ch = Counter(zip(d1.reason[cross].tolist(), d2.reason[cross].tolist()))
    rows = [[f"`{a}`", f"`{b}`", n] for (a, b), n in sorted(ch.items(), key=lambda kv: -kv[1]) if a != b]
    w("Cambios de motivo (entre proveedores; solo los que cambian):")
    w()
    lines(lcal.md_table(["bands-v1", "bands-v2", "pares"], rows))
    for name, dd in (("bands-v1", d1), ("bands-v2", d2)):
        c = Counter(dd.band[cross].tolist())
        w(f"- `{name}`: ACCEPT {c.get('ACCEPT', 0):,} · REJECT {c.get('REJECT', 0):,} · GRAY {c.get('GRAY', 0):,}")
    w()
    # scorer on the population (stored pair_scores)
    rows = []
    for sname, ver, acc, rej in (("ps1 · psb-v1", "ps1", SCORER_V1["accept"], SCORER_V1["reject"]),
                                 ("ps2 · psb-v1", "ps2", SCORER_V1["accept"], SCORER_V1["reject"]),
                                 ("ps2 · psb-v2", "ps2", SCORER_V2["accept"], SCORER_V2["reject"])):
        p, _ = data.load_pair_scores(pt, ver, "psf-v1", pairs_build=args.pairs_build)
        for rname, dd in (("bands-v1", d1), ("bands-v2", d2)):
            fbp, frp, srcp = lcal.final_bands(dd.band, dd.reason, pt.same_supplier, p, acc, rej)
            c = Counter(fbp[cross].tolist())
            sa = int(((frp == bd.R_SCORER_ACCEPT) & cross).sum())
            sr = int(((frp == bd.R_SCORER_REJECT) & cross).sum())
            rows.append([f"`{rname}` + `{sname}`", c.get("ACCEPT", 0), sa, c.get("REJECT", 0), sr, c.get("GRAY", 0)])
    w("Reglas + scorer sobre todos los pares entre proveedores (sin juez ni etiquetas; `pair_scores` guardado):")
    w()
    lines(lcal.md_table(["combinación", "ACCEPT", "… de ellos SCORER_ACCEPT", "REJECT", "… SCORER_REJECT", "GRAY"],
                        rows))

    text = "\n".join(OUT).rstrip() + "\n"
    if args.out:
        out = Path(args.out)
        out = out if out.is_absolute() else ROOT / out
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
        print(f"informe -> {out}")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
