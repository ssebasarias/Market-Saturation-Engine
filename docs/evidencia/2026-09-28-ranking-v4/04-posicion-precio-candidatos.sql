-- 04 · Posición de precio de los candidatos de cv2.7 frente a productos del mismo tipo (vecinos por título).
-- Pares: candidate_pairs (hoy rv2.3; universo = catálogo vendible de hoy) con carril de título (title_knn_bge,
-- title_knn_minilm o title_core_exact). Pares del clúster = vecinos de cualquiera de sus listados vendibles que no
-- están en el clúster, activos PRODUCT, costo >= 1,000, de OTRA identidad de proveedor (sg-v2).
-- Posición = (pares más baratos + ½ empates) / pares (0 = el más barato, 1 = el más caro). Solo lectura.
WITH cand AS (
  SELECT w.cluster_id FROM winners_v2 w WHERE w.build_version = 'cv2.7' AND w.is_candidate
), mem AS (
  SELECT m.cluster_id, p.product_id, p.sale_price::float c, COALESCE(sg.group_id, p.supplier_id) ident
  FROM cand JOIN cluster_membership_v2 m ON m.cluster_id = cand.cluster_id AND m.level = 'PRODUCT'
  JOIN products p ON p.product_id = m.product_id
  LEFT JOIN supplier_groups sg ON sg.supplier_id = p.supplier_id AND sg.version = 'sg-v2'
  WHERE p.is_active AND p.listing_kind = 'PRODUCT' AND p.supplier_id IS NOT NULL AND p.sale_price >= 1000
), own AS (
  SELECT cluster_id, percentile_cont(0.5) WITHIN GROUP (ORDER BY c) c, array_agg(DISTINCT ident) idents,
         array_agg(product_id) pids
  FROM mem GROUP BY 1
), nb AS (
  SELECT mem.cluster_id, cp.pid_b other FROM mem JOIN candidate_pairs cp ON cp.pid_a = mem.product_id
   WHERE (cp.lanes ?| array['title_knn_bge','title_knn_minilm','title_core_exact'])
  UNION
  SELECT mem.cluster_id, cp.pid_a FROM mem JOIN candidate_pairs cp ON cp.pid_b = mem.product_id
   WHERE (cp.lanes ?| array['title_knn_bge','title_knn_minilm','title_core_exact'])
), peers AS (
  SELECT nb.cluster_id, q.sale_price::float qc
  FROM nb JOIN own ON own.cluster_id = nb.cluster_id
  JOIN products q ON q.product_id = nb.other
  LEFT JOIN supplier_groups sq ON sq.supplier_id = q.supplier_id AND sq.version = 'sg-v2'
  WHERE q.is_active AND q.listing_kind = 'PRODUCT' AND q.supplier_id IS NOT NULL AND q.sale_price >= 1000
    AND NOT (nb.other = ANY(own.pids)) AND NOT (COALESCE(sq.group_id, q.supplier_id) = ANY(own.idents))
), pos AS (
  SELECT own.cluster_id, own.c, count(pe.qc) n_peers,
         percentile_cont(0.5) WITHIN GROUP (ORDER BY pe.qc) peer_med,
         (count(*) FILTER (WHERE pe.qc < own.c) + 0.5 * count(*) FILTER (WHERE pe.qc = own.c))::float
           / NULLIF(count(pe.qc), 0) AS position
  FROM own LEFT JOIN peers pe ON pe.cluster_id = own.cluster_id GROUP BY own.cluster_id, own.c
)
SELECT count(*) candidatos_con_costo,
       count(*) FILTER (WHERE n_peers >= 5) con_5_pares, count(*) FILTER (WHERE n_peers >= 10) con_10_pares,
       round(percentile_cont(0.5) WITHIN GROUP (ORDER BY n_peers)::numeric, 0) pares_p50,
       round(percentile_cont(0.5) WITHIN GROUP (ORDER BY position)::numeric, 3) posicion_p50,
       count(*) FILTER (WHERE n_peers >= 5 AND position < 0.2) pos_lt_02,
       count(*) FILTER (WHERE n_peers >= 5 AND position >= 0.2 AND position < 0.4) pos_02_04,
       count(*) FILTER (WHERE n_peers >= 5 AND position >= 0.4 AND position < 0.6) pos_04_06,
       count(*) FILTER (WHERE n_peers >= 5 AND position >= 0.6 AND position < 0.8) pos_06_08,
       count(*) FILTER (WHERE n_peers >= 5 AND position >= 0.8) pos_ge_08,
       count(*) FILTER (WHERE n_peers >= 5 AND peer_med < 5000) tipo_lt_5000,
       count(*) FILTER (WHERE n_peers >= 5 AND peer_med < 10000) tipo_lt_10000,
       count(*) FILTER (WHERE c > 150000) costo_gt_150k, count(*) FILTER (WHERE c > 90000) costo_gt_90k,
       count(*) FILTER (WHERE n_peers >= 10 AND c >= 2 * peer_med) doble_del_tipo
FROM pos;
