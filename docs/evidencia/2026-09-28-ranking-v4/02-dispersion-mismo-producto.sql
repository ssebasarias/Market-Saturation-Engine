-- 02 · ¿Coinciden los proveedores distintos del MISMO producto en el precio sugerido? (cv2.7, clústeres PRODUCT)
-- Por clúster y por identidad de proveedor (supplier_groups sg-v2; sin grupo = la cuenta): mediana del costo
-- (sale_price) y del sugerido de sus listados activos PRODUCT con ambos precios >= 1,000 COP. Solo clústeres con
-- >= 2 identidades así. Dispersión entre identidades = max/min de esas medianas (1.00 = todos iguales) y CV.
-- Si el sugerido fuera un precio de mercado fiable, sería MENOS disperso que el costo (el mercado es uno solo).
-- Solo lectura.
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
         percentile_cont(0.5) WITHIN GROUP (ORDER BY g / c) AS mk
  FROM l GROUP BY 1, 2
), k AS (
  SELECT cluster_id, count(*) AS n_ident,
         max(c) / min(c) AS c_ratio, max(g) / min(g) AS g_ratio, max(mk) / min(mk) AS mk_ratio,
         stddev_samp(c) / avg(c) AS c_cv, stddev_samp(g) / avg(g) AS g_cv,
         corr(c, g) AS r_cg
  FROM i GROUP BY 1 HAVING count(*) >= 2
)
SELECT CASE WHEN n_ident = 2 THEN '2' WHEN n_ident <= 4 THEN '3-4' ELSE '5+' END AS identidades, count(*) clusters,
       round(percentile_cont(0.5) WITHIN GROUP (ORDER BY c_ratio)::numeric, 3) costo_maxmin_p50,
       round(percentile_cont(0.5) WITHIN GROUP (ORDER BY g_ratio)::numeric, 3) sugerido_maxmin_p50,
       round(percentile_cont(0.75) WITHIN GROUP (ORDER BY c_ratio)::numeric, 3) costo_maxmin_p75,
       round(percentile_cont(0.75) WITHIN GROUP (ORDER BY g_ratio)::numeric, 3) sugerido_maxmin_p75,
       round(percentile_cont(0.5) WITHIN GROUP (ORDER BY mk_ratio)::numeric, 3) markup_maxmin_p50,
       round(percentile_cont(0.5) WITHIN GROUP (ORDER BY c_cv)::numeric, 3) costo_cv_p50,
       round(percentile_cont(0.5) WITHIN GROUP (ORDER BY g_cv)::numeric, 3) sugerido_cv_p50,
       round(100.0 * avg((g_ratio > c_ratio + 1e-9)::int), 1) pct_sug_mas_disperso,
       round(100.0 * avg((g_ratio < c_ratio - 1e-9)::int), 1) pct_sug_menos_disperso,
       round(100.0 * avg((g_ratio >= 1.5)::int), 1) pct_sug_ratio_ge_1_5,
       round(100.0 * avg((c_ratio >= 1.5)::int), 1) pct_costo_ratio_ge_1_5
FROM k GROUP BY ROLLUP (1) ORDER BY 1 NULLS LAST;
