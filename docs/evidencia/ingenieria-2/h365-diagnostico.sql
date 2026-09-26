-- H-365 diagnóstico (solo lectura)
SELECT count(*) FILTER (WHERE nh > 1) AS urls_con_hash_distinto, count(DISTINCT product_id) FILTER (WHERE nh > 1) AS productos
FROM (SELECT pi.product_id, pi.url, count(DISTINCT ih.phash) nh
      FROM product_images pi JOIN image_hashes ih ON ih.image_id = pi.id AND ih.status = 'OK'
      GROUP BY pi.product_id, pi.url HAVING count(*) > 1) g;
-- ejemplo: el lienzo PAISAJE-MAR-06
SELECT pi.product_id, pi.position, pi.is_main, right(pi.url, 60) AS url, ih.phash, ih.status, ih.computed_at, pi.created_at
FROM product_images pi LEFT JOIN image_hashes ih ON ih.image_id = pi.id
WHERE pi.product_id IN (SELECT product_id FROM product_images WHERE url ILIKE '%PAISAJE-MAR-06%' LIMIT 1)
ORDER BY pi.position;
SELECT p.product_id, jsonb_array_length(p.raw_data->'gallery') AS n_gallery, p.updated_at, p.created_at,
       (SELECT count(*) FROM product_images i WHERE i.product_id = p.product_id) AS n_rows
FROM products p WHERE p.product_id IN (SELECT product_id FROM product_images WHERE url ILIKE '%PAISAJE-MAR-06%' LIMIT 1);
SELECT ord - 1 AS pos, right(COALESCE(g->>'urlS3', g->>'url'), 60) AS url_gallery
FROM products p, jsonb_array_elements(p.raw_data->'gallery') WITH ORDINALITY AS t(g, ord)
WHERE p.product_id IN (SELECT product_id FROM product_images WHERE url ILIKE '%PAISAJE-MAR-06%' LIMIT 1);
-- H-365 alcance (solo lectura). n_gallery = elementos del gallery actual en raw_data.
WITH g AS (
  SELECT p.product_id, CASE WHEN jsonb_typeof(p.raw_data->'gallery') = 'array'
                            THEN jsonb_array_length(p.raw_data->'gallery') ELSE 0 END AS n_gallery
  FROM products p WHERE EXISTS (SELECT 1 FROM product_images i WHERE i.product_id = p.product_id)
), r AS (
  SELECT i.product_id, count(*) AS n_rows, count(*) FILTER (WHERE i.position >= g.n_gallery) AS n_orphan,
         count(*) FILTER (WHERE i.is_main) AS n_main
  FROM product_images i JOIN g USING (product_id) GROUP BY i.product_id
), d AS (
  SELECT product_id FROM (SELECT pi.product_id, pi.url, count(DISTINCT ih.phash) nh
      FROM product_images pi JOIN image_hashes ih ON ih.image_id = pi.id AND ih.status = 'OK'
      GROUP BY pi.product_id, pi.url HAVING count(*) > 1) x WHERE nh > 1 GROUP BY product_id
)
SELECT count(*) AS productos_con_imagenes,
       count(*) FILTER (WHERE n_orphan > 0) AS productos_con_filas_huerfanas,
       sum(n_orphan) AS filas_huerfanas,
       count(*) FILTER (WHERE n_main > 1) AS productos_con_2_principales,
       count(*) FILTER (WHERE product_id IN (SELECT product_id FROM d)) AS productos_url_repetida_hash_distinto,
       count(*) FILTER (WHERE product_id IN (SELECT product_id FROM d) AND n_orphan > 0) AS de_ellos_con_huerfanas
FROM r;
-- filas con hash por estado
SELECT status, count(*) FROM image_hashes GROUP BY 1 ORDER BY 2 DESC;
SELECT count(*) AS filas_product_images, count(ih.image_id) AS con_hash FROM product_images pi LEFT JOIN image_hashes ih ON ih.image_id = pi.id;
