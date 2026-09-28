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
  SELECT pc.cluster_id,
         wv.is_candidate, wv.is_deliverable AS v2m_deliverable,
         COALESCE(wv.ranking_breakdown->'gate'->'failed', '[]'::jsonb) AS failed_json,
         (wv.ranking_breakdown->'gate'->'values'->>'margin_abs')::numeric AS margin_abs,
         (wv.ranking_breakdown->'gate'->'values'->>'sale_price')::numeric AS sale_price,
         (wv.ranking_breakdown->'gate'->'values'->>'markup')::numeric AS markup
  FROM pc LEFT JOIN winners_v2 wv ON wv.cluster_id = pc.cluster_id AND wv.build_version = 'cv2.7'
), f AS (
  SELECT cluster_id, is_candidate, v2m_deliverable, margin_abs, sale_price, markup,
         COALESCE((SELECT array_agg(x) FROM jsonb_array_elements_text(failed_json) x), ARRAY[]::text[]) AS failed
  FROM w
), v3 AS (
  SELECT cluster_id, is_candidate, v2m_deliverable, margin_abs, sale_price, markup,
         (NOT EXISTS (SELECT 1 FROM unnest(failed) r WHERE r <> 'precio_bajo')
          AND NOT (margin_abs IS NOT NULL AND margin_abs < 20000)) AS v3_deliverable
  FROM f
)
SELECT count(*) n, round(min(markup)::numeric,2) markup_min, round(max(markup)::numeric,2) markup_max,
       round(percentile_cont(0.5) WITHIN GROUP (ORDER BY markup)::numeric,2) markup_mediana,
       round(min(sale_price)::numeric,0) venta_min, round(max(sale_price)::numeric,0) venta_max
FROM v3 WHERE is_candidate AND NOT v2m_deliverable AND v3_deliverable;
