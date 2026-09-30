-- Cifras de cv2.9 frente a cv2.8 (agente-refresco-cv29, 2026-09-30). Solo lectura.
-- Uso: py .claude/skills/mse-contexto/scripts/sql_ro.py -f docs/evidencia/refresco-cv2.9/cifras-cv2.8-cv2.9.sql
-- 1) candidatos, entregables, estados, k de los candidatos
SELECT build_version, ranking_version, count(*) AS filas, count(*) FILTER (WHERE is_candidate) AS candidatos,
       count(*) FILTER (WHERE is_deliverable) AS entregables,
       count(*) FILTER (WHERE is_candidate AND verification_status = 'VERIFIED') AS verified,
       count(*) FILTER (WHERE is_candidate AND verification_status = 'PENDING') AS pending,
       count(*) FILTER (WHERE is_candidate AND verification_status = 'UNVERIFIED') AS unverified,
       count(*) FILTER (WHERE is_candidate AND n_suppliers = 2) AS cand_k2,
       count(*) FILTER (WHERE is_deliverable AND n_suppliers = 2) AS entreg_k2
FROM winners_v2 WHERE build_version IN ('cv2.8', 'cv2.9') GROUP BY 1, 2 ORDER BY 1;
-- 2) niveles de la lista completa (D-530 + piso de marca D-561, como views/v2/winners.py:_level_expr)
SELECT build_version,
       CASE GREATEST(
              CASE WHEN gate_passed AND sat_view_m = 1 THEN 1 WHEN gate_passed AND sat_view_m = 2 THEN 2
                   WHEN gate_passed AND sat_view_m IN (3, 4) THEN 3 WHEN gate_passed THEN 4 ELSE 5 END,
              CASE WHEN gate_passed AND brand_suppliers >= 5 THEN 4 WHEN gate_passed AND brand_suppliers >= 3 THEN 3 ELSE 0 END)
         WHEN 1 THEN '1 muy_baja' WHEN 2 THEN '2 baja' WHEN 3 THEN '3 media' WHEN 4 THEN '4 alta' ELSE '5 descartable' END AS nivel,
       count(*) AS clusters,
       count(*) FILTER (WHERE type_kind = 'hero') AS heroe, count(*) FILTER (WHERE type_kind = 'catalog') AS catalogo,
       count(*) FILTER (WHERE type_kind = 'insumo') AS insumo, count(*) FILTER (WHERE type_kind IS NULL) AS sin_tipo
FROM winners_v2 WHERE build_version IN ('cv2.8', 'cv2.9') GROUP BY 1, 2 ORDER BY 1, 2;
-- 3) explorador por vista (entregables de la vista = gate_passed y sat_view_m <= m)
SELECT build_version, m, count(*) FILTER (WHERE gate_passed AND sat_view_m <= m) AS entregables_vista,
       count(*) FILTER (WHERE gate_passed AND sat_view_m <= m AND n_suppliers = 2) AS k2,
       count(*) FILTER (WHERE gate_passed AND sat_view_m <= m AND n_suppliers = 3) AS k3,
       count(*) FILTER (WHERE gate_passed AND sat_view_m <= m AND type_kind = 'hero') AS heroe,
       count(*) FILTER (WHERE gate_passed AND sat_view_m <= m AND type_kind = 'catalog') AS catalogo
FROM winners_v2, generate_series(1, 4) AS m WHERE build_version IN ('cv2.8', 'cv2.9') GROUP BY 1, 2 ORDER BY 1, 2;
-- 4) motivos de exclusión de la compuerta ranking-v4f entre los candidatos
SELECT w.build_version, f.motivo, count(*) AS candidatos
FROM winners_v2 w, jsonb_array_elements_text(COALESCE(w.ranking_breakdown -> 'gate' -> 'failed', '[]'::jsonb)) AS f(motivo)
WHERE w.build_version IN ('cv2.8', 'cv2.9') AND w.is_candidate GROUP BY 1, 2 ORDER BY 1, 3 DESC;
-- 5) top-100 entregable: estados, k, P mínima
SELECT build_version, count(*) FILTER (WHERE verification_status = 'VERIFIED') AS verified,
       count(*) FILTER (WHERE verification_status = 'PENDING') AS pending,
       count(*) FILTER (WHERE n_suppliers = 2) AS k2, count(*) FILTER (WHERE demand_users > 0) AS con_demanda,
       round(min(p_low_saturation)::numeric, 4) AS p_min
FROM winners_v2 WHERE build_version IN ('cv2.8', 'cv2.9') AND is_deliverable AND rank_v2 <= 100 GROUP BY 1 ORDER BY 1;
-- 6) parámetros del modelo de ganadores
SELECT build_version, breakdown -> 'params' ->> 'pi' AS pi, breakdown -> 'params' ->> 'q_gray_logit_shift' AS q_shift,
       breakdown -> 'params' ->> 'supplier_identity_version' AS sg, breakdown -> 'params' -> 'prior' AS prior
FROM winners_v2 WHERE build_version IN ('cv2.8', 'cv2.9') AND is_candidate AND rank_v2 = 1;
