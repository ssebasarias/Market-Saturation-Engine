-- Señal 5 (categoría y público): tasa de inventario privado por categoría del clúster y por tipo (tipo-v2), sobre los
-- clústeres de cv2.8 con 1 ≤ k ≤ 4 (los que sat-v1 midió: demand_users no nulo). Solo lectura.
SELECT coalesce(c.category_primary,'(sin categoría)') AS categoria, count(*) AS clusters,
       count(*) FILTER (WHERE w.is_deliverable) AS entregables,
       round(100.0*count(*) FILTER (WHERE w.demand_users > 0)/count(*),2) AS pct_inv_privado,
       round(100.0*count(*) FILTER (WHERE w.demand_units > 0)/count(*),2) AS pct_rot_privada,
       round(100.0*count(*) FILTER (WHERE w.demand_units >= 50)/count(*),2) AS pct_rot50,
       count(*) FILTER (WHERE w.demand_users > 0) AS n_inv_privado
FROM winners_v2 w JOIN clusters_v2 c ON c.cluster_id = w.cluster_id
WHERE w.build_version='cv2.8' AND w.demand_users IS NOT NULL
GROUP BY ROLLUP(coalesce(c.category_primary,'(sin categoría)')) HAVING count(*) >= 300 ORDER BY clusters DESC;
SELECT coalesce(w.type_kind,'(sin tipo)') AS type_kind, count(*) AS clusters,
       round(100.0*count(*) FILTER (WHERE w.demand_users > 0)/count(*),2) AS pct_inv_privado,
       round(100.0*count(*) FILTER (WHERE w.demand_units >= 50)/count(*),2) AS pct_rot50
FROM winners_v2 w WHERE w.build_version='cv2.8' AND w.demand_users IS NOT NULL GROUP BY 1 ORDER BY 2 DESC;
