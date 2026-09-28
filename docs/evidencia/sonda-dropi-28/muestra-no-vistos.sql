-- Muestra (semilla fija) de entregables de cv2.8 cuyo representante no se ve desde antes del 25-sep.
SELECT p.product_id, p.last_seen_at::date AS visto, left(regexp_replace(p.title, '[^[:alnum:] ]', ' ', 'g'), 40) AS titulo
FROM winners_v2 w JOIN clusters_v2 c ON c.cluster_id = w.cluster_id JOIN products p ON p.product_id = c.representative_product_id
WHERE w.build_version = 'cv2.8' AND w.is_deliverable AND p.last_seen_at < date '2026-09-25'
ORDER BY md5('vigencia-28' || p.product_id::text) LIMIT 20;
