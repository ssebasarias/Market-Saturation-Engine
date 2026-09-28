-- 02b · Para el MISMO producto (clúster de cv2.7 con >= 2 identidades), ¿cuánto cambia la «ganancia» (sugerido −
-- costo) que promete cada proveedor? Por identidad: medianas de costo, sugerido y ganancia de sus listados activos
-- PRODUCT con ambos precios >= 1,000 COP. Diferencia entre la ganancia más alta y la más baja del clúster, en COP y
-- frente a la mediana de ganancias; y qué parte de la diferencia de sugerido explica la diferencia de costo. Solo lectura.
WITH l AS (
  SELECT m.cluster_id, COALESCE(sg.group_id, p.supplier_id) AS ident,
         p.sale_price::float AS c, p.suggested_price::float AS g
  FROM cluster_membership_v2 m
  JOIN clusters_v2 cl ON cl.cluster_id = m.cluster_id AND cl.build_version = 'cv2.7' AND cl.level = 'PRODUCT'
  JOIN products p ON p.product_id = m.product_id
  LEFT JOIN supplier_groups sg ON sg.supplier_id = p.supplier_id AND sg.version = 'sg-v2'
  WHERE m.level = 'PRODUCT' AND p.is_active AND p.listing_kind = 'PRODUCT' AND p.supplier_id IS NOT NULL
    AND p.sale_price >= 1000 AND p.suggested_price >= 1000
), i AS (
  SELECT cluster_id, ident,
         percentile_cont(0.5) WITHIN GROUP (ORDER BY c) AS c, percentile_cont(0.5) WITHIN GROUP (ORDER BY g) AS g,
         percentile_cont(0.5) WITHIN GROUP (ORDER BY g - c) AS gan
  FROM l GROUP BY 1, 2
), k AS (
  SELECT cluster_id, count(*) n, max(gan) - min(gan) AS gan_spread, percentile_cont(0.5) WITHIN GROUP (ORDER BY gan) gan_med,
         max(c) - min(c) AS c_spread, max(g) - min(g) AS g_spread,
         -- the cheapest supplier promises more profit? (sign of corr between cost and promised profit)
         corr(c, gan) AS r_c_gan
  FROM i GROUP BY 1 HAVING count(*) >= 2
)
SELECT count(*) clusters,
       round(percentile_cont(0.5) WITHIN GROUP (ORDER BY gan_spread)::numeric, 0) dif_ganancia_p50_cop,
       round(percentile_cont(0.75) WITHIN GROUP (ORDER BY gan_spread)::numeric, 0) dif_ganancia_p75_cop,
       round(percentile_cont(0.5) WITHIN GROUP (ORDER BY c_spread)::numeric, 0) dif_costo_p50_cop,
       round(percentile_cont(0.5) WITHIN GROUP (ORDER BY g_spread)::numeric, 0) dif_sugerido_p50_cop,
       round(100.0 * avg((gan_spread >= 20000)::int), 1) pct_dif_ganancia_ge_20000,
       round(100.0 * avg((gan_med > 0 AND gan_spread >= gan_med)::int), 1) pct_dif_ganancia_ge_mediana,
       round(100.0 * avg((g_spread > c_spread)::int), 1) pct_dif_sug_mayor_que_dif_costo
FROM k;
