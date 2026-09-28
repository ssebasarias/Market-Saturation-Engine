EXPLAIN (ANALYZE, BUFFERS, TIMING)
WITH base AS (
  SELECT w.id, w.cluster_id, w.n_suppliers, w.winner_score, w.value_score,
    w.gate_passed, w.sat_view_m, w.p_le1, w.p_le2, w.p_le3, w.p_le4,
    CASE
      WHEN w.gate_passed = true AND w.sat_view_m = 1 THEN 1
      WHEN w.gate_passed = true AND w.sat_view_m = 2 THEN 2
      WHEN w.gate_passed = true AND w.sat_view_m IN (3,4) THEN 3
      WHEN w.gate_passed = true THEN 4
      ELSE 5
    END AS level,
    CASE w.sat_view_m WHEN 1 THEN w.p_le1 WHEN 2 THEN w.p_le2 WHEN 3 THEN w.p_le3 WHEN 4 THEN w.p_le4 ELSE w.p_le4 END AS eff_p
  FROM winners_v2 w JOIN clusters_v2 c ON c.cluster_id = w.cluster_id
  WHERE c.build_version = 'cv2.7' AND c.level = 'PRODUCT'
)
SELECT cluster_id, level FROM base ORDER BY level LIMIT 48;
