WITH cand AS (
  SELECT cluster_id, verification_status AS st, is_deliverable AS deliv, rank_v2
  FROM winners_v2 WHERE build_version = 'cv2.5' AND is_candidate),
mem AS (
  SELECT m.cluster_id, m.product_id FROM cluster_membership_v2 m JOIN cand USING (cluster_id)
  WHERE m.level = 'PRODUCT' AND m.build_version = 'cv2.5'),
dp AS (
  SELECT mem.cluster_id, d.pid_a, d.pid_b, d.band, d.band_initial, d.band_source, d.pid_b AS other
  FROM mem JOIN pair_decisions d ON d.pid_a = mem.product_id AND d.build_version = 'cv2.5' AND NOT d.same_supplier
  UNION ALL
  SELECT mem.cluster_id, d.pid_a, d.pid_b, d.band, d.band_initial, d.band_source, d.pid_a
  FROM mem JOIN pair_decisions d ON d.pid_b = mem.product_id AND d.build_version = 'cv2.5' AND NOT d.same_supplier),
lab AS (
  SELECT pid_a, pid_b,
         bool_or(upper(label) IN ('SAME', 'VARIANT')) AS any_pos,
         bool_or(upper(label) = 'DIFFERENT') AS any_neg
  FROM pair_labels WHERE source IN ('HUMAN', 'CLAUDE') AND upper(label) IN ('SAME', 'VARIANT', 'DIFFERENT')
  GROUP BY 1, 2),
x AS (
  SELECT dp.*, l.any_pos, l.any_neg, mo.cluster_id AS other_cluster
  FROM dp JOIN lab l ON l.pid_a = dp.pid_a AND l.pid_b = dp.pid_b
  LEFT JOIN cluster_membership_v2 mo ON mo.product_id = dp.other AND mo.level = 'PRODUCT' AND mo.build_version = 'cv2.5'
  WHERE COALESCE(dp.band_source, '') NOT IN ('HUMAN', 'CLAUDE') AND mo.cluster_id IS DISTINCT FROM dp.cluster_id),
g AS (
  SELECT dp.cluster_id, count(*) AS n_gray
  FROM dp LEFT JOIN cluster_membership_v2 mo ON mo.product_id = dp.other AND mo.level = 'PRODUCT' AND mo.build_version = 'cv2.5'
  WHERE dp.band = 'GRAY' AND mo.cluster_id IS DISTINCT FROM dp.cluster_id GROUP BY 1),
per AS (
  SELECT c.cluster_id, c.st, c.deliv, c.rank_v2,
         count(x.pid_a) AS n_lab, count(x.pid_a) FILTER (WHERE x.band = 'GRAY') AS n_lab_gray,
         bool_or(x.any_pos) AS pos, COALESCE(max(g.n_gray), 0) AS n_gray
  FROM cand c LEFT JOIN x ON x.cluster_id = c.cluster_id LEFT JOIN g ON g.cluster_id = c.cluster_id
  GROUP BY 1, 2, 3, 4)
SELECT CASE WHEN rank_v2 <= 100 THEN 'top-100' WHEN deliv THEN 'entregable' ELSE 'candidato' END AS grupo, st,
       count(*) AS candidatos,
       count(*) FILTER (WHERE n_lab > 0) AS con_pares_etiquetados_no_aplicados,
       count(*) FILTER (WHERE st = 'PENDING' AND n_gray > 0 AND n_lab_gray = n_gray) AS pending_todos_grises_etiquetados,
       count(*) FILTER (WHERE pos) AS con_algun_positivo
FROM per GROUP BY 1, 2 ORDER BY 1, 2
