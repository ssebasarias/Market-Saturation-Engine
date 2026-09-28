-- Entregables simulados de ranking-v3 sobre cv2.7 con precio del proveedor (sale_price, mediana de los listados
-- vendibles) < 5,000 COP (H-422/H-429 conto 57). Titulo = canonical_title del cluster.
WITH c AS (
  SELECT w.cluster_id, cl.canonical_title,
         COALESCE(w.ranking_breakdown->'gate'->'failed', '[]'::jsonb) AS failed_json,
         (w.ranking_breakdown->'gate'->'values'->>'margin_abs')::numeric AS margin_abs,
         (w.ranking_breakdown->'gate'->'values'->>'margin_rel')::numeric AS margin_rel,
         (w.ranking_breakdown->'gate'->'values'->>'sale_price')::numeric AS sale_price,
         (w.ranking_breakdown->'gate'->'values'->>'suggested_price')::numeric AS suggested_price
  FROM winners_v2 w JOIN clusters_v2 cl ON cl.cluster_id = w.cluster_id
  WHERE w.build_version = 'cv2.7' AND w.is_candidate = true
), f AS (
  SELECT cluster_id, canonical_title, margin_abs, margin_rel, sale_price, suggested_price,
         COALESCE((SELECT array_agg(x) FROM jsonb_array_elements_text(failed_json) x), ARRAY[]::text[]) AS failed
  FROM c
), v3 AS (
  SELECT cluster_id, canonical_title, margin_abs, margin_rel, sale_price, suggested_price,
         (NOT EXISTS (SELECT 1 FROM unnest(failed) r WHERE r <> 'precio_bajo')
          AND NOT (margin_abs IS NOT NULL AND margin_abs < 20000)) AS v3_deliverable
  FROM f
)
SELECT cluster_id, left(canonical_title, 60) AS titulo, sale_price::bigint AS costo,
       suggested_price::bigint AS sugerido, margin_abs::bigint AS margen_abs, margin_rel
FROM v3
WHERE v3_deliverable AND sale_price IS NOT NULL AND sale_price < 5000
ORDER BY sale_price ASC, cluster_id ASC;
