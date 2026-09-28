SELECT
  CASE
    WHEN gate_passed = true AND sat_view_m = 1 THEN '1_muy_baja'
    WHEN gate_passed = true AND sat_view_m = 2 THEN '2_baja'
    WHEN gate_passed = true AND sat_view_m IN (3,4) THEN '3_media'
    WHEN gate_passed = true THEN '4_alta'
    ELSE '5_descartable'
  END AS nivel,
  count(*) AS n
FROM winners_v2 w
JOIN clusters_v2 c ON c.cluster_id = w.cluster_id
WHERE c.build_version = 'cv2.7' AND c.level = 'PRODUCT'
GROUP BY 1 ORDER BY 1;
