-- 03 · ¿El sugerido predice la demanda? Rotación del inventario privado (H-414: Σ max(separado − stock, 0) por
-- entrada, sin el propio proveedor) por banda de costo y por banda de markup (sugerido / costo), listados activos
-- PRODUCT con costo >= 1,000. Solo lectura.
WITH inv AS (
  SELECT p.product_id,
         SUM(GREATEST(COALESCE((e->>'last_quantity_separed')::numeric, 0) - COALESCE((e->>'stock')::numeric, 0), 0)) AS rot
  FROM products p, jsonb_array_elements(p.raw_data->'private_product_inventories') e
  WHERE p.is_active AND p.listing_kind = 'PRODUCT'
    AND jsonb_typeof(p.raw_data->'private_product_inventories') = 'array'
    AND (e->>'user_id') IS DISTINCT FROM p.supplier_id::text
    AND (e->>'last_quantity_separed') ~ '^-?[0-9]+(\.[0-9]+)?$' AND COALESCE(e->>'stock', '0') ~ '^-?[0-9]+(\.[0-9]+)?$'
  GROUP BY 1
), l AS (
  SELECT p.product_id, p.sale_price::float c,
         CASE WHEN p.suggested_price >= 1000 THEN p.suggested_price::float / p.sale_price::float END mk,
         COALESCE(inv.rot, 0) rot
  FROM products p LEFT JOIN inv ON inv.product_id = p.product_id
  WHERE p.is_active AND p.listing_kind = 'PRODUCT' AND p.sale_price >= 1000
)
SELECT 'costo' eje, CASE WHEN c < 5000 THEN '1 <5k' WHEN c < 10000 THEN '2 5-10k' WHEN c < 20000 THEN '3 10-20k'
            WHEN c < 40000 THEN '4 20-40k' WHEN c < 60000 THEN '5 40-60k' WHEN c < 90000 THEN '6 60-90k'
            WHEN c < 150000 THEN '7 90-150k' ELSE '8 >=150k' END banda, count(*) n,
       round(100.0 * avg((rot > 0)::int), 2) pct_rot_gt0, round(100.0 * avg((rot >= 50)::int), 2) pct_rot_ge50,
       round(100.0 * avg((rot >= 200)::int), 2) pct_rot_ge200, sum((rot >= 50)::int) n_rot_ge50
FROM l GROUP BY 1, 2
UNION ALL
SELECT 'markup', CASE WHEN mk IS NULL THEN '0 sin sugerido' WHEN mk < 1.25 THEN '1 <1.25' WHEN mk < 1.5 THEN '2 1.25-1.5'
            WHEN mk < 2 THEN '3 1.5-2' WHEN mk < 2.5 THEN '4 2-2.5' WHEN mk < 3.2 THEN '5 2.5-3.2'
            WHEN mk < 5 THEN '6 3.2-5' ELSE '7 >=5' END, count(*),
       round(100.0 * avg((rot > 0)::int), 2), round(100.0 * avg((rot >= 50)::int), 2),
       round(100.0 * avg((rot >= 200)::int), 2), sum((rot >= 50)::int)
FROM l GROUP BY 1, 2 ORDER BY 1, 2;
WITH inv AS (
  SELECT p.product_id,
         SUM(GREATEST(COALESCE((e->>'last_quantity_separed')::numeric, 0) - COALESCE((e->>'stock')::numeric, 0), 0)) AS rot
  FROM products p, jsonb_array_elements(p.raw_data->'private_product_inventories') e
  WHERE p.is_active AND p.listing_kind = 'PRODUCT'
    AND jsonb_typeof(p.raw_data->'private_product_inventories') = 'array'
    AND (e->>'user_id') IS DISTINCT FROM p.supplier_id::text
    AND (e->>'last_quantity_separed') ~ '^-?[0-9]+(\.[0-9]+)?$' AND COALESCE(e->>'stock', '0') ~ '^-?[0-9]+(\.[0-9]+)?$'
  GROUP BY 1
)
SELECT 'rot>=50' grupo, count(*) n,
       round(percentile_cont(0.05) WITHIN GROUP (ORDER BY p.sale_price)::numeric, 0) c_p05,
       round(percentile_cont(0.10) WITHIN GROUP (ORDER BY p.sale_price)::numeric, 0) c_p10,
       round(percentile_cont(0.25) WITHIN GROUP (ORDER BY p.sale_price)::numeric, 0) c_p25,
       round(percentile_cont(0.50) WITHIN GROUP (ORDER BY p.sale_price)::numeric, 0) c_p50,
       round(percentile_cont(0.75) WITHIN GROUP (ORDER BY p.sale_price)::numeric, 0) c_p75,
       round(percentile_cont(0.90) WITHIN GROUP (ORDER BY p.sale_price)::numeric, 0) c_p90,
       round(percentile_cont(0.95) WITHIN GROUP (ORDER BY p.sale_price)::numeric, 0) c_p95
FROM products p JOIN inv ON inv.product_id = p.product_id WHERE inv.rot >= 50 AND p.sale_price >= 1000
UNION ALL
SELECT 'catalogo', count(*),
       round(percentile_cont(0.05) WITHIN GROUP (ORDER BY p.sale_price)::numeric, 0),
       round(percentile_cont(0.10) WITHIN GROUP (ORDER BY p.sale_price)::numeric, 0),
       round(percentile_cont(0.25) WITHIN GROUP (ORDER BY p.sale_price)::numeric, 0),
       round(percentile_cont(0.50) WITHIN GROUP (ORDER BY p.sale_price)::numeric, 0),
       round(percentile_cont(0.75) WITHIN GROUP (ORDER BY p.sale_price)::numeric, 0),
       round(percentile_cont(0.90) WITHIN GROUP (ORDER BY p.sale_price)::numeric, 0),
       round(percentile_cont(0.95) WITHIN GROUP (ORDER BY p.sale_price)::numeric, 0)
FROM products p WHERE p.is_active AND p.listing_kind = 'PRODUCT' AND p.sale_price >= 1000;
