-- Entregables de {w} (clústeres de {b}) que tocaría bands-v5: (a) ACCEPT de motivo fuerte hacia un listado de otro
-- clúster mayor (unión D-511, con el entregable de 1-2 listados), (b) par GRAY_VISUAL visual >= 0.93 y puesto <= 3
-- (TOP_VISUAL, D-512), (c) par GRAY_VISUAL visual >= 0.90, puesto <= 5 y p_same >= 0.20 (D-514). Sin veto ni tope:
-- cota superior. {w} y {b} deben ser el mismo build (los cluster_id de winners_v2 son los del build).
WITH e AS (
  SELECT w.cluster_id, w.rank_v2, c.n_listings FROM winners_v2 w JOIN clusters_v2 c ON c.cluster_id = w.cluster_id
  WHERE w.build_version = '{w}' AND w.is_deliverable
),
m AS (SELECT product_id, cluster_id FROM cluster_membership_v2 WHERE build_version = '{b}' AND level = 'PRODUCT'),
me AS (SELECT m.product_id, e.cluster_id, e.rank_v2, e.n_listings FROM m JOIN e USING (cluster_id)),
pd AS (
  SELECT me.cluster_id, me.rank_v2, me.n_listings, d.band, d.reason, d.p_same, o.cluster_id AS other, co.n_listings AS o_n,
         cp.visual_cos, cp.rank_visual
  FROM me
  JOIN pair_decisions d ON d.build_version = '{b}' AND NOT d.same_supplier
       AND (d.pid_a = me.product_id OR d.pid_b = me.product_id) AND d.band IN ('ACCEPT', 'GRAY')
  JOIN m o ON o.product_id = CASE WHEN d.pid_a = me.product_id THEN d.pid_b ELSE d.pid_a END
  JOIN clusters_v2 co ON co.cluster_id = o.cluster_id
  LEFT JOIN candidate_pairs cp ON cp.pid_a = d.pid_a AND cp.pid_b = d.pid_b AND cp.build_version = '{p}'
  WHERE o.cluster_id <> me.cluster_id
)
SELECT (SELECT count(*) FROM e) AS entregables,
       count(DISTINCT cluster_id) FILTER (WHERE band = 'ACCEPT' AND reason IN ('VISUAL_HIGH', 'PHASH', 'TITLE_EXACT',
         'SCORER_ACCEPT', 'JUDGE_SAME', 'HUMAN_SAME') AND n_listings <= 2 AND o_n > n_listings) AS a_union,
       count(DISTINCT cluster_id) FILTER (WHERE band = 'GRAY' AND reason = 'GRAY_VISUAL' AND visual_cos >= 0.93
         AND rank_visual BETWEEN 1 AND 3) AS b_top_visual,
       count(DISTINCT cluster_id) FILTER (WHERE band = 'GRAY' AND reason = 'GRAY_VISUAL' AND visual_cos >= 0.90
         AND rank_visual BETWEEN 1 AND 5 AND p_same >= 0.20) AS c_region,
       count(DISTINCT cluster_id) FILTER (WHERE (band = 'ACCEPT' AND reason IN ('VISUAL_HIGH', 'PHASH', 'TITLE_EXACT',
         'SCORER_ACCEPT', 'JUDGE_SAME', 'HUMAN_SAME') AND n_listings <= 2 AND o_n > n_listings)
         OR (band = 'GRAY' AND reason = 'GRAY_VISUAL' AND ((visual_cos >= 0.93 AND rank_visual BETWEEN 1 AND 3)
         OR (visual_cos >= 0.90 AND rank_visual BETWEEN 1 AND 5 AND p_same >= 0.20)))) AS alguna,
       count(DISTINCT cluster_id) FILTER (WHERE rank_v2 <= 100 AND ((band = 'ACCEPT' AND reason IN ('VISUAL_HIGH',
         'PHASH', 'TITLE_EXACT', 'SCORER_ACCEPT', 'JUDGE_SAME', 'HUMAN_SAME') AND n_listings <= 2 AND o_n > n_listings)
         OR (band = 'GRAY' AND reason = 'GRAY_VISUAL' AND ((visual_cos >= 0.93 AND rank_visual BETWEEN 1 AND 3)
         OR (visual_cos >= 0.90 AND rank_visual BETWEEN 1 AND 5 AND p_same >= 0.20))))) AS alguna_top100
FROM pd;
