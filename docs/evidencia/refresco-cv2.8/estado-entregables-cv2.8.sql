-- Entregables de cv2.8 por estado y base de verificación (solo lectura)
SELECT verification_status, count(*) FILTER (WHERE is_candidate) AS candidatos, count(*) FILTER (WHERE is_deliverable) AS entregables,
       count(*) FILTER (WHERE is_deliverable AND rank_v2 <= 100) AS top100
FROM winners_v2 WHERE build_version = 'cv2.8' GROUP BY 1 ORDER BY 1;
SELECT count(*) FILTER (WHERE is_deliverable AND rank_v2 <= 100 AND n_suppliers = 2) AS top100_k2,
       count(*) FILTER (WHERE is_deliverable AND rank_v2 <= 100 AND demand_users > 0) AS top100_con_demanda,
       round(min(p_low_saturation) FILTER (WHERE is_deliverable AND rank_v2 <= 100)::numeric, 4) AS p_min_top100
FROM winners_v2 WHERE build_version = 'cv2.8';
