-- Señal 2 (inventario privado) en cv2.8. Solo lectura. demand_* los escribió sat-v1 (explorer.attach_demand):
-- usuarios distintos del proveedor con inventario privado del producto y Σ max(last_quantity_separed − stock, 0).
-- (a) cobertura en entregables y en todo el build
SELECT 'entregables' AS conjunto, count(*) AS n,
       count(*) FILTER (WHERE demand_users IS NOT NULL) AS medidos,
       count(*) FILTER (WHERE demand_users > 0) AS con_usuarios,
       round(100.0*count(*) FILTER (WHERE demand_users > 0)/count(*),2) AS pct_usuarios,
       count(*) FILTER (WHERE demand_units > 0) AS con_rotacion,
       round(100.0*count(*) FILTER (WHERE demand_units > 0)/count(*),2) AS pct_rotacion,
       count(*) FILTER (WHERE demand_units >= 50) AS rot_ge50
FROM winners_v2 WHERE build_version='cv2.8' AND is_deliverable
UNION ALL
SELECT 'ganadores_k1a4', count(*), count(*) FILTER (WHERE demand_users IS NOT NULL),
       count(*) FILTER (WHERE demand_users > 0), round(100.0*count(*) FILTER (WHERE demand_users > 0)/count(*),2),
       count(*) FILTER (WHERE demand_units > 0), round(100.0*count(*) FILTER (WHERE demand_units > 0)/count(*),2),
       count(*) FILTER (WHERE demand_units >= 50)
FROM winners_v2 WHERE build_version='cv2.8' AND demand_users IS NOT NULL;
-- (b) distribución en los entregables con usuarios > 0
SELECT percentile_disc(ARRAY[0.25,0.5,0.75,0.9,0.99]) WITHIN GROUP (ORDER BY demand_users) AS usuarios_p25_50_75_90_99,
       percentile_disc(ARRAY[0.25,0.5,0.75,0.9,0.99]) WITHIN GROUP (ORDER BY demand_units) AS unidades_p25_50_75_90_99
FROM winners_v2 WHERE build_version='cv2.8' AND is_deliverable AND demand_users > 0;
-- (c) catálogo activo PRODUCT: productos con entradas, entradas, usuarios, campos de la entrada
SELECT count(*) AS activos_product,
       count(*) FILTER (WHERE jsonb_typeof(raw_data->'private_product_inventories')='array' AND jsonb_array_length(raw_data->'private_product_inventories')>0) AS con_ppi,
       round(100.0*count(*) FILTER (WHERE jsonb_typeof(raw_data->'private_product_inventories')='array' AND jsonb_array_length(raw_data->'private_product_inventories')>0)/count(*),2) AS pct
FROM products WHERE is_active AND listing_kind='PRODUCT';
SELECT k, count(*) AS n FROM products p, jsonb_array_elements(p.raw_data->'private_product_inventories') e, jsonb_object_keys(e) k
WHERE p.is_active AND jsonb_typeof(p.raw_data->'private_product_inventories')='array' GROUP BY k ORDER BY n DESC;
-- (d) entradas: separado vs stock (¿la resta tiene sentido?)
SELECT count(*) AS entradas,
       count(DISTINCT (e->>'user_id')) AS usuarios,
       count(*) FILTER (WHERE (e->>'stock')::numeric < (e->>'last_quantity_separed')::numeric) AS stock_menor_sep,
       count(*) FILTER (WHERE (e->>'stock')::numeric = (e->>'last_quantity_separed')::numeric) AS stock_igual_sep,
       count(*) FILTER (WHERE (e->>'stock')::numeric > (e->>'last_quantity_separed')::numeric) AS stock_mayor_sep,
       count(*) FILTER (WHERE (e->>'stock')::numeric = 0) AS stock_cero,
       count(*) FILTER (WHERE (e->>'user_id')::bigint = p.supplier_id) AS del_propio_proveedor,
       percentile_disc(0.5) WITHIN GROUP (ORDER BY (e->>'last_quantity_separed')::numeric) AS sep_p50,
       percentile_disc(0.9) WITHIN GROUP (ORDER BY (e->>'last_quantity_separed')::numeric) AS sep_p90
FROM products p, jsonb_array_elements(p.raw_data->'private_product_inventories') e
WHERE p.is_active AND jsonb_typeof(p.raw_data->'private_product_inventories')='array';
