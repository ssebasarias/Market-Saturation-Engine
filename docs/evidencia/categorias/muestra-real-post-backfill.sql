SELECT product_id, title, category_primary, jsonb_array_length(raw_data->'categories') AS n_cats
FROM products
WHERE is_active = true AND category_primary IS NOT NULL
ORDER BY md5(product_id::text || 'spotcheck-real-20260928')
LIMIT 20;
