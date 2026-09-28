WITH c AS (
  SELECT w.cluster_id,
    (w.ranking_breakdown->'gate'->'values'->>'margin_abs')::numeric AS m_abs,
    (w.ranking_breakdown->'order'->>'margin_bounded')::numeric AS m_b,
    (w.ranking_breakdown->'gate'->'values'->>'markup')::numeric AS markup,
    ARRAY(SELECT jsonb_array_elements_text(w.ranking_breakdown->'gate'->'failed')) AS failed
  FROM winners_v2 w WHERE w.build_version='cv2.7' AND w.is_candidate
), v3 AS (SELECT * FROM c WHERE (failed <@ ARRAY['precio_bajo']) AND m_abs >= 20000)
SELECT count(*) v3_entregables,
  sum((m_b >= 20000)::int) siguen_con_acotado,
  sum((m_b < 20000)::int) caen_con_acotado,
  sum((m_b < 20000 AND markup > 5)::int) caen_y_markup_mayor_5,
  sum((m_b < 20000 AND markup <= 5)::int) caen_y_markup_3_2_a_5
FROM v3;
