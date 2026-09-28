SELECT count(*) AS total_active,
       count(*) FILTER (WHERE category_version = 'cat-v1') AS processed,
       count(*) FILTER (WHERE category_primary IS NOT NULL) AS with_category
FROM products WHERE is_active = true;

SELECT category_primary, count(*) AS n
FROM products
WHERE is_active = true AND category_primary IS NOT NULL
GROUP BY category_primary
ORDER BY n DESC
LIMIT 15;
