"""Auditoría 2 · «vecino visual» frente a «mismo producto», con las 600 etiquetas CLAUDE (agente-arquitectura).

    py scripts/analysis/auditoria2_vecinos.py

Solo lectura. Escribe ``docs/evidencia/auditoria-pipeline-2/vecinos-etiquetas.md`` y ``.json``.

Qué mide:

1. Para cada par etiquetado, el coseno visual **exacto** entre centroides SigLIP (``product_embeddings``, pgvector
   ``<=>``; también para los 171 pares que el rebuild de pares ya no contiene) y la etiqueta por banda de coseno,
   en todas las colas y en las muestras de probabilidad (``gray`` = uniforme en visual [0.80, 0.95) de los pares
   candidatos de la noche; ``random`` = uniforme en todos los pares candidatos).
2. Si el concepto (``product_concepts``: ``concept_key``, dominio, tipo de objeto) separa «parecido» de «igual».
3. Señales de **vecindario** (lo que pide el dueño: el contexto de los k vecinos visuales), calculadas sobre los
   pares candidatos actuales entre proveedores (``candidate_pairs``, build de 145k productos):
   * ``r10`` = media de los 10 cosenos visuales más altos del producto hacia **otros** proveedores (densidad local
     de parecidos; los huecos se rellenan con 0.78, el mínimo de recuperación);
   * ``n90`` = vecinos de otros proveedores con coseno ≥ 0.90;
   * ``csls`` = 2·cos − r10_a − r10_b (Conneau et al. 2018: similitud corregida por «hubness»);
   * ``gap`` = cos − max(r10_a, r10_b) (cuánto sobresale b del fondo de la categoría de a);
   * ``rank`` = puesto de b entre los vecinos de otros proveedores de a (y viceversa); ``mrank`` = el peor de los dos;
   * ``snn`` = vecinos compartidos (Jaccard de las listas de vecinos visuales de otros proveedores).
   Con cada señal, AUC entre SAME/VARIANT y DIFFERENT en la zona difícil (visual ≥ 0.78) y en [0.85, 0.953).
4. Densidad de parecidos en la población del build: cuántos vecinos visuales de otro proveedor ≥ 0.85 / 0.90 /
   0.93 / 0.953 tiene cada listado del universo de ``cv2.5`` y cuántos serían el mismo producto según las tasas
   por banda de la muestra ``gray``.
"""

from __future__ import annotations

import math
import sys
from collections import defaultdict

import numpy as np
import pandas as pd

from auditoria2_common import BUILD, IDENTITY_VERSION, ROOT, Report, prop, q  # noqa: E402

from saturation_engine.services import label_calibration as lcal  # noqa: E402

BANDS = [(-1.0, 0.78, "< 0.78"), (0.78, 0.85, "0.78–0.85"), (0.85, 0.90, "0.85–0.90"), (0.90, 0.93, "0.90–0.93"),
         (0.93, 0.953, "0.93–0.953"), (0.953, 1.01, "≥ 0.953")]
POS, NEG = ("SAME", "VARIANT"), ("DIFFERENT",)


def band_of(v: float) -> str:
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return "sin visual"
    for lo, hi, name in BANDS:
        if lo <= v < hi:
            return name
    return "≥ 0.953"


def load_frame() -> pd.DataFrame:
    df = lcal.load_label_frame(batches_dir=ROOT / "docs" / "evidencia" / "etiquetas-claude" / "batches")
    a, b = df["pid_a"].astype("int64").tolist(), df["pid_b"].astype("int64").tolist()
    rows = q(
        f"""
        SELECT s.a, s.b,
               1 - (ea.embedding_visual <=> eb.embedding_visual) AS vis,
               1 - (ta.emb_minilm <=> tb.emb_minilm) AS t_minilm,
               1 - (ta.emb_bge <=> tb.emb_bge) AS t_bge,
               ca.concept_key, cb.concept_key, ca.dominio_uso, cb.dominio_uso,
               lower(trim(ca.tipo_objeto)), lower(trim(cb.tipo_objeto)), ca.source, cb.source,
               COALESCE(ga.group_id, pa.supplier_id), COALESCE(gb.group_id, pb.supplier_id),
               cp.id IS NOT NULL, cp.rank_visual, cp.mutual_visual, cp.lanes, cp.title_core_equal,
               ps.p_same, pa.title, pb.title
        FROM unnest(%s::bigint[], %s::bigint[]) AS s(a, b)
        JOIN products pa ON pa.product_id = s.a
        JOIN products pb ON pb.product_id = s.b
        LEFT JOIN product_embeddings ea ON ea.product_id = s.a
        LEFT JOIN product_embeddings eb ON eb.product_id = s.b
        LEFT JOIN product_title_embeddings ta ON ta.product_id = s.a
        LEFT JOIN product_title_embeddings tb ON tb.product_id = s.b
        LEFT JOIN product_concepts ca ON ca.product_id = s.a
        LEFT JOIN product_concepts cb ON cb.product_id = s.b
        LEFT JOIN supplier_groups ga ON ga.supplier_id = pa.supplier_id AND ga.version = '{IDENTITY_VERSION}'
        LEFT JOIN supplier_groups gb ON gb.supplier_id = pb.supplier_id AND gb.version = '{IDENTITY_VERSION}'
        LEFT JOIN candidate_pairs cp ON cp.pid_a = s.a AND cp.pid_b = s.b
        LEFT JOIN pair_scores ps ON ps.pid_a = s.a AND ps.pid_b = s.b AND ps.model_version = 'ps2'
        """,
        [a, b],
    )
    cols = ["pid_a", "pid_b", "vis", "t_minilm", "t_bge", "ka", "kb", "da", "db", "ta", "tb", "srca", "srcb",
            "ida", "idb", "in_cp", "rank_visual", "mutual_visual", "lanes", "title_core_equal", "p_same",
            "title_a", "title_b"]
    ext = pd.DataFrame(rows, columns=cols)
    for c in ("vis", "t_minilm", "t_bge", "p_same"):
        ext[c] = pd.to_numeric(ext[c], errors="coerce")
    out = df.merge(ext, on=["pid_a", "pid_b"], how="left")
    out["band"] = out["vis"].map(band_of)
    out["lote"] = np.where(out["batch"] == "b03", "b03 (cv2.5)", "b01–b02 (noche)")
    out["same_identity"] = out["ida"] == out["idb"]

    def rel(r) -> str:
        if pd.isna(r["ka"]) or pd.isna(r["kb"]) or not r["ka"] or not r["kb"]:
            return "sin concepto en algún lado"
        if r["ka"] == r["kb"]:
            return "mismo concept_key"
        if r["da"] == r["db"] and not pd.isna(r["ta"]) and r["ta"] and r["ta"] == r["tb"]:
            return "mismo dominio y tipo, otra clave"
        if r["da"] == r["db"]:
            return "mismo dominio, otro tipo"
        return "dominio distinto"

    out["concept_rel"] = out.apply(rel, axis=1)
    return out


def neighbourhood(pids: list[int]) -> dict[int, list[tuple[int, float]]]:
    """Vecinos visuales de otros proveedores (pares candidatos actuales) de cada pid, ordenados por coseno."""
    nb: dict[int, list[tuple[int, float]]] = defaultdict(list)
    for chunk in range(0, len(pids), 400):
        ids = pids[chunk:chunk + 400]
        rows = q(
            """
            SELECT cp.pid_a, cp.pid_b, cp.visual_cos, cp.supplier_b FROM candidate_pairs cp
            WHERE cp.pid_a = ANY(%s) AND NOT cp.same_supplier AND cp.visual_cos IS NOT NULL
            UNION ALL
            SELECT cp.pid_b, cp.pid_a, cp.visual_cos, cp.supplier_a FROM candidate_pairs cp
            WHERE cp.pid_b = ANY(%s) AND NOT cp.same_supplier AND cp.visual_cos IS NOT NULL
            """,
            [ids, ids],
        )
        for me, other, v, sup in rows:
            nb[int(me)].append((int(other), float(v), int(sup) if sup is not None else None))
    for k in nb:
        nb[k].sort(key=lambda t: -t[1])
    return nb


def attach_neighbourhood(df: pd.DataFrame) -> pd.DataFrame:
    pids = sorted(set(df["pid_a"].astype(int)) | set(df["pid_b"].astype(int)))
    nb = neighbourhood(pids)

    sup_of = dict(q("SELECT product_id, supplier_id FROM products WHERE product_id = ANY(%s)", [pids]))

    def same_sup_close(p: int, other: int, t: float = 0.85) -> int:
        """Listings of ``other``'s supplier among p's neighbours with cosine >= t (one-to-one test, proposal g)."""
        s = sup_of.get(other)
        return sum(1 for _, v, sp in nb.get(p, []) if sp == s and v >= t)

    def r10(p: int) -> float:
        vals = [v for _, v, _ in nb.get(p, [])[:10]]
        vals += [0.78] * (10 - len(vals))
        return float(np.mean(vals))

    def n_ge(p: int, t: float) -> int:
        return sum(1 for _, v, _ in nb.get(p, []) if v >= t)

    def rank_of(p: int, other: int, v: float) -> int:
        lst = nb.get(p, [])
        for i, (o, _, _) in enumerate(lst):
            if o == other:
                return i + 1
        # not in the list (pair not retrieved, or retrieved only by a title lane): rank by cosine
        return 1 + sum(1 for _, x, _ in lst if x > v) if not math.isnan(v) else 999

    def snn(a: int, b: int, k: int = 50) -> float:
        na = {o for o, _, _ in nb.get(a, [])[:k]} - {b}
        nbb = {o for o, _, _ in nb.get(b, [])[:k]} - {a}
        return len(na & nbb) / len(na | nbb) if (na | nbb) else 0.0

    recs = []
    for r in df.itertuples(index=False):
        a, b, v = int(r.pid_a), int(r.pid_b), float(r.vis) if pd.notna(r.vis) else float("nan")
        ra, rb = r10(a), r10(b)
        rk_a, rk_b = rank_of(a, b, v), rank_of(b, a, v)
        recs.append({
            "pid_a": a, "pid_b": b, "r10_a": ra, "r10_b": rb, "n90_a": n_ge(a, 0.90), "n90_b": n_ge(b, 0.90),
            "n85_max": max(n_ge(a, 0.85), n_ge(b, 0.85)),
            "csls": (2 * v - ra - rb) if not math.isnan(v) else float("nan"),
            "gap": (v - max(ra, rb)) if not math.isnan(v) else float("nan"),
            "rank_ab": rk_a, "rank_ba": rk_b, "mrank": max(rk_a, rk_b), "snn": snn(a, b),
            "same_sup_close": max(same_sup_close(a, b), same_sup_close(b, a)),
        })
    return df.merge(pd.DataFrame(recs), on=["pid_a", "pid_b"], how="left")


def counts(g: pd.DataFrame) -> tuple[int, int, int, int, int]:
    s = int((g["label"] == "SAME").sum())
    va = int((g["label"] == "VARIANT").sum())
    d = int((g["label"] == "DIFFERENT").sum())
    u = int((g["label"] == "UNSURE").sum())
    return s, va, d, u, len(g)


def main() -> int:
    rep = Report("vecinos-etiquetas", "Auditoría 2 · vecino visual frente a mismo producto (etiquetas CLAUDE b01–b03)",
                 "py scripts/analysis/auditoria2_vecinos.py")
    df = load_frame()
    df = attach_neighbourhood(df)
    dec = df[df["y"] >= 0].copy()
    rep.data["n_labels"] = int(len(df))
    rep.data["n_decided"] = int(len(dec))
    rep.data["origins"] = df["origin"].value_counts().to_dict()
    rep.data["in_candidate_pairs_now"] = {
        "all": int(df["in_cp"].sum()),
        "positives": int(dec[dec["y"] == 1]["in_cp"].sum()), "n_positives": int((dec["y"] == 1).sum()),
        "different": int(dec[dec["y"] == 0]["in_cp"].sum()), "n_different": int((dec["y"] == 0).sum()),
    }

    # ---------------------------------------------------------------- 1. etiqueta por banda de coseno visual
    rep.w("## 1. Etiqueta por banda de coseno visual (centroide SigLIP, calculado en la BD)")
    rep.w("")
    rep.w("Positivo = SAME o VARIANT; UNSURE fuera del denominador. Intervalo de Wilson al 95 %.")
    rep.w("")
    order = [b[2] for b in BANDS] + ["sin visual"]
    tab = []
    by_band = {}
    for bname in order:
        g = df[df["band"] == bname]
        if not len(g):
            continue
        s, va, d, u, n = counts(g)
        by_band[bname] = {"same": s, "variant": va, "different": d, "unsure": u, "n": n}
        tab.append([bname, n, s, va, d, u, prop(s + va, s + va + d)])
    rep.w("### 1.1 Todas las colas (sesgadas: `winners` e `intra` buscan pares difíciles)")
    rep.w("")
    rep.table(["visual", "pares", "SAME", "VARIANT", "DIFFERENT", "UNSURE", "P(mismo producto)"], tab)
    rep.data["by_band_all"] = by_band

    sections = [
        ("candidate_pairs:gray", None, "gray", "1.2 Cola `gray` (muestra uniforme de los pares candidatos con visual en "
         "[0.80, 0.95): b01–b02 sobre los pares de la noche, 26k productos; b03 sobre los pares de `cv2.5`, 145k): "
         "estimación sin sesgo por banda"),
        ("candidate_pairs:gray", "b01–b02 (noche)", "gray_noche", "1.2a Cola `gray`, solo b01–b02 (pares de la noche)"),
        ("candidate_pairs:gray", "b03 (cv2.5)", "gray_cv25", "1.2b Cola `gray`, solo b03 (pares actuales, 145k productos)"),
        ("pair_decisions:winner_neighbor", "b01–b02 (noche)", "winners_cv23",
         "1.3a Cola `winners`: vecinos pendientes (GRAY/ACCEPT) de los candidatos de `cv2.3` (b01–b02)"),
        ("pair_decisions:winner_neighbor", "b03 (cv2.5)", "winners_cv25",
         "1.3b Cola `winners`: vecinos pendientes (GRAY/ACCEPT) de los candidatos de `cv2.5` (b03)"),
        ("candidate_pairs:random", None, "random", "1.4 Cola `random` (uniforme en todos los pares candidatos de la noche)"),
    ]
    for origin, lote, key, title in sections:
        g0 = df[df["origin"] == origin]
        if lote is not None:
            g0 = g0[g0["lote"] == lote]
        tab, dd = [], {}
        for bname in order:
            g = g0[g0["band"] == bname]
            if not len(g):
                continue
            s, va, d, u, n = counts(g)
            dd[bname] = {"pos": s + va, "different": d, "unsure": u, "n": n}
            tab.append([bname, n, s + va, d, u, prop(s + va, s + va + d)])
        s, va, d, u, n = counts(g0)
        tab.append(["**total**", n, s + va, d, u, prop(s + va, s + va + d)])
        rep.w(f"### {title}")
        rep.w("")
        rep.table(["visual", "pares", "SAME+VARIANT", "DIFFERENT", "UNSURE", "P(mismo producto)"], tab)
        rep.data[f"by_band_{key}"] = dd

    # ---------------------------------------------------------------- 2. concepto
    rep.w("## 2. ¿El concepto separa «parecido» de «igual»?")
    rep.w("")
    rep.w("`concept_key` = concepto canónico (`dominio|slug`); «tipo» = `tipo_objeto` normalizado. Solo pares "
          "decididos (sin UNSURE).")
    rep.w("")
    vb = {"sin visual": "sin visual"}

    def vb3(v):
        if pd.isna(v):
            return "sin visual"
        return "< 0.85" if v < 0.85 else ("0.85–0.90" if v < 0.90 else "≥ 0.90")

    dec["vb3"] = dec["vis"].map(vb3)
    rels = ["mismo concept_key", "mismo dominio y tipo, otra clave", "mismo dominio, otro tipo", "dominio distinto",
            "sin concepto en algún lado"]
    tab, dd = [], {}
    for rl in rels:
        row = [rl]
        g1 = dec[dec["concept_rel"] == rl]
        for b3 in ["< 0.85", "0.85–0.90", "≥ 0.90", "sin visual"]:
            g = g1[g1["vb3"] == b3]
            k, n = int((g["y"] == 1).sum()), len(g)
            row.append(f"{k}/{n}" if n else "—")
            dd[f"{rl}|{b3}"] = [k, n]
        k, n = int((g1["y"] == 1).sum()), len(g1)
        row.append(prop(k, n))
        tab.append(row)
    rep.table(["relación de concepto", "visual < 0.85", "0.85–0.90", "≥ 0.90", "sin visual", "total P(mismo)"], tab)
    rep.data["concept_rel"] = dd
    pos_c = dec[(dec["y"] == 1) & (dec["concept_rel"] != "sin concepto en algún lado")]
    rep.data["positives_with_concept"] = int(len(pos_c))
    rep.data["positives_same_key"] = int((pos_c["concept_rel"] == "mismo concept_key").sum())
    rep.data["positives_other_domain"] = int((pos_c["concept_rel"] == "dominio distinto").sum())
    rep.w(f"- De los {len(pos_c)} positivos con concepto en los dos lados, **{rep.data['positives_same_key']}** "
          f"comparten `concept_key` ({100 * rep.data['positives_same_key'] / max(1, len(pos_c)):.0f} %) y "
          f"**{rep.data['positives_other_domain']}** tienen dominios distintos: como filtro duro (bloqueo), el "
          "concepto perdería esos pares.")
    hi = dec[dec["vb3"] == "≥ 0.90"]
    hs = hi[hi["concept_rel"] == "mismo concept_key"]
    ho = hi[(hi["concept_rel"] != "mismo concept_key")]
    rep.w(f"- Con visual ≥ 0.90: mismo `concept_key` {prop(int((hs['y'] == 1).sum()), len(hs))}; el resto "
          f"(otra clave o sin concepto) {prop(int((ho['y'] == 1).sum()), len(ho))}.")
    rep.w("")
    # gray only (probability sample)
    gg = dec[dec["origin"] == "candidate_pairs:gray"]
    tab = []
    for rl in rels:
        g1 = gg[gg["concept_rel"] == rl]
        tab.append([rl, len(g1), prop(int((g1["y"] == 1).sum()), len(g1))])
    rep.w("Solo la cola `gray` (visual [0.80, 0.95), muestra de probabilidad):")
    rep.w("")
    rep.table(["relación de concepto", "pares", "P(mismo producto)"], tab)
    rep.data["coverage_concept_both"] = {
        o: int(((df["origin"] == o) & df["ka"].notna() & df["kb"].notna()).sum()) for o in df["origin"].unique()}

    # ---------------------------------------------------------------- 3. señales de vecindario
    rep.w("## 3. Señales de vecindario: ¿sobresale b del fondo de parecidos de a?")
    rep.w("")
    rep.w("AUC (SAME/VARIANT frente a DIFFERENT; 0.5 = azar). `mrank` y `n85_max` se invierten (menor = más "
          "parecido). La zona difícil es visual ≥ 0.78 con los dos embeddings; «ambigua» = visual en [0.85, 0.953), "
          "donde las reglas no deciden solas.")
    rep.w("")
    dec["neg_mrank"] = -dec["mrank"].astype(float)
    dec["neg_n85"] = -dec["n85_max"].astype(float)
    dec["same_key"] = (dec["concept_rel"] == "mismo concept_key").astype(float)
    dec["vis_plus_key"] = dec["vis"] + 0.05 * dec["same_key"]
    dec["csls_plus_key"] = dec["csls"] + 0.10 * dec["same_key"]
    sig = [("vis", "coseno visual (lo que usan las bandas)"), ("t_bge", "coseno de título bge-m3"),
           ("p_same", "`p_same` de `ps2` (pares con puntuación)"), ("csls", "CSLS = 2·cos − r10_a − r10_b"),
           ("gap", "gap = cos − max(r10_a, r10_b)"), ("neg_mrank", "rango mutuo (−max(rango a→b, b→a))"),
           ("snn", "vecinos compartidos (Jaccard top-50)"), ("neg_n85", "−(vecinos ≥ 0.85 del lado más denso)"),
           ("same_key", "mismo `concept_key` (0/1)"), ("vis_plus_key", "visual + 0.05·mismo concepto"),
           ("csls_plus_key", "CSLS + 0.10·mismo concepto")]
    zones = {
        "difícil (visual ≥ 0.78)": dec[dec["vis"] >= 0.78],
        "ambigua (0.85 ≤ visual < 0.953)": dec[(dec["vis"] >= 0.85) & (dec["vis"] < 0.953)],
        "cola gray (probabilística)": dec[dec["origin"] == "candidate_pairs:gray"],
    }
    tab = []
    aucs = {}
    for col, name in sig:
        row = [name]
        for zn, zdf in zones.items():
            ok = zdf[pd.notna(zdf[col])]
            a = lcal.auc(ok["y"].to_numpy(), ok[col].to_numpy(dtype=float)) if len(ok) else float("nan")
            aucs[f"{col}|{zn}"] = {"auc": a, "n": int(len(ok)), "pos": int((ok["y"] == 1).sum())}
            row.append(f"{a:.3f} (n={len(ok)}, +{int((ok['y'] == 1).sum())})" if not math.isnan(a) else "—")
        tab.append(row)
    rep.table(["señal", *zones.keys()], tab)
    rep.data["auc"] = aucs

    # rank table: P(pos | mutual rank) in hard zone
    hz = dec[dec["vis"] >= 0.85]
    tab = []
    rk = {}
    for lo, hi_, name in [(1, 1, "1 (mutuo 1.º)"), (2, 3, "2–3"), (4, 10, "4–10"), (11, 50, "11–50"), (51, 10**9, "> 50 / fuera")]:
        g = hz[(hz["mrank"] >= lo) & (hz["mrank"] <= hi_)]
        k, n = int((g["y"] == 1).sum()), len(g)
        rk[name] = [k, n]
        tab.append([name, n, prop(k, n)])
    rep.w("### 3.1 Rango mutuo con visual ≥ 0.85 (¿b es de los primeros vecinos de a **y** a de los de b?)")
    rep.w("")
    rep.table(["rango mutuo (peor de los dos lados)", "pares", "P(mismo producto)"], tab)
    rep.data["mutual_rank_ge085"] = rk

    tab = []
    dn = {}
    for lo, hi_, name in [(0, 2, "0–2 vecinos ≥ 0.85"), (3, 10, "3–10"), (11, 30, "11–30"), (31, 10**9, "> 30")]:
        g = hz[(hz["n85_max"] >= lo) & (hz["n85_max"] <= hi_)]
        k, n = int((g["y"] == 1).sum()), len(g)
        dn[name] = [k, n]
        tab.append([name, n, prop(k, n)])
    rep.w("### 3.2 Densidad de parecidos (lado más denso) con visual ≥ 0.85")
    rep.w("")
    rep.table(["vecinos de otros proveedores ≥ 0.85", "pares", "P(mismo producto)"], tab)
    rep.data["density_ge085"] = dn

    tab = []
    oo = {}
    for lo, hi_, name in [(0, 1, "0–1 (el vecino es el único de su proveedor)"), (2, 3, "2–3"), (4, 10**9, "≥ 4")]:
        g = hz[(hz["same_sup_close"] >= lo) & (hz["same_sup_close"] <= hi_)]
        k, n = int((g["y"] == 1).sum()), len(g)
        oo[name] = [k, n]
        tab.append([name, n, prop(k, n)])
    rep.w("### 3.2b Uno-a-uno por proveedor (propuesta g), visual ≥ 0.85: listados del proveedor de b que están entre "
          "los vecinos ≥ 0.85 de a (máximo de los dos lados)")
    rep.w("")
    rep.table(["listados del otro proveedor cerca", "pares", "P(mismo producto)"], tab)
    rep.data["one_to_one_ge085"] = oo

    # CSLS thresholds as a rule
    tab = []
    cs = {}
    for t in (0.00, 0.03, 0.05, 0.08, 0.10, 0.15):
        g = dec[(dec["vis"] >= 0.85) & (dec["gap"] >= t)]
        k, n = int((g["y"] == 1).sum()), len(g)
        tp = int((dec[(dec["vis"] >= 0.85)]["y"] == 1).sum())
        cs[t] = [k, n, tp]
        tab.append([f"gap ≥ {t:.2f}", n, prop(k, n), f"{k}/{tp}"])
    rep.w("### 3.3 Regla «sobresale del fondo»: visual ≥ 0.85 y gap ≥ t")
    rep.w("")
    rep.table(["regla", "pares aceptados", "precisión", "recobrado (positivos con visual ≥ 0.85)"], tab)
    rep.data["gap_rule"] = cs

    # 3.4 combined model with cross-validation: do neighbourhood / concept features add to the visual cosine?
    from sklearn.linear_model import LogisticRegression
    from sklearn.model_selection import StratifiedKFold

    zone = dec[(dec["vis"] >= 0.78)].copy()
    zone["l_mrank"] = np.log1p(zone["mrank"].clip(upper=200).astype(float))
    zone["l_n85"] = np.log1p(zone["n85_max"].astype(float))
    zone["t_bge_f"] = zone["t_bge"].fillna(zone["t_bge"].median())
    feats = {
        "visual": ["vis"],
        "visual + título": ["vis", "t_bge_f"],
        "visual + vecindario (rango mutuo, densidad, SNN, gap)": ["vis", "l_mrank", "l_n85", "snn", "gap"],
        "visual + título + vecindario": ["vis", "t_bge_f", "l_mrank", "l_n85", "snn", "gap"],
        "visual + título + vecindario + concepto": ["vis", "t_bge_f", "l_mrank", "l_n85", "snn", "gap", "same_key"],
    }
    y = zone["y"].to_numpy()
    tab, lr = [], {}
    for name, cols in feats.items():
        X = zone[cols].to_numpy(dtype=float)
        oof = np.zeros(len(zone))
        for seed in range(5):
            skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=seed)
            for tr, te in skf.split(X, y):
                m = LogisticRegression(max_iter=2000, C=1.0)
                mu, sd = X[tr].mean(0), X[tr].std(0) + 1e-9
                m.fit((X[tr] - mu) / sd, y[tr])
                oof[te] += m.predict_proba((X[te] - mu) / sd)[:, 1] / 5
        a = lcal.auc(y, oof)
        # precision at the recall of the visual >= 0.93 rule
        lr[name] = {"auc": a, "n": int(len(zone)), "pos": int(y.sum())}
        tab.append([name, f"{a:.3f}"])
    rep.w("### 3.4 Modelo combinado (regresión logística, 5 × 5 folds estratificados, fuera de fold), visual ≥ 0.78")
    rep.w("")
    rep.w(f"n = {len(zone)} pares decididos, {int(y.sum())} positivos. Mide si el vecindario y el concepto **añaden** "
          "información al coseno visual (no es un modelo para producción).")
    rep.w("")
    rep.table(["variables", "AUC fuera de fold"], tab)
    rep.data["logistic_cv"] = lr

    # ---------------------------------------------------------------- 4. densidad en la población de cv2.5
    rep.w("## 4. Densidad de parecidos en el universo de `cv2.5`")
    rep.w("")
    rows = q(
        f"""
        WITH u AS (SELECT product_id FROM cluster_membership_v2 WHERE build_version = '{BUILD}' AND level = 'PRODUCT'),
        x AS (
          SELECT pid_a pid, visual_cos v FROM candidate_pairs WHERE NOT same_supplier AND visual_cos >= 0.85
          UNION ALL
          SELECT pid_b, visual_cos FROM candidate_pairs WHERE NOT same_supplier AND visual_cos >= 0.85),
        c AS (SELECT pid, count(*) n85, count(*) FILTER (WHERE v >= 0.90) n90, count(*) FILTER (WHERE v >= 0.93) n93,
                     count(*) FILTER (WHERE v >= 0.953) n953,
                     count(*) FILTER (WHERE v >= 0.85 AND v < 0.90) b1, count(*) FILTER (WHERE v >= 0.90 AND v < 0.93) b2,
                     count(*) FILTER (WHERE v >= 0.93 AND v < 0.953) b3
              FROM x GROUP BY pid)
        SELECT count(*), count(c.pid), count(*) FILTER (WHERE c.n90 > 0), count(*) FILTER (WHERE c.n93 > 0),
               count(*) FILTER (WHERE c.n953 > 0),
               percentile_cont(0.5) WITHIN GROUP (ORDER BY COALESCE(c.n85, 0)),
               percentile_cont(0.9) WITHIN GROUP (ORDER BY COALESCE(c.n85, 0)),
               avg(COALESCE(c.n85, 0)), avg(COALESCE(c.b1, 0)), avg(COALESCE(c.b2, 0)), avg(COALESCE(c.b3, 0)),
               avg(COALESCE(c.n953, 0)),
               count(*) FILTER (WHERE c.n85 >= 3)
        FROM u LEFT JOIN c ON c.pid = u.product_id
        """
    )[0]
    n, n85p, n90p, n93p, n953p, med, p90, m85, mb1, mb2, mb3, m953, n3 = [float(x) for x in rows]
    rep.data["population_density"] = dict(zip(
        ["n", "with_ge085", "with_ge090", "with_ge093", "with_ge0953", "median_n085", "p90_n085", "mean_n085",
         "mean_085_090", "mean_090_093", "mean_093_0953", "mean_ge0953", "with_3plus_ge085"],
        [int(n), int(n85p), int(n90p), int(n93p), int(n953p), float(med), float(p90), float(m85), float(mb1),
         float(mb2), float(mb3), float(m953), int(n3)]))
    rep.table(
        ["medida (listados del universo de `cv2.5`, vecinos visuales de OTRO proveedor en `candidate_pairs`)", "valor"],
        [["listados", int(n)],
         ["con ≥ 1 vecino ≥ 0.85", f"{int(n85p):,} ({100 * n85p / n:.1f} %)"],
         ["con ≥ 3 vecinos ≥ 0.85 («2 de 3 vecinos se parecen»)", f"{int(n3):,} ({100 * n3 / n:.1f} %)"],
         ["con ≥ 1 vecino ≥ 0.90", f"{int(n90p):,} ({100 * n90p / n:.1f} %)"],
         ["con ≥ 1 vecino ≥ 0.93", f"{int(n93p):,} ({100 * n93p / n:.1f} %)"],
         ["con ≥ 1 vecino ≥ 0.953", f"{int(n953p):,} ({100 * n953p / n:.1f} %)"],
         ["vecinos ≥ 0.85 por listado: mediana / p90 / media", f"{med:.0f} / {p90:.0f} / {m85:.2f}"],
         ["media por listado en [0.85, 0.90) / [0.90, 0.93) / [0.93, 0.953) / ≥ 0.953",
          f"{mb1:.2f} / {mb2:.2f} / {mb3:.2f} / {m953:.2f}"]])
    for key, label in [("by_band_gray_cv25", "b03 (pares actuales)"), ("by_band_gray", "b01–b03 juntas")]:
        g = rep.data.get(key, {})

        def rate(name):
            d = g.get(name)
            return (d["pos"] / (d["pos"] + d["different"])) if d and (d["pos"] + d["different"]) else float("nan")

        r1, r2, r3 = rate("0.85–0.90"), rate("0.90–0.93"), rate("0.93–0.953")
        exp_same = mb1 * r1 + mb2 * r2 + mb3 * r3
        rep.data[f"expected_same_per_listing_085_0953|{key}"] = exp_same
        rep.data[f"gray_rates|{key}"] = {"0.85-0.90": r1, "0.90-0.93": r2, "0.93-0.953": r3}
        rep.w(f"- Con las tasas de la cola `gray` {label} (0.85–0.90: {r1:.1%}; 0.90–0.93: {r2:.1%}; 0.93–0.953: "
              f"{r3:.1%}), un listado medio tiene {mb1 + mb2 + mb3:.2f} vecinos de otro proveedor en [0.85, 0.953), de "
              f"los que **{exp_same:.2f}** serían el mismo producto ({100 * exp_same / max(1e-9, mb1 + mb2 + mb3):.0f} %).")
    rep.w("- La media está dominada por los listados de categorías densas (p90 = 56 vecinos ≥ 0.85; mediana 1): el "
          "número de «vecinos parecidos» crece con la categoría, no con la competencia por el mismo artículo.")
    rep.w("")

    # ---------------------------------------------------------------- 5. retrieval: pares etiquetados que ya no son candidatos
    ic = rep.data["in_candidate_pairs_now"]
    rep.w("## 5. Recuperación: pares etiquetados que el rebuild de pares (145k productos) ya no contiene")
    rep.w("")
    rep.w(f"- Positivos (SAME/VARIANT) aún en `candidate_pairs`: {ic['positives']}/{ic['n_positives']}; DIFFERENT: "
          f"{ic['different']}/{ic['n_different']}. El top-50 por producto expulsa sobre todo negativos al crecer el "
          "catálogo.")
    lost = dec[(dec["y"] == 1) & (~dec["in_cp"].astype(bool))]
    for r in lost.itertuples(index=False):
        rep.w(f"  - positivo fuera: {r.pid_a}–{r.pid_b} visual {r.vis:.3f}, rango {r.rank_ab}/{r.rank_ba}, "
              f"vecinos ≥ 0.85 del lado más denso {r.n85_max} («{r.title_a}» / «{r.title_b}»)")
    rep.w("")

    # dump per-pair frame for the evidence (no titles with personal data: titles only)
    keep = ["pid_a", "pid_b", "label", "origin", "batch", "vis", "t_bge", "p_same", "band", "concept_rel",
            "same_identity", "in_cp", "r10_a", "r10_b", "n90_a", "n90_b", "n85_max", "csls", "gap", "rank_ab",
            "rank_ba", "mrank", "snn", "same_sup_close"]
    (ROOT / "docs" / "evidencia" / "auditoria-pipeline-2").mkdir(parents=True, exist_ok=True)
    df[keep].to_csv(ROOT / "docs" / "evidencia" / "auditoria-pipeline-2" / "vecinos-etiquetas-pares.csv",
                    index=False, float_format="%.4f")
    md, js = rep.save()
    print(f"escrito {md} y {js}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
