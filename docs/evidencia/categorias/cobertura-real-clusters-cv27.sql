SELECT build_version, count(*) AS n_clusters,
       count(*) FILTER (WHERE category_primary IS NOT NULL) AS with_category
FROM clusters_v2
WHERE build_version IN ('cv2.7', 'cv2.8')
GROUP BY build_version;

-- categorias con conteos de entregables por vista 1 / hasta2 / 3 / 4 en cv2.7 (D-472 b, entrega final)
SELECT c.category_primary,
       count(*) FILTER (WHERE w.sat_view_m = 1 AND w.gate_passed) AS v1,
       count(*) FILTER (WHERE w.sat_view_m <= 2 AND w.gate_passed) AS v2,
       count(*) FILTER (WHERE w.sat_view_m <= 3 AND w.gate_passed) AS v3,
       count(*) FILTER (WHERE w.sat_view_m <= 4 AND w.gate_passed) AS v4
FROM clusters_v2 c
JOIN winners_v2 w ON w.cluster_id = c.cluster_id
WHERE c.build_version = 'cv2.7' AND c.category_primary IS NOT NULL
GROUP BY c.category_primary
ORDER BY v2 DESC
LIMIT 20;
