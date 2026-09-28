SELECT json_object_agg(supplier_id, n ORDER BY supplier_id)::text AS base
FROM (
  SELECT supplier_id, count(*) AS n
  FROM products
  WHERE is_active AND supplier_id IS NOT NULL
  GROUP BY supplier_id
) t;
