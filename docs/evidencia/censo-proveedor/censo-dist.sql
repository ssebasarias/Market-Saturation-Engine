WITH per AS (
  SELECT supplier_id, count(*) AS n
  FROM products
  WHERE supplier_id IS NOT NULL
  GROUP BY supplier_id
)
SELECT count(*) AS proveedores,
       sum(n) AS productos,
       sum(n / 60 + 1) AS peticiones_pagina60,
       sum(CASE WHEN n <= 60 THEN 1 ELSE 0 END) AS prov_1pag,
       sum(CASE WHEN n > 600 THEN 1 ELSE 0 END) AS prov_mas600,
       max(n) AS max_n,
       percentile_cont(0.5) WITHIN GROUP (ORDER BY n) AS mediana,
       percentile_cont(0.9) WITHIN GROUP (ORDER BY n) AS p90,
       percentile_cont(0.99) WITHIN GROUP (ORDER BY n) AS p99
FROM per;
