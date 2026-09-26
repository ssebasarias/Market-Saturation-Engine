-- Foto de partida de la BD antes (y después) de un refresco. Solo lectura.
-- Uso: py .claude/skills/mse-contexto/scripts/sql_ro.py -f .claude/skills/mse-refresco/scripts/foto-bd.sql -v desde=2026-09-25
-- {desde} = inicio del día (o de la tanda) para contar «nuevos».
SELECT to_char(now() AT TIME ZONE 'America/Bogota', 'YYYY-MM-DD HH24:MI:SS') AS hora_local;
SELECT count(*) AS productos,
       count(*) FILTER (WHERE created_at >= '{desde}') AS nuevos_desde,
       count(*) FILTER (WHERE is_active) AS activos,
       count(*) FILTER (WHERE hygiene_version IS NULL OR hygiene_version <> 'h1') AS sin_higiene,
       count(*) FILTER (WHERE listing_kind = 'PRODUCT') AS vendibles
FROM products;
SELECT count(*) AS cuentas_proveedor FROM suppliers;
SELECT model_version, count(*) AS embeddings_visuales FROM product_embeddings GROUP BY 1 ORDER BY 1;
SELECT count(*) AS con_fotos_sin_embedding_fp16
FROM products p
WHERE EXISTS (SELECT 1 FROM product_images i WHERE i.product_id = p.product_id)
  AND NOT EXISTS (SELECT 1 FROM product_embeddings e WHERE e.product_id = p.product_id
                  AND e.model_version = 'siglip-so400m-patch14-384-fp16-v1');
SELECT count(*) AS imagenes, (SELECT count(*) FROM image_hashes) AS hashes,
       (SELECT count(*) FROM image_hashes WHERE status <> 'OK') AS hashes_no_ok,
       count(*) FILTER (WHERE url LIKE 'https://cdn.example.com/%') AS urls_con_relleno_h216
FROM product_images;
SELECT count(*) AS titulos_minilm, count(emb_bge) AS titulos_bge FROM product_title_embeddings;
SELECT build_version, count(*) AS candidate_pairs, max(created_at) AS creado FROM candidate_pairs GROUP BY 1;
SELECT model_version, count(*) AS pair_scores, min(pairs_build_version) AS pares, max(scored_at) AS puntuado FROM pair_scores GROUP BY 1 ORDER BY 1;
SELECT count(*) AS fichas_concepto FROM product_concepts;
