-- Fase B de cv2.8 (ranking-v4, explorador con su compuerta, tipo-v1): cifras finales. Solo lectura.
-- 1) candidatos, entregables y estados
SELECT ranking_version, count(*) FILTER (WHERE is_candidate) AS candidatos, count(*) FILTER (WHERE is_deliverable) AS entregables,
       count(*) FILTER (WHERE is_candidate AND verification_status = 'VERIFIED') AS verified,
       count(*) FILTER (WHERE is_candidate AND verification_status = 'PENDING') AS pending,
       count(*) FILTER (WHERE is_candidate AND verification_status = 'UNVERIFIED') AS unverified,
       count(*) FILTER (WHERE is_candidate AND n_suppliers = 2) AS cand_k2
FROM winners_v2 WHERE build_version = 'cv2.8' GROUP BY 1;
-- 2) niveles de la lista completa (D-530: la regla de views/v2/winners.py:_level_expr)
SELECT CASE WHEN gate_passed AND sat_view_m = 1 THEN '1 muy_baja' WHEN gate_passed AND sat_view_m = 2 THEN '2 baja'
            WHEN gate_passed AND sat_view_m IN (3, 4) THEN '3 media' WHEN gate_passed THEN '4 alta' ELSE '5 descartable' END AS nivel,
       count(*) AS clusters,
       count(*) FILTER (WHERE type_kind = 'hero') AS heroe, count(*) FILTER (WHERE type_kind = 'catalog') AS catalogo,
       count(*) FILTER (WHERE type_kind IS NULL) AS sin_tipo
FROM winners_v2 WHERE build_version = 'cv2.8' GROUP BY 1 ORDER BY 1;
-- 3) explorador por vista (entregables = gate_passed y sat_view_m <= m) y héroe / catálogo
SELECT m, count(*) FILTER (WHERE gate_passed AND sat_view_m <= m) AS entregables_vista,
       count(*) FILTER (WHERE gate_passed AND sat_view_m <= m AND type_kind = 'hero') AS heroe,
       count(*) FILTER (WHERE gate_passed AND sat_view_m <= m AND type_kind = 'catalog') AS catalogo,
       count(DISTINCT type_group) FILTER (WHERE gate_passed AND sat_view_m <= m AND type_kind = 'catalog') AS grupos_catalogo
FROM winners_v2, generate_series(1, 4) AS m WHERE build_version = 'cv2.8' GROUP BY m ORDER BY m;
-- 4) competencia del tipo (tipo-v1)
SELECT type_level, count(*) AS clusters, count(*) FILTER (WHERE is_deliverable) AS entregables
FROM winners_v2 WHERE build_version = 'cv2.8' AND type_version IS NOT NULL GROUP BY 1 ORDER BY 1;
