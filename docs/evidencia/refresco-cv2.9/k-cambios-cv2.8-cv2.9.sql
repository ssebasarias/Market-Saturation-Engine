-- ¿Cuántos entregables cambian de k (identidades) entre cv2.8 y cv2.9? (agente-refresco-cv29, 2026-09-30). Solo lectura.
-- Cada clúster se empareja con el del otro build que más miembros PRODUCT comparte (como top100-cv2.7-en-cv2.8.sql).
-- 1) entregables de cv2.9: k en cv2.9 frente a k de su clúster de cv2.8 ('nuevo' = ningún miembro en cv2.8)
WITH d AS (SELECT cluster_id, n_suppliers AS k9 FROM winners_v2 WHERE build_version = 'cv2.9' AND is_deliverable),
mo AS (SELECT d.cluster_id AS c9, d.k9, m8.cluster_id AS c8, count(*) AS n
       FROM d JOIN cluster_membership_v2 m9 ON m9.cluster_id = d.cluster_id AND m9.level = 'PRODUCT'
       LEFT JOIN cluster_membership_v2 m8 ON m8.product_id = m9.product_id AND m8.build_version = 'cv2.8' AND m8.level = 'PRODUCT'
       GROUP BY 1, 2, 3),
best AS (SELECT DISTINCT ON (c9) c9, k9, c8, n FROM mo ORDER BY c9, (c8 IS NULL), n DESC, c8)
SELECT CASE WHEN b.c8 IS NULL THEN 'nuevo' ELSE w8.n_suppliers::text END AS k_cv28, b.k9 AS k_cv29,
       count(*) AS entregables_cv29,
       count(*) FILTER (WHERE w8.is_deliverable) AS tambien_entregable_en_cv28
FROM best b LEFT JOIN winners_v2 w8 ON w8.cluster_id = b.c8 AND w8.build_version = 'cv2.8'
GROUP BY 1, 2 ORDER BY 1, 2;
-- 2) entregables de cv2.8: destino en cv2.9 (k, candidato, entregable)
WITH d AS (SELECT cluster_id, n_suppliers AS k8 FROM winners_v2 WHERE build_version = 'cv2.8' AND is_deliverable),
mo AS (SELECT d.cluster_id AS c8, d.k8, m9.cluster_id AS c9, count(*) AS n
       FROM d JOIN cluster_membership_v2 m8 ON m8.cluster_id = d.cluster_id AND m8.level = 'PRODUCT'
       LEFT JOIN cluster_membership_v2 m9 ON m9.product_id = m8.product_id AND m9.build_version = 'cv2.9' AND m9.level = 'PRODUCT'
       GROUP BY 1, 2, 3),
best AS (SELECT DISTINCT ON (c8) c8, k8, c9, n FROM mo ORDER BY c8, (c9 IS NULL), n DESC, c9)
SELECT b.k8 AS k_cv28, CASE WHEN b.c9 IS NULL THEN 'fuera del universo' ELSE w9.n_suppliers::text END AS k_cv29,
       count(*) AS entregables_cv28,
       count(*) FILTER (WHERE w9.is_candidate) AS candidatos_cv29,
       count(*) FILTER (WHERE w9.is_deliverable) AS entregables_cv29
FROM best b LEFT JOIN winners_v2 w9 ON w9.cluster_id = b.c9 AND w9.build_version = 'cv2.9'
GROUP BY 1, 2 ORDER BY 1, 2;
