-- Cuántos productos anteriores al corte T tienen fotos y aún no tienen embedding SigLIP fp16 (D-243, H-275).
-- Uso: py .claude/skills/mse-contexto/scripts/sql_ro.py -f .claude/skills/mse-refresco/scripts/pendientes-corte.sql \
--          -v "T=2026-09-25 15:00:00-05"
-- Cuando pend_T llega a 0 (o vence el plazo que fije el orquestador) se construyen los pares y el build con
-- build_clusters_v2 --created-before <T en ISO con zona>.
SELECT to_char(now() AT TIME ZONE 'America/Bogota', 'HH24:MI:SS') AS hora,
       count(*) AS pend_T,
       (SELECT count(*) FROM products WHERE created_at < '{T}') AS productos_T,
       (SELECT count(*) FROM products) AS productos
FROM products p
WHERE p.created_at < '{T}'
  AND EXISTS (SELECT 1 FROM product_images i WHERE i.product_id = p.product_id)
  AND NOT EXISTS (SELECT 1 FROM product_embeddings e WHERE e.product_id = p.product_id
                  AND e.model_version = 'siglip-so400m-patch14-384-fp16-v1');
