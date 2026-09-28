-- ranking-v3 vs ranking-v2m sobre cv2.7 (D-405, solo lectura). cv2.7 esta puntuado entero con ranking-v2m
-- (confirmado: 116310 filas, un solo ranking_version). listing_kind, margen_bajo, margen_desconocido, sin_stock,
-- titulo_generico y sin_foto son identicos entre v2m y v3 (ranking.py): solo cambian sale_price_min_cop (apagado
-- en v3, precio_bajo nunca sale) y margin_abs_min_cop (nuevo, 20,000 COP). Por eso el v3 real se puede simular desde
-- el ranking_breakdown ya persistido de v2m: quitar 'precio_bajo' de los motivos y anadir 'margen_absoluto_bajo' si
-- margin_abs es conocido y < 20,000.
WITH c AS (
  SELECT cluster_id,
         is_deliverable AS v2m_deliverable,
         COALESCE(ranking_breakdown->'gate'->'failed', '[]'::jsonb) AS failed_json,
         (ranking_breakdown->'gate'->'values'->>'margin_abs')::numeric AS margin_abs
  FROM winners_v2
  WHERE build_version = 'cv2.7' AND is_candidate = true
), f AS (
  SELECT cluster_id, v2m_deliverable, margin_abs,
         COALESCE((SELECT array_agg(x) FROM jsonb_array_elements_text(failed_json) x), ARRAY[]::text[]) AS failed
  FROM c
), v3 AS (
  SELECT cluster_id, v2m_deliverable, margin_abs,
         NOT EXISTS (SELECT 1 FROM unnest(failed) r WHERE r <> 'precio_bajo') AS pasa_sin_precio,
         (margin_abs IS NOT NULL AND margin_abs < 20000) AS falla_margen_abs
  FROM f
)
SELECT count(*) AS candidatos,
       count(*) FILTER (WHERE v2m_deliverable) AS entregables_v2m,
       count(*) FILTER (WHERE pasa_sin_precio AND NOT falla_margen_abs) AS entregables_v3,
       count(*) FILTER (WHERE v2m_deliverable AND NOT (pasa_sin_precio AND NOT falla_margen_abs)) AS pierden_v3,
       count(*) FILTER (WHERE NOT v2m_deliverable AND (pasa_sin_precio AND NOT falla_margen_abs)) AS ganan_v3
FROM v3;
