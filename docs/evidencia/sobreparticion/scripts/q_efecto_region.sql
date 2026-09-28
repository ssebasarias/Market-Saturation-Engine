-- (c) pares GRAY_VISUAL de {b} con visual >= 0.90, puesto visual 1..5 y p_same (ps2) >= 0.20 (D-513), entre clústeres;
-- y cuántos de ellos ya cubre TOP_VISUAL (visual >= 0.93 y puesto <= 3)
WITH m AS (SELECT product_id, cluster_id FROM cluster_membership_v2 WHERE build_version = '{b}' AND level = 'PRODUCT'),
g AS (
  SELECT d.pid_a, d.pid_b, d.p_same, cp.visual_cos, cp.rank_visual, ma.cluster_id AS ca, mb.cluster_id AS cb
  FROM pair_decisions d
  JOIN candidate_pairs cp ON cp.pid_a = d.pid_a AND cp.pid_b = d.pid_b AND cp.build_version = '{p}'
  JOIN m ma ON ma.product_id = d.pid_a
  JOIN m mb ON mb.product_id = d.pid_b
  WHERE d.build_version = '{b}' AND d.band = 'GRAY' AND d.reason = 'GRAY_VISUAL' AND NOT d.same_supplier
    AND cp.visual_cos >= 0.90 AND cp.rank_visual BETWEEN 1 AND 5 AND d.p_same >= 0.20
)
SELECT count(*) AS pares, count(*) FILTER (WHERE ca <> cb) AS entre_clusteres,
       count(*) FILTER (WHERE ca <> cb AND visual_cos >= 0.93 AND rank_visual <= 3) AS tambien_top_visual,
       (SELECT count(*) FROM (SELECT ca FROM g WHERE ca <> cb UNION SELECT cb FROM g WHERE ca <> cb) z) AS clusteres
FROM g;
