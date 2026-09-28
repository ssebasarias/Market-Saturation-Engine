-- 05 · ¿Cuánto más barato que los demás puede ser un proveedor del MISMO producto? (cv2.7, clústeres PRODUCT con
-- >= 3 identidades sg-v2). Por identidad: mediana de costo de sus listados activos PRODUCT (costo >= 1,000). Cociente
-- = costo de la identidad / mediana del costo de las identidades del clúster (incluida ella: con >= 3 identidades la
-- mediana no es la suya salvo que sea la del medio). Sirve de referencia para decidir
-- cuándo un producto es «comparable» con sus parecidos por título: por debajo de lo que se ve entre proveedores del
-- mismo producto, lo más probable es que sea otro producto (más chico, otra calidad, un accesorio). Solo lectura.
WITH l AS (
  SELECT m.cluster_id, COALESCE(sg.group_id, p.supplier_id) AS ident, p.sale_price::float AS c
  FROM cluster_membership_v2 m
  JOIN clusters_v2 cl ON cl.cluster_id = m.cluster_id AND cl.build_version = 'cv2.7' AND cl.level = 'PRODUCT'
  JOIN products p ON p.product_id = m.product_id
  LEFT JOIN supplier_groups sg ON sg.supplier_id = p.supplier_id AND sg.version = 'sg-v2'
  WHERE m.level = 'PRODUCT' AND p.is_active AND p.listing_kind = 'PRODUCT' AND p.supplier_id IS NOT NULL
    AND p.sale_price >= 1000
), i AS (
  SELECT cluster_id, ident, percentile_cont(0.5) WITHIN GROUP (ORDER BY c) AS c FROM l GROUP BY 1, 2
), k AS (
  SELECT cluster_id, percentile_cont(0.5) WITHIN GROUP (ORDER BY c) AS med FROM i GROUP BY 1 HAVING count(*) >= 3
), r AS (
  SELECT i.cluster_id, i.ident, i.c / k.med AS ratio FROM i JOIN k ON k.cluster_id = i.cluster_id
)
SELECT count(*) identidades, count(DISTINCT cluster_id) clusters,
       round(percentile_cont(0.01) WITHIN GROUP (ORDER BY ratio)::numeric, 3) p01,
       round(percentile_cont(0.05) WITHIN GROUP (ORDER BY ratio)::numeric, 3) p05,
       round(percentile_cont(0.10) WITHIN GROUP (ORDER BY ratio)::numeric, 3) p10,
       round(percentile_cont(0.25) WITHIN GROUP (ORDER BY ratio)::numeric, 3) p25,
       round(percentile_cont(0.50) WITHIN GROUP (ORDER BY ratio)::numeric, 3) p50,
       round(percentile_cont(0.90) WITHIN GROUP (ORDER BY ratio)::numeric, 3) p90,
       round(percentile_cont(0.95) WITHIN GROUP (ORDER BY ratio)::numeric, 3) p95,
       round(percentile_cont(0.99) WITHIN GROUP (ORDER BY ratio)::numeric, 3) p99,
       round(100.0 * avg((ratio < 0.4)::int), 2) pct_lt_04, round(100.0 * avg((ratio < 0.5)::int), 2) pct_lt_05,
       round(100.0 * avg((ratio >= 2)::int), 2) pct_ge_2
FROM r;
