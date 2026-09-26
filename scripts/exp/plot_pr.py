"""Curvas precisión–recobrado de E1 (fuera de fold) con los puntos de las líneas base. Solo lee los CSV/JSON de E1.

    py scripts/exp/plot_pr.py --curves docs/evidencia/exp-fusion-psf2/e1-curvas-pr.csv \
        --json docs/evidencia/exp-fusion-psf2/e1-fusion.json --out docs/evidencia/exp-fusion-psf2/e1-curvas-pr.png
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

SURFACE, INK, INK2, GRID = "#fcfcfb", "#0b0b0b", "#52514e", "#e4e3df"
SERIES = ["#2a78d6", "#eb6834", "#1baf7a"]  # categorical slots 1-3 (reference palette), fixed order
CURVES = ["ps2 solo (p_same)", "LR: regla + ps2", "híbrido: reglas precisas + LR"]
# marker, label, label position in data coordinates (empty regions of the panels), arrow to the point
BASES = {"bands-v2vt + ps2 (vigente)": ("o", "bands-v2vt + ps2", (0.55, 0.905)),
         "bands-v2 + ps2 (propuesta D-210)": ("s", "bands-v2 + ps2", (0.05, 0.86))}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--curves", required=True)
    ap.add_argument("--json", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    cv = pd.read_csv(args.curves)
    js = json.loads(Path(args.json).read_text(encoding="utf-8"))
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.6), sharey=True, facecolor=SURFACE)
    for ax, sub in zip(axes, ["winners + intra", "todas (900)"]):
        ax.set_facecolor(SURFACE)
        for i, name in enumerate(CURVES):
            c = cv[(cv["combinador"] == name) & (cv["subconjunto"] == sub)].sort_values("recall")
            if len(c):
                ax.plot(c["recall"], c["precision"], color=SERIES[i], lw=2, label=name, drawstyle="steps-post")
        for bname, (marker, short, off) in BASES.items():
            o = js.get("baselines", {}).get(bname, {}).get(sub)
            if o and o.get("prec_ok") == o.get("prec_ok"):
                ax.plot([o["recall"]], [o["prec_ok"]], marker=marker, ms=9, color=INK, mfc=SURFACE, mew=2,
                        linestyle="none")
                ax.annotate(short, (o["recall"], o["prec_ok"]), xytext=off, textcoords="data", color=INK2, fontsize=9,
                            arrowprops=dict(arrowstyle="-", color=INK2, lw=0.8, shrinkB=6))
        ax.axhline(0.95, color=INK2, lw=1, ls="--")
        ax.text(0.99, 0.952, "precisión 95 %", ha="right", va="bottom", color=INK2, fontsize=8,
                transform=ax.get_yaxis_transform())
        if sub == "winners + intra":
            ax.axvline(0.35, color=INK2, lw=1, ls=":")
            ax.text(0.345, 0.66, "recobrado 35 %", color=INK2, fontsize=8, rotation=90, va="bottom", ha="right")
        ax.set_title(f"cola {sub}", color=INK, fontsize=11, loc="left")
        ax.set_xlabel("recobrado (positivos aceptados / positivos)", color=INK2)
        ax.set_xlim(0, 1)
        ax.set_ylim(0.5, 1.01)
        ax.grid(True, color=GRID, lw=0.8)
        for s in ax.spines.values():
            s.set_color(GRID)
        ax.tick_params(colors=INK2)
    axes[0].set_ylabel("precisión (fuera de fold)", color=INK2)
    axes[0].legend(loc="lower left", frameon=False, fontsize=8, labelcolor=INK)
    fig.suptitle("E1 · Fusión de evidencia frente a bandas + ps2 (900 etiquetas CLAUDE, CV agrupada de 5 folds)",
                 color=INK, fontsize=11, x=0.01, ha="left")
    fig.tight_layout()
    fig.savefig(args.out, dpi=130, facecolor=SURFACE)
    print(f"-> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
