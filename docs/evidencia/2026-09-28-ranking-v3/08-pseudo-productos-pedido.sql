WITH c AS (
  SELECT w.cluster_id, cl.canonical_title,
         COALESCE(w.ranking_breakdown->'gate'->'failed', '[]'::jsonb) AS failed_json,
         (w.ranking_breakdown->'gate'->'values'->>'margin_abs')::numeric AS margin_abs,
         (w.ranking_breakdown->'gate'->'values'->>'sale_price')::numeric AS sale_price,
         (w.ranking_breakdown->'gate'->'values'->>'suggested_price')::numeric AS suggested_price
  FROM winners_v2 w JOIN clusters_v2 cl ON cl.cluster_id = w.cluster_id
  WHERE w.build_version = 'cv2.7' AND w.is_candidate = true
    AND (lower(cl.canonical_title) LIKE '%despacho%' OR lower(cl.canonical_title) LIKE '%pedido%')
), f AS (
  SELECT cluster_id, canonical_title, margin_abs, sale_price, suggested_price,
         COALESCE((SELECT array_agg(x) FROM jsonb_array_elements_text(failed_json) x), ARRAY[]::text[]) AS failed
  FROM c
)
SELECT cluster_id, left(canonical_title,40) titulo, sale_price, suggested_price, margin_abs, failed,
       (NOT EXISTS (SELECT 1 FROM unnest(failed) r WHERE r <> 'precio_bajo')
        AND NOT (margin_abs IS NOT NULL AND margin_abs < 20000)) AS v3_deliverable
FROM f;
