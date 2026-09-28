-- distribution of category count per listing
SELECT jsonb_array_length(raw_data->'categories') AS n_cats, count(*) AS n_listings
FROM products
WHERE is_active = true AND raw_data ? 'categories'
GROUP BY 1
ORDER BY 1
LIMIT 40;
