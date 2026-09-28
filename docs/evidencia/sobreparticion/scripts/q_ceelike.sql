-- Caso Ceelike (H-536, H-533): listados, clústeres de cv2.7/cv2.8 y señales y decisiones de cada par. Solo lectura.
SELECT p.product_id, p.supplier_id, p.title, p.title_core, p.sale_price, p.created_at::date, p.listing_kind, p.is_active,
       (SELECT cluster_id FROM cluster_membership_v2 m WHERE m.product_id=p.product_id AND m.build_version='cv2.7' AND m.level='PRODUCT') c27,
       (SELECT cluster_id FROM cluster_membership_v2 m WHERE m.product_id=p.product_id AND m.build_version='cv2.8' AND m.level='PRODUCT') c28,
       EXISTS(SELECT 1 FROM product_embeddings e WHERE e.product_id=p.product_id) has_vis
FROM products p WHERE p.product_id IN (1935096,2030744,2036460,2092953,2074881,2099543) ORDER BY 1;
WITH ids AS (SELECT unnest(ARRAY[1935096,2030744,2036460,2092953,2074881,2099543]::bigint[]) id)
SELECT a.id, b.id,
  round((1-(ea.embedding_visual <=> eb.embedding_visual))::numeric,3) vis,
  round((1-(ta.emb_bge <=> tb.emb_bge))::numeric,3) bge,
  round((1-(ta.emb_minilm <=> tb.emb_minilm))::numeric,3) mini,
  cp.lanes, cp.rank_visual, cp.rank_title,
  d8.band b28, d8.reason r28, round(d8.p_same::numeric,3) p28, d7.band b27, d7.reason r27
FROM ids a JOIN ids b ON a.id < b.id
LEFT JOIN product_embeddings ea ON ea.product_id=a.id LEFT JOIN product_embeddings eb ON eb.product_id=b.id
LEFT JOIN product_title_embeddings ta ON ta.product_id=a.id LEFT JOIN product_title_embeddings tb ON tb.product_id=b.id
LEFT JOIN candidate_pairs cp ON cp.pid_a=a.id AND cp.pid_b=b.id
LEFT JOIN pair_decisions d8 ON d8.pid_a=a.id AND d8.pid_b=b.id AND d8.build_version='cv2.8'
LEFT JOIN pair_decisions d7 ON d7.pid_a=a.id AND d7.pid_b=b.id AND d7.build_version='cv2.7'
ORDER BY 1,2;
