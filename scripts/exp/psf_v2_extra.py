"""E2, análisis complementario sobre el OOF de ``psf_v2.py`` (agente-experimentos). Solo lectura.

* AUC dentro de los pares que las reglas de ``cv2.3`` aceptaron (``TITLE_EXACT`` + ``VISUAL_TITLE``: el problema de
  H-242) con bootstrap pareado de la diferencia ``psx1`` − ``ps2r``;
* los falsos ACCEPT de ``cv2.3`` que cada scorer deja por debajo del umbral que da el **mismo recobrado** de positivos
  (comparación sin depender de la escala de cada modelo) y cuántos DIFFERENT quedan por encima;
* AUC por lote (``b04`` = verificación del top; su carpeta de lote no está en esta rama: aparece como «(sin lote)»).

    py scripts/exp/psf_v2_extra.py --oof docs/evidencia/exp-fusion-psf2/e2-oof.csv \
        --out docs/evidencia/exp-fusion-psf2/e2-psf-v2-extra.md
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from saturation_engine.console import utf8_stdio  # noqa: E402

utf8_stdio()
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from saturation_engine.services import evidence_fusion as ef  # noqa: E402
from saturation_engine.services import label_calibration as lcal  # noqa: E402

COLS = {"ps2 (referencia)": "p_ps2_ref", "ps2r (CV)": "p_ps2r", "psx1 (CV)": "p_psx1"}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--oof", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--reps", type=int, default=2000)
    args = ap.parse_args()
    d = lcal.attach_decisions(pd.read_csv(args.oof), "cv2.3", prefix="d3_")
    y = d["y"].to_numpy()
    ra = d["d3_reason"].isin(["TITLE_EXACT", "VISUAL_TITLE"]).to_numpy()
    fa = ((d["d3_band"] == "ACCEPT") & (d["label"] == "DIFFERENT")).to_numpy()
    rng = np.random.default_rng(11)
    commit = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"], capture_output=True,
                            text=True).stdout.strip()
    L = ["# E2 · Análisis complementario de `psf-v2` (OOF)", "",
         f"- Generado: {datetime.now():%Y-%m-%d %H:%M} · commit `{commit}` · `py scripts/exp/psf_v2_extra.py --oof "
         f"{args.oof} --out {args.out}`", ""]
    L += ["## 1. Dentro de los pares aceptados por las reglas de `cv2.3` (`TITLE_EXACT` + `VISUAL_TITLE`)", ""]
    idx = np.flatnonzero(ra & (y >= 0))
    for name, c in COLS.items():
        L.append(f"- AUC {name}: {ef.auc(y[idx], d[c].to_numpy()[idx]):.3f}")
    for sub, reasons in (("TITLE_EXACT", ["TITLE_EXACT"]), ("VISUAL_TITLE", ["VISUAL_TITLE"])):
        m = d["d3_reason"].isin(reasons).to_numpy() & (y >= 0)
        L.append(f"- solo `{sub}` ({int(m.sum())} pares, {int((y[m] == 1).sum())} positivos): "
                 + ", ".join(f"{name} {ef.auc(y[m], d[c].to_numpy()[m]):.3f}" for name, c in COLS.items()))
    diffs = []
    for _ in range(args.reps):
        b = rng.choice(idx, len(idx), replace=True)
        diffs.append(ef.auc(y[b], d["p_psx1"].to_numpy()[b]) - ef.auc(y[b], d["p_ps2r"].to_numpy()[b]))
    d0 = ef.auc(y[idx], d["p_psx1"].to_numpy()[idx]) - ef.auc(y[idx], d["p_ps2r"].to_numpy()[idx])
    lo, hi = np.nanpercentile(diffs, [2.5, 97.5])
    L += [f"- {len(idx)} pares ({int((y[idx] == 1).sum())} positivos); ΔAUC `psx1` − `ps2r` = **{d0:+.3f}**, bootstrap "
          f"pareado 95 % [{lo:+.3f}, {hi:+.3f}] ({args.reps:,} réplicas).", "",
          f"## 2. Los {int(fa.sum())} falsos ACCEPT de `cv2.3` al mismo recobrado de positivos", "",
          "Umbral de cada scorer = el cuantil que deja por encima ese recobrado de los positivos etiquetados.", "",
          "| recobrado | " + " | ".join(f"{n}: falsos ACCEPT bajo el umbral · DIFFERENT por encima" for n in COLS) + " |",
          "|---:|" + "---|" * len(COLS)]
    pos = y == 1
    for R in (0.5, 0.6, 0.7):
        cells = []
        for c in COLS.values():
            p = d[c].to_numpy()
            t = np.nanquantile(p[pos], 1 - R)
            acc = p >= t
            cells.append(f"{int((~acc & fa).sum())}/{int(fa.sum())} · {int((acc & (y == 0)).sum())}")
        L.append(f"| {R:.0%} | " + " | ".join(cells) + " |")
    L += ["", "## 3. AUC por lote", "", "| lote | pares | positivos | " + " | ".join(COLS) + " |",
          "|---|---:|---:|" + "---:|" * len(COLS)]
    for b, g in d.groupby("batch"):
        yy = g["y"].to_numpy()
        L.append(f"| {b} | {int((yy >= 0).sum())} | {int((yy == 1).sum())} | "
                 + " | ".join(f"{ef.auc(yy, g[c].to_numpy()):.3f}" for c in COLS.values()) + " |")
    Path(args.out).write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
