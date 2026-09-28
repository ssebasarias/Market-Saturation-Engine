-- Alcance de H-566 (agente-reembed, 2026-09-28): señales en la BD de embeddings de una foto que ya no está.
-- Solo lectura: py .claude/skills/mse-contexto/scripts/sql_ro.py -f docs/evidencia/reembed/alcance-senales.sql
-- 1. Embeddings por época: antes del primer archivo del historial de JSONL (2026-09-25 12:38:05 UTC) o después.
SELECT CASE WHEN ie.processed_at < '2026-09-25 12:38:05+00' THEN '1-antes-del-historial' ELSE '2-con-historial' END AS epoca,
       count(*) AS embeddings, count(DISTINCT ie.product_id) AS productos
FROM image_embeddings ie GROUP BY 1 ORDER BY 1;
-- 2. Embeddings por relación de su fila con la galería de hoy (raw_data.gallery): vigente, huérfana (posición >= longitud) o sin galería.
WITH g AS (
  SELECT product_id, CASE WHEN jsonb_typeof(raw_data->'gallery') = 'array' THEN jsonb_array_length(raw_data->'gallery') ELSE 0 END AS n_gallery
  FROM products
)
SELECT CASE WHEN g.n_gallery = 0 THEN 'sin-galeria' WHEN pi.position >= g.n_gallery THEN 'huerfana' ELSE 'vigente' END AS fila,
       CASE WHEN ie.processed_at < '2026-09-25 12:38:05+00' THEN 'antes' ELSE 'despues' END AS epoca,
       count(*) AS embeddings, count(DISTINCT ie.product_id) AS productos
FROM image_embeddings ie JOIN product_images pi ON pi.id = ie.image_id JOIN g ON g.product_id = ie.product_id
GROUP BY 1, 2 ORDER BY 1, 2;
-- 3. Productos vectorizados con al menos una fila huérfana (su galería cambió: el loader nunca borra, H-380).
WITH g AS (
  SELECT product_id, CASE WHEN jsonb_typeof(raw_data->'gallery') = 'array' THEN jsonb_array_length(raw_data->'gallery') ELSE 0 END AS n_gallery
  FROM products
)
SELECT count(DISTINCT pi.product_id) AS productos_con_huerfanas,
       count(DISTINCT pi.product_id) FILTER (WHERE EXISTS (SELECT 1 FROM product_embeddings pe WHERE pe.product_id = pi.product_id)) AS vectorizados
FROM product_images pi JOIN g ON g.product_id = pi.product_id
WHERE g.n_gallery > 0 AND pi.position >= g.n_gallery;
-- 4. URL de hoy repetida dentro del producto (señal de reordenación, H-365).
SELECT count(*) AS grupos_url_repetida, count(DISTINCT product_id) AS productos, sum(n) AS filas
FROM (SELECT product_id, url, count(*) AS n FROM product_images GROUP BY 1, 2 HAVING count(*) > 1) t;
-- 5. Embeddings cuya fila es la posición 0 (foto principal) de un producto con filas huérfanas.
WITH g AS (
  SELECT product_id, CASE WHEN jsonb_typeof(raw_data->'gallery') = 'array' THEN jsonb_array_length(raw_data->'gallery') ELSE 0 END AS n_gallery
  FROM products
), h AS (
  SELECT DISTINCT pi.product_id FROM product_images pi JOIN g ON g.product_id = pi.product_id
  WHERE g.n_gallery > 0 AND pi.position >= g.n_gallery
)
SELECT CASE WHEN ie.processed_at < '2026-09-25 12:38:05+00' THEN 'antes' ELSE 'despues' END AS epoca,
       count(*) AS embeddings_pos0
FROM image_embeddings ie JOIN product_images pi ON pi.id = ie.image_id JOIN h ON h.product_id = ie.product_id
WHERE pi.position = 0 GROUP BY 1 ORDER BY 1;
