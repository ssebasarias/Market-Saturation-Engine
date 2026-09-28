-- Efecto de bands-v4pg en cv2.8 (solo lectura): pares PRICE_GAP con la misma foto que bands-v3 rechazaba y bands-v4pg
-- deja en GRAY (reason GRAY_SAME_PHOTO_PRICE tras reglas, juez y scorer), y los clústeres PRODUCT que tocan.
SELECT band, band_source, count(*) AS pares
FROM pair_decisions WHERE build_version = 'cv2.8' AND reason = 'GRAY_SAME_PHOTO_PRICE' GROUP BY 1, 2 ORDER BY 3 DESC;
WITH p AS (SELECT pid_a, pid_b FROM pair_decisions WHERE build_version = 'cv2.8' AND reason = 'GRAY_SAME_PHOTO_PRICE'),
m AS (SELECT product_id, cluster_id FROM cluster_membership_v2 WHERE build_version = 'cv2.8' AND level = 'PRODUCT'),
e AS (SELECT ma.cluster_id AS ca, mb.cluster_id AS cb FROM p JOIN m ma ON ma.product_id = p.pid_a JOIN m mb ON mb.product_id = p.pid_b),
c AS (SELECT ca AS cluster_id FROM e WHERE ca <> cb UNION SELECT cb FROM e WHERE ca <> cb)
SELECT count(*) AS clusters_con_par_pendiente_v4pg,
       count(*) FILTER (WHERE w.is_candidate) AS candidatos,
       count(*) FILTER (WHERE w.is_deliverable) AS entregables,
       count(*) FILTER (WHERE w.is_deliverable AND w.rank_v2 <= 100) AS en_top100,
       (SELECT count(*) FROM e WHERE ca = cb) AS pares_dentro_del_mismo_cluster
FROM c JOIN winners_v2 w ON w.cluster_id = c.cluster_id AND w.build_version = 'cv2.8';
