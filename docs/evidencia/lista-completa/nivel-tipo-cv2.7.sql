SELECT
  CASE
    WHEN w.gate_passed = true AND w.sat_view_m = 1 THEN '1_muy_baja'
    WHEN w.gate_passed = true AND w.sat_view_m = 2 THEN '2_baja'
    WHEN w.gate_passed = true AND w.sat_view_m IN (3,4) THEN '3_media'
    WHEN w.gate_passed = true THEN '4_alta'
    ELSE '5_descartable'
  END AS nivel,
  w.type_kind,
  count(*) AS n
FROM winners_v2 w
WHERE w.build_version = 'cv2.7'
GROUP BY 1, 2 ORDER BY 1, 2;
