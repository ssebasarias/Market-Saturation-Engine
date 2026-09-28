-- Efecto de las dos correcciones propuestas sobre {b} (solo lectura; sin veto ni tope de tamaño: cota superior).
-- (a) clústeres pequeños (1–2 listados) con al menos una arista ACCEPT de motivo fuerte hacia un listado de otro clúster
WITH m AS (SELECT product_id, cluster_id FROM cluster_membership_v2 WHERE build_version = '{b}' AND level = 'PRODUCT'),
x AS (
  SELECT d.reason, ma.cluster_id AS ca, mb.cluster_id AS cb
  FROM pair_decisions d
  JOIN m ma ON ma.product_id = d.pid_a
  JOIN m mb ON mb.product_id = d.pid_b
  WHERE d.build_version = '{b}' AND d.band = 'ACCEPT' AND NOT d.same_supplier AND ma.cluster_id <> mb.cluster_id
    AND d.reason IN ('VISUAL_HIGH', 'PHASH', 'TITLE_EXACT', 'SCORER_ACCEPT', 'JUDGE_SAME', 'HUMAN_SAME')
),
e AS (SELECT ca AS cid, cb AS other FROM x UNION SELECT cb, ca FROM x)
SELECT CASE WHEN c.n_listings = 1 THEN '1 listado' WHEN c.n_listings = 2 THEN '2 listados' ELSE '3+' END AS tam,
       count(DISTINCT e.cid) AS clusteres_con_accept_fuerte_fuera
FROM e JOIN clusters_v2 c ON c.cluster_id = e.cid GROUP BY 1 ORDER BY 1;
-- (b) pares GRAY_VISUAL con visual >= 0.93 y puesto visual <= 3 (candidate_pairs {p}), y clústeres que tocan
WITH m AS (SELECT product_id, cluster_id FROM cluster_membership_v2 WHERE build_version = '{b}' AND level = 'PRODUCT'),
g AS (
  SELECT d.pid_a, d.pid_b, ma.cluster_id AS ca, mb.cluster_id AS cb
  FROM pair_decisions d
  JOIN candidate_pairs cp ON cp.pid_a = d.pid_a AND cp.pid_b = d.pid_b AND cp.build_version = '{p}'
  JOIN m ma ON ma.product_id = d.pid_a
  JOIN m mb ON mb.product_id = d.pid_b
  WHERE d.build_version = '{b}' AND d.band = 'GRAY' AND d.reason = 'GRAY_VISUAL' AND NOT d.same_supplier
    AND cp.visual_cos >= 0.93 AND cp.rank_visual BETWEEN 1 AND 3
)
SELECT count(*) AS pares, count(*) FILTER (WHERE ca <> cb) AS pares_entre_clusteres,
       (SELECT count(*) FROM (SELECT ca FROM g WHERE ca <> cb UNION SELECT cb FROM g WHERE ca <> cb) z) AS clusteres
FROM g;
