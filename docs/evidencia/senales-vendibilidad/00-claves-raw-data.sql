-- Claves de primer nivel de products.raw_data en una muestra (1 %) y su frecuencia
SELECT k, count(*) AS n
FROM (SELECT raw_data FROM products TABLESAMPLE SYSTEM (1)) s, jsonb_object_keys(s.raw_data) k
WHERE jsonb_typeof(s.raw_data) = 'object'
GROUP BY k ORDER BY n DESC;
SELECT count(*) AS muestra FROM products TABLESAMPLE SYSTEM (1);
