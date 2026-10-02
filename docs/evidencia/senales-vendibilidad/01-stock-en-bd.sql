-- Señal 1 (rotación de stock): ¿qué stock guarda la BD? Solo lectura.
-- (a) product_stock_log (tabla de historia de stock) y columnas de stock en products
SELECT 'product_stock_log' AS tabla, count(*) AS filas FROM product_stock_log;
-- (b) productos por época de última vista y forma de raw_data (claves de stock presentes)
SELECT CASE WHEN last_seen_at >= '2026-09-25' THEN 'visto_deep' WHEN last_seen_at IS NULL THEN 'sin_last_seen' ELSE 'solo_junio' END AS epoca,
       count(*) AS productos,
       count(*) FILTER (WHERE raw_data ? 'warehouse_product') AS con_warehouse_product,
       count(*) FILTER (WHERE jsonb_typeof(raw_data->'warehouse_product')='array' AND jsonb_array_length(raw_data->'warehouse_product')>0) AS wp_no_vacio,
       count(*) FILTER (WHERE jsonb_typeof(raw_data->'variations')='array' AND jsonb_array_length(raw_data->'variations')>0) AS con_variaciones,
       count(*) FILTER (WHERE raw_data ? 'stock') AS con_stock_top,
       count(*) FILTER (WHERE raw_data ? 'total_stock') AS con_total_stock,
       count(*) FILTER (WHERE raw_data ? 'description') AS con_description_raw,
       count(*) FILTER (WHERE raw_data ? 'private_product_inventories') AS con_ppi
FROM products GROUP BY 1 ORDER BY 1;
