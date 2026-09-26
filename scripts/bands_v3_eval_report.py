"""Evaluación de ``bands-v3`` frente a ``bands-v2vt`` (agente-bandas, D-330…D-333) — solo lectura, sin builds.

    py scripts/bands_v3_eval_report.py --build cv2.5 --out-dir docs/evidencia/bands-v3

Tres medidas, todas en memoria (la sesión de BD se pone en ``READ ONLY``: una escritura accidental falla):

1. **Etiquetas CLAUDE (900, sin circularidad).** Banda de las reglas sobre las señales de ``candidate_pairs``, **sin**
   etiquetas ni juez, y sobre lo que sigue GRAY entre proveedores el scorer ``ps2 · psb-v2`` con el ``p_same`` **fuera
   de fold** para ``b01``–``b02`` (``calibracion/scorer-cv-oof.csv``, el scorer se entrenó con esas etiquetas) y el
   ``pair_scores`` guardado para ``b03`` (``ps2`` no lo vio). Contexto de catálogo = universo de ``cv2.5`` (corte T) con
   las fotos marcador de ``image_duplicates.placeholder_main_images``. Precisión / recobrado de ACCEPT y tamaño de GRAY,
   por cola y por lote; falsos ACCEPT nuevos.
2. **Revisión visual de la auditoría 2** (``auditoria-pipeline-2/revision-visual-ejemplos.csv``, veredictos a mano):
   los 20 pares ``PRICE_GAP`` y el ``PHASH`` entre dos «imagen no disponible»; ``p_same`` = el guardado en ``cv2.5``.
3. **Población de ``cv2.5``** (SQL de solo lectura): pares ``PRICE_GAP`` que pasan a GRAY y qué haría el scorer con
   ellos; aristas ACCEPT por ``PHASH`` / ``VISUAL_HIGH`` (y ``SCORER_ACCEPT``) con una foto marcador; entregables de
   ``cv2.5`` que la compuerta ``sin_foto`` de ``ranking-v2m`` excluiría; candidatos y entregables que tocan los pares
   rescatados. Sin reconstruir el build: las cifras de entregables que cambian por las bandas son cotas / conteos de
   contacto, no un rebuild (§5 de la evidencia).
"""

from __future__ import annotations

import argparse
import copy
import dataclasses
import json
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
from django.db import connection  # noqa: E402

from saturation_engine.services import image_duplicates as dup  # noqa: E402
from saturation_engine.services import label_calibration as lcal  # noqa: E402
from saturation_engine.services.clustering_v2 import bands as bd  # noqa: E402
from saturation_engine.services.clustering_v2 import data  # noqa: E402
from saturation_engine.services.clustering_v2.config import BANDS_V2VT, BANDS_V3, SCORER_V2  # noqa: E402
from saturation_engine.services.winners_v2 import ranking as rk  # noqa: E402

CUTOFF = "2026-09-25T15:00:00-05:00"  # --created-before de cv2.5 (D-240, D-243)
ACC, REJ = float(SCORER_V2["accept"]), float(SCORER_V2["reject"])
CONFIGS = {"bands-v2vt": BANDS_V2VT, "bands-v3": BANDS_V3}
OUT: list[str] = []
JS: dict = {}


def w(line: str = "") -> None:
    OUT.append(line)


def table(header, rows) -> None:
    OUT.extend(lcal.md_table(header, rows))
    OUT.append("")


def q(sql: str, params=None) -> list[tuple]:
    with connection.cursor() as cur:
        cur.execute(sql, params or [])
        return cur.fetchall() if cur.description else []


def read_only() -> None:
    with connection.cursor() as cur:
        cur.execute("SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY")
        cur.execute("SET statement_timeout = '1800s'")


def say(msg: str) -> None:
    print(f"[{datetime.now():%H:%M:%S}] {msg}", flush=True)


def metrics(labels, band) -> dict:
    o = lcal.outcome_row(labels, band)
    return o


def mrow(name, labels, band) -> list:
    o = metrics(labels, band)
    return [name, o["n"], o["pos"], o["accept"], o["accept_pos"], o["accept_neg"],
            lcal.fmt_prop(o["accept_pos"], o["accept_pos"] + o["accept_neg"]),
            lcal.fmt_prop(o["accept_pos"], o["pos"], ci=False), o["reject_pos"], o["gray"],
            f"{100 * o['gray_share']:.1f} %" if o["n"] else "—"]


MHDR = ["combinación", "pares", "positivos", "ACCEPT", "correctos", "falsos", "precisión ACCEPT [Wilson]",
        "recobrado", "positivos en REJECT", "GRAY", "% GRAY"]


def evaluate(df: pd.DataFrame, p: np.ndarray) -> dict:
    same = df["same_supplier"].fillna(False).to_numpy(dtype=bool)
    out = {}
    for name, cfg in CONFIGS.items():
        b, r, na = lcal.rule_decisions(df, cfg)
        fb, fr, src = lcal.final_bands(b, r, same, p, ACC, REJ, no_accept=na)
        out[name] = {"rule": b, "rule_reason": r, "final": fb, "final_reason": fr}
    return out


# =============================================================================
# 1. labels
# =============================================================================
def section_labels(args, cat) -> None:
    say("etiquetas: cargando las 900 CLAUDE con señales, decisiones de cv2.5, ps2 y contexto")
    df = lcal.load_full_frame(args.build, ["ps2"], batches_dir=Path(args.batches_dir), catalog=cat)
    oof = pd.read_csv(args.oof_csv)[["pid_a", "pid_b", "p_ps2-w1"]]
    df = df.merge(oof, on=["pid_a", "pid_b"], how="left")
    in_cv = df["batch"].isin(["b01", "b02"]).to_numpy()
    p = np.where(in_cv, pd.to_numeric(df["p_ps2-w1"], errors="coerce"), pd.to_numeric(df["p_ps2"], errors="coerce"))
    p = np.asarray(p, dtype=np.float64)
    res = evaluate(df, p)
    lab = df["label"]
    n_pos = int((df["y"] == 1).sum())
    w("## 1. Las 900 etiquetas CLAUDE (medida sin circularidad)")
    w()
    w(f"- {len(df)} pares ({n_pos} positivos SAME/VARIANT, {int((df['y'] == 0).sum())} DIFFERENT, "
      f"{int((df['y'] < 0).sum())} UNSURE); lotes {dict(Counter(df['batch']))}; en `candidate_pairs` "
      f"{int(df['in_candidates'].sum())}.")
    w(f"- `p_same`: `ps2` fuera de fold (`p_ps2-w1` de `{Path(args.oof_csv).name}`) para b01–b02 "
      f"({int(np.isfinite(p[in_cv]).sum())} con valor) y `pair_scores` `ps2` para b03 "
      f"({int(np.isfinite(p[~in_cv]).sum())} con valor). Umbrales `psb-v2`: ACCEPT p ≥ {ACC}, REJECT p < {REJ}.")
    w(f"- Sin etiquetas ni juez en la banda (las etiquetas son la verdad, no una entrada). Contexto: universo de "
      f"`{args.build}` (corte {CUTOFF}) con {int(cat.placeholder_image.sum()):,} listados de foto principal marcador.")
    w(f"- Pares etiquetados con foto marcador en algún lado: {int((df['placeholder_photo'] == 1).sum())}; con señal de "
      f"paquete: {int(df['pack_signal'].sum())}; `PRICE_GAP` (bands-v2vt) con visual ≥ 0.93 o pHash ≤ 2: "
      f"{int(((res['bands-v2vt']['rule_reason'] == 'PRICE_GAP') & ((df['visual_cos'].fillna(0) >= 0.93) | (df['phash_min_hamming'].fillna(99) <= 2))).sum())}.")
    w()
    rows = []
    for name in CONFIGS:
        rows.append(mrow(f"`{name}` solo reglas", lab, res[name]["rule"]))
    for name in CONFIGS:
        rows.append(mrow(f"`{name}` + `ps2 · psb-v2`", lab, res[name]["final"]))
    table(MHDR, rows)
    f2, f3 = res["bands-v2vt"]["final"], res["bands-v3"]["final"]
    new_acc = (f3 == bd.ACCEPT) & (f2 != bd.ACCEPT)
    lost_acc = (f2 == bd.ACCEPT) & (f3 != bd.ACCEPT)
    new_false = new_acc & (lab == "DIFFERENT").to_numpy()
    w(f"**Falsos ACCEPT nuevos de `bands-v3` (DIFFERENT aceptado por v3 y no por v2vt): {int(new_false.sum())}** "
      f"(ACCEPT nuevos: {int(new_acc.sum())}; ACCEPT que v3 deja de dar: {int(lost_acc.sum())}, etiquetas "
      f"{dict(Counter(lab[lost_acc]))}).")
    w()
    JS["labels"] = {"n": len(df), "pos": n_pos,
                    "metrics": {f"{n}/{k}": metrics(lab, res[n][k]) for n in CONFIGS for k in ("rule", "final")},
                    "new_accept": int(new_acc.sum()), "new_false_accept": int(new_false.sum()),
                    "lost_accept": int(lost_acc.sum()), "lost_accept_labels": dict(Counter(lab[lost_acc]))}

    w("### 1.1 Por cola (reglas + `ps2 · psb-v2`; `bands-v2vt` → `bands-v3`)")
    w()
    rows = []
    for origin, g in df.groupby("origin"):
        idx = g.index.to_numpy()
        o2, o3 = metrics(g["label"], f2[idx]), metrics(g["label"], f3[idx])
        rows.append([f"`{origin}`", len(g), o2["pos"],
                     f"{o2['accept_pos']}/{o2['accept_neg']} → {o3['accept_pos']}/{o3['accept_neg']}",
                     f"{lcal.fmt_prop(o2['accept_pos'], o2['accept_pos'] + o2['accept_neg'], ci=False)} → "
                     f"{lcal.fmt_prop(o3['accept_pos'], o3['accept_pos'] + o3['accept_neg'], ci=False)}",
                     f"{lcal.fmt_prop(o2['accept_pos'], o2['pos'], ci=False)} → "
                     f"{lcal.fmt_prop(o3['accept_pos'], o3['pos'], ci=False)}",
                     f"{o2['reject_pos']} → {o3['reject_pos']}", f"{o2['gray']} → {o3['gray']}"])
    table(["cola", "pares", "positivos", "ACCEPT correctos/falsos", "precisión", "recobrado", "positivos en REJECT",
           "GRAY"], rows)
    w("### 1.2 Por lote (b03 es la prueba limpia: etiquetado después de `cv2.5`, `ps2` no lo vio)")
    w()
    rows = []
    for batch, g in df.groupby("batch"):
        idx = g.index.to_numpy()
        for name in CONFIGS:
            o = metrics(g["label"], res[name]["final"][idx])
            rows.append([batch, f"`{name}`", o["accept_pos"], o["accept_neg"],
                         lcal.fmt_prop(o["accept_pos"], o["accept_pos"] + o["accept_neg"]),
                         lcal.fmt_prop(o["accept_pos"], o["pos"], ci=False), o["reject_pos"], o["gray"]])
    table(["lote", "bandas (+ ps2 · psb-v2)", "ACCEPT correctos", "falsos", "precisión", "recobrado",
           "positivos en REJECT", "GRAY"], rows)
    ch = (res["bands-v2vt"]["rule_reason"] != res["bands-v3"]["rule_reason"]) | (f2 != f3)
    w(f"### 1.3 Pares etiquetados cuya banda cambia ({int(ch.sum())})")
    w()
    rows = []
    for i in np.flatnonzero(ch):
        r = df.iloc[i]
        rows.append([f"{r.pid_a}-{r.pid_b}", r.label, r.origin.split(":")[-1], r.batch,
                     f"{res['bands-v2vt']['final'][i]} / {res['bands-v2vt']['final_reason'][i]}",
                     f"{res['bands-v3']['final'][i]} / {res['bands-v3']['final_reason'][i]}",
                     r.visual_cos, r.phash_min_hamming, p[i],
                     f"{(r.title_a or '')[:30]} ‖ {(r.title_b or '')[:30]}"])
    table(["par", "etiqueta", "cola", "lote", "bands-v2vt final", "bands-v3 final", "visual", "pHash", "p ps2",
           "títulos"], rows)
    JS["labels"]["changed"] = [
        {"pair": f"{df.iloc[i].pid_a}-{df.iloc[i].pid_b}", "label": df.iloc[i].label,
         "v2vt": [res["bands-v2vt"]["final"][i], res["bands-v2vt"]["final_reason"][i]],
         "v3": [res["bands-v3"]["final"][i], res["bands-v3"]["final_reason"][i]]} for i in np.flatnonzero(ch)]


# =============================================================================
# 2. the visual review of the audit
# =============================================================================
def section_review(args, cat) -> None:
    say("revisión visual de la auditoría 2")
    rv = pd.read_csv(ROOT / "docs" / "evidencia" / "auditoria-pipeline-2" / "revision-visual-ejemplos.csv")
    rv["pid_a"] = rv[["pid", "vecino_pid"]].min(axis=1).astype("int64")
    rv["pid_b"] = rv[["pid", "vecino_pid"]].max(axis=1).astype("int64")
    rv = rv.drop_duplicates(["pid_a", "pid_b"]).reset_index(drop=True)
    df = rv[["pid_a", "pid_b"]].copy()
    df = lcal.attach_signals(df)
    df = lcal.attach_decisions(df, args.build)
    df = lcal.attach_products(df)
    df = lcal.attach_context(df, cat)
    df = df.merge(rv[["pid_a", "pid_b", "rank_v2", "veredicto", "decision_build", "motivo"]], on=["pid_a", "pid_b"])
    df["label"] = df["veredicto"]
    p = pd.to_numeric(df["d_p_same"], errors="coerce").to_numpy(dtype=np.float64)
    res = evaluate(df, p)
    w("## 2. Revisión visual de la auditoría 2 (veredictos a mano, `revision-visual-ejemplos.csv`)")
    w()
    w("`p_same` = el guardado en `cv2.5` (`pair_decisions.p_same`, `ps2`; pares sin etiqueta: no hay circularidad). "
      "Veredicto: SAME/VARIANT = mismo producto (paquete de consumible = VARIANT, D-215).")
    w()
    rows = []
    for i, r in df.sort_values("rank_v2").iterrows():
        rows.append([int(r.rank_v2), f"{r.pid_a}-{r.pid_b}", r.veredicto, r.visual_cos, r.phash_min_hamming,
                     (1.0 / r.price_ratio) if r.price_ratio and r.price_ratio > 0 else None,
                     "sí" if r.pack_signal else "", "sí" if r.placeholder_photo == 1 else "",
                     f"{res['bands-v2vt']['final'][i]} / {res['bands-v2vt']['final_reason'][i]}",
                     f"{res['bands-v3']['rule'][i]} / {res['bands-v3']['rule_reason'][i]}",
                     f"{res['bands-v3']['final'][i]} / {res['bands-v3']['final_reason'][i]}", p[i],
                     f"{(r.title_a or '')[:28]} ‖ {(r.title_b or '')[:28]}"])
    table(["rank_v2", "par", "veredicto", "visual", "pHash", "cociente precio", "paquete", "marcador",
           "bands-v2vt final", "bands-v3 reglas", "bands-v3 final", "p ps2", "títulos"], rows)
    pg = (res["bands-v2vt"]["rule_reason"] == "PRICE_GAP")
    pos = df["veredicto"].isin(["SAME", "VARIANT"]).to_numpy()
    neg = (df["veredicto"] == "DIFFERENT").to_numpy()
    resc = res["bands-v3"]["rule_reason"] == bd.R_GRAY_PACK_PRICE
    k_pos, n_pos = int((pg & pos & resc).sum()), int((pg & pos).sum())
    k_neg, n_neg = int((pg & neg & resc).sum()), int((pg & neg).sum())
    k_uns = int((pg & ~pos & ~neg & resc).sum())
    fin3 = res["bands-v3"]["final"]
    w(f"- **Pares de paquete (`PRICE_GAP` con veredicto SAME/VARIANT) rescatados a GRAY: {k_pos}/{n_pos}** "
      f"({100 * k_pos / max(n_pos, 1):.0f} %; criterio ≥ 30 %). Tras el scorer: "
      f"{dict(Counter(fin3[pg & pos & resc]))}.")
    w(f"- `PRICE_GAP` DIFFERENT rescatados: {k_neg}/{n_neg}; UNSURE rescatados: {k_uns} "
      f"(de {int((pg & ~pos & ~neg).sum())}). Falsos ACCEPT nuevos: "
      f"{int(((fin3 == bd.ACCEPT) & (res['bands-v2vt']['final'] != bd.ACCEPT) & neg).sum())}.")
    ph = (res["bands-v2vt"]["rule_reason"] == "PHASH") & (df["placeholder_photo"] == 1).to_numpy()
    w(f"- `PHASH` con foto marcador: {int(ph.sum())} → bands-v3 {dict(Counter(res['bands-v3']['final_reason'][ph]))}.")
    w()
    JS["review"] = {"pack_rescued": [k_pos, n_pos], "different_rescued": [k_neg, n_neg], "unsure_rescued": k_uns,
                    "pack_final": dict(Counter(fin3[pg & pos & resc]))}


# =============================================================================
# 3. population of cv2.5
# =============================================================================
def cluster_maps(build: str, cat) -> tuple[dict, dict, dict]:
    """pid -> cluster; cluster -> (is_candidate, is_deliverable, rank_v2); cluster -> identities."""
    mem = {int(p): int(c) for p, c in q(
        "SELECT product_id, cluster_id FROM cluster_membership_v2 WHERE build_version = %s AND level = 'PRODUCT'",
        [build])}
    win = {int(c): (bool(ic), bool(dv), rv) for c, ic, dv, rv in q(
        "SELECT cluster_id, is_candidate, COALESCE(is_deliverable, FALSE), rank_v2 FROM winners_v2 "
        "WHERE build_version = %s", [build])}
    ident_of = dict(zip(cat.pids.tolist(), cat.identities.tolist()))
    ids: dict[int, set] = defaultdict(set)
    for pid, c in mem.items():
        i = ident_of.get(pid)
        if i is not None and i >= 0:
            ids[c].add(i)
    return mem, win, ids


def section_population(args, cat) -> None:
    b = args.build
    say("población: pares PRICE_GAP con la misma foto")
    n_pg = q("SELECT count(*) FROM pair_decisions WHERE build_version = %s AND band = 'REJECT' AND reason = 'PRICE_GAP'",
             [b])[0][0]
    rows = q(
        """SELECT d.pid_a, d.pid_b, d.supplier_a, d.supplier_b, d.p_same, c.visual_cos, c.phash_min_hamming,
                  c.price_ratio, c.title_cos_minilm, c.token_jaccard, c.title_core_equal
           FROM pair_decisions d JOIN candidate_pairs c ON c.pid_a = d.pid_a AND c.pid_b = d.pid_b
           WHERE d.build_version = %s AND d.band = 'REJECT' AND d.reason = 'PRICE_GAP'
             AND (c.visual_cos >= %s OR c.phash_min_hamming <= %s)""",
        [b, float(BANDS_V3["pack_visual_min"]), int(BANDS_V3["pack_phash_max"])])
    pg = pd.DataFrame(rows, columns=["pid_a", "pid_b", "supplier_a", "supplier_b", "p_same", "visual_cos",
                                     "phash_min_hamming", "price_ratio", "title_cos_minilm", "token_jaccard",
                                     "title_core_equal"])
    for c in ("p_same", "visual_cos", "phash_min_hamming", "price_ratio", "title_cos_minilm", "token_jaccard"):
        pg[c] = pd.to_numeric(pg[c], errors="coerce")
    pg["same_supplier"] = False
    na, nb = cat.node_of(pg["pid_a"].to_numpy()), cat.node_of(pg["pid_b"].to_numpy())
    pa = np.where(na >= 0, cat.price[np.clip(na, 0, None)], np.nan)
    pb = np.where(nb >= 0, cat.price[np.clip(nb, 0, None)], np.nan)
    pg["price_lo"] = np.fmin(pa, pb)
    pg = lcal.attach_context(pg, cat)
    res = {}
    for name, cfg in CONFIGS.items():
        bb, rr, na_ = lcal.rule_decisions(pg, cfg)
        p = pg["p_same"].to_numpy(dtype=np.float64)
        fb, fr, _ = lcal.final_bands(bb, rr, pg["same_supplier"].to_numpy(), p, ACC, REJ, no_accept=na_)
        res[name] = (bb, rr, fb, fr)
    resc = res["bands-v3"][1] == bd.R_GRAY_PACK_PRICE
    v2_ok = res["bands-v2vt"][1] == "PRICE_GAP"
    ratio = bd.pack_price_ratio(pg["price_ratio"], BANDS_V3["pack_price_ratio_band"])
    pack = pg["pack_signal"].to_numpy(dtype=bool)
    marker = (pg["placeholder_photo"] == 1).to_numpy()
    vis = pg["visual_cos"].to_numpy(dtype=np.float64)
    band = np.where(np.nan_to_num(vis, nan=0) >= 0.953, "visual ≥ 0.953",
                    np.where(np.nan_to_num(vis, nan=0) >= 0.93, "visual 0.93–0.953", "solo pHash ≤ 2"))
    fin = res["bands-v3"][2]
    pv = pg["p_same"].to_numpy(dtype=np.float64)
    would = resc & (np.nan_to_num(pv, nan=-1.0) >= ACC)  # the scorer would accept them without pack_price_blocks_scorer
    w(f"## 3. Población de `{b}`")
    w()
    w("### 3.1 `PRICE_GAP` → GRAY (`GRAY_PACK_PRICE`)")
    w()
    w(f"- `PRICE_GAP` en `{b}`: **{n_pg:,}** pares. Con la misma foto (visual ≥ {BANDS_V3['pack_visual_min']} o pHash ≤ "
      f"{BANDS_V3['pack_phash_max']}): {len(pg):,} (control: bands-v2vt los recalcula como `PRICE_GAP` "
      f"{int(v2_ok.sum()):,}).")
    w(f"- **Pasan a GRAY con bands-v3: {int(resc.sum()):,}** ({100 * resc.sum() / max(n_pg, 1):.2f} % de los "
      f"`PRICE_GAP`): por palabra de paquete {int((resc & pack & ~ratio).sum()):,}, por cociente en [8, 12] "
      f"{int((resc & ratio & ~pack).sum()):,}, por ambas {int((resc & pack & ratio).sum()):,}. No se rescatan por foto "
      f"marcador: {int((marker & (pack | ratio)).sum()):,}.")
    rows_t = []
    for bname in ("visual ≥ 0.953", "visual 0.93–0.953", "solo pHash ≤ 2"):
        m = band == bname
        rows_t.append([bname, int(m.sum()), int((m & resc).sum()), int((m & would).sum()),
                       int((m & resc & (fin == bd.ACCEPT)).sum()),
                       int((m & resc & (fin == bd.REJECT)).sum()), int((m & resc & (fin == bd.GRAY)).sum())])
    rows_t.append(["total", len(pg), int(resc.sum()), int(would.sum()), int((resc & (fin == bd.ACCEPT)).sum()),
                   int((resc & (fin == bd.REJECT)).sum()), int((resc & (fin == bd.GRAY)).sum())])
    w()
    table(["banda de la foto", "`PRICE_GAP` con misma foto", "→ GRAY (reglas v3)",
           "p ≥ 0.5 (el scorer los aceptaría)", "final ACCEPT", "final REJECT (p < 0.005)", "final GRAY"], rows_t)
    # judge cache over the rescued pairs
    rp = pg[resc]
    nj = 0
    if len(rp) and data.table_exists("pair_judgments"):
        nj = q("""SELECT count(DISTINCT (j.pid_a, j.pid_b)) FROM unnest(%s::bigint[], %s::bigint[]) AS s(a, b)
                  JOIN pair_judgments j ON j.pid_a = s.a AND j.pid_b = s.b""",
               [rp["pid_a"].astype("int64").tolist(), rp["pid_b"].astype("int64").tolist()])[0][0]
    w(f"- Veredictos del juez en caché para los rescatados (cualquier modelo): {nj:,} pares (el build solo usa "
      "`qwen3:8b` · `pj-v2`).")
    # examples
    ex = rp.assign(fin=fin[resc], reason=res["bands-v3"][3][resc]).sort_values("p_same", ascending=False)
    ex = ex.head(max(15, int(would.sum())))
    tmap = dict(zip(cat.pids.tolist(), cat.title.tolist()))
    pmap = dict(zip(cat.pids.tolist(), cat.price.tolist()))
    ex[["pid_a", "pid_b", "visual_cos", "phash_min_hamming", "price_ratio", "pack_signal", "p_same"]].to_csv(
        Path(args.out_dir) / "rescatados-p-alto.csv", index=False)
    rows_e = [[f"{r.pid_a}-{r.pid_b}", r.visual_cos, r.phash_min_hamming, 1 / r.price_ratio if r.price_ratio else None,
               "sí" if r.pack_signal else "", r.p_same, r.fin,
               f"{tmap.get(r.pid_a, '')[:30]} ({pmap.get(r.pid_a, float('nan')):,.0f}) ‖ "
               f"{tmap.get(r.pid_b, '')[:30]} ({pmap.get(r.pid_b, float('nan')):,.0f})"] for r in ex.itertuples()]
    w()
    w(f"Los {len(ex)} rescatados con más `p_same` (los {int(would.sum())} primeros tienen p ≥ 0.5: `pack_price_blocks_scorer` "
      "los deja GRAY; títulos y precio de hoy):")
    w()
    table(["par", "visual", "pHash", "cociente", "paquete", "p ps2", "final v3", "títulos (precio)"], rows_e)

    # --- who is touched: candidates / deliverables ---------------------------------------------------------------
    say("población: clústeres, candidatos y entregables")
    mem, win, ids = cluster_maps(b, cat)
    ident_of = dict(zip(cat.pids.tolist(), cat.identities.tolist()))

    def touched(sub: pd.DataFrame, final: np.ndarray):
        out = {"ACCEPT": set(), "GRAY": set()}
        drop = set()
        for (a, bb_, f) in zip(sub["pid_a"].tolist(), sub["pid_b"].tolist(), final.tolist()):
            ca, cb = mem.get(a), mem.get(bb_)
            if ca is None or cb is None or ca == cb or f not in out:
                continue
            for c, other, oc in ((ca, bb_, cb), (cb, a, ca)):
                wv = win.get(c)
                if not wv or not wv[0]:
                    continue
                if ident_of.get(other) in ids.get(c, set()):
                    continue  # the other listing is of an identity already in the cluster
                out[f].add(c)
                if f == "ACCEPT" and len(ids.get(c, set()) | ids.get(oc, set())) >= 3:
                    drop.add(c)
        return out, drop

    tch, drop = touched(rp, fin[resc])

    def split(cs):
        d = [c for c in cs if win.get(c, (0, 0, None))[1]]
        top = [c for c in d if (win[c][2] or 10**9) <= 100]
        return len(cs), len(d), len(top)

    rows_c = [[f"par rescatado que acaba {k}", *split(v)] for k, v in tch.items()]
    rows_c.append(["… ACCEPT que llevaría el clúster a ≥ 3 identidades (dejaría de ser candidato)", *split(drop)])
    w()
    w("Candidatos y entregables de `cv2.5` que tocan los pares rescatados (el otro listado está en otro clúster y es de "
      "otra identidad). Conteo de contacto, no un rebuild: un par GRAY entra como duplicado pendiente con q = `p_same` "
      "y baja P(S ≤ 2); un ACCEPT fusiona los clústeres.")
    w()
    table(["efecto", "candidatos", "entregables", "del top-100"], rows_c)
    JS["price_gap"] = {"n_price_gap": int(n_pg), "same_photo": len(pg), "rescued": int(resc.sum()),
                       "by_pack_only": int((resc & pack & ~ratio).sum()), "by_ratio_only": int((resc & ratio & ~pack).sum()),
                       "by_both": int((resc & pack & ratio).sum()), "marker_not_rescued": int((marker & (pack | ratio)).sum()),
                       "final": dict(Counter(fin[resc])), "judge_cached": int(nj), "would_accept": int(would.sum()),
                       "touched": {k: split(v) for k, v in tch.items()}, "drop": split(drop)}

    # --- placeholder guard on the ACCEPT edges ---------------------------------------------------------------------
    say("población: aristas ACCEPT con foto marcador")
    acc = pd.DataFrame(q(
        """SELECT pid_a, pid_b, reason, band_source, p_same FROM pair_decisions
           WHERE build_version = %s AND band = 'ACCEPT' AND NOT same_supplier""", [b]),
        columns=["pid_a", "pid_b", "reason", "band_source", "p_same"])
    ph = cat.placeholder_image
    na, nb = cat.node_of(acc["pid_a"].to_numpy()), cat.node_of(acc["pid_b"].to_numpy())
    mk = ((na >= 0) & ph[np.clip(na, 0, None)]) | ((nb >= 0) & ph[np.clip(nb, 0, None)])
    acc["marker"] = mk
    stopped = set(BANDS_V3["placeholder_photo_guard"])
    rule_stop = mk & acc["reason"].isin(stopped).to_numpy() & (acc["band_source"] == bd.SRC_RULES).to_numpy()
    scorer_stop = mk & (acc["reason"] == bd.R_SCORER_ACCEPT).to_numpy()
    p = pd.to_numeric(acc["p_same"], errors="coerce").to_numpy(dtype=np.float64)
    after = np.where(np.nan_to_num(p, nan=1.0) < REJ, "REJECT", "GRAY")
    w()
    w("### 3.2 Guarda de foto marcador sobre las aristas ACCEPT")
    w()
    rows_r = []
    for reason, g in acc[mk].groupby("reason"):
        rows_r.append([f"`{reason}`", int((acc["reason"] == reason).sum()), len(g),
                       "sí" if reason in stopped else ("sí (scorer)" if reason == bd.R_SCORER_ACCEPT else "no")])
    table(["motivo del ACCEPT en cv2.5", "aristas ACCEPT entre proveedores", "con foto marcador", "bands-v3 lo detiene"],
          rows_r)
    stop_all = rule_stop | scorer_stop
    w(f"- Aristas que bands-v3 deja de aceptar: **{int(stop_all.sum()):,}** (`PHASH`/`VISUAL_HIGH` de reglas "
      f"{int(rule_stop.sum()):,} → `GRAY_PLACEHOLDER_PHOTO`; `SCORER_ACCEPT` {int(scorer_stop.sum()):,} → GRAY). Tras el "
      f"scorer (no puede aceptarlas): { {str(k): v for k, v in Counter(after[stop_all].tolist()).items()} }.")
    inside = defaultdict(int)
    for a, bb_, s in zip(acc["pid_a"].tolist(), acc["pid_b"].tolist(), stop_all.tolist()):
        if s and mem.get(a) is not None and mem.get(a) == mem.get(bb_):
            inside[mem[a]] += 1
    cl = list(inside)
    n_cand = sum(1 for c in cl if win.get(c, (0, 0, None))[0])
    n_del = sum(1 for c in cl if win.get(c, (0, 0, None))[1])
    n_sat = sum(1 for c in cl if len(ids.get(c, set())) >= 3)
    w(f"- Clústeres de `{b}` que contienen una de esas aristas (podrían partirse): {len(cl):,}; de ellos candidatos "
      f"{n_cand:,}, entregables {n_del:,} y con ≥ 3 identidades {n_sat:,} (si se parten pueden aparecer candidatos "
      "nuevos: cota, sin rebuild).")
    w()
    JS["placeholder_edges"] = {"accept_with_marker": int(mk.sum()), "by_reason": {r: int(v) for r, v in
                                                                                   Counter(acc["reason"][mk]).items()},
                               "stopped_rules": int(rule_stop.sum()), "stopped_scorer": int(scorer_stop.sum()),
                               "after_scorer": {str(k): v for k, v in Counter(after[stop_all].tolist()).items()},
                               "clusters": len(cl),
                               "clusters_candidates": n_cand, "clusters_deliverables": n_del,
                               "clusters_ge3_identities": n_sat}


# =============================================================================
# 4. ranking-v2m over the deliverables of the build
# =============================================================================
def section_ranking(args) -> None:
    b = args.build
    say("ranking-v2m: compuerta sin_foto sobre los entregables")
    dl = q("SELECT cluster_id, rank_v2 FROM winners_v2 WHERE build_version = %s AND is_deliverable", [b])
    ids = [int(c) for c, _ in dl]
    rank = {int(c): r for c, r in dl}
    v2, v2m = rk.get_ranking(rk.RANKING_V2), rk.get_ranking(rk.RANKING_V2M)
    feats = rk.load_value_features(b, ids, v2m)
    newly, rep_marker, any_marker, other_fail = [], 0, 0, 0
    for cid, f in feats.items():
        f2 = dataclasses.replace(f, listings=list(f.listings))
        f2.finalize(v2)
        g2, g2m = rk.value_gate(f2, v2), rk.value_gate(f, v2m)
        if f.n_photo_placeholders:
            any_marker += 1
        rep = next((x for x in f.listings if x.product_id == f.representative_product_id), None)
        if rep is not None and rep.photo_placeholder:
            rep_marker += 1
        if g2:
            other_fail += 1
        if rk.REASON_PHOTO in g2m and rk.REASON_PHOTO not in g2:
            newly.append(cid)
    newly.sort(key=lambda c: rank.get(c) or 10**9)
    top100 = [c for c in newly if (rank.get(c) or 10**9) <= 100]
    w("## 4. Compuerta `sin_foto` de `ranking-v2m` sobre los entregables de `cv2.5`")
    w()
    w(f"- Entregables de `{b}` (`ranking-v2`): {len(ids):,}; con algún listado de foto principal marcador: "
      f"{any_marker:,}; con el listado representativo marcador: {rep_marker:,} (la auditoría contó 240 con la regla "
      "H-152 sobre el representativo).")
    w(f"- **Dejarían de ser entregables con `ranking-v2m` (todas sus fotos son marcador): {len(newly):,}**, "
      f"{len(top100)} de ellos en el top-100. (Con los listados de hoy, {other_fail:,} entregables ya fallarían otra "
      "regla de la compuerta por cambios de precio/stock desde la escritura: no se cuentan.)")
    w()
    rows = []
    for c in newly[:20]:
        f = feats[c]
        rows.append([rank.get(c), c, (f.canonical_title or "")[:40], f.n_listings, f.n_photo_placeholders,
                     (f.representative.image_url if f.representative else "")[-60:]])
    table(["rank_v2", "cluster", "título", "listados", "con marcador", "foto principal (final de la URL)"], rows)
    JS["ranking_v2m"] = {"deliverables": len(ids), "with_marker_listing": any_marker, "rep_marker": rep_marker,
                         "excluded": len(newly), "excluded_top100": len(top100), "excluded_clusters": newly[:200]}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--build", default="cv2.5")
    ap.add_argument("--created-before", default=CUTOFF)
    ap.add_argument("--oof-csv", default=str(ROOT / "docs" / "evidencia" / "calibracion" / "scorer-cv-oof.csv"))
    ap.add_argument("--batches-dir", default=str(ROOT / "docs" / "evidencia" / "etiquetas-claude" / "batches"))
    ap.add_argument("--out-dir", default=str(ROOT / "docs" / "evidencia" / "bands-v3"))
    ap.add_argument("--skip", default="", help="secciones a saltar: labels,review,population,ranking")
    args = ap.parse_args()
    skip = {s.strip() for s in args.skip.split(",") if s.strip()}
    Path(args.out_dir).mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    read_only()
    say("catálogo del universo y fotos marcador")
    cat = data.load_catalog(created_before=datetime.fromisoformat(args.created_before))
    data.apply_supplier_identity(cat, "sg-v1")
    ph_info = data.attach_placeholder_images(cat)
    now = datetime.now().astimezone()
    w("# `bands-v3` frente a `bands-v2vt`: etiquetas, revisión de la auditoría y población de `cv2.5`")
    w()
    w(f"- Generado por `py scripts/bands_v3_eval_report.py --build {args.build}` el {now:%Y-%m-%d %H:%M} (UTC{now:%z}); "
      "BD `mse_dev` en sesión `READ ONLY`; nada se escribió.")
    w(f"- Universo de `{args.build}`: {len(cat):,} listados activos vendibles creados hasta {args.created_before}; "
      f"identidades `sg-v1`.")
    w(f"- Fotos principales marcador (`image_duplicates.placeholder_main_images`): **{ph_info['placeholder_images']:,}** "
      f"listados, por motivo {ph_info['by_reason']} (`url` = nombre de archivo; `archivo_pequeno` < 3 KB; "
      "`hash_conocido`; `hash_compartido` = pHash exacto en ≥ 6 productos con títulos incoherentes).")
    w()
    JS["placeholders"] = ph_info
    if "labels" not in skip:
        section_labels(args, cat)
    if "review" not in skip:
        section_review(args, cat)
    if "population" not in skip:
        section_population(args, cat)
    if "ranking" not in skip:
        section_ranking(args)
    w(f"_Tiempo: {time.perf_counter() - t0:.0f} s._")
    out = Path(args.out_dir)
    (out / "informe-bands-v3.md").write_text("\n".join(OUT) + "\n", encoding="utf-8")
    (out / "informe-bands-v3.json").write_text(json.dumps(JS, ensure_ascii=False, indent=1, default=str),
                                              encoding="utf-8")
    say(f"informe -> {out / 'informe-bands-v3.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
