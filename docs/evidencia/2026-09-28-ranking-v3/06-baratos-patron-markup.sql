WITH c AS (
  SELECT w.cluster_id, cl.canonical_title,
         COALESCE(w.ranking_breakdown->'gate'->'failed', '[]'::jsonb) AS failed_json,
         (w.ranking_breakdown->'gate'->'values'->>'margin_abs')::numeric AS margin_abs,
         (w.ranking_breakdown->'gate'->'values'->>'sale_price')::numeric AS sale_price,
         (w.ranking_breakdown->'gate'->'values'->>'suggested_price')::numeric AS suggested_price,
         (w.ranking_breakdown->'gate'->'values'->>'markup')::numeric AS markup
  FROM winners_v2 w JOIN clusters_v2 cl ON cl.cluster_id = w.cluster_id
  WHERE w.build_version = 'cv2.7' AND w.is_candidate = true
), f AS (
  SELECT cluster_id, canonical_title, margin_abs, sale_price, suggested_price, markup,
         COALESCE((SELECT array_agg(x) FROM jsonb_array_elements_text(failed_json) x), ARRAY[]::text[]) AS failed
  FROM c
), v3 AS (
  SELECT cluster_id, canonical_title, margin_abs, sale_price, suggested_price, markup,
         (NOT EXISTS (SELECT 1 FROM unnest(failed) r WHERE r <> 'precio_bajo')
          AND NOT (margin_abs IS NOT NULL AND margin_abs < 20000)) AS v3_deliverable
  FROM f
)
SELECT count(*) AS n,
       count(*) FILTER (WHERE markup > 3.2) AS con_markup_mayor_a_cap,
       round(min(markup),2) AS markup_min, round(max(markup),2) AS markup_max,
       round(percentile_cont(0.5) WITHIN GROUP (ORDER BY markup)::numeric,2) AS markup_mediana,
       count(*) FILTER (WHERE (LEAST(suggested_price, 3.2*sale_price) - sale_price) >= 20000) AS pasarian_con_margen_acotado
FROM v3
WHERE v3_deliverable AND sale_price IS NOT NULL AND sale_price < 5000;
