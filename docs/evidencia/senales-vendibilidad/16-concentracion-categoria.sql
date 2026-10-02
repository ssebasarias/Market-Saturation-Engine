-- ¿La tasa de inventario privado de una categoría viene de pocos proveedores? Por categoría del clúster (cv2.8,
-- 1 ≤ k ≤ 4): clústeres con inventario privado, proveedores (cuenta del representante) distintos entre ellos y la
-- parte del proveedor con más clústeres con inventario privado. Solo lectura.
WITH x AS (
  SELECT coalesce(c.category_primary,'') AS cat, w.cluster_id, (w.demand_users > 0) AS ppi,
         p.supplier_id
  FROM winners_v2 w JOIN clusters_v2 c ON c.cluster_id = w.cluster_id
  JOIN products p ON p.product_id = c.representative_product_id
  WHERE w.build_version = 'cv2.8' AND w.demand_users IS NOT NULL
), s AS (
  SELECT cat, supplier_id, count(*) FILTER (WHERE ppi) AS n_ppi, count(*) AS n FROM x GROUP BY 1, 2
)
SELECT cat AS categoria, sum(n) AS clusters, sum(n_ppi) AS con_inv_privado,
       count(*) FILTER (WHERE n_ppi > 0) AS proveedores_con_inv,
       count(*) AS proveedores,
       round(100.0 * max(n_ppi) / nullif(sum(n_ppi),0), 1) AS pct_top1,
       round(100.0 * (SELECT sum(t.n_ppi) FROM (SELECT n_ppi FROM s s2 WHERE s2.cat = s.cat ORDER BY n_ppi DESC LIMIT 5) t)
             / nullif(sum(n_ppi),0), 1) AS pct_top5,
       round(100.0 * count(*) FILTER (WHERE n_ppi > 0) / count(*), 2) AS pct_proveedores_con_inv
FROM s GROUP BY cat HAVING sum(n) >= 1000 ORDER BY sum(n_ppi)::float / sum(n) DESC;
