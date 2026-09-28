-- Verificación del marcado (agente-reembed, 2026-09-28; solo lectura).
-- py .claude/skills/mse-contexto/scripts/sql_ro.py -f docs/evidencia/reembed/verificacion-marcado.sql
-- 1. Embeddings totales, marcados y con source_url; productos con alguna imagen marcada.
SELECT count(*) AS embeddings, count(*) FILTER (WHERE stale_since IS NOT NULL) AS marcados,
       count(*) FILTER (WHERE source_url IS NOT NULL) AS con_source_url,
       count(DISTINCT product_id) FILTER (WHERE stale_since IS NOT NULL) AS productos_marcados
FROM image_embeddings;
-- 2. Marcados por posición y por día de vectorización (hora de Bogotá).
SELECT pi.position = 0 AS pos0, (ie.processed_at AT TIME ZONE 'America/Bogota')::date AS vectorizado, count(*)
FROM image_embeddings ie JOIN product_images pi ON pi.id = ie.image_id
WHERE ie.stale_since IS NOT NULL GROUP BY 1, 2 ORDER BY 1, 2;
-- 3. Lo que tomará el vectorizador nuevo en su primer ciclo (la consulta _STALE_SQL sin FOR UPDATE).
EXPLAIN (ANALYZE, COSTS OFF, TIMING OFF)
SELECT p.product_id FROM products p
WHERE p.is_active = TRUE AND NOT (p.product_id = ANY('{}'::bigint[]))
  AND EXISTS (SELECT 1 FROM image_embeddings ie WHERE ie.product_id = p.product_id AND ie.stale_since IS NOT NULL)
ORDER BY p.product_id LIMIT 13;
-- 4. Coste del escaneo de source_url del vectorizador (hoy 0 filas con source_url: el peor caso llega tras re-vectorizar).
EXPLAIN (ANALYZE, COSTS OFF, TIMING OFF)
SELECT ie.image_id, ie.source_url, pi.url FROM image_embeddings ie JOIN product_images pi ON pi.id = ie.image_id
WHERE ie.source_url IS NOT NULL AND ie.stale_since IS NULL AND ie.source_url <> pi.url;
-- 5. Entregables de cv2.8 con algún miembro marcado.
SELECT count(DISTINCT w.cluster_id) AS entregables, count(DISTINCT w.cluster_id) FILTER (WHERE w.rank_v2 <= 100) AS top100,
       count(DISTINCT w.cluster_id) FILTER (WHERE w.rank_v2 <= 1000) AS top1000, count(DISTINCT m.product_id) AS productos
FROM winners_v2 w
JOIN cluster_membership_v2 m ON m.cluster_id = w.cluster_id AND m.build_version = w.build_version
WHERE w.build_version = 'cv2.8' AND w.is_deliverable
  AND EXISTS (SELECT 1 FROM image_embeddings ie WHERE ie.product_id = m.product_id AND ie.stale_since IS NOT NULL);
