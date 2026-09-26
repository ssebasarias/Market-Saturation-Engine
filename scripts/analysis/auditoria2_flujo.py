"""Auditoría 2 · flujo del dato de ``raw_data`` a la tarjeta de ganador, medido en ``cv2.5`` (agente-arquitectura).

    py scripts/analysis/auditoria2_flujo.py

Solo lectura. Escribe ``docs/evidencia/auditoria-pipeline-2/flujo-cv2.5.md`` y ``.json``.

Cada bloque imprime el SQL que usa. Las cifras «en el momento del build» que ya midió el agente-refresco (p. ej. los
99,965 listados con visual antes de los pares) se citan en la evidencia principal; aquí se mide el estado actual de las
tablas para el universo del build (los listados del build no cambian: ``cluster_membership_v2`` del build).
"""

from __future__ import annotations

import json
import sys

from auditoria2_common import BUILD, CUTOFF, IDENTITY_VERSION, ROOT, Report, q, q1  # noqa: E402

U = f"(SELECT product_id FROM cluster_membership_v2 WHERE build_version = '{BUILD}' AND level = 'PRODUCT')"


def main() -> int:
    rep = Report("flujo-cv2.5", "Auditoría 2 · flujo del dato y pérdidas por paso en `cv2.5`",
                 "py scripts/analysis/auditoria2_flujo.py")
    D = rep.data

    # ---------------------------------------------------------------- 1. carga e higiene
    rep.w("## 1. Carga e higiene (foto con corte)")
    rep.w("")
    sql = f"""SELECT listing_kind, is_active, count(*) FROM products
WHERE created_at <= '{CUTOFF}' GROUP BY 1, 2 ORDER BY 3 DESC"""
    rows = q(sql)
    rep.sql(sql)
    rep.table(["listing_kind", "activo", "listados"], [[r[0], r[1], int(r[2])] for r in rows])
    D["load"] = [[r[0], bool(r[1]), int(r[2])] for r in rows]

    # ---------------------------------------------------------------- 2. fotos, visual, título, concepto
    sql = f"""WITH u AS {U}
SELECT count(*) AS universo,
  count(*) FILTER (WHERE EXISTS (SELECT 1 FROM product_images i WHERE i.product_id = u.product_id)) AS con_galeria,
  count(*) FILTER (WHERE EXISTS (SELECT 1 FROM image_hashes h WHERE h.product_id = u.product_id AND h.status = 'OK')) AS con_hash_ok,
  count(*) FILTER (WHERE EXISTS (SELECT 1 FROM product_embeddings e WHERE e.product_id = u.product_id)) AS con_visual,
  count(*) FILTER (WHERE NOT EXISTS (SELECT 1 FROM product_embeddings e WHERE e.product_id = u.product_id)
                     AND EXISTS (SELECT 1 FROM product_images i WHERE i.product_id = u.product_id)) AS galeria_sin_visual,
  count(*) FILTER (WHERE NOT EXISTS (SELECT 1 FROM product_images i WHERE i.product_id = u.product_id)) AS sin_galeria,
  count(*) FILTER (WHERE EXISTS (SELECT 1 FROM product_title_embeddings t WHERE t.product_id = u.product_id AND t.emb_bge IS NOT NULL)) AS con_titulo_bge,
  count(*) FILTER (WHERE EXISTS (SELECT 1 FROM product_concepts c WHERE c.product_id = u.product_id AND c.concept_key IS NOT NULL)) AS con_concepto
FROM u"""
    r = qd_one(sql)
    rep.w("## 2. Señales por listado (universo del build)")
    rep.w("")
    rep.sql(sql)
    n = r["universo"]
    rep.table(["señal", "listados", "% del universo", "qué pasa si falta"], [
        ["universo del build (activos `PRODUCT`, `created_at` ≤ T)", n, "100 %", "—"],
        ["con galería (`product_images`)", r["con_galeria"], pc(r["con_galeria"], n), "sin foto: solo texto"],
        ["con algún hash de imagen OK", r["con_hash_ok"], pc(r["con_hash_ok"], n), "sin carril pHash"],
        ["con embedding visual SigLIP", r["con_visual"], pc(r["con_visual"], n),
         "carril solo texto: ρ = 0.18 (H-072); `TEXT_ONLY`/`TITLE_EXACT` sin foto"],
        ["… galería sin embedding (descarga fallida o no vectorizado)", r["galeria_sin_visual"],
         pc(r["galeria_sin_visual"], n), "ídem"],
        ["… sin galería", r["sin_galeria"], pc(r["sin_galeria"], n), "ídem"],
        ["con embedding de título bge-m3", r["con_titulo_bge"], pc(r["con_titulo_bge"], n), "—"],
        ["con concepto canónico (`concept_key`)", r["con_concepto"], pc(r["con_concepto"], n),
         "sin concepto: no entra en FAMILY por concepto; **el concepto no se usa para emparejar**"],
    ])
    D["signals"] = r

    # ---------------------------------------------------------------- 3. recuperación
    rep.w("## 3. Recuperación (`candidate_pairs`, 145,456 productos, top-50 por carril)")
    rep.w("")
    sql = f"""WITH x AS (
  SELECT pid_a pid, visual_cos v FROM candidate_pairs
  WHERE NOT same_supplier AND lane_ranks->'visual_knn'->>0 IS NOT NULL
  UNION ALL
  SELECT pid_b, visual_cos FROM candidate_pairs
  WHERE NOT same_supplier AND lane_ranks->'visual_knn'->>1 IS NOT NULL),
l AS (SELECT pid, count(*) n, min(v) piso FROM x GROUP BY pid)
SELECT count(*) AS con_visual_en_universo,
  count(l.pid) AS con_lista_visual,
  count(*) FILTER (WHERE l.n >= 50) AS lista_llena_50,
  count(*) FILTER (WHERE l.n >= 50 AND l.piso >= 0.85) AS llena_piso_085,
  count(*) FILTER (WHERE l.n >= 50 AND l.piso >= 0.90) AS llena_piso_090,
  count(*) FILTER (WHERE l.n >= 50 AND l.piso >= 0.93) AS llena_piso_093
FROM {U} u JOIN product_embeddings e USING (product_id) LEFT JOIN l ON l.pid = u.product_id"""
    r = qd_one(sql)
    rep.sql(sql)
    nv = r["con_visual_en_universo"]
    rep.table(["lista visual de otros proveedores (top-50, coseno ≥ 0.78)", "listados", "% de los que tienen visual"], [
        ["listados del universo con visual", nv, "100 %"],
        ["con al menos un vecino visual de otro proveedor", r["con_lista_visual"], pc(r["con_lista_visual"], nv)],
        ["lista llena (50 vecinos): hay más parecidos que no entran", r["lista_llena_50"], pc(r["lista_llena_50"], nv)],
        ["… y el 50.º vecino ≥ 0.85", r["llena_piso_085"], pc(r["llena_piso_085"], nv)],
        ["… y el 50.º vecino ≥ 0.90", r["llena_piso_090"], pc(r["llena_piso_090"], nv)],
        ["… y el 50.º vecino ≥ 0.93", r["llena_piso_093"], pc(r["llena_piso_093"], nv)],
    ])
    rep.w("Un listado con la lista llena y el piso ≥ 0.90 tiene más de 50 parecidos de otros proveedores por encima de "
          "0.90: un duplicado real con coseno 0.88 (el 23–32 % de los pares de esa banda son el mismo producto, "
          "`vecinos-etiquetas.md` §1.2) solo entra si lo trae un carril de título o de pHash. Ese recorte es "
          "**irreversible** aguas abajo: ni las bandas, ni el juez, ni ganadores ven el par (solo `ρ`).")
    rep.w("")
    D["retrieval_lists"] = r

    sql = f"""WITH x AS (
  SELECT pid_a pid, band FROM pair_decisions WHERE build_version = '{BUILD}' AND NOT same_supplier
  UNION ALL
  SELECT pid_b, band FROM pair_decisions WHERE build_version = '{BUILD}' AND NOT same_supplier),
a AS (SELECT pid, count(*) n, count(*) FILTER (WHERE band = 'ACCEPT') acc, count(*) FILTER (WHERE band = 'GRAY') gray
      FROM x GROUP BY pid)
SELECT count(*) AS universo, count(*) FILTER (WHERE a.pid IS NULL) AS sin_pares,
  count(*) FILTER (WHERE a.pid IS NOT NULL AND a.acc = 0 AND a.gray = 0) AS solo_reject,
  count(*) FILTER (WHERE a.gray > 0) AS con_gray, count(*) FILTER (WHERE a.acc > 0) AS con_accept,
  percentile_cont(0.5) WITHIN GROUP (ORDER BY COALESCE(a.n, 0)) AS mediana_pares
FROM {U} u LEFT JOIN a ON a.pid = u.product_id"""
    r = qd_one(sql)
    rep.sql(sql)
    rep.table(["pares entre proveedores del listado en `pair_decisions` de `cv2.5`", "listados", "%"], [
        ["sin ningún par entre proveedores", r["sin_pares"], pc(r["sin_pares"], r["universo"])],
        ["solo pares REJECT (reglas o scorer)", r["solo_reject"], pc(r["solo_reject"], r["universo"])],
        ["con algún par GRAY sin decidir", r["con_gray"], pc(r["con_gray"], r["universo"])],
        ["con algún par ACCEPT", r["con_accept"], pc(r["con_accept"], r["universo"])],
        ["mediana de pares por listado", float(r["mediana_pares"]), "—"],
    ])
    D["pairs_per_listing"] = r

    # ---------------------------------------------------------------- 4. bandas (resumen del build)
    summ = json.loads((ROOT / "docs" / "evidencia" / "cluster-v2" / f"summary-{BUILD}.json").read_text(encoding="utf-8"))
    bi, bf = summ["bands_initial"], summ["bands_final"]
    rep.w("## 4. Bandas, juez y scorer (resumen del build, `cluster-v2/summary-cv2.5.json`)")
    rep.w("")
    rows = []
    for k in ("ACCEPT", "GRAY", "REJECT"):
        rows.append([k, bi["cross_supplier_band"][k], bf["cross_supplier_band"][k]])
    rep.table(["banda (pares entre proveedores)", "tras las reglas", "final (juez caché + scorer `ps2`)"], rows)
    rr = sorted(bf["reason"].items(), key=lambda kv: -kv[1])
    rep.table(["motivo final", "pares"], [[k, v] for k, v in rr])
    D["bands"] = {"initial": bi["cross_supplier_band"], "final": bf["cross_supplier_band"], "reason_final": bf["reason"]}
    D["judge"] = summ["judge"]
    D["scorer_applied"] = summ["scorer"].get("applied")

    # ACCEPT not merged (bridges)
    sql = f"""WITH m AS (SELECT product_id, cluster_id FROM cluster_membership_v2 WHERE build_version = '{BUILD}' AND level = 'PRODUCT')
SELECT d.reason, count(*) AS accept, count(*) FILTER (WHERE ma.cluster_id <> mb.cluster_id) AS sin_fusionar
FROM pair_decisions d JOIN m ma ON ma.product_id = d.pid_a JOIN m mb ON mb.product_id = d.pid_b
WHERE d.build_version = '{BUILD}' AND NOT d.same_supplier AND d.band = 'ACCEPT'
GROUP BY ROLLUP (d.reason) ORDER BY 2 DESC"""
    rows = q(sql)
    rep.w("### 4.1 Aristas ACCEPT que el average-linkage no fusionó (tensión del grafo: posibles puentes o productos partidos)")
    rep.w("")
    rep.sql(sql)
    rep.table(["motivo", "ACCEPT", "sin fusionar", "%"],
              [[r[0] or "**total**", int(r[1]), int(r[2]), pc(int(r[2]), int(r[1]))] for r in rows])
    D["accept_unmerged"] = {(r[0] or "total"): [int(r[1]), int(r[2])] for r in rows}
    cl = summ["clusters"]
    rep.w(f"- Mayor componente conexa del grafo de ACCEPT: **{cl['partition']['accept_graph_max_component']:,}** listados "
          f"({cl['partition']['accept_graph_components_over_alarm']} componentes por encima de la alarma). Con "
          "componentes conexas (el v1) sería un solo «producto»; el average-linkage lo parte, pero cada arista ACCEPT "
          "que queda entre dos clústeres es un par que las reglas dieron por igual y el clúster no: o la regla se "
          "equivocó (puente) o el clúster partió un producto.")
    rep.w("")

    # ---------------------------------------------------------------- 5. clústeres
    rep.w("## 5. Clústeres PRODUCT y FAMILY")
    rep.w("")
    rep.table(["medida", "valor"], [
        ["clústeres PRODUCT", cl["n_clusters"]],
        ["… de un listado", f"{cl['n_singletons']:,} ({pc(cl['n_singletons'], cl['n_clusters'])})"],
        ["… con ≥ 2 proveedores (identidades)", cl["n_multi_supplier"]],
        ["tamaño (listados): 1 / 2 / 3 / 4–5 / 6–10 / 11–20 / 21–50",
         " / ".join(f"{cl['size_hist'][k]:,}" for k in ("1", "2", "3", "4-5", "6-10", "11-20", "21-50"))],
        ["identidades: 1 / 2 / 3–5 / 6–10 / 11–20 / > 20",
         " / ".join(f"{cl['suppliers_hist'][k]:,}" for k in ("1", "2", "3-5", "6-10", "11-20", ">20"))],
        ["pureza (clústeres multi)", cl["purity_multi"]],
        ["membresías por método", ", ".join(f"{k} {v:,}" for k, v in cl["join_methods_nodes"].items())],
        ["clústeres con menos identidades que cuentas", cl["clusters_fewer_identities_than_accounts"]],
        ["familias / clústeres PRODUCT con familia / con concepto",
         f"{summ['families']['n_families']:,} / {summ['families']['product_clusters_in_family']:,} / "
         f"{summ['families']['n_with_concept']:,}"],
    ])
    D["clusters"] = cl

    # ---------------------------------------------------------------- 6. ganadores
    sql = f"""SELECT w.is_candidate, COALESCE(w.is_deliverable, false) AS entregable, w.verification_status, count(*) n,
  count(*) FILTER (WHERE c.n_listings = 1) AS de_un_listado,
  count(*) FILTER (WHERE c.n_suppliers = 1) AS k1, count(*) FILTER (WHERE c.n_suppliers = 2) AS k2,
  count(*) FILTER (WHERE c.n_accounts > c.n_suppliers) AS mas_cuentas_que_identidades,
  sum((w.breakdown->'pending'->>'gray_pending')::int) AS pares_gray_pendientes,
  count(*) FILTER (WHERE (w.breakdown->'pending'->>'gray_pending')::int > 0) AS con_gray_pendiente,
  count(*) FILTER (WHERE (w.breakdown->'pending'->>'external_pairs')::int = 0) AS sin_pares_externos_no_rechazados,
  count(*) FILTER (WHERE (w.breakdown->'pending'->>'gray_judged')::int > 0) AS con_par_juzgado,
  count(*) FILTER (WHERE (w.breakdown->'pending'->>'gray_scored')::int > 0) AS con_par_del_scorer,
  round(sum((w.breakdown->>'e_s')::numeric - c.n_suppliers), 1) AS proveedores_extra_esperados,
  round(avg(w.p_low_saturation)::numeric, 3) AS p_low_media
FROM winners_v2 w JOIN clusters_v2 c USING (cluster_id)
WHERE w.build_version = '{BUILD}'
GROUP BY ROLLUP (w.is_candidate, COALESCE(w.is_deliverable, false), w.verification_status)
ORDER BY 1, 2, 3"""
    rows = qd(sql)
    rep.w("## 6. Ganadores (`winners_v2` de `cv2.5`)")
    rep.w("")
    rep.sql(sql)
    hdr = ["candidato", "entregable", "estado", "clústeres", "de 1 listado", "k=1", "k=2", "cuentas > identidades",
           "pares GRAY pendientes", "con GRAY pendiente", "sin pares externos no rechazados", "con par juzgado",
           "con par decidido por el scorer", "proveedores extra esperados (Σ E[S] − k)", "P(S≤2) media"]
    rep.table(hdr, [[
        "—" if r["is_candidate"] is None else ("sí" if r["is_candidate"] else "no"),
        "—" if r["entregable"] is None else ("sí" if r["entregable"] else "no"),
        r["verification_status"] or "(todos)", r["n"], r["de_un_listado"], r["k1"], r["k2"],
        r["mas_cuentas_que_identidades"], r["pares_gray_pendientes"], r["con_gray_pendiente"],
        r["sin_pares_externos_no_rechazados"], r["con_par_juzgado"], r["con_par_del_scorer"],
        float(r["proveedores_extra_esperados"] or 0), float(r["p_low_media"] or 0)] for r in rows])
    D["winners_rollup"] = rows
    rep.w("«sin pares externos no rechazados» = todos los pares hacia otros proveedores los rechazó una **regla** "
          "(`LOW_SIGNAL`, `PRICE_GAP`, `NO_VISUAL_LOW_TITLE`): ganadores no los carga (`scoring.py`, "
          "`band <> 'REJECT' OR band_initial = 'GRAY'`), así que el clúster queda VERIFIED sin que nadie mire un par.")
    rep.w("")

    sql = f"""SELECT c.n_suppliers AS identidades, c.n_accounts AS cuentas, count(*) AS candidatos,
  count(*) FILTER (WHERE w.is_deliverable) AS entregables
FROM winners_v2 w JOIN clusters_v2 c USING (cluster_id)
WHERE w.build_version = '{BUILD}' AND w.is_candidate GROUP BY 1, 2 ORDER BY 1, 2"""
    rows = q(sql)
    rep.w("### 6.1 Candidatos por identidades (`n_suppliers`, `sg-v1`) y cuentas (`n_accounts`)")
    rep.w("")
    rep.sql(sql)
    rep.table(["identidades", "cuentas", "candidatos", "entregables"], [[int(a), int(b), int(c), int(d)] for a, b, c, d in rows])
    D["candidates_by_identity_accounts"] = [[int(a), int(b), int(c), int(d)] for a, b, c, d in rows]

    sql = f"""SELECT CASE WHEN c.n_suppliers >= 6 THEN '6+' ELSE c.n_suppliers::text END AS identidades, count(*),
  sum(c.n_listings) AS listados
FROM clusters_v2 c WHERE c.build_version = '{BUILD}' AND c.level = 'PRODUCT' GROUP BY 1 ORDER BY 1"""
    rows = q(sql)
    rep.w("### 6.2 Todos los clústeres PRODUCT por identidades")
    rep.w("")
    rep.table(["identidades", "clústeres", "listados"], [[a, int(b), int(c)] for a, b, c in rows])
    D["clusters_by_identity"] = [[a, int(b), int(c)] for a, b, c in rows]

    # verification basis of candidates
    sql = f"""SELECT w.verification_status,
  CASE WHEN (w.breakdown->'pending'->>'gray_judged')::int > 0 AND (w.breakdown->'pending'->>'gray_scored')::int > 0 THEN 'mixed'
       WHEN (w.breakdown->'pending'->>'gray_judged')::int > 0 THEN 'judge'
       WHEN (w.breakdown->'pending'->>'gray_scored')::int > 0 THEN 'scorer'
       ELSE 'none' END AS base, count(*)
FROM winners_v2 w WHERE w.build_version = '{BUILD}' AND w.is_candidate GROUP BY 1, 2 ORDER BY 1, 2"""
    rows = q(sql)
    rep.w("### 6.3 Base de la verificación de los candidatos (`verification_basis`, D-149)")
    rep.w("")
    rep.table(["estado", "base", "candidatos"], [[a, b, int(c)] for a, b, c in rows])
    D["verification_basis"] = [[a, b, int(c)] for a, b, c in rows]

    # GRAY pairs touching candidates, by p_same
    sql = f"""WITH cand AS (SELECT cluster_id FROM winners_v2 WHERE build_version = '{BUILD}' AND is_candidate),
mem AS (SELECT m.product_id, m.cluster_id FROM cluster_membership_v2 m JOIN cand USING (cluster_id)
        WHERE m.level = 'PRODUCT' AND m.build_version = '{BUILD}'),
g AS (
  SELECT d.pid_a, d.pid_b, d.p_same FROM pair_decisions d JOIN mem ON mem.product_id = d.pid_a
  WHERE d.build_version = '{BUILD}' AND d.band = 'GRAY' AND NOT d.same_supplier
  UNION
  SELECT d.pid_a, d.pid_b, d.p_same FROM pair_decisions d JOIN mem ON mem.product_id = d.pid_b
  WHERE d.build_version = '{BUILD}' AND d.band = 'GRAY' AND NOT d.same_supplier)
SELECT CASE WHEN p_same < 0.02 THEN 'a [0.005, 0.02)' WHEN p_same < 0.05 THEN 'b [0.02, 0.05)'
            WHEN p_same < 0.2 THEN 'c [0.05, 0.2)' ELSE 'd [0.2, 0.5)' END AS p_same_ps2, count(*), round(sum(p_same)::numeric, 1)
FROM g GROUP BY ROLLUP (1) ORDER BY 1"""
    rows = q(sql)
    rep.w("### 6.4 Pares GRAY sin decidir que tocan candidatos, por `p_same` (`ps2`)")
    rep.w("")
    rep.sql(sql)
    rep.table(["`p_same`", "pares", "Σ p_same"], [[a or "**total**", int(b), float(c)] for a, b, c in rows])
    D["gray_touching_candidates"] = [[a or "total", int(b), float(c)] for a, b, c in rows]
    rep.w("H-243: en la muestra probabilística, los pares con `p_same` en [0.05, 0.2) son el mismo producto el 31 % de "
          "las veces y en [0.2, 0.5) el 80 %: la Σ p_same de la tabla subestima los duplicados pendientes.")
    rep.w("")

    md, js = rep.save()
    print(f"escrito {md} y {js}")
    return 0


def pc(k, n) -> str:
    return "—" if not n else f"{100.0 * float(k) / float(n):.1f} %"


def qd_one(sql: str) -> dict:
    from auditoria2_common import qd

    return qd(sql)[0]


def qd(sql: str) -> list[dict]:
    from auditoria2_common import qd as _qd

    return _qd(sql)


if __name__ == "__main__":
    sys.exit(main())
