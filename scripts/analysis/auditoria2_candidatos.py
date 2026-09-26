"""Auditoría 2 · candidatos a ganador de ``cv2.5`` con vecinos visuales fuertes de OTRO proveedor sin fusionar.

    py scripts/analysis/auditoria2_extraer_vecinos_candidatos.py --out <csv>     # ≈ 3 min, solo lectura
    py scripts/analysis/auditoria2_candidatos.py --neighbours <csv>

Solo lectura. Escribe ``docs/evidencia/auditoria-pipeline-2/candidatos-vecinos.md`` / ``.json`` y
``ejemplos-vecinos.csv`` (los 20 ejemplos con fotos resueltas por ``services/image_urls.resolve_image_url``).

1. Por candidato: vecinos de otra identidad (``sg-v1``) en otro clúster con visual ≥ 0.85, agrupados en **unidades**
   (el clúster PRODUCT del vecino: si es el mismo producto, se fusiona entero), con la decisión del par más fuerte.
2. Riesgo de falso ganador por esos vecinos: cada unidad es el mismo producto con probabilidad ``r(banda)`` (tasa de la
   cola ``gray``, muestra uniforme por banda de coseno visual, b01–b03; ≥ 0.953 de todas las colas), salvo que la
   decisión del par la haya descartado con evidencia fuerte (etiqueta o juez DIFFERENT; ``PRICE_GAP``, 32/32 DIFFERENT
   en las etiquetas). P(S ≥ 3) exacto por programación dinámica sobre las unidades (proveedores nuevos de cada una).
   Se compara con lo que el propio build estima (1 − P(S ≤ 2)).
3. Prueba limpia con el lote ``b03`` (etiquetado después del build, sobre la cola ``winners`` de ``cv2.5``): cuántos
   candidatos auditados tienen un vecino que es el mismo producto y cuántos pasan a ≥ 3 identidades.
4. 20 ejemplos: los entregables mejor ordenados (``rank_v2``) cuyo vecino sin fusionar más fuerte tiene visual ≥ 0.93.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections import defaultdict

import numpy as np
import pandas as pd

from auditoria2_common import BUILD, IDENTITY_VERSION, OUT_DIR, ROOT, Report, prop, q  # noqa: E402

from saturation_engine.services.image_urls import resolve_image_url  # noqa: E402

BANDS = [(0.85, 0.90, "0.85–0.90"), (0.90, 0.93, "0.90–0.93"), (0.93, 0.953, "0.93–0.953"), (0.953, 1.01, "≥ 0.953")]


def band_of(v: float) -> str:
    for lo, hi, name in BANDS:
        if lo <= v < hi:
            return name
    return "≥ 0.953"


def decision_class(band: str, band_initial: str, reason: str, band_source) -> str:
    reason = str(reason or "")
    if band == "ACCEPT":
        return "ACCEPT sin fusionar"
    if band == "GRAY":
        return "GRAY pendiente"
    if reason in ("HUMAN_DIFFERENT",) or band_source in ("CLAUDE", "HUMAN"):
        return "REJECT etiqueta"
    if reason.startswith("JUDGE"):
        return "REJECT juez"
    if reason == "SCORER_REJECT":
        return "REJECT scorer (p < 0.005)"
    if reason == "PRICE_GAP":
        return "REJECT regla PRICE_GAP"
    return f"REJECT regla {reason}"


def load_rates() -> dict[str, float]:
    js = json.loads((OUT_DIR / "vecinos-etiquetas.json").read_text(encoding="utf-8"))
    g = js["by_band_gray"]
    allb = js["by_band_all"]

    def r(d):
        return d["pos"] / (d["pos"] + d["different"]) if (d["pos"] + d["different"]) else float("nan")

    rates = {name: r(g[name]) for name in ("0.85–0.90", "0.90–0.93", "0.93–0.953")}
    a = allb["≥ 0.953"]
    rates["≥ 0.953"] = (a["same"] + a["variant"]) / (a["same"] + a["variant"] + a["different"])
    return rates


def p_false(k: int, units: list[tuple[float, int]]) -> float:
    """P(k + Σ X_u·n_u ≥ 3) with independent X_u ~ Bernoulli(q_u), n_u new identities (capped at 3)."""
    need = 3 - k
    if need <= 0:
        return 1.0
    dist = np.zeros(need + 1)  # dist[j] = P(sum = j) for j < need; dist[need] = P(sum >= need)
    dist[0] = 1.0
    for qu, nu in units:
        nu = min(int(nu), need)
        new = dist * (1 - qu)
        for j in range(need + 1):
            if dist[j] == 0:
                continue
            t = min(need, j + nu)
            new[t] += dist[j] * qu
        dist = new
    return float(dist[need])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--neighbours", required=True)
    args = ap.parse_args()
    rep = Report("candidatos-vecinos",
                 "Auditoría 2 · candidatos de `cv2.5` con vecinos visuales fuertes de otro proveedor sin fusionar",
                 "py scripts/analysis/auditoria2_candidatos.py --neighbours <csv de auditoria2_extraer_vecinos_candidatos.py>")
    D = rep.data
    nb = pd.read_csv(args.neighbours)
    D["rows_extracted"] = int(len(nb))

    # candidates and their identity sets ------------------------------------------------------------
    cands = pd.DataFrame(q(
        f"""SELECT w.cluster_id, w.is_deliverable, w.rank, w.rank_v2, w.verification_status, w.p_low_saturation,
                   c.n_listings, c.n_suppliers, c.n_accounts, c.canonical_title, c.representative_product_id,
                   (w.breakdown->'pending'->>'gray_pending')::int
            FROM winners_v2 w JOIN clusters_v2 c USING (cluster_id)
            WHERE w.build_version = '{BUILD}' AND w.is_candidate"""),
        columns=["cluster_id", "deliverable", "rank", "rank_v2", "status", "p_low", "n_listings", "k", "n_accounts",
                 "title", "rep_pid", "gray_pending"])
    cands["deliverable"] = cands["deliverable"].fillna(False).astype(bool)
    cands["p_low"] = cands["p_low"].astype(float)
    ids = q(
        f"""SELECT m.cluster_id, array_agg(DISTINCT COALESCE(g.group_id, p.supplier_id))
            FROM cluster_membership_v2 m JOIN products p ON p.product_id = m.product_id
            LEFT JOIN supplier_groups g ON g.supplier_id = p.supplier_id AND g.version = '{IDENTITY_VERSION}'
            WHERE m.build_version = '{BUILD}' AND m.level = 'PRODUCT'
              AND m.cluster_id IN (SELECT cluster_id FROM clusters_v2 WHERE build_version = '{BUILD}' AND level = 'PRODUCT'
                                    AND n_suppliers <= 30)
            GROUP BY m.cluster_id""")
    idset = {int(c): set(int(x) for x in arr) for c, arr in ids}
    D["n_candidates"] = int(len(cands))

    # filter neighbours: other cluster, other identity -------------------------------------------------
    nb = nb[nb["other_cluster"].notna()].copy()
    nb["other_cluster"] = nb["other_cluster"].astype(int)
    nb = nb[nb["other_cluster"] != nb["cluster_id"]]
    keep = [int(o) not in idset.get(int(c), set()) for c, o in zip(nb["cluster_id"], nb["other_identity"])]
    nb = nb[np.array(keep, dtype=bool)].copy()
    nb["vband"] = nb["visual_cos"].map(band_of)
    nb["cls"] = [decision_class(b, bi, r, s) for b, bi, r, s in
                 zip(nb["band"], nb["band_initial"], nb["reason"], nb["band_source"].where(nb["band_source"].notna(), None))]
    D["rows_other_identity_other_cluster"] = int(len(nb))

    # 1. pairs and candidates by band x decision class --------------------------------------------------
    rep.w("## 1. Pares de candidatos con un vecino de otra identidad en otro clúster (visual ≥ 0.85)")
    rep.w("")
    rep.w(f"{len(nb):,} pares (de {D['rows_extracted']:,} pares con visual ≥ 0.85 que tocan candidatos). Clase = "
          "decisión final del build sobre el par.")
    rep.w("")
    classes = sorted(nb["cls"].unique(), key=lambda c: (-int((nb["cls"] == c).sum())))
    tab = []
    pc_tab = {}
    for cl in classes:
        g = nb[nb["cls"] == cl]
        row = [cl]
        for _, _, name in BANDS:
            row.append(int((g["vband"] == name).sum()))
        row.append(len(g))
        row.append(int(g["cluster_id"].nunique()))
        tab.append(row)
        pc_tab[cl] = row[1:]
    row = ["**total**"] + [int((nb["vband"] == name).sum()) for _, _, name in BANDS] + [len(nb), int(nb["cluster_id"].nunique())]
    tab.append(row)
    rep.table(["decisión del par", *[b[2] for b in BANDS], "pares", "candidatos tocados"], tab)
    D["pairs_by_class_band"] = pc_tab

    # candidate-level: strongest neighbour
    best = nb.sort_values("visual_cos", ascending=False).drop_duplicates("cluster_id")
    cm = cands.merge(best[["cluster_id", "visual_cos", "cls", "other", "me", "other_cluster", "reason", "p_same"]],
                     on="cluster_id", how="left")
    tab = []
    cc = {}
    for label, sub in [("todos los candidatos", cm), ("entregables", cm[cm["deliverable"]]),
                       ("top-100 del tester (`rank_v2` ≤ 100)", cm[cm["rank_v2"].notna() & (cm["rank_v2"] <= 100)]),
                       ("candidatos VERIFIED", cm[cm["status"] == "VERIFIED"])]:
        n = len(sub)
        r = [label, n]
        vals = []
        for t in (0.85, 0.90, 0.93, 0.953):
            k = int((sub["visual_cos"] >= t).sum())
            r.append(f"{k:,} ({100 * k / max(1, n):.1f} %)")
            vals.append(k)
        tab.append(r)
        cc[label] = [n, *vals]
    rep.w("### 1.1 Candidatos con al menos un vecino así, por umbral del vecino más fuerte")
    rep.w("")
    rep.table(["grupo", "candidatos", "≥ 0.85", "≥ 0.90", "≥ 0.93", "≥ 0.953"], tab)
    D["candidates_with_strong_neighbour"] = cc

    tab = []
    for cl in classes:
        s = best[(best["cls"] == cl) & (best["visual_cos"] >= 0.90)]
        tab.append([cl, int(len(s)), int(cm[(cm["cls"] == cl) & (cm["visual_cos"] >= 0.90) & cm["deliverable"]].shape[0])])
    rep.w("### 1.2 Decisión sobre el vecino más fuerte (≥ 0.90) de cada candidato")
    rep.w("")
    rep.table(["decisión", "candidatos", "entregables"], tab)

    # 2. risk of false winner ---------------------------------------------------------------------------
    rates = load_rates()
    D["rates"] = rates
    zero = {"REJECT etiqueta", "REJECT juez", "REJECT regla PRICE_GAP"}
    # other clusters' identity sets for "new identities"
    unit_rows = nb.sort_values("visual_cos", ascending=False).drop_duplicates(["cluster_id", "other_cluster"])
    kmap = dict(zip(cands["cluster_id"], cands["k"]))
    per = defaultdict(list)
    for r in unit_rows.itertuples(index=False):
        if r.cls in zero:
            continue
        qv = rates[r.vband]
        own = idset.get(int(r.cluster_id), set())
        other_ids = idset.get(int(r.other_cluster))
        new = len(other_ids - own) if other_ids is not None else 3
        per[int(r.cluster_id)].append((qv, max(1, new)))
    cm["p_false_strong"] = [p_false(int(k), per.get(int(c), [])) for c, k in zip(cm["cluster_id"], cm["k"])]
    cm["p_false_model"] = 1 - cm["p_low"]
    tab = []
    rk = {}
    for label, sub in [("todos los candidatos", cm), ("entregables", cm[cm["deliverable"]]),
                       ("top-100 del tester", cm[cm["rank_v2"].notna() & (cm["rank_v2"] <= 100)]),
                       ("k = 1", cm[cm["k"] == 1]), ("k = 2", cm[cm["k"] == 2])]:
        e_s, e_m = float(sub["p_false_strong"].sum()), float(sub["p_false_model"].sum())
        n50 = int((sub["p_false_strong"] >= 0.5).sum())
        rk[label] = {"n": int(len(sub)), "expected_false_strong": e_s, "expected_false_model": e_m,
                     "n_p_false_ge_05": n50}
        tab.append([label, len(sub), f"{e_s:,.0f} ({100 * e_s / max(1, len(sub)):.1f} %)",
                    f"{e_m:,.0f} ({100 * e_m / max(1, len(sub)):.1f} %)", n50])
    rep.w("## 2. Riesgo de falso ganador por vecinos fuertes sin fusionar")
    rep.w("")
    rep.w("q por unidad = tasa de «mismo producto» de la cola `gray` en la banda del par más fuerte (0.85–0.90 "
          f"{rates['0.85–0.90']:.1%}, 0.90–0.93 {rates['0.90–0.93']:.1%}, 0.93–0.953 {rates['0.93–0.953']:.1%}; ≥ 0.953 "
          f"{rates['≥ 0.953']:.1%} de todas las colas); q = 0 si el par lo rechazó una etiqueta, el juez o `PRICE_GAP`. "
          "Falso ganador = k + identidades nuevas ≥ 3. **Solo cuenta vecinos ≥ 0.85**; el modelo del build cuenta "
          "todos los pares pendientes con q = `p_same` (subconfiado, H-243) más ρ y λ.")
    rep.w("")
    rep.table(["grupo", "candidatos", "falsos esperados por vecinos ≥ 0.85 (esta auditoría)",
               "falsos esperados según el build (Σ 1 − P(S≤2))", "candidatos con P(falso) ≥ 0.5"], tab)
    D["risk"] = rk
    D["n_candidates_p_false_ge_05"] = int((cm["p_false_strong"] >= 0.5).sum())

    # how many units with >=2 new identities (fragment of saturated product, H-018)
    frag = unit_rows[~unit_rows["cls"].isin(zero)].copy()
    frag["new"] = [len(idset.get(int(o), set()) - idset.get(int(c), set())) for c, o in
                   zip(frag["cluster_id"], frag["other_cluster"])]
    D["units_ge2_new_identities_ge090"] = int(((frag["new"] >= 2) & (frag["visual_cos"] >= 0.90)).sum())
    D["candidates_with_unit_ge2_new_ge090"] = int(frag[(frag["new"] >= 2) & (frag["visual_cos"] >= 0.90)]["cluster_id"].nunique())
    rep.w(f"- {D['candidates_with_unit_ge2_new_ge090']:,} candidatos tienen un vecino ≥ 0.90 sin fusionar cuyo clúster "
          "ya tiene ≥ 2 identidades nuevas: si es el mismo producto, el candidato es un **fragmento de un producto "
          "saturado** (H-018) y pasa a ≥ 3 de golpe.")
    rep.w("")

    # 2.1 verification queue for the top of the list (proposal c) ---------------------------------------
    gp = nb[nb["cls"] == "GRAY pendiente"]
    tab, qd_ = [], {}
    dl_sorted = cm[cm["deliverable"]].sort_values("rank_v2")
    for n_top in (100, 500, 1000, 5000, None):
        sub = dl_sorted if n_top is None else dl_sorted.head(n_top)
        ids_ = set(sub["cluster_id"])
        g = gp[gp["cluster_id"].isin(ids_)]
        g90 = g[g["visual_cos"] >= 0.90]
        pairs_all = int(sub["gray_pending"].fillna(0).sum())
        row = {"candidates": int(len(sub)), "gray_pending_all_bands": pairs_all,
               "gray_ge085": int(len(g)), "gray_ge090": int(len(g90)),
               "candidates_with_gray_ge085": int(g["cluster_id"].nunique())}
        qd_["all" if n_top is None else n_top] = row
        # qwen3:8b text judge: 11.53 s of wall clock per pair (H-067)
        tab.append(["todos los entregables" if n_top is None else f"top-{n_top} entregables (`rank_v2`)", row["candidates"],
                    pairs_all, row["gray_ge085"], row["gray_ge090"], row["candidates_with_gray_ge085"],
                    f"{row['gray_ge085'] * 11.53 / 3600:.1f} h"])
    rep.w("### 2.1 Tamaño de la cola de verificación en la cabeza de la lista (propuesta c)")
    rep.w("")
    rep.table(["grupo", "candidatos", "pares GRAY pendientes (todas las bandas, `breakdown`)",
               "GRAY de otra identidad ≥ 0.85", "≥ 0.90", "candidatos con alguno ≥ 0.85",
               "horas de juez qwen3:8b para los ≥ 0.85 (11.53 s/par, H-067)"], tab)
    D["verification_queue"] = qd_

    # one-to-one per supplier (proposal g): how many close listings of the same other identity per member
    oo = nb.groupby(["me", "other_identity"]).size()
    D["one_to_one"] = {"member_identity_pairs": int(len(oo)), "with_2plus": int((oo >= 2).sum()),
                       "pairs_in_2plus": int(oo[oo >= 2].sum()), "pairs_total": int(oo.sum())}
    rep.w(f"- Uno-a-uno por proveedor (propuesta g): de {int(len(oo)):,} combinaciones (listado candidato, identidad "
          f"vecina) con visual ≥ 0.85, {int((oo >= 2).sum()):,} tienen ≥ 2 listados de esa misma identidad cerca "
          f"({int(oo[oo >= 2].sum()):,} de {int(oo.sum()):,} pares): en esos casos a lo sumo uno es «el mismo producto» "
          "(o son variantes del vecino entre sí).")
    rep.w("")

    # 2.2 PRICE_GAP rejections among strong neighbours: packs / wholesale / price typos --------------
    import re

    pg = nb[(nb["cls"] == "REJECT regla PRICE_GAP") & (nb["visual_cos"] >= 0.90)].drop_duplicates(["me", "other"])
    pp = sorted(set(pg["me"].astype(int)) | set(pg["other"].astype(int)))
    info = {int(r[0]): r[1:] for r in q(
        """SELECT product_id, title, sale_price, (title_signals->>'quantity')::numeric FROM products
           WHERE product_id = ANY(%s)""", [pp])}
    pack_re = re.compile(r"(x\s?mayor|por\s+mayor|al\s+mayor|docena|paq|paquete|caja|pack|"
                         r"\bx\s?\d{1,3}\b|\b\d{1,3}\s?(u|und|unds|unid|unidades|pcs|piezas)\b)", re.I)
    n_pack = n_ratio_qty = n_ratio10 = 0
    for r in pg.itertuples(index=False):
        a, b = info.get(int(r.me)), info.get(int(r.other))
        if not a or not b or not a[1] or not b[1]:
            continue
        hi, lo = (a, b) if float(a[1]) >= float(b[1]) else (b, a)
        ratio = float(hi[1]) / max(1.0, float(lo[1]))
        packish = bool(pack_re.search(a[0] or "") or pack_re.search(b[0] or ""))
        n_pack += int(packish)
        qh = float(hi[2]) if hi[2] is not None else None
        if qh and qh > 1 and 0.6 * qh <= ratio <= 1.6 * qh:
            n_ratio_qty += 1
        if 8.5 <= ratio <= 11.5 and not packish:
            n_ratio10 += 1
    D["price_gap_ge090"] = {"pairs": int(len(pg)), "pack_signal": n_pack, "ratio_matches_quantity": n_ratio_qty,
                            "ratio_about_10_no_pack": n_ratio10}
    rep.w("### 2.2 Vecinos ≥ 0.90 rechazados por `PRICE_GAP` (precio × 4 o más)")
    rep.w("")
    rep.w(f"- {len(pg):,} pares distintos; **{n_pack:,}** ({100 * n_pack / max(1, len(pg)):.0f} %) tienen en algún título "
          "una señal de paquete o mayoreo (`x5`, `docena`, `caja`, `paquete`, `por mayor`, `12 unid`…; combos y kits no cuentan); en "
          f"{n_ratio_qty:,} el cociente de precios coincide (± 40 %) con la cantidad de `title_signals`; en "
          f"{n_ratio10:,} el cociente es ≈ 10 sin señal de paquete (posible cero de más en el precio).")
    rep.w("- `PRICE_GAP` acierta 32/32 en las etiquetas (calibración §1), pero esas etiquetas tienen visual < 0.85: con "
          "visual ≥ 0.90 no hay ningún par etiquetado. Según D-215 un paquete de un consumible es VARIANT (mismo "
          "producto para contar proveedores), así que esta regla puede esconder competidores mayoristas.")
    rep.w("")

    # 2.3 generic / placeholder main photos among deliverables (they get visual neighbours from other placeholders)
    from saturation_engine.services.image_duplicates import generic_main_image_products

    dl_all = cm[cm["deliverable"]]
    gen = generic_main_image_products(dl_all["rep_pid"].dropna().astype(int).tolist())
    top100_rep = set(cm[cm["rank_v2"].notna() & (cm["rank_v2"] <= 100)]["rep_pid"].dropna().astype(int))
    D["deliverables_generic_main_photo"] = {"n": len(gen), "of": int(len(dl_all)), "top100": len(gen & top100_rep)}
    rep.w("### 2.3 Entregables cuya foto principal es genérica o un marcador («PRODUCTO PRIVADO», logos)")
    rep.w("")
    rep.w(f"- `image_duplicates.generic_main_image_products` sobre el listado representativo: **{len(gen):,}** de "
          f"{len(dl_all):,} entregables ({100 * len(gen) / max(1, len(dl_all)):.1f} %); en el top-100 del tester: "
          f"{len(gen & top100_rep)}. La compuerta `sin_foto` de ranking-v2 no los excluye (la foto descarga bien) y sus "
          "«vecinos» visuales son otros marcadores (coseno ≥ 0.95).")
    rep.w("")

    # 3. clean test with b03 ------------------------------------------------------------------------
    lab = pd.DataFrame(q(
        """SELECT LEAST(pid_a, pid_b), GREATEST(pid_a, pid_b), upper(label), origin FROM pair_labels
           WHERE source = 'CLAUDE' AND created_at >= '2026-09-26T02:30:00+00:00'"""),
        columns=["a", "b", "label", "origin"])
    D["b03_labels"] = int(len(lab))
    mem = dict(q(f"""SELECT product_id, cluster_id FROM cluster_membership_v2
                     WHERE build_version = '{BUILD}' AND level = 'PRODUCT'
                       AND product_id = ANY(%s)""", [sorted(set(lab["a"]) | set(lab["b"]))]))
    cand_ids = set(cands["cluster_id"].astype(int))
    pid_ident = dict(q(f"""SELECT p.product_id, COALESCE(g.group_id, p.supplier_id) FROM products p
                          LEFT JOIN supplier_groups g ON g.supplier_id = p.supplier_id AND g.version = '{IDENTITY_VERSION}'
                          WHERE p.product_id = ANY(%s)""", [sorted(set(lab["a"]) | set(lab["b"]))]))
    touched = defaultdict(lambda: {"n": 0, "pos": set(), "neg": 0})
    wn = lab[lab["origin"] == "pair_decisions:winner_neighbor"]
    for r in wn.itertuples(index=False):
        ca, cb = mem.get(int(r.a)), mem.get(int(r.b))
        for me, other, cme, cother in ((r.a, r.b, ca, cb), (r.b, r.a, cb, ca)):
            if cme in cand_ids and cother != cme:
                t = touched[int(cme)]
                t["n"] += 1
                if r.label in ("SAME", "VARIANT"):
                    oc = cother
                    t["pos"].add(("c", oc) if oc is not None else ("p", int(other)))
                elif r.label == "DIFFERENT":
                    t["neg"] += 1
    n_t = len(touched)
    n_pos = sum(1 for t in touched.values() if t["pos"])
    n_false = 0
    for c, t in touched.items():
        k = int(kmap.get(c, 1))
        new_ids = set()
        for kind, u in t["pos"]:
            if kind == "c":
                new_ids |= idset.get(int(u), set())
        new_ids -= idset.get(c, set())
        if k + len(new_ids) >= 3:
            n_false += 1
    cand_rank = cands.set_index("cluster_id")
    touched_deliv = sum(1 for c in touched if bool(cand_rank.loc[c, "deliverable"]))
    D["b03_winner_neighbor"] = {"pairs": int(len(wn)), "candidates_touched": n_t, "deliverable_touched": touched_deliv,
                                "candidates_with_positive_neighbour": n_pos, "candidates_to_ge3": n_false,
                                "rank_range": [int(cand_rank.loc[list(touched), "rank"].min()),
                                               int(cand_rank.loc[list(touched), "rank"].max())] if touched else None}
    rep.w("## 3. Prueba limpia con el lote `b03` (etiquetado después de construir `cv2.5`)")
    rep.w("")
    rep.w(f"- Pares `winner_neighbor` de b03: {len(wn)} (vecinos pendientes GRAY/ACCEPT de los candidatos de `cv2.5` en "
          f"orden de `rank`, puestos {D['b03_winner_neighbor']['rank_range']}); tocan **{n_t}** candidatos "
          f"({touched_deliv} entregables).")
    rep.w(f"- Candidatos con al menos un vecino etiquetado SAME/VARIANT (duplicado no fusionado): **{n_pos}/{n_t}** "
          f"({100 * n_pos / max(1, n_t):.0f} %).")
    rep.w(f"- De ellos, pasan a ≥ 3 identidades al sumar el clúster del vecino: **{n_false}/{n_t}** (falsos ganadores "
          "confirmados por la etiqueta). El resto sube de 1 a 2 identidades y sigue siendo ganador por la regla ≤ 2.")
    rep.w("")

    # 4. twenty examples -----------------------------------------------------------------------------
    # stratified: the best-ranked deliverables per decision class of their strongest unmerged neighbour
    dl = cm[cm["deliverable"] & cm["visual_cos"].notna()].sort_values("rank_v2")
    ex = pd.concat([
        dl[(dl["cls"] == "GRAY pendiente") & (dl["visual_cos"] >= 0.90)].head(8),
        dl[(dl["cls"] == "ACCEPT sin fusionar")].head(4),
        dl[(dl["cls"] == "REJECT regla PRICE_GAP") & (dl["visual_cos"] >= 0.93)].head(8),
    ])
    pids = sorted(set(ex["me"].astype(int)) | set(ex["other"].astype(int)))
    prow = {int(r[0]): r[1:] for r in q(
        """SELECT p.product_id, p.title, p.sale_price, p.suggested_price, p.url_image_s3, p.supplier_id,
                  (SELECT i.url FROM product_images i WHERE i.product_id = p.product_id ORDER BY i.position LIMIT 1)
           FROM products p WHERE p.product_id = ANY(%s)""", [pids])}

    def photo(pid):
        r = prow.get(int(pid))
        raw = (r[3] or r[5]) if r else None
        return resolve_image_url(raw) if raw else None

    out = []
    for r in ex.itertuples(index=False):
        a, b = prow.get(int(r.me)), prow.get(int(r.other))
        out.append({
            "rank_v2": int(r.rank_v2), "cluster_id": int(r.cluster_id), "k": int(r.k), "estado": r.status,
            "p_low": round(float(r.p_low), 4), "pid": int(r.me), "titulo": a[0] if a else None,
            "precio": float(a[1]) if a and a[1] is not None else None, "foto": photo(r.me),
            "vecino_pid": int(r.other), "vecino_titulo": b[0] if b else None,
            "vecino_precio": float(b[1]) if b and b[1] is not None else None, "vecino_foto": photo(r.other),
            "vecino_cluster": int(r.other_cluster), "visual_cos": round(float(r.visual_cos), 4),
            "decision": r.cls, "reason": r.reason, "p_same": None if pd.isna(r.p_same) else round(float(r.p_same), 4),
        })
    exdf = pd.DataFrame(out)
    exdf.to_csv(OUT_DIR / "ejemplos-vecinos.csv", index=False)
    D["examples"] = out
    rep.w("## 4. 20 ejemplos: entregables mejor ordenados (`rank_v2`) con un vecino fuerte de otra identidad sin fusionar")
    rep.w("")
    rep.w("Estratificados por la decisión sobre el vecino más fuerte: 8 GRAY pendientes (visual ≥ 0.90), 4 ACCEPT sin "
          "fusionar, 8 rechazados por `PRICE_GAP` (visual ≥ 0.93).")
    rep.w("")
    rep.w("Fotos: `services/image_urls.resolve_image_url` sobre `products.url_image_s3` (o la primera de la galería). "
          "Veredicto visual en la evidencia principal (§2.5).")
    rep.w("")
    rep.table(["rank_v2", "candidato (pid · título · precio)", "vecino (pid · título · precio)", "visual", "decisión",
               "p_same", "fotos"],
              [[o["rank_v2"], f"{o['pid']} · {o['titulo']} · {o['precio']:,.0f}", f"{o['vecino_pid']} · "
                f"{o['vecino_titulo']} · {o['vecino_precio']:,.0f}" if o['vecino_precio'] is not None else o['vecino_titulo'],
                o["visual_cos"], f"{o['decision']} ({o['reason']})", o["p_same"],
                f"[a]({o['foto']}) · [b]({o['vecino_foto']})"] for o in out])
    cm[["cluster_id", "deliverable", "rank", "rank_v2", "status", "k", "n_listings", "p_low", "visual_cos", "cls",
        "p_false_strong", "p_false_model"]].to_csv(OUT_DIR / "candidatos-riesgo.csv.gz", index=False,
                                                    float_format="%.4f", compression="gzip")
    md, js = rep.save()
    print(f"escrito {md} y {js}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
