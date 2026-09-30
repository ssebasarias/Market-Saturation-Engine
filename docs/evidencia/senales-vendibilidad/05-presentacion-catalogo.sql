-- Señal 4 (presentación del proveedor): qué campos existen y su cobertura en el catálogo activo PRODUCT. Solo lectura.
-- (a) fotos por producto (product_images), descripción, galería en raw_data
WITH pi AS (SELECT product_id, count(*) AS n FROM product_images GROUP BY product_id)
SELECT count(*) AS activos,
       count(*) FILTER (WHERE coalesce(pi.n,0) = 0) AS fotos_0,
       count(*) FILTER (WHERE pi.n = 1) AS fotos_1,
       count(*) FILTER (WHERE pi.n BETWEEN 2 AND 4) AS fotos_2a4,
       count(*) FILTER (WHERE pi.n >= 5) AS fotos_5mas,
       count(*) FILTER (WHERE jsonb_typeof(p.raw_data->'gallery')='array' AND jsonb_array_length(p.raw_data->'gallery')>=2) AS raw_gallery_2mas,
       count(*) FILTER (WHERE length(coalesce(p.description_clean,'')) > 50) AS desc_gt50,
       count(*) FILTER (WHERE length(coalesce(p.description_clean,'')) > 300) AS desc_gt300,
       count(*) FILTER (WHERE length(coalesce(p.app_description,'')) > 50) AS app_desc_gt50
FROM products p LEFT JOIN pi ON pi.product_id = p.product_id
WHERE p.is_active AND p.listing_kind='PRODUCT';
-- (b) fotos por época (el scraper deep solo trae la principal; las galerías vienen de la importación de junio)
WITH pi AS (SELECT product_id, count(*) AS n, min(created_at) AS primera FROM product_images GROUP BY product_id)
SELECT CASE WHEN p.created_at < '2026-09-25' THEN 'importado_mayo_junio' ELSE 'alta_deep' END AS origen,
       count(*) AS activos, round(avg(coalesce(pi.n,0)),2) AS fotos_media,
       count(*) FILTER (WHERE pi.n >= 2) AS con_2mas, round(100.0*count(*) FILTER (WHERE pi.n >= 2)/count(*),1) AS pct_2mas
FROM products p LEFT JOIN pi ON pi.product_id = p.product_id
WHERE p.is_active AND p.listing_kind='PRODUCT' GROUP BY 1;
-- (c) insignias en el título
SELECT count(*) FILTER (WHERE title ~* 'dropi\s*cup') AS dropi_cup,
       count(*) FILTER (WHERE title ~* 'verificad') AS verificado,
       count(*) FILTER (WHERE title ~* 'premium') AS premium,
       count(*) FILTER (WHERE title ~* 'exclusiv') AS exclusivo,
       count(*) FILTER (WHERE title ~* '\moriginal\M') AS original,
       count(*) FILTER (WHERE title ~* '\mpromo|oferta|combo\M') AS promo_combo
FROM products WHERE is_active AND listing_kind='PRODUCT';
-- (d) plan y verificación del proveedor (tabla suppliers) y plan en raw_data.user.plan
SELECT plan_name, count(*) AS cuentas, count(*) FILTER (WHERE is_verified) AS is_verified, count(*) FILTER (WHERE user_verified) AS user_verified
FROM suppliers GROUP BY plan_name ORDER BY cuentas DESC;
SELECT raw_data->'user'->'plan'->>'name' AS plan_raw, count(*) AS productos
FROM products WHERE is_active AND listing_kind='PRODUCT' GROUP BY 1 ORDER BY 2 DESC;
-- (e) photo_content: versiones y cobertura
SELECT detector_version, count(*) AS imagenes, count(DISTINCT product_id) AS productos,
       count(*) FILTER (WHERE NOT is_product_photo) AS no_es_foto_producto
FROM photo_content GROUP BY 1;
