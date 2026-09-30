-- Entrada de la tabla de afinidad por categoría (vend-v1): conteos de inventario privado por categoría del clúster
-- en cv2.8, clústeres con 1 ≤ k ≤ 4 (demand_users medido por sat-v1). Solo lectura.
SELECT coalesce(c.category_primary,'') AS categoria, count(*) AS clusters,
       count(*) FILTER (WHERE w.demand_users > 0) AS n_inv_privado,
       count(*) FILTER (WHERE w.demand_units >= 50) AS n_rot50,
       count(*) FILTER (WHERE w.is_deliverable) AS entregables
FROM winners_v2 w JOIN clusters_v2 c ON c.cluster_id = w.cluster_id
WHERE w.build_version='cv2.8' AND w.demand_users IS NOT NULL
GROUP BY 1 ORDER BY 2 DESC;
