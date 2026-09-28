-- 01 · Cociente sugerido / costo (markup) sobre los listados activos PRODUCT con ambos precios >= 1,000 COP.
-- Solo lectura (mse_dev). Global, por tipo de producto (SIMPLE/VARIABLE), por banda de costo y por categoría de Dropi.
WITH l AS (
  SELECT p.product_id, p.sale_price::float AS c, p.suggested_price::float AS g,
         p.suggested_price::float / p.sale_price::float AS mk, p.product_type,
         COALESCE(NULLIF(p.raw_data->'categories'->0->>'name', ''), '(sin categoría)') AS cat
  FROM products p
  WHERE p.is_active AND p.listing_kind = 'PRODUCT' AND p.sale_price >= 1000 AND p.suggested_price >= 1000
)
SELECT 'global' AS grupo, count(*) n,
       round(percentile_cont(0.10) WITHIN GROUP (ORDER BY mk)::numeric, 2) p10,
       round(percentile_cont(0.25) WITHIN GROUP (ORDER BY mk)::numeric, 2) p25,
       round(percentile_cont(0.50) WITHIN GROUP (ORDER BY mk)::numeric, 2) p50,
       round(percentile_cont(0.75) WITHIN GROUP (ORDER BY mk)::numeric, 2) p75,
       round(percentile_cont(0.90) WITHIN GROUP (ORDER BY mk)::numeric, 2) p90,
       round(percentile_cont(0.95) WITHIN GROUP (ORDER BY mk)::numeric, 2) p95,
       round(100.0 * avg((mk < 1)::int), 1) pct_lt1, round(100.0 * avg((mk > 3.2)::int), 1) pct_gt32,
       round(100.0 * avg((mk >= 5)::int), 1) pct_ge5
FROM l;
WITH l AS (
  SELECT p.sale_price::float AS c, p.suggested_price::float / p.sale_price::float AS mk, p.product_type
  FROM products p
  WHERE p.is_active AND p.listing_kind = 'PRODUCT' AND p.sale_price >= 1000 AND p.suggested_price >= 1000
)
SELECT COALESCE(product_type, '?') AS tipo, count(*) n,
       round(percentile_cont(0.25) WITHIN GROUP (ORDER BY mk)::numeric, 2) p25,
       round(percentile_cont(0.50) WITHIN GROUP (ORDER BY mk)::numeric, 2) p50,
       round(percentile_cont(0.75) WITHIN GROUP (ORDER BY mk)::numeric, 2) p75,
       round(percentile_cont(0.90) WITHIN GROUP (ORDER BY mk)::numeric, 2) p90,
       round(100.0 * avg((mk > 3.2)::int), 1) pct_gt32
FROM l GROUP BY 1 ORDER BY n DESC;
WITH l AS (
  SELECT p.sale_price::float AS c, p.suggested_price::float / p.sale_price::float AS mk,
         (p.suggested_price - p.sale_price)::float AS gan
  FROM products p
  WHERE p.is_active AND p.listing_kind = 'PRODUCT' AND p.sale_price >= 1000 AND p.suggested_price >= 1000
)
SELECT CASE WHEN c < 5000 THEN '1 <5k' WHEN c < 10000 THEN '2 5-10k' WHEN c < 20000 THEN '3 10-20k'
            WHEN c < 40000 THEN '4 20-40k' WHEN c < 80000 THEN '5 40-80k' WHEN c < 160000 THEN '6 80-160k'
            ELSE '7 >=160k' END AS banda_costo, count(*) n,
       round(percentile_cont(0.25) WITHIN GROUP (ORDER BY mk)::numeric, 2) mk_p25,
       round(percentile_cont(0.50) WITHIN GROUP (ORDER BY mk)::numeric, 2) mk_p50,
       round(percentile_cont(0.75) WITHIN GROUP (ORDER BY mk)::numeric, 2) mk_p75,
       round(percentile_cont(0.90) WITHIN GROUP (ORDER BY mk)::numeric, 2) mk_p90,
       round(percentile_cont(0.50) WITHIN GROUP (ORDER BY gan)::numeric, 0) ganancia_p50,
       round(100.0 * avg((mk > 3.2)::int), 1) pct_gt32
FROM l GROUP BY 1 ORDER BY 1;
WITH l AS (
  SELECT p.sale_price::float / 1 AS c, p.suggested_price::float / p.sale_price::float AS mk,
         COALESCE(NULLIF(p.raw_data->'categories'->0->>'name', ''), '(sin categoría)') AS cat
  FROM products p
  WHERE p.is_active AND p.listing_kind = 'PRODUCT' AND p.sale_price >= 1000 AND p.suggested_price >= 1000
)
SELECT cat, count(*) n,
       round(percentile_cont(0.50) WITHIN GROUP (ORDER BY c)::numeric, 0) costo_p50,
       round(percentile_cont(0.25) WITHIN GROUP (ORDER BY mk)::numeric, 2) mk_p25,
       round(percentile_cont(0.50) WITHIN GROUP (ORDER BY mk)::numeric, 2) mk_p50,
       round(percentile_cont(0.75) WITHIN GROUP (ORDER BY mk)::numeric, 2) mk_p75,
       round(percentile_cont(0.90) WITHIN GROUP (ORDER BY mk)::numeric, 2) mk_p90,
       round(100.0 * avg((mk > 3.2)::int), 1) pct_gt32
FROM l GROUP BY 1 HAVING count(*) >= 1500 ORDER BY n DESC;
