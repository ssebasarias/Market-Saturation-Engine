SELECT
  (SELECT count(*) FROM winners_v2 WHERE build_version = 'cv2.7') AS by_winner_build,
  (SELECT count(*) FROM winners_v2 w JOIN clusters_v2 c ON c.cluster_id = w.cluster_id
    WHERE c.build_version = 'cv2.7' AND c.level = 'PRODUCT') AS by_cluster_build_product,
  (SELECT count(*) FROM winners_v2 w JOIN clusters_v2 c ON c.cluster_id = w.cluster_id
    WHERE w.build_version = 'cv2.7' AND c.level != 'PRODUCT') AS mismatched_level;
