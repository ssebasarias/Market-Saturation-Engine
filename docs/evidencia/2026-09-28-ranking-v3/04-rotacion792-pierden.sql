WITH pe AS (
  SELECT m.cluster_id, (e->>'user_id') AS uid,
    GREATEST(COALESCE(NULLIF(e->>'last_quantity_separed','')::numeric,0) - COALESCE(NULLIF(e->>'stock','')::numeric,0), 0) AS rot
  FROM cluster_membership_v2 m
  JOIN clusters_v2 c ON c.cluster_id = m.cluster_id AND c.build_version = 'cv2.7' AND c.level = 'PRODUCT' AND c.n_suppliers = 1
  JOIN products p ON p.product_id = m.product_id
  CROSS JOIN LATERAL jsonb_array_elements(CASE WHEN jsonb_typeof(p.raw_data->'private_product_inventories')='array' THEN p.raw_data->'private_product_inventories' ELSE '[]'::jsonb END) e
  WHERE m.level='PRODUCT' AND m.build_version='cv2.7' AND COALESCE((e->>'user_id')::bigint,-1) <> COALESCE(p.supplier_id,-2)
), pc AS (
  SELECT cluster_id, sum(rot) rot FROM pe GROUP BY 1 HAVING sum(rot) >= 50
), w AS (
  SELECT pc.cluster_id, pc.rot,
         wv.is_candidate, wv.is_deliverable AS v2m_deliverable,
         (wv.ranking_breakdown->'gate'->'values'->>'margin_abs')::numeric AS margin_abs,
         (wv.ranking_breakdown->'gate'->'values'->>'margin_rel')::numeric AS margin_rel,
         (wv.ranking_breakdown->'gate'->'values'->>'sale_price')::numeric AS sale_price,
         (wv.ranking_breakdown->'gate'->'values'->>'suggested_price')::numeric AS suggested_price
  FROM pc LEFT JOIN winners_v2 wv ON wv.cluster_id = pc.cluster_id AND wv.build_version = 'cv2.7'
)
SELECT cluster_id, rot::bigint, margin_abs, margin_rel, sale_price, suggested_price
FROM w WHERE v2m_deliverable AND margin_abs IS NOT NULL AND margin_abs < 20000
ORDER BY rot DESC;
