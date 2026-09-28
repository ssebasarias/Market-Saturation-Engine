-- Entregables de cv2.8 con algún miembro cuyo embedding de imagen está marcado (agente-reembed; solo lectura).
-- py .claude/skills/mse-contexto/scripts/sql_ro.py -f docs/evidencia/reembed/entregables-cv2.8.sql
SELECT w.ranking_version, count(DISTINCT w.cluster_id) AS entregables,
       count(DISTINCT w.cluster_id) FILTER (WHERE EXISTS (SELECT 1 FROM image_embeddings ie WHERE ie.product_id = m.product_id AND ie.stale_since IS NOT NULL)) AS con_marcadas,
       count(DISTINCT w.cluster_id) FILTER (WHERE w.rank_v2 <= 100 AND EXISTS (SELECT 1 FROM image_embeddings ie WHERE ie.product_id = m.product_id AND ie.stale_since IS NOT NULL)) AS top100,
       count(DISTINCT w.cluster_id) FILTER (WHERE w.rank_v2 <= 1000 AND EXISTS (SELECT 1 FROM image_embeddings ie WHERE ie.product_id = m.product_id AND ie.stale_since IS NOT NULL)) AS top1000,
       count(DISTINCT m.product_id) FILTER (WHERE EXISTS (SELECT 1 FROM image_embeddings ie WHERE ie.product_id = m.product_id AND ie.stale_since IS NOT NULL)) AS productos_marcados
FROM winners_v2 w
JOIN cluster_membership_v2 m ON m.cluster_id = w.cluster_id AND m.build_version = w.build_version
WHERE w.build_version = 'cv2.8' AND w.is_deliverable
GROUP BY 1;
-- Los 11 primeros entregables afectados por rank_v2 (el producto marcado y su foto de hoy).
SELECT w.rank_v2, w.cluster_id, m.product_id, pi.position, left(pi.url, 100) AS url_hoy
FROM winners_v2 w
JOIN cluster_membership_v2 m ON m.cluster_id = w.cluster_id AND m.build_version = w.build_version
JOIN image_embeddings ie ON ie.product_id = m.product_id AND ie.stale_since IS NOT NULL
JOIN product_images pi ON pi.id = ie.image_id
WHERE w.build_version = 'cv2.8' AND w.is_deliverable AND w.rank_v2 <= 100
ORDER BY w.rank_v2 LIMIT 15;
