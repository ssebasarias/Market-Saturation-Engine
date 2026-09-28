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
  FROM winners_v2 w
  WHERE w.build_version = 'cv2.7'
), scored AS (
  SELECT *,
    CASE
      WHEN eff_p IS NULL THEN 0
      WHEN eff_p >= 0.99 - 1e-12 THEN 5
      WHEN eff_p >= 0.98 - 1e-12 THEN 4
      WHEN eff_p >= 0.95 - 1e-12 THEN 3
      WHEN eff_p >= 0.90 - 1e-12 THEN 2
      WHEN eff_p >= 0.80 - 1e-12 THEN 1
      ELSE 0
    END AS eff_band
  FROM base
)
SELECT cluster_id, level,
  CASE WHEN gate_passed = true THEN eff_band + COALESCE(value_score, 0.0) ELSE COALESCE(value_score, -1000000.0) END AS score_vigente
FROM scored
ORDER BY level ASC,
  (CASE WHEN gate_passed = true THEN eff_band + COALESCE(value_score, 0.0) ELSE COALESCE(value_score, -1000000.0) END) DESC NULLS LAST,
  n_suppliers ASC NULLS LAST, winner_score DESC NULLS LAST, id
LIMIT 48 OFFSET 0;
