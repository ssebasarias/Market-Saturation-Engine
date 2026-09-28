"""Evaluación de ``bands-v4`` frente a ``bands-v3`` con las etiquetas CLAUDE (agente-bandas-3, D-380…D-382).

    py scripts/analysis/bands_v4_frame.py --build cv2.7     # 1) tabla de señales de los pares etiquetados (solo lectura)
    py scripts/analysis/bands_v4_eval.py                     # 2) este informe (no toca la BD)

Lee ``docs/evidencia/bands-v4/etiquetas-senales.csv``. Secciones:

1. ``VISUAL_TITLE``: etiquetas por cola, señales (media y AUC), ``ps2`` solo con ``psb-v2`` sobre esos pares y la búsqueda
   de una sub-regla con precisión ≥ 90 % con validación cruzada (mitades estratificadas repetidas: la regla se elige en
   una mitad —la de mayor soporte con precisión ≥ 0.90 y soporte ≥ 8 en ella— y se mide en la otra).
2. ``PRICE_GAP`` con la misma foto: la regla de ``bands-v4`` (REJECT solo con foto marcador, combo/kit/promo/«+» u
   original/1.1/réplica) frente a ``bands-v3`` y a las alternativas, en el estrato al azar de ``b06`` y fuera de él.
3. ``bands-v3`` frente a ``bands-v4`` en todas las etiquetas: reglas sobre las señales (sin etiquetas ni juez) y después
   ``ps2 · psb-v2`` sobre lo que sigue GRAY, con ``p_same`` fuera de fold en b01–b02 (``p_eval``).
4. Estimación poblacional en ``cv2.7`` de lo que cambia (estratos al azar ``rule:*`` × tamaño de cada población).

UNSURE nunca cuenta. Intervalos de Wilson al 95 %. Todas las tablas salen de este script.
"""

from __future__ import annotations

import argparse
import itertools
import re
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
from saturation_engine.services.clustering_v2.config import BANDS_V3, BANDS_V4, SCORER_V2, merged  # noqa: E402

FRAME = ROOT / "docs" / "evidencia" / "bands-v4" / "etiquetas-senales.csv"
OUT: list[str] = []
LABEL_ORDER = ("SAME", "VARIANT", "DIFFERENT", "UNSURE")
ACC, REJ = SCORER_V2["accept"], SCORER_V2["reject"]
#: poblaciones de ``cv2.7`` (pares entre proveedores por motivo, ``pair_decisions``; SQL de solo lectura del 2026-09-27,
#: docs/evidencia/bands-v4/impacto-cv2.7.md) de los estratos al azar ``rule:*``
POP = {"rule:visual_title": 236_237, "rule:visual_high": 83_952, "rule:low_signal": 4_252_727}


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


def _bool(v) -> bool:
    return str(v).strip().lower() in ("true", "1", "1.0")


def load(path: Path = FRAME) -> pd.DataFrame:
    df = pd.read_csv(path, low_memory=False)
    df["y"] = df["label"].map({"SAME": 1, "VARIANT": 1, "DIFFERENT": 0}).fillna(-1).astype(int)
    for c in ("mutual_visual", "mutual_title", "title_core_equal", "same_supplier", "in_candidates", "model_conflict",
              "pack_signal", "combo_signal", "replica_signal"):
        if c in df:
            df[c] = df[c].map(_bool)
    df.loc[df["origin"] == "rule:visual_high", "batch"] = "b07"
    # señales de bands-v4 recalculadas desde los títulos crudos (el CSV de la sesión anterior no las tenía)
    df["combo_signal"] = [bd.combo_signal(a) or bd.combo_signal(b) for a, b in zip(df["title_a"], df["title_b"])]
    df["replica_signal"] = [bd.replica_signal(a) or bd.replica_signal(b) for a, b in zip(df["title_a"], df["title_b"])]
    df["combo_sin_mas"] = [bd.combo_signal(a, plus=False) or bd.combo_signal(b, plus=False)
                           for a, b in zip(df["title_a"], df["title_b"])]
    df["marker"] = pd.to_numeric(df["placeholder_photo"], errors="coerce").fillna(0).astype(int) == 1
    vis = pd.to_numeric(df["visual_cos"], errors="coerce")
    ph = pd.to_numeric(df["phash_min_hamming"], errors="coerce")
    df["same_photo"] = ((vis >= BANDS_V4["pack_visual_min"]) | (ph <= BANDS_V4["pack_phash_max"])).fillna(False)
    df["inv"] = 1.0 / pd.to_numeric(df["price_ratio"], errors="coerce")
    return df


def rules_and_final(d: pd.DataFrame, cfg: dict, scorer_accepts_rescued: bool = False):
    """(banda de las reglas, motivo, banda final, motivo final) de ``d`` con ``cfg``; el scorer ``ps2 · psb-v2`` decide
    lo que sigue GRAY (``p_eval``), sin poder aceptar lo que ``cfg`` le bloquea (salvo ``scorer_accepts_rescued``)."""
    ok = d["in_candidates"].to_numpy(dtype=bool)
    rb = np.full(len(d), None, dtype=object)
    rr = np.full(len(d), None, dtype=object)
    na = np.zeros(len(d), dtype=bool)
    if ok.any():
        b, r, n = lcal.rule_decisions(d[ok], cfg)
        rb[ok], rr[ok], na[ok] = b, r, n
    if scorer_accepts_rescued:
        na = na & (rr != bd.R_GRAY_SAME_PHOTO_PRICE)
    fb, fr, _ = lcal.final_bands(rb, rr, d["same_supplier"].to_numpy(dtype=bool), d["p_eval"].to_numpy(dtype=float),
                                 ACC, REJ, no_accept=na)
    return rb, rr, fb, fr


# =============================================================================
# 1. VISUAL_TITLE
# =============================================================================
#: umbrales de la búsqueda de sub-reglas (los del agente-bandas-2, fijados antes de la validación cruzada)
GRID = {
    "visual_cos": [0.0, 0.83, 0.86, 0.88, 0.90, 0.92, 0.94],
    "title_cos_bge": [0.0, 0.80, 0.85, 0.88, 0.90, 0.92],
    "mutual_visual": [False, True],
    "cat_overlap": [0.0, 0.34, 0.5],
    "price_ratio": [0.0, 0.5],
    "token_jaccard": [0.0, 0.5],
}


def rule_masks(d: pd.DataFrame) -> tuple[list[tuple], np.ndarray]:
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
    p = np.where(n > 0, k / np.maximum(n, 1), 0.0)
    ok = (n >= min_support) & (p >= min_prec)
    if not ok.any():
        return None
    cand = np.flatnonzero(ok)
    return int(cand[np.lexsort((-p[cand], -n[cand]))[0]])


def cv_search(d: pd.DataFrame, reps: int, min_support: int, min_prec: float, seed: int = 20260927) -> dict:
    combos, m = rule_masks(d)
    y = d["y"].to_numpy()
    rng = np.random.default_rng(seed)
    pos, neg = np.flatnonzero(y == 1), np.flatnonzero(y == 0)
    tp = fp = tested = none = 0
    chosen: Counter = Counter()
    per_fold = []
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
            k1, k0 = int((hit & (y[te] == 1)).sum()), int((hit & (y[te] == 0)).sum())
            tp, fp, tested = tp + k1, fp + k0, tested + len(te)
            if k1 + k0:
                per_fold.append(k1 / (k1 + k0))
    return {"tp": tp, "fp": fp, "tested": tested, "none": none, "folds": 2 * reps, "per_fold": per_fold,
            "chosen": [(rule_name(combos[r]), n) for r, n in chosen.most_common(8)], "combos": combos, "m": m}


def section_visual_title(df: pd.DataFrame, reps: int) -> dict:
    vt = df[df["rule_reason_v3"] == "VISUAL_TITLE"].copy()
    d = vt[vt["y"] >= 0].reset_index(drop=True)
    rnd = vt[vt["origin"] == "rule:visual_title"]
    w("## 1. `VISUAL_TITLE`")
    w()
    w("Pares cuya regla, recalculada con `bands-v3` sobre las señales de `candidate_pairs` (sin etiquetas), es "
      f"`VISUAL_TITLE` (visual ≥ 0.783, MiniLM ≥ 0.867, sin conflicto de códigos): **{len(vt)}**. Solo el estrato "
      "`rule:visual_title` de `b06` es una muestra al azar de la población de la regla en `cv2.7` "
      f"({POP['rule:visual_title']:,} pares).")
    w()
    rows = []
    for name, g in [("todas", vt), ("`rule:visual_title` (b06, muestra al azar)", rnd),
                    ("resto (colas sesgadas)", vt[vt["origin"] != "rule:visual_title"])]:
        s, v, dd, u = counts(g)
        rows.append([name, len(g), s, v, dd, u, prop(s + v, s + v + dd)])
    table(["pares", "n", "SAME", "VARIANT", "DIFFERENT", "UNSURE", "precisión del ACCEPT de `bands-v3`"], rows)

    w("Con `bands-v4` esos pares dejan de ser ACCEPT por `VISUAL_TITLE`; las reglas que quedan les dan:")
    w()
    rows = []
    for reason, g in vt.groupby("rule_reason_v4"):
        s, v, dd, u = counts(g)
        band = g["rule_band_v4"].iloc[0]
        rows.append([f"`{reason}`", band, len(g), s, v, dd, u,
                     prop(s + v, s + v + dd) if band == bd.ACCEPT else f"{s + v} positivos"])
    table(["motivo `bands-v4`", "banda", "pares", "SAME", "VARIANT", "DIFFERENT", "UNSURE", "precisión / positivos"],
          rows)

    w("### 1.1 Qué separa los positivos de los DIFFERENT (media y AUC de cada señal)")
    w()
    feats = [("p_eval", "p_same `ps2` (fuera de fold en b01–b02)", 1), ("visual_cos", "visual (SigLIP, centroide)", 1),
             ("visual_max_img", "visual máx. por imagen", 1), ("title_cos_bge", "título bge-m3", 1),
             ("title_cos_minilm", "título MiniLM", 1), ("token_jaccard", "Jaccard de tokens", 1),
             ("cat_overlap", "solape de categorías del marketplace", 1), ("price_ratio", "razón de precios", 1),
             ("phash_min_hamming", "pHash (Hamming, menor = más parecido)", -1),
             ("mutual_visual", "vecinos visuales mutuos", 1), ("rank_visual", "rango visual (menor = mejor)", -1),
             ("n_lanes", "carriles que lo propusieron", 1), ("title_core_freq", "frecuencia del title_core", -1)]
    rows = []
    for col, name, sign in feats:
        x = pd.to_numeric(d[col], errors="coerce").astype(float)
        fill = x.min() - 1 if sign > 0 else x.max() + 1
        rows.append([name, f"{x[d['y'] == 1].mean():.3f}", f"{x[d['y'] == 0].mean():.3f}",
                     f"{auc(d['y'], sign * x.fillna(fill)):.3f}", int(x.isna().sum())])
    table(["señal", "media SAME/VARIANT", "media DIFFERENT", "AUC", "sin dato"], rows)

    w("### 1.2 `ps2` solo sobre esos pares (lo que decide en `bands-v4` si el juez no llega)")
    w()
    rows = []
    for name, g in [("todas (decididas)", d), ("b06 `rule:visual_title` (decididas)", d[d["origin"] == "rule:visual_title"])]:
        p = g["p_eval"].to_numpy(dtype=float)
        ya = g["y"].to_numpy()
        for acc, rej in ((ACC, REJ), (0.30, REJ), (0.20, REJ)):
            A, R = p >= acc, p < rej
            G = ~A & ~R
            rows.append([name, f"{acc} / {rej}", int(A.sum()), prop((ya[A] == 1).sum(), A.sum()), int(R.sum()),
                         int((ya[R] == 1).sum()), int(G.sum()), int((ya[G] == 1).sum()), int((ya[G] == 0).sum()),
                         f"{(ya[A] == 1).sum()}/{(ya == 1).sum()}"])
    table(["pares", "ACCEPT / REJECT", "ACCEPT", "precisión ACCEPT", "REJECT", "positivos en REJECT", "GRAY",
           "positivos GRAY", "DIFFERENT GRAY", "recobrado"], rows)

    min_support, min_prec = 8, 0.90
    cv = cv_search(d, reps, min_support, min_prec)
    n_sel = cv["tp"] + cv["fp"]
    w(f"### 1.3 ¿Hay una sub-regla con precisión ≥ 90 %? (validación cruzada, {reps} × 2 mitades)")
    w()
    w(f"Espacio: conjunciones de umbrales sobre {', '.join(f'`{k}` {v}' for k, v in GRID.items())} "
      f"({len(cv['combos']):,} reglas; la rejilla es la del agente-bandas-2, fijada antes de esta validación). En cada "
      f"mitad de entrenamiento se elige la regla de mayor soporte con precisión ≥ {min_prec:.2f} y soporte ≥ "
      f"{min_support}; se mide en la otra mitad. Mitades estratificadas por etiqueta; {len(d)} pares decididos "
      f"({int((d['y'] == 1).sum())} positivos).")
    w()
    pf = np.array(cv["per_fold"]) if cv["per_fold"] else np.array([np.nan])
    w(f"- Particiones con alguna regla elegible: {cv['folds'] - cv['none']} de {cv['folds']}.")
    w(f"- **Precisión en la mitad de prueba (sumando todas las particiones): {prop(cv['tp'], n_sel)}**; mediana por "
      f"partición {np.nanmedian(pf):.1%} (p10 {np.nanpercentile(pf, 10):.1%}, p90 {np.nanpercentile(pf, 90):.1%}); "
      f"cobertura media de la regla elegida: {n_sel / max(cv['tested'], 1):.1%} de los pares de prueba.")
    w("- Reglas elegidas con más frecuencia:")
    w()
    table(["regla", "veces"], [[a, b] for a, b in cv["chosen"]])
    combos, m = cv["combos"], cv["m"]
    y = d["y"].to_numpy()
    is_rnd = (d["origin"] == "rule:visual_title").to_numpy()
    rows = []
    for i in range(len(combos)):
        n = int(m[i].sum())
        if n < 10:
            continue
        k = int((m[i] & (y == 1)).sum())
        rows.append((lcal.wilson(k, n)[0], k / n, n, i, k))
    rows.sort(reverse=True)
    seen, top = set(), []
    for lo, pr, n, i, k in rows:
        if (n, k) in seen:
            continue
        seen.add((n, k))
        top.append([rule_name(combos[i]), n, prop(k, n), f"{m[i][is_rnd].sum() / max(is_rnd.sum(), 1):.0%}"])
        if len(top) >= 10:
            break
    w("Las 10 mejores sub-reglas **dentro de la muestra** (optimistas: elegidas mirando todas las etiquetas), por el "
      "límite inferior de Wilson; última columna = fracción del estrato al azar que cubrirían:")
    w()
    table(["sub-regla", "pares", "precisión (en la muestra)", "cubre del estrato al azar"], top)
    return {"cv_tp": cv["tp"], "cv_fp": cv["fp"], "n": len(vt), "decided": len(d)}


# =============================================================================
# 2. PRICE_GAP con la misma foto
# =============================================================================
#: tokens de la alternativa (a) del agente-bandas-2 (incluía paquetes: pack, set, docena, xN), solo como referencia
_ALT_A = re.compile(r"\b(?:combos?|kits?|promo\w*|pack|set|docenas?)\b|(?<![a-z0-9])x ?(?:[2-9]|1[0-9])(?![0-9])|\+")
_ALT_A_REP = re.compile(r"\b(?:original\w*|replica\w*|aaa)\b|(?<![0-9.,])1[.,]1(?![0-9.,])")


def _alt_a(t) -> bool:
    return bool(_ALT_A.search(bd._fold(t)))


def _alt_a_rep(t) -> bool:
    return bool(_ALT_A_REP.search(bd._fold(t)))


def section_price_gap(df: pd.DataFrame) -> None:
    pg_all = df[df["rule_reason_v3"] == "PRICE_GAP"].copy()
    same = pg_all[pg_all["same_photo"]]
    strat = same[same["origin"] == "rule:price_gap"]
    rest = same[same["origin"] != "rule:price_gap"]
    w("## 2. `PRICE_GAP` con la misma foto")
    w()
    s, v, dd, u = counts(strat)
    w(f"Estrato al azar `rule:price_gap` de `b06` (100 pares de los ≈ 5,084 de `cv2.7` con cociente < 0.25, `title_core` "
      f"distinto y visual ≥ 0.93 o pHash ≤ 2): SAME {s}, VARIANT {v}, DIFFERENT {dd}, UNSURE {u}; con foto marcador "
      f"(algún lado): {int(strat['marker'].sum())}. Fuera del estrato, pares etiquetados de `PRICE_GAP` con la misma "
      f"foto: {len(rest)} (colas sesgadas y `b08`).")
    w()
    w("Señales (`bands.combo_signal`, `bands.replica_signal`), definidas con el protocolo de etiquetado: combo/kit/promo "
      "o «+» entre dos palabras (combo frente a artículo suelto = DIFFERENT); original/originales/1.1/réplica (D-370). Un "
      "paquete del mismo artículo (x3, docena, unidades) es VARIANT por protocolo y ya lo rescata `bands-v3` "
      "(`GRAY_PACK_PRICE`), por eso no son señal de combo (la alternativa (a) del agente-bandas-2 sí los contaba). "
      "**Dentro de muestra:** el estrato ya se había mirado al fijar las palabras (el «+» salió de sus títulos, H-401) y "
      "no hay pares etiquetados de este tipo fuera de él; se da también la variante sin «+».")
    w()
    tot = {"estrato b06": strat, "fuera del estrato": rest}
    for name, g in tot.items():
        dd_ = g[g["y"] >= 0]
        if not len(dd_):
            continue
        yy = dd_["y"].to_numpy()
        p = dd_["p_eval"].to_numpy(dtype=float)
        n_diff = int((yy == 0).sum())
        rows = []

        def alt(label, R, scorer_accepts=False):
            R = np.asarray(R, dtype=bool)
            k, n = int((yy[R] == 0).sum()), int(R.sum())
            G = ~R
            s_acc = G & (p >= ACC) if scorer_accepts else np.zeros(len(yy), dtype=bool)
            s_rej = G & (p < REJ)
            rows.append([label, n, prop(k, n), f"{k}/{n_diff}", n - k, int(G.sum()), int((yy[G] == 1).sum()),
                         f"{int(s_acc.sum())} ({int((yy[s_acc] == 1).sum())} pos.)" if scorer_accepts else "bloqueado",
                         f"{int(s_rej.sum())} ({int((yy[s_rej] == 1).sum())} pos.)"])

        mk = dd_["marker"].to_numpy(dtype=bool)
        cb = dd_["combo_signal"].to_numpy(dtype=bool)
        cb0 = dd_["combo_sin_mas"].to_numpy(dtype=bool)
        rp = dd_["replica_signal"].to_numpy(dtype=bool)
        v4 = (dd_["rule_reason_v4"] == "PRICE_GAP").to_numpy()
        alt("`bands-v3`: todo REJECT", np.ones(len(yy), dtype=bool))
        alt("**`bands-v4`**: marcador, combo o réplica → REJECT; resto GRAY (scorer solo rechaza)", v4)
        alt("`bands-v4` pero el scorer puede aceptar", v4, scorer_accepts=True)
        alt("`bands-v4` sin «+» como combo", mk | cb0 | rp)
        alt("solo marcador → REJECT", mk)
        alt("marcador o réplica", mk | rp)
        alt("marcador o combo", mk | cb)
        a_tok = np.array([_alt_a(a) or _alt_a(b) for a, b in zip(dd_["title_a"], dd_["title_b"])], dtype=bool)
        a_rep = np.array([_alt_a_rep(a) or _alt_a_rep(b) for a, b in zip(dd_["title_a"], dd_["title_b"])], dtype=bool)
        alt("alternativa (a) del agente-bandas-2 (con pack/set/docena/xN, AAA)", mk | a_tok | a_rep)
        for thr in (8, 15):
            alt(f"solo cociente inverso ≥ {thr} (y marcador)", mk | (dd_["inv"].to_numpy() >= thr))
        w(f"### 2.{1 if name == 'estrato b06' else 2} {name} ({len(dd_)} decididos: {int((yy == 1).sum())} positivos, "
          f"{n_diff} DIFFERENT)")
        w()
        table(["alternativa", "REJECT", "precisión REJECT", "DIFFERENT cubiertos", "positivos rechazados", "GRAY",
               "positivos GRAY", f"scorer ACCEPT (p ≥ {ACC})", f"scorer REJECT (p < {REJ})"], rows)
    ex = strat[strat["y"] >= 0]
    ex = ex[(ex["rule_reason_v4"] == "PRICE_GAP") & (ex["y"] == 1) | (ex["rule_reason_v4"] != "PRICE_GAP") & (ex["y"] == 0)]
    w("Errores de `bands-v4` en el estrato (positivos que sigue rechazando y DIFFERENT que pasan a GRAY):")
    w()
    table(["etiqueta", "banda v4", "título A", "título B", "combo", "réplica", "1/cociente", "p_same"],
          [[r.label, "REJECT" if r.rule_reason_v4 == "PRICE_GAP" else "GRAY", str(r.title_a)[:45], str(r.title_b)[:45],
            "sí" if r.combo_signal else "", "sí" if r.replica_signal else "", f"{r.inv:.1f}", f"{r.p_eval:.3f}"]
           for r in ex.sort_values(["rule_reason_v4", "label"]).itertuples()])


# =============================================================================
# 3. bands-v3 vs bands-v4 on every label
# =============================================================================
def section_compare(df: pd.DataFrame) -> dict:
    d = df[df["in_candidates"] & ~df["same_supplier"]].copy()
    variants = {
        "bands-v3": (BANDS_V3, False),
        "bands-v4": (BANDS_V4, False),
        "bands-v4 (scorer acepta GRAY_SAME_PHOTO_PRICE)": (BANDS_V4, True),
    }
    res = {name: rules_and_final(d, cfg, acc) for name, (cfg, acc) in variants.items()}
    w("## 3. `bands-v3` frente a `bands-v4` en todas las etiquetas (reglas y después `ps2 · psb-v2`)")
    w()
    w(f"Pares etiquetados en `candidate_pairs` entre proveedores: {len(d):,} "
      f"({', '.join(f'{k} {v}' for k, v in sorted(Counter(d['batch']).items()))}). Reglas sobre las señales, sin "
      "etiquetas ni juez; sobre lo que sigue GRAY, el scorer con `p_same` fuera de fold en b01–b02. Las colas `rule:*` "
      "son muestras al azar de cada regla en `cv2.7`; `verif:*` (b04, b05, b08) son los vecinos de los primeros "
      "candidatos; el resto está sesgado hacia pares difíciles. Precisión de REJECT = DIFFERENT / decididos.")
    w()
    rows = []
    for name, (rb, rr, fb, fr) in res.items():
        for stage, band in (("reglas", rb), ("reglas + scorer", fb)):
            o = lcal.outcome_row(d["label"], band)
            rows.append([name, stage, o["accept"], o["accept_pos"], o["accept_neg"],
                         prop(o["accept_pos"], o["accept_pos"] + o["accept_neg"]), f"{o['recall']:.1%}",
                         o["reject"], o["reject_pos"], prop(o["reject_neg"], o["reject_neg"] + o["reject_pos"]),
                         o["gray"], o["gray_pos"], o["gray_neg"]])
    table(["bandas", "etapa", "ACCEPT", "correctos", "falsos", "precisión ACCEPT", "recobrado", "REJECT",
           "positivos en REJECT", "precisión REJECT", "GRAY", "positivos GRAY", "DIFFERENT GRAY"], rows)

    w("### 3.1 Precisión por regla (motivo de las reglas, sin scorer), `bands-v3` frente a `bands-v4`")
    w()
    w("Precisión de ACCEPT = (SAME + VARIANT) / decididos; de REJECT = DIFFERENT / decididos; en GRAY, positivos. Todas las "
      "colas juntas (las `rule:*` al azar y las sesgadas); la última columna dice si la regla cambia.")
    w()
    rows = []
    r3, r4 = res["bands-v3"][1], res["bands-v4"][1]
    b3, b4 = res["bands-v3"][0], res["bands-v4"][0]
    reasons = sorted(set(r3.tolist()) | set(r4.tolist()), key=lambda x: (str(x)))
    for reason in reasons:
        if reason is None:
            continue
        cells = [f"`{reason}`"]
        band = None
        for rr, bb in ((r3, b3), (r4, b4)):
            m = rr == reason
            if not m.any():
                cells += ["—", "—"]
                continue
            g = d[m]
            s, v, dd, u = counts(g)
            band = bb[m][0]
            met = (prop(s + v, s + v + dd) if band == bd.ACCEPT else prop(dd, s + v + dd) if band == bd.REJECT
                   else f"{s + v}/{s + v + dd} positivos")
            cells += [f"{len(g)} ({u} UNSURE)", met]
        same_mask = (r3 == reason) == (r4 == reason)
        cells.append("igual" if same_mask.all() else "cambia")
        rows.append([cells[0], band] + cells[1:])
    table(["regla", "banda", "`bands-v3`: pares", "`bands-v3`: precisión", "`bands-v4`: pares", "`bands-v4`: precisión",
           ""], rows)

    w("### 3.2 Por motivo final (reglas + scorer), solo los motivos que cambian entre versiones")
    w()
    changed = set()
    base = res["bands-v3"][3]
    for name, (rb, rr, fb, fr) in res.items():
        changed |= set(fr[fr != base].tolist()) | set(base[fr != base].tolist())
    rows = []
    for name, (rb, rr, fb, fr) in list(res.items())[:2]:
        for reason in sorted(x for x in changed if x is not None):
            m = fr == reason
            if not m.any():
                continue
            g = d[m]
            s, v, dd, u = counts(g)
            band = Counter(fb[m].tolist()).most_common(1)[0][0]
            met = (prop(s + v, s + v + dd) if band == bd.ACCEPT else prop(dd, s + v + dd) if band == bd.REJECT
                   else f"{s + v} positivos")
            rows.append([name, f"`{reason}`", band, len(g), s, v, dd, u, met])
    table(["bandas", "motivo", "banda", "pares", "SAME", "VARIANT", "DIFFERENT", "UNSURE", "precisión"], rows)

    w("### 3.3 Por estrato: los `rule:*` son muestras al azar de cada regla de `cv2.7`; `b08` es la verificación del "
      "top-300")
    w()
    rows = []
    strata = [(o, d["origin"] == o) for o in sorted(o for o in set(d["origin"]) if str(o).startswith("rule:"))]
    strata += [("b08 (verif top-300 de cv2.7)", d["batch"] == "b08"), ("verif:* (b04, b05, b08)",
                                                                       d["origin"].astype(str).str.startswith("verif"))]
    for label, mask in strata:
        m = mask.to_numpy()
        for name, (rb, rr, fb, fr) in list(res.items())[:2]:
            o = lcal.outcome_row(d["label"][m], fb[m])
            rows.append([label, name, o["accept"], prop(o["accept_pos"], o["accept_pos"] + o["accept_neg"]),
                         o["reject"], prop(o["reject_neg"], o["reject_neg"] + o["reject_pos"]), o["gray"],
                         o["gray_pos"], o["gray_neg"]])
    table(["estrato", "bandas", "ACCEPT", "precisión ACCEPT", "REJECT", "precisión REJECT", "GRAY", "positivos GRAY",
           "DIFFERENT GRAY"], rows)
    return {"d": d, "res": res}


# =============================================================================
# 4. population estimate of what changes (cv2.7)
# =============================================================================
def section_population(df: pd.DataFrame, pg_same_n: int | None) -> None:
    w("## 4. Estimación en la población de `cv2.7` (estratos al azar × tamaño de la población)")
    w()
    w("Cada estrato `rule:*` es una muestra al azar de su regla en `cv2.7`; la proporción de la muestra (Wilson) × el "
      "tamaño de la población estima cuántos pares de cada clase hay. Banda final = reglas + `ps2 · psb-v2` (sin juez ni "
      "etiquetas).")
    w()
    pops = dict(POP)
    if pg_same_n:
        pops["rule:price_gap"] = pg_same_n
    rows = []
    for origin, N in pops.items():
        g = df[(df["origin"] == origin) & df["in_candidates"] & ~df["same_supplier"]]
        g = g[g["y"] >= 0]
        if not len(g):
            continue
        for name, cfg in (("bands-v3", BANDS_V3), ("bands-v4", BANDS_V4)):
            rb, rr, fb, fr = rules_and_final(g, cfg)
            yy = g["y"].to_numpy()
            n = len(g)

            def est(mask):
                k = int(mask.sum())
                lo, hi = lcal.wilson(k, n)
                return f"{k} → {N * k / n:,.0f} [{N * lo:,.0f}–{N * hi:,.0f}]"

            rows.append([origin, f"{N:,}", name, n, est((fb == bd.ACCEPT) & (yy == 0)), est((fb == bd.ACCEPT) & (yy == 1)),
                         est((fb == bd.REJECT) & (yy == 1)), est((fb == bd.GRAY) & (yy == 1)),
                         est((fb == bd.GRAY) & (yy == 0))])
    table(["estrato", "población", "bandas", "decididos", "ACCEPT falsos", "ACCEPT correctos", "REJECT de positivos",
           "positivos GRAY", "DIFFERENT GRAY"], rows)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--frame", default=str(FRAME))
    ap.add_argument("--out", default=str(ROOT / "docs" / "evidencia" / "bands-v4" / "informe-bands-v4.md"))
    ap.add_argument("--reps", type=int, default=200)
    ap.add_argument("--price-gap-same-photo", type=int, default=None,
                    help="pares de PRICE_GAP con la misma foto en cv2.7 (impacto SQL) para la §4")
    args = ap.parse_args()
    df = load(Path(args.frame))
    w("# Informe `bands-v4` frente a `bands-v3` (agente-bandas-3)")
    w()
    w(f"- Generado: {datetime.now():%Y-%m-%d %H:%M} · fuente `{Path(args.frame).relative_to(ROOT).as_posix()}` "
      f"({len(df):,} pares con etiqueta CLAUDE: "
      f"{', '.join(f'{k} {v}' for k, v in sorted(Counter(df['batch']).items()))}) · comando "
      f"`py scripts/analysis/bands_v4_eval.py --reps {args.reps}"
      + (f" --price-gap-same-photo {args.price_gap_same_photo}" if args.price_gap_same_photo else "") + "`")
    w("- `p_eval` = `p_same` de `ps2`: fuera de fold (`calibracion/scorer-cv-oof.csv`) en b01–b02, guardado en b03–b08 "
      f"(`ps2` no las vio: se entrenó el 2026-09-25 08:59). Fuente: {dict(Counter(df['p_eval_src']))}.")
    w(f"- Bandas: `bands-v3` y `bands-v4` de `saturation_engine/services/clustering_v2/config.py`; scorer `psb-v2` "
      f"(ACCEPT p ≥ {ACC}, REJECT p < {REJ}).")
    w()
    section_visual_title(df, args.reps)
    section_price_gap(df)
    section_compare(df)
    section_population(df, args.price_gap_same_photo)
    Path(args.out).write_text("\n".join(OUT) + "\n", encoding="utf-8")
    print("\n".join(OUT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
