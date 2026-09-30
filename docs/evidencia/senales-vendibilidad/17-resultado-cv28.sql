-- Resultado de vend-v1 en cv2.8 (después de score_sellability). Solo lectura.
-- (a) cobertura de cada señal en los entregables
SELECT count(*) AS entregables,
       count(*) FILTER (WHERE sellability_stock IS NOT NULL) AS stock_medible,
       round(100.0*count(*) FILTER (WHERE sellability_stock IS NOT NULL)/count(*),1) AS pct_stock_medible,
       count(*) FILTER (WHERE sellability_stock > 0) AS stock_baja,
       round(100.0*count(*) FILTER (WHERE sellability_stock > 0)/count(*),2) AS pct_stock_baja,
       count(*) FILTER (WHERE sellability_private > 0) AS privado,
       round(100.0*count(*) FILTER (WHERE sellability_private > 0)/count(*),2) AS pct_privado,
       count(*) FILTER (WHERE sellability_stock > 0 OR sellability_private > 0) AS alguna_demanda,
       round(100.0*count(*) FILTER (WHERE sellability_stock > 0 OR sellability_private > 0)/count(*),2) AS pct_alguna_demanda,
       count(*) FILTER (WHERE sellability_stock > 0 AND sellability_private > 0) AS ambas,
       count(*) FILTER (WHERE sellability_price = 1.0) AS precio_en_banda,
       count(*) FILTER (WHERE (sellability_breakdown->'category'->>'known')::boolean) AS categoria_conocida,
       count(*) FILTER (WHERE (sellability_breakdown->'info'->>'dropi_cup')::boolean) AS dropi_cup
FROM winners_v2 WHERE build_version='cv2.8' AND is_deliverable;
-- (b) rotación por clúster según k (todas las filas medidas de cv2.8)
SELECT CASE WHEN n_suppliers >= 5 THEN '5+' ELSE n_suppliers::text END AS k, count(*) AS clusters,
       round(100.0*count(*) FILTER (WHERE sellability_stock > 0)/nullif(count(*) FILTER (WHERE sellability_stock IS NOT NULL),0),2) AS pct_baja_entre_medibles,
       round(100.0*count(*) FILTER (WHERE sellability_private > 0)/count(*),2) AS pct_privado,
       round(avg(sellability_score)::numeric,1) AS puntuacion_media
FROM winners_v2 WHERE build_version='cv2.8' GROUP BY 1 ORDER BY 1;
-- (c) puntuación de los entregables por tipo (tipo-v2)
SELECT coalesce(type_kind,'(sin tipo)') AS tipo, count(*) AS entregables,
       percentile_disc(ARRAY[0.1,0.5,0.9]) WITHIN GROUP (ORDER BY sellability_score) AS p10_p50_p90,
       round(100.0*count(*) FILTER (WHERE sellability_stock > 0 OR sellability_private > 0)/count(*),2) AS pct_demanda
FROM winners_v2 WHERE build_version='cv2.8' AND is_deliverable GROUP BY 1 ORDER BY 2 DESC;
-- (d) puntuación de los entregables por categoría (≥ 400 entregables)
SELECT coalesce(c.category_primary,'(sin categoría)') AS categoria, count(*) AS entregables,
       percentile_disc(ARRAY[0.1,0.5,0.9]) WITHIN GROUP (ORDER BY w.sellability_score) AS p10_p50_p90,
       round(avg(w.sellability_category)::numeric,2) AS categoria_media,
       round(100.0*count(*) FILTER (WHERE w.sellability_stock > 0 OR w.sellability_private > 0)/count(*),2) AS pct_demanda
FROM winners_v2 w JOIN clusters_v2 c ON c.cluster_id = w.cluster_id
WHERE w.build_version='cv2.8' AND w.is_deliverable GROUP BY 1 HAVING count(*) >= 400 ORDER BY 3 DESC;
-- (e) cabeza de los entregables por puntuación (top 25) — para leer
SELECT w.cluster_id, w.rank_v2, w.n_suppliers AS k, w.sellability_score AS punt, w.sellability_stock AS stock,
       w.sellability_private AS priv, w.sellability_price AS precio, w.sellability_category AS cat,
       (w.sellability_breakdown->'stock'->>'units_down') AS u_bajadas, (w.sellability_breakdown->'private'->>'users') AS usuarios,
       c.category_primary, left(c.canonical_title, 50) AS titulo
FROM winners_v2 w JOIN clusters_v2 c ON c.cluster_id = w.cluster_id
WHERE w.build_version='cv2.8' AND w.is_deliverable ORDER BY w.sellability_score DESC, w.rank_v2 LIMIT 25;
-- (f) correlación de la puntuación con el orden actual (rank_v2) en los entregables
SELECT corr(sellability_score, -rank_v2) AS pearson_con_orden_actual,
       round(avg(sellability_score) FILTER (WHERE rank_v2 <= 100)::numeric,1) AS media_top100,
       round(avg(sellability_score) FILTER (WHERE rank_v2 <= 1000)::numeric,1) AS media_top1000,
       round(avg(sellability_score)::numeric,1) AS media_todos
FROM winners_v2 WHERE build_version='cv2.8' AND is_deliverable;
