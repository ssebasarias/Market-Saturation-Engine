WITH buckets AS (
  SELECT product_id, title, raw_data->'categories' AS cats,
         jsonb_array_length(raw_data->'categories') AS n_cats,
         CASE
           WHEN jsonb_array_length(raw_data->'categories') = 1 THEN 'a_1'
           WHEN jsonb_array_length(raw_data->'categories') BETWEEN 2 AND 5 THEN 'b_2_5'
           WHEN jsonb_array_length(raw_data->'categories') BETWEEN 6 AND 10 THEN 'c_6_10'
           ELSE 'd_11_plus'
         END AS bucket,
         row_number() OVER (PARTITION BY
           CASE
             WHEN jsonb_array_length(raw_data->'categories') = 1 THEN 'a_1'
             WHEN jsonb_array_length(raw_data->'categories') BETWEEN 2 AND 5 THEN 'b_2_5'
             WHEN jsonb_array_length(raw_data->'categories') BETWEEN 6 AND 10 THEN 'c_6_10'
             ELSE 'd_11_plus'
           END
           ORDER BY md5(product_id::text || 'cat-sample-seed-20260928')
         ) AS rn
  FROM products
  WHERE is_active = true AND raw_data ? 'categories' AND jsonb_array_length(raw_data->'categories') > 0
)
SELECT product_id, title, n_cats, bucket, cats
FROM buckets
WHERE rn <= 13
ORDER BY bucket, rn;
