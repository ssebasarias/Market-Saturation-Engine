"""Auditoría 2 · ¿Los vecinos visuales dicen «qué es» un producto? (agente-arquitectura)

    py scripts/analysis/auditoria2_concepto.py

Solo lectura. Escribe ``docs/evidencia/auditoria-pipeline-2/concepto-vecindario.md`` y ``.json``.

La intuición del dueño: «si 2 de 3 vecinos visuales se parecen, eso contextualiza el producto (qué es)». Se prueba
con las fichas de concepto del LLM como referencia (``product_concepts.source = 'LLM'``, qwen3:8b, `concept-v2.4`):

1. Cobertura y fragmentación del concepto en el universo de ``cv2.5`` (cuántos listados tienen ficha, cuántos
   productos por ``concept_key``).
2. Propagación por vecinos visuales, dejando uno fuera: para cada producto con ficha LLM, sus vecinos visuales
   (``candidate_pairs``, de cualquier proveedor, coseno ≥ umbral) que también tienen ficha LLM y **otro**
   ``title_core`` (para no contar re-publicaciones con el mismo título); se predice dominio, tipo de objeto y
   ``concept_key`` por mayoría de los 3 más cercanos («2 de 3») y por el más cercano. Precisión frente a la ficha
   propia y cobertura. H-022 midió lo mismo por vecinos de **título**: dominio 89.7 %, concepto 54.5 %, cobertura 9.1 %.
"""

from __future__ import annotations

import sys
from collections import Counter, defaultdict

import numpy as np

from auditoria2_common import BUILD, Report, q  # noqa: E402


def norm(s) -> str:
    return " ".join(str(s or "").strip().lower().split())


def main() -> int:
    rep = Report("concepto-vecindario", "Auditoría 2 · los vecinos visuales como contexto de «qué es» el producto",
                 "py scripts/analysis/auditoria2_concepto.py")

    # 1. coverage / fragmentation --------------------------------------------------------------
    cov = q(
        f"""
        WITH u AS (SELECT product_id FROM cluster_membership_v2 WHERE build_version = '{BUILD}' AND level = 'PRODUCT')
        SELECT count(*), count(c.product_id), count(c.concept_key), count(*) FILTER (WHERE c.source = 'LLM'),
               count(*) FILTER (WHERE c.source = 'PROPAGATED_TITLE'), count(*) FILTER (WHERE c.source = 'PROPAGATED_KNN'),
               count(*) FILTER (WHERE c.concepto = 'sin identificar'), count(DISTINCT c.concept_key),
               count(DISTINCT c.dominio_uso), count(DISTINCT lower(trim(c.tipo_objeto)))
        FROM u LEFT JOIN product_concepts c USING (product_id)
        """
    )[0]
    n, n_c, n_key, n_llm, n_pt, n_pk, n_si, n_keys, n_dom, n_tipo = [int(x) for x in cov]
    frag = q(
        f"""
        WITH u AS (SELECT product_id FROM cluster_membership_v2 WHERE build_version = '{BUILD}' AND level = 'PRODUCT'),
        k AS (SELECT c.concept_key, count(*) n FROM u JOIN product_concepts c USING (product_id)
              WHERE c.concept_key IS NOT NULL GROUP BY 1)
        SELECT count(*), count(*) FILTER (WHERE n = 1), count(*) FILTER (WHERE n BETWEEN 2 AND 4),
               count(*) FILTER (WHERE n BETWEEN 5 AND 19), count(*) FILTER (WHERE n >= 20),
               percentile_cont(0.5) WITHIN GROUP (ORDER BY n), max(n)
        FROM k
        """
    )[0]
    rep.data["coverage"] = dict(zip(["universe", "with_row", "with_key", "llm", "propagated_title", "propagated_knn",
                                     "sin_identificar", "distinct_keys", "distinct_domains", "distinct_tipos"],
                                    [n, n_c, n_key, n_llm, n_pt, n_pk, n_si, n_keys, n_dom, n_tipo]))
    rep.data["fragmentation"] = dict(zip(["keys", "n1", "n2_4", "n5_19", "n20p", "median", "max"],
                                         [int(frag[0]), int(frag[1]), int(frag[2]), int(frag[3]), int(frag[4]),
                                          float(frag[5]), int(frag[6])]))
    rep.w("## 1. Cobertura y fragmentación del concepto en el universo de `cv2.5`")
    rep.w("")
    rep.table(["medida", "valor"], [
        ["listados del universo", n],
        ["con ficha de concepto", f"{n_c:,} ({100 * n_c / n:.1f} %)"],
        ["… con `concept_key`", f"{n_key:,} ({100 * n_key / n:.1f} %)"],
        ["… de ellas del LLM / propagadas por título / por kNN de título", f"{n_llm:,} / {n_pt:,} / {n_pk:,}"],
        ["«sin identificar»", n_si],
        ["`concept_key` distintos en el universo", n_keys],
        ["… con 1 listado / 2–4 / 5–19 / ≥ 20",
         f"{int(frag[1]):,} / {int(frag[2]):,} / {int(frag[3]):,} / {int(frag[4]):,}"],
        ["listados por `concept_key`: mediana / máximo", f"{float(frag[5]):.0f} / {int(frag[6]):,}"],
        ["dominios distintos / `tipo_objeto` distintos", f"{n_dom} / {n_tipo:,}"],
    ])

    # 2. leave-one-out propagation by visual neighbours -----------------------------------------
    rows = q(
        """
        SELECT cp.pid_a, cp.pid_b, cp.visual_cos, cp.same_supplier,
               ca.concept_key, cb.concept_key, ca.dominio_uso, cb.dominio_uso,
               lower(trim(ca.tipo_objeto)), lower(trim(cb.tipo_objeto)), pa.title_core, pb.title_core
        FROM candidate_pairs cp
        JOIN product_concepts ca ON ca.product_id = cp.pid_a AND ca.source = 'LLM' AND ca.concept_key IS NOT NULL
        JOIN product_concepts cb ON cb.product_id = cp.pid_b AND cb.source = 'LLM' AND cb.concept_key IS NOT NULL
        JOIN products pa ON pa.product_id = cp.pid_a
        JOIN products pb ON pb.product_id = cp.pid_b
        WHERE cp.visual_cos >= 0.80
        """
    )
    own: dict[int, tuple[str, str, str]] = {}
    nbrs: dict[int, list[tuple[float, int, bool]]] = defaultdict(list)
    same_tc = 0
    for a, b, v, ss, ka, kb, da, db, ta, tb, tca, tcb in rows:
        a, b = int(a), int(b)
        own[a] = (ka, da, norm(ta))
        own[b] = (kb, db, norm(tb))
        if tca and tca == tcb:
            same_tc += 1
            continue
        nbrs[a].append((float(v), b, bool(ss)))
        nbrs[b].append((float(v), a, bool(ss)))
    rep.data["pairs_loaded"] = len(rows)
    rep.data["pairs_same_title_core_skipped"] = same_tc
    rep.data["products_with_llm_concept_and_neighbours"] = len(nbrs)

    def evaluate(min_cos: float, mode: str, cross_only: bool) -> dict:
        res = {"n_eval": 0, "covered": 0, "dom_ok": 0, "tipo_ok": 0, "key_ok": 0}
        for p, lst in nbrs.items():
            cand = sorted([t for t in lst if t[0] >= min_cos and (not cross_only or not t[2])], reverse=True)
            res["n_eval"] += 1
            if not cand:
                continue
            if mode == "top1":
                pick = [cand[0][1]]
            else:  # "2 de 3": the three closest, majority of >= 2
                pick = [t[1] for t in cand[:3]]
                if len(pick) < 3:
                    continue
            k_own, d_own, t_own = own[p]
            out = {}
            for i, name in enumerate(("key", "dom", "tipo")):
                vals = [own[x][[0, 1, 2][i]] for x in pick]
                val, c = Counter(vals).most_common(1)[0]
                if mode == "2de3" and c < 2:
                    out[name] = None
                else:
                    out[name] = val
            if mode == "2de3" and out["dom"] is None:
                continue
            res["covered"] += 1
            res["dom_ok"] += int(out["dom"] == d_own)
            res["tipo_ok"] += int(out["tipo"] is not None and out["tipo"] == t_own)
            res["key_ok"] += int(out["key"] is not None and out["key"] == k_own)
        return res

    tab = []
    ev = {}
    n_llm_univ = n_llm
    for min_cos in (0.80, 0.85, 0.90, 0.93):
        for mode in ("top1", "2de3"):
            for cross_only in (False, True):
                r = evaluate(min_cos, mode, cross_only)
                key = f"{min_cos}|{mode}|{'otros' if cross_only else 'todos'}"
                ev[key] = r
                c = r["covered"]
                tab.append([f"≥ {min_cos:.2f}", "más cercano" if mode == "top1" else "2 de 3",
                            "otros proveedores" if cross_only else "cualquiera", c,
                            f"{100 * c / max(1, n_llm_univ):.1f} %",
                            f"{100 * r['dom_ok'] / max(1, c):.1f} %", f"{100 * r['tipo_ok'] / max(1, c):.1f} %",
                            f"{100 * r['key_ok'] / max(1, c):.1f} %"])
    rep.data["loo"] = ev
    rep.w("## 2. Propagación por vecinos visuales, dejando uno fuera (referencia: la ficha LLM del propio producto)")
    rep.w("")
    rep.w(f"Pares con ficha LLM en los dos lados y visual ≥ 0.80: {len(rows):,}; se descartan {same_tc:,} con el mismo "
          f"`title_core` (re-publicaciones). Productos evaluables: {len(nbrs):,} de {n_llm_univ:,} fichas LLM del "
          "universo (cobertura = cubiertos / fichas LLM). «Tipo» = `tipo_objeto` en minúsculas, comparación exacta.")
    rep.w("")
    rep.table(["visual mínimo", "regla", "vecinos", "cubiertos", "cobertura", "dominio correcto",
               "tipo correcto", "`concept_key` correcto"], tab)
    rep.w("Referencia (H-022, vecinos de **título** bge-m3 ≥ 0.92, 2/3 de acuerdo): dominio 89.7 %, concepto 54.5 %, "
          "cobertura 9.1 %.")
    rep.w("")
    md, js = rep.save()
    print(f"escrito {md} y {js}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
