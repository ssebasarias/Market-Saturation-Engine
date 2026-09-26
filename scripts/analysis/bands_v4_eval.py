"""Diagnóstico y evaluación de ``bands-v4`` frente a las etiquetas CLAUDE (agente-bandas-2).

    py scripts/analysis/bands_v4_frame.py --build cv2.7            # 1) tabla de señales de los pares etiquetados
    py scripts/analysis/bands_v4_eval.py --out docs/evidencia/bands-v4/informe-bands-v4.md

No toca la BD: lee ``docs/evidencia/bands-v4/etiquetas-senales.csv``. Secciones:

1. ``VISUAL_TITLE``: etiquetas por cola, señales (media y AUC), el scorer ``ps2`` solo con ``psb-v2`` sobre esos pares,
   y la búsqueda de una sub-regla con validación cruzada (2 mitades estratificadas repetidas; la regla se elige en una
   mitad —máximo soporte con precisión ≥ 0.90 en ella— y se mide en la otra).
2. ``PRICE_GAP`` con la misma foto (estrato ``rule:price_gap`` de ``b06``): alternativas de rechazo y cobertura.
3. ``bands-v3`` frente a ``bands-v4`` en todas las etiquetas: reglas (sin etiquetas ni juez) y después ``ps2 · psb-v2``
   sobre lo que sigue GRAY, con ``p_same`` fuera de fold para b01–b02 (``p_eval``).

UNSURE nunca cuenta. Intervalos de Wilson al 95 %.
"""

from __future__ import annotations

import argparse
import itertools
import math
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from saturation_engine.services import label_calibration as lcal  # noqa: E402
from saturation_engine.services.clustering_v2 import bands as bd  # noqa: E402
from saturation_engine.services.clustering_v2.config import BANDS_V3, BANDS_V4, SCORER_V2  # noqa: E402

FRAME = ROOT / "docs" / "evidencia" / "bands-v4" / "etiquetas-senales.csv"
OUT: list[str] = []
LABEL_ORDER = ("SAME", "VARIANT", "DIFFERENT", "UNSURE")


def w(s: str = "") -> None:
    OUT.append(s)


def table(header, rows) -> None:
    OUT.extend(lcal.md_table(header, rows))
    OUT.append("")


def prop(k: int, n: int) -> str:
    return lcal.fmt_prop(int(k), int(n))


def counts(g: pd.DataFrame) -> list[int]:
    return [int((g["label"] == lab).sum()) for lab in LABEL_ORDER]


def auc(y, s) -> float:
    return lcal.auc(np.asarray(y), np.asarray(s, dtype=np.float64))


def load() -> pd.DataFrame:
    df = pd.read_csv(FRAME, low_memory=False)
    df["y"] = df["label"].map({"SAME": 1, "VARIANT": 1, "DIFFERENT": 0}).fillna(-1).astype(int)
    for c in ("mutual_visual", "mutual_title", "title_core_equal", "same_supplier", "in_candidates", "model_conflict",
              "pack_signal"):
        if c in df:
            df[c] = df[c].map(lambda v: str(v).strip().lower() in ("true", "1", "1.0"))
    df.loc[df["origin"] == "rule:visual_high", "batch"] = "b07"
    return df


# =============================================================================
# 1. VISUAL_TITLE
# =============================================================================
#: umbrales de la búsqueda de sub-reglas (fijados antes de mirar los resultados de la validación cruzada)
GRID = {
    "visual_cos": [0.0, 0.83, 0.86, 0.88, 0.90, 0.92, 0.94],
    "title_cos_bge": [0.0, 0.80, 0.85, 0.88, 0.90, 0.92],
    "mutual_visual": [False, True],
    "cat_overlap": [0.0, 0.34, 0.5],
    "price_ratio": [0.0, 0.5],
    "token_jaccard": [0.0, 0.5],
}


def rule_masks(d: pd.DataFrame) -> tuple[list[tuple], np.ndarray]:
    """Todas las sub-reglas del GRID (conjunción de umbrales) como matriz booleana reglas × pares."""
    keys = list(GRID)
    combos = list(itertools.product(*[GRID[k] for k in keys]))
    cols = {k: pd.to_numeric(d[k], errors="coerce").fillna(-1).to_numpy() if k != "mutual_visual"
            else d[k].to_numpy(dtype=bool) for k in keys}
    m = np.ones((len(combos), len(d)), dtype=bool)
    for i, c in enumerate(combos):
        for k, t in zip(keys, c):
            if k == "mutual_visual":
                if t:
                    m[i] &= cols[k]
            elif t > 0:
                m[i] &= cols[k] >= t
    return combos, m


def rule_name(c: tuple) -> str:
    parts = []
    for k, t in zip(GRID, c):
        if k == "mutual_visual":
            if t:
                parts.append("mutuo visual")
        elif t > 0:
            parts.append(f"{k} ≥ {t}")
    return " y ".join(parts) or "(toda la regla)"


def pick(m: np.ndarray, y: np.ndarray, idx: np.ndarray, min_support: int, min_prec: float) -> int | None:
    sub = m[:, idx]
    n = sub.sum(axis=1)
    k = (sub & (y[idx] == 1)).sum(axis=1)
    with np.errstate(invalid="ignore", divide="ignore"):
        p = np.where(n > 0, k / np.maximum(n, 1), 0.0)
    ok = (n >= min_support) & (p >= min_prec)
    if not ok.any():
        return None
    cand = np.flatnonzero(ok)
    best = cand[np.lexsort((-p[cand], -n[cand]))[0]]
    return int(best)


def cv_search(d: pd.DataFrame, reps: int, min_support: int, min_prec: float, seed: int = 20260926) -> dict:
    combos, m = rule_masks(d)
    y = d["y"].to_numpy()
    rng = np.random.default_rng(seed)
    pos, neg = np.flatnonzero(y == 1), np.flatnonzero(y == 0)
    tp = fp = tested = none = 0
    chosen: Counter = Counter()
    for _ in range(reps):
        a = np.concatenate([rng.permutation(pos)[: len(pos) // 2], rng.permutation(neg)[: len(neg) // 2]])
        b = np.setdiff1d(np.arange(len(y)), a)
        for tr, te in ((a, b), (b, a)):
            r = pick(m, y, tr, min_support, min_prec)
            if r is None:
                none += 1
                continue
            chosen[r] += 1
            hit = m[r, te]
            tp += int((hit & (y[te] == 1)).sum())
            fp += int((hit & (y[te] == 0)).sum())
            tested += len(te)
    return {"tp": tp, "fp": fp, "tested": tested, "none": none, "folds": 2 * reps,
            "chosen": [(rule_name(combos[r]), n) for r, n in chosen.most_common(8)], "combos": combos, "m": m}


def section_visual_title(df: pd.DataFrame, reps: int) -> dict:
    vt = df[df["rule_reason_v3"] == "VISUAL_TITLE"].copy()
    d = vt[vt["y"] >= 0].reset_index(drop=True)
    b06 = vt[vt["origin"] == "rule:visual_title"]
    w("## 1. `VISUAL_TITLE`")
    w()
    w("Pares cuya regla, recalculada con `bands-v3` sobre las señales de `candidate_pairs` (sin etiquetas), es "
      f"`VISUAL_TITLE` (visual ≥ 0.783, MiniLM ≥ 0.867, sin conflicto de códigos): **{len(vt)}** "
      f"(los 122 de `bands-v1` del informe de precisión + {len(vt) - int((vt['rule_reason_v1'] == 'VISUAL_TITLE').sum())} "
      "de `title_core` igual que `bands-v3` ya no acepta como `TITLE_EXACT`). Solo el estrato `rule:visual_title` de "
      "`b06` es una muestra al azar de la población de la regla en `cv2.7` (236,237 pares).")
    w()
    rows = []
    for name, g in [("todas", vt), ("`rule:visual_title` (b06, muestra al azar)", b06),
                    ("resto (colas sesgadas)", vt[vt["origin"] != "rule:visual_title"]),
                    ("definición `bands-v1` (122)", vt[vt["rule_reason_v1"] == "VISUAL_TITLE"])]:
        s, v, dd, u = counts(g)
        rows.append([name, len(g), s, v, dd, u, prop(s + v, s + v + dd)])
    table(["pares", "n", "SAME", "VARIANT", "DIFFERENT", "UNSURE", "precisión del ACCEPT"], rows)

    # signals
    w("### 1.1 Qué separa los positivos de los DIFFERENT (media y AUC de cada señal)")
    w()
    feats = [("p_eval", "p_same `ps2` (fuera de fold en b01–b02)", 1), ("visual_cos", "visual (SigLIP, centroide)", 1),
             ("visual_max_img", "visual máx. por imagen", 1), ("title_cos_bge", "título bge-m3", 1),
             ("title_cos_minilm", "título MiniLM", 1), ("token_jaccard", "Jaccard de tokens", 1),
             ("cat_overlap", "solape de categorías del marketplace", 1), ("price_ratio", "razón de precios", 1),
             ("phash_min_hamming", "pHash (Hamming, menor = más parecido)", -1),
             ("mutual_visual", "vecinos visuales mutuos", 1), ("mutual_title", "vecinos de título mutuos", 1),
             ("rank_visual", "rango visual (menor = mejor)", -1), ("rank_title", "rango de título", -1),
             ("n_lanes", "carriles que lo propusieron", 1), ("title_core_freq", "frecuencia del title_core", -1)]
    rows = []
    for col, name, sign in feats:
        x = pd.to_numeric(d[col], errors="coerce").astype(float)
        fill = x.min() - 1 if sign > 0 else x.max() + 1
        a = auc(d["y"], sign * x.fillna(fill))
        rows.append([name, f"{x[d['y'] == 1].mean():.3f}", f"{x[d['y'] == 0].mean():.3f}", f"{a:.3f}",
                     int(x.isna().sum())])
    table(["señal", "media SAME/VARIANT", "media DIFFERENT", "AUC", "sin dato"], rows)

    # scorer alone
    w("### 1.2 ¿Qué haría `ps2` solo con estos pares? (`psb-v2`: ACCEPT p ≥ 0.50, REJECT p < 0.005, resto GRAY)")
    w()
    rows = []
    for name, g in [("todas (decididas)", d), ("b06 `rule:visual_title` (decididas)", d[d["origin"] == "rule:visual_title"])]:
        p = g["p_eval"].to_numpy(dtype=float)
        for acc, rej in ((SCORER_V2["accept"], SCORER_V2["reject"]), (0.30, 0.005), (0.20, 0.005), (0.50, 0.05)):
            A, R = p >= acc, p < rej
            G = ~A & ~R
            ya = g["y"].to_numpy()
            rows.append([name, f"{acc} / {rej}", int(A.sum()), prop((ya[A] == 1).sum(), A.sum()), int(R.sum()),
                         int((ya[R] == 1).sum()), int(G.sum()), int((ya[G] == 1).sum()), int((ya[G] == 0).sum()),
                         f"{(ya[A] == 1).sum()}/{(ya == 1).sum()}"])
    table(["pares", "ACCEPT / REJECT", "ACCEPT", "precisión ACCEPT", "REJECT", "positivos en REJECT", "GRAY",
           "positivos GRAY", "DIFFERENT GRAY", "recobrado"], rows)

    # CV sub-rule search
    min_support, min_prec = 8, 0.90
    cv = cv_search(d, reps, min_support, min_prec)
    w(f"### 1.3 Búsqueda de una sub-regla con precisión ≥ 90 % (validación cruzada, {reps} × 2 mitades)")
    w()
    w(f"Espacio: conjunciones de umbrales sobre {', '.join(f'`{k}` {v}' for k, v in GRID.items())} "
      f"({len(cv['combos']):,} reglas). En cada mitad de entrenamiento se elige la regla de mayor soporte con precisión "
      f"≥ {min_prec:.2f} y soporte ≥ {min_support}; se mide en la otra mitad. Mitades estratificadas por etiqueta.")
    w()
    n_sel = cv["tp"] + cv["fp"]
    w(f"- Particiones con alguna regla elegible: {cv['folds'] - cv['none']} de {cv['folds']}.")
    w(f"- **Precisión en la mitad de prueba (sumando todas las particiones): {prop(cv['tp'], n_sel)}**; cobertura media "
      f"de la regla elegida: {n_sel / max(cv['tested'], 1):.1%} de los pares de prueba "
      f"(recobrado de positivos {cv['tp'] / max(1, (d['y'] == 1).sum() * (cv['folds'] - cv['none']) / 2):.1%}).")
    w("- Reglas elegidas con más frecuencia:")
    w()
    table(["regla", "veces"], [[a, b] for a, b in cv["chosen"]])

    # in-sample best (transparency) with the share of the b06 stratum they would cover
    combos, m = cv["combos"], cv["m"]
    y = d["y"].to_numpy()
    is_b06 = (d["origin"] == "rule:visual_title").to_numpy()
    rows = []
    for i, c in enumerate(combos):
        n = int(m[i].sum())
        if n < 10:
            continue
        k = int((m[i] & (y == 1)).sum())
        lo, _ = lcal.wilson(k, n)
        rows.append((lo, k / n, n, i, k))
    rows.sort(reverse=True)
    seen, top = set(), []
    for lo, pr, n, i, k in rows:
        key = (n, k)
        if key in seen:
            continue
        seen.add(key)
        cover = m[i][is_b06].sum() / max(is_b06.sum(), 1)
        top.append([rule_name(combos[i]), n, prop(k, n), f"{cover:.0%}"])
        if len(top) >= 10:
            break
    w("Las 10 mejores sub-reglas **dentro de la muestra** (optimistas: elegidas mirando todas las etiquetas), por el "
      "límite inferior de Wilson; última columna = fracción del estrato al azar de b06 que cubrirían (≈ fracción de los "
      "236,237 pares de la población):")
    w()
    table(["sub-regla", "pares", "precisión (en la muestra)", "cubre del estrato b06"], top)
    return {"n": len(vt), "decided": len(d), "pos": int((d["y"] == 1).sum()), "cv": {k: cv[k] for k in ("tp", "fp")}}


# =============================================================================
# 2. PRICE_GAP con la misma foto
# =============================================================================
def section_price_gap(df: pd.DataFrame) -> None:
    pg = df[df["origin"] == "rule:price_gap"].copy()
    d = pg[pg["y"] >= 0].copy()
    d["combo"] = [bd.combo_signal(a) or bd.combo_signal(b) for a, b in zip(d["title_a"], d["title_b"])]
    d["combo_sin_mas"] = [bd.combo_signal(a, plus=False) or bd.combo_signal(b, plus=False)
                          for a, b in zip(d["title_a"], d["title_b"])]
    d["replica"] = [bd.replica_signal(a) or bd.replica_signal(b) for a, b in zip(d["title_a"], d["title_b"])]
    d["marker"] = pd.to_numeric(d["placeholder_photo"], errors="coerce").fillna(0).astype(int) == 1
    d["inv"] = 1.0 / pd.to_numeric(d["price_ratio"], errors="coerce")
    s, v, dd, u = counts(pg)
    w("## 2. `PRICE_GAP` con la misma foto (estrato `rule:price_gap` de `b06`)")
    w()
    w(f"100 pares al azar de los 5,084 de `cv2.7` con cociente de precios < 0.25, `title_core` distinto y la misma foto "
      f"(visual ≥ 0.93 o pHash ≤ 2) que `bands-v3` rechaza: SAME {s}, VARIANT {v}, DIFFERENT {dd}, UNSURE {u}. "
      f"Con foto marcador (detección vigente, algún lado): {int(pg['placeholder_photo'].fillna(0).eq(1).sum())} pares "
      f"(16 de los {u} UNSURE). Precisión del REJECT de `bands-v3` = {prop(dd, dd + s + v)}.")
    w()
    w("Señales de la alternativa (a) (`bands.combo_signal`, `bands.replica_signal`): combo/kit/promo/pack/set/docena, "
      "«xN» con N de 2 a 19 y el signo «+» (un título que suma productos); original/«1.1»/réplica/AAA.")
    w()
    tot_d = int((d["y"] == 0).sum())
    rows = []

    def alt(name, R, scorer_accepts=False):
        R = np.asarray(R, dtype=bool)
        yy = d["y"].to_numpy()
        k, n = int((yy[R] == 0).sum()), int(R.sum())
        G = ~R
        p = d["p_eval"].to_numpy(dtype=float)
        s_acc = G & (p >= SCORER_V2["accept"]) if scorer_accepts else np.zeros(len(d), dtype=bool)
        s_rej = G & (p < SCORER_V2["reject"])
        rows.append([name, n, prop(k, n), f"{k}/{tot_d}", n - k, int(G.sum()), int((yy[G] == 1).sum()),
                     f"{int(s_acc.sum())} ({int((yy[s_acc] == 1).sum())} pos.)" if scorer_accepts else "bloqueado",
                     f"{int(s_rej.sum())} ({int((yy[s_rej] == 1).sum())} pos.)"])

    alt("`bands-v3`: todo REJECT", np.ones(len(d), dtype=bool))
    alt("marcador → REJECT; resto GRAY", d["marker"])
    alt("(a) marcador, combo o réplica → REJECT", d["marker"] | d["combo"] | d["replica"])
    alt("(a) sin «+» como señal de combo", d["marker"] | d["combo_sin_mas"] | d["replica"])
    for thr in (10, 15, 20):
        alt(f"(a) + cociente inverso ≥ {thr}", d["marker"] | d["combo"] | d["replica"] | (d["inv"] >= thr))
    for thr in (8, 15, 20):
        alt(f"solo cociente inverso ≥ {thr} (y marcador)", d["marker"] | (d["inv"] >= thr))
    alt("(b) ninguno REJECT; el scorer decide (puede aceptar)", np.zeros(len(d), dtype=bool), scorer_accepts=True)
    alt("(b) ninguno REJECT; el scorer solo rechaza", np.zeros(len(d), dtype=bool))
    table(["alternativa", "REJECT", "precisión REJECT", "DIFFERENT cubiertos", "positivos rechazados", "GRAY",
           "positivos GRAY", "scorer ACCEPT (p ≥ 0.5)", "scorer REJECT (p < 0.005)"], rows)
    w("Pares con señal de combo o réplica (los que la alternativa (a) sigue rechazando):")
    w()
    ex = d[d["combo"] | d["replica"]]
    table(["etiqueta", "título A", "título B", "combo", "réplica", "1/cociente"],
          [[r.label, str(r.title_a)[:40], str(r.title_b)[:40], "sí" if r.combo else "", "sí" if r.replica else "",
            f"{r.inv:.1f}"] for r in ex.itertuples()])


# =============================================================================
# 3. bands-v3 vs bands-v4 on every label
# =============================================================================
def final_for(df: pd.DataFrame, cfg: dict) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    band = np.full(len(df), None, dtype=object)
    reason = np.full(len(df), None, dtype=object)
    na = np.zeros(len(df), dtype=bool)
    ok = df["in_candidates"].to_numpy(dtype=bool)
    sub = df[ok].copy()
    if "marker_freq" in df and cfg.get("placeholder_frequency"):
        sub["placeholder_photo"] = np.maximum(pd.to_numeric(sub["placeholder_photo"], errors="coerce").fillna(0),
                                              sub["marker_freq"].astype(int)).astype(int)
    b, r, n = lcal.rule_decisions(sub, cfg)
    band[ok], reason[ok], na[ok] = b, r, n
    fb, fr, fs = lcal.final_bands(band, reason, df["same_supplier"].to_numpy(dtype=bool),
                                  df["p_eval"].to_numpy(dtype=float), SCORER_V2["accept"], SCORER_V2["reject"],
                                  no_accept=na)
    return band, reason, (fb, fr, fs)


def section_compare(df: pd.DataFrame) -> None:
    d = df[df["in_candidates"]].copy()
    d = d[~d["same_supplier"]]
    res = {}
    for name, cfg in (("bands-v3", BANDS_V3), ("bands-v4", BANDS_V4)):
        rb, rr, (fb, fr, fs) = final_for(d, cfg)
        res[name] = (rb, rr, fb, fr)
    w("## 3. `bands-v3` frente a `bands-v4` en todas las etiquetas (reglas y después `ps2 · psb-v2`)")
    w()
    w(f"Pares etiquetados en `candidate_pairs` entre proveedores: {len(d):,} (b01–b07). Reglas sobre las señales, sin "
      "etiquetas ni juez; sobre lo que sigue GRAY, el scorer con `p_same` fuera de fold para b01–b02. Las colas "
      "`rule:*` son muestras al azar de cada regla en `cv2.7`; las demás están sesgadas hacia pares difíciles.")
    w()
    rows = []
    for name, (rb, rr, fb, fr) in res.items():
        o = lcal.outcome_row(d["label"], fb)
        rows.append([name, o["accept"], o["accept_pos"], o["accept_neg"], prop(o["accept_pos"], o["accept_pos"] + o["accept_neg"]),
                     f"{o['recall']:.1%}", o["reject"], o["reject_pos"], prop(o["reject_neg"], o["reject_neg"] + o["reject_pos"]),
                     o["gray"], o["gray_pos"]])
    table(["bandas", "ACCEPT", "correctos", "falsos", "precisión ACCEPT", "recobrado", "REJECT", "positivos en REJECT",
           "precisión REJECT", "GRAY", "positivos GRAY"], rows)
    w("Por motivo final (reglas + scorer):")
    w()
    rows = []
    for name, (rb, rr, fb, fr) in res.items():
        for reason in sorted(set(fr[fb != None].tolist()) - {None}):  # noqa: E711
            m = fr == reason
            g = d[m]
            s, v, dd, u = counts(g)
            band = Counter(fb[m].tolist()).most_common(1)[0][0]
            if band == bd.ACCEPT:
                met = prop(s + v, s + v + dd)
            elif band == bd.REJECT:
                met = prop(dd, s + v + dd)
            else:
                met = f"{s + v} positivos"
            rows.append([name, reason, band, len(g), s, v, dd, u, met])
    table(["bandas", "motivo", "banda", "pares", "SAME", "VARIANT", "DIFFERENT", "UNSURE", "precisión"], rows)
    w("Estratos al azar (`rule:*`, b06–b07): banda final de cada estrato con las dos versiones:")
    w()
    rows = []
    for origin in sorted(o for o in set(d["origin"]) if str(o).startswith("rule:")):
        m = (d["origin"] == origin).to_numpy()
        for name, (rb, rr, fb, fr) in res.items():
            o = lcal.outcome_row(d["label"][m], fb[m])
            rows.append([origin, name, o["accept"], prop(o["accept_pos"], o["accept_pos"] + o["accept_neg"]),
                         o["reject"], prop(o["reject_neg"], o["reject_neg"] + o["reject_pos"]), o["gray"],
                         o["gray_pos"], o["gray_neg"]])
    table(["estrato", "bandas", "ACCEPT", "precisión ACCEPT", "REJECT", "precisión REJECT", "GRAY", "positivos GRAY",
           "DIFFERENT GRAY"], rows)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default=str(ROOT / "docs" / "evidencia" / "bands-v4" / "informe-bands-v4.md"))
    ap.add_argument("--reps", type=int, default=200)
    args = ap.parse_args()
    df = load()
    w("# Informe `bands-v4` (agente-bandas-2)")
    w()
    w(f"- Generado: {datetime.now():%Y-%m-%d %H:%M} · fuente `{FRAME.relative_to(ROOT).as_posix()}` "
      f"({len(df):,} pares con etiqueta CLAUDE; b01–b07) · comando `py scripts/analysis/bands_v4_eval.py`")
    w("- `p_eval` = `p_same` de `ps2`: fuera de fold (`calibracion/scorer-cv-oof.csv`) en b01–b02, guardado en b03–b07 "
      "(`ps2` no las vio).")
    w()
    section_visual_title(df, args.reps)
    section_price_gap(df)
    section_compare(df)
    Path(args.out).write_text("\n".join(OUT) + "\n", encoding="utf-8")
    print("\n".join(OUT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
