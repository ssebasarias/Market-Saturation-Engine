-- distinct category names and their listing frequency
WITH cats AS (
  SELECT product_id, elem->>'name' AS cat_name
  FROM products, jsonb_array_elements(raw_data->'categories') AS elem
  WHERE is_active = true AND raw_data ? 'categories'
)
SELECT cat_name, count(*) AS n_listings
FROM cats
GROUP BY cat_name
ORDER BY n_listings DESC;
