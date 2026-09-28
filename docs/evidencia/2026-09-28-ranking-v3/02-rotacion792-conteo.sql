-- 792 clusteres de 1 proveedor (H-415) con rotacion de inventario privado (H-414) >= 50: entregables con v2m (117,
-- H-415) y con v3 (simulado igual que en v3_vs_v2m.sql). Consulta base de docs/evidencia/2026-09-27-demanda-
-- inventario-privado-top.sql (H-415), sin el LIMIT 40 y con k=1 fijo.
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
         COALESCE(wv.ranking_breakdown->'gate'->'failed', '[]'::jsonb) AS failed_json,
         (wv.ranking_breakdown->'gate'->'values'->>'margin_abs')::numeric AS margin_abs
  FROM pc LEFT JOIN winners_v2 wv ON wv.cluster_id = pc.cluster_id AND wv.build_version = 'cv2.7'
), f AS (
  SELECT cluster_id, rot, is_candidate, v2m_deliverable, margin_abs,
         COALESCE((SELECT array_agg(x) FROM jsonb_array_elements_text(failed_json) x), ARRAY[]::text[]) AS failed
  FROM w
), v3 AS (
  SELECT cluster_id, rot, is_candidate, v2m_deliverable, margin_abs,
         NOT EXISTS (SELECT 1 FROM unnest(failed) r WHERE r <> 'precio_bajo') AS pasa_sin_precio,
         (margin_abs IS NOT NULL AND margin_abs < 20000) AS falla_margen_abs
  FROM f
)
SELECT count(*) AS total_792,
       count(*) FILTER (WHERE is_candidate) AS candidatos,
       count(*) FILTER (WHERE v2m_deliverable) AS entregables_v2m_117,
       count(*) FILTER (WHERE is_candidate AND pasa_sin_precio AND NOT falla_margen_abs) AS entregables_v3,
       count(*) FILTER (WHERE v2m_deliverable AND NOT (pasa_sin_precio AND NOT falla_margen_abs)) AS pierden_v3,
       count(*) FILTER (WHERE is_candidate AND NOT v2m_deliverable AND pasa_sin_precio AND NOT falla_margen_abs) AS ganan_v3
FROM v3;
