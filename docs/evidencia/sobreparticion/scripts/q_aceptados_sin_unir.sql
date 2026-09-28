-- Pares ACCEPT (entre proveedores) cuyas dos puntas quedaron en clústeres PRODUCT distintos de {b}: el enlace promedio
-- (corte 0.85, arista ausente = 0) no los unió. Por estrato de tamaño del clúster.
WITH m AS (SELECT product_id, cluster_id FROM cluster_membership_v2 WHERE build_version = '{b}' AND level = 'PRODUCT'),
acc AS (
  SELECT d.pid_a, d.pid_b, d.reason, ma.cluster_id AS ca, mb.cluster_id AS cb
  FROM pair_decisions d
  JOIN m ma ON ma.product_id = d.pid_a
  JOIN m mb ON mb.product_id = d.pid_b
  WHERE d.build_version = '{b}' AND d.band = 'ACCEPT' AND NOT d.same_supplier
),
x AS (SELECT * FROM acc WHERE ca <> cb),
cl AS (SELECT ca AS cid FROM x UNION SELECT cb FROM x)
SELECT (SELECT count(*) FROM acc) AS pares_accept, (SELECT count(*) FROM x) AS accept_entre_clusteres,
       (SELECT count(*) FROM cl) AS clusteres_con_accept_fuera;
WITH m AS (SELECT product_id, cluster_id FROM cluster_membership_v2 WHERE build_version = '{b}' AND level = 'PRODUCT'),
x AS (
  SELECT d.reason, ma.cluster_id AS ca, mb.cluster_id AS cb
  FROM pair_decisions d
  JOIN m ma ON ma.product_id = d.pid_a
  JOIN m mb ON mb.product_id = d.pid_b
  WHERE d.build_version = '{b}' AND d.band = 'ACCEPT' AND NOT d.same_supplier AND ma.cluster_id <> mb.cluster_id
),
cl AS (SELECT ca AS cid FROM x UNION SELECT cb FROM x)
SELECT CASE WHEN c.n_listings = 1 THEN 'S1' WHEN c.n_suppliers = 1 THEN 'S2' WHEN c.n_suppliers = 2 THEN 'S3' ELSE 'S4' END AS estrato,
       count(*) AS clusteres_con_accept_fuera
FROM cl JOIN clusters_v2 c ON c.cluster_id = cl.cid GROUP BY 1 ORDER BY 1;
WITH m AS (SELECT product_id, cluster_id FROM cluster_membership_v2 WHERE build_version = '{b}' AND level = 'PRODUCT')
SELECT d.reason, count(*) AS pares_accept_entre_clusteres
FROM pair_decisions d
JOIN m ma ON ma.product_id = d.pid_a
JOIN m mb ON mb.product_id = d.pid_b
WHERE d.build_version = '{b}' AND d.band = 'ACCEPT' AND NOT d.same_supplier AND ma.cluster_id <> mb.cluster_id
GROUP BY 1 ORDER BY 2 DESC;
