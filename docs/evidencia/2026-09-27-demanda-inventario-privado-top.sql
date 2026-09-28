WITH pe AS (
  SELECT m.cluster_id, (e->>'user_id') AS uid,
    GREATEST(COALESCE(NULLIF(e->>'last_quantity_separed','')::numeric,0) - COALESCE(NULLIF(e->>'stock','')::numeric,0), 0) AS rot
  FROM cluster_membership_v2 m
  JOIN clusters_v2 c ON c.cluster_id = m.cluster_id AND c.build_version = 'cv2.7' AND c.level = 'PRODUCT' AND c.n_suppliers <= 2
  JOIN products p ON p.product_id = m.product_id
  CROSS JOIN LATERAL jsonb_array_elements(CASE WHEN jsonb_typeof(p.raw_data->'private_product_inventories')='array' THEN p.raw_data->'private_product_inventories' ELSE '[]'::jsonb END) e
  WHERE m.level='PRODUCT' AND m.build_version='cv2.7' AND COALESCE((e->>'user_id')::bigint,-1) <> COALESCE(p.supplier_id,-2)
), pc AS (SELECT cluster_id, count(DISTINCT uid) users, sum(rot) rot FROM pe GROUP BY 1),
rep AS (SELECT DISTINCT ON (m.cluster_id) m.cluster_id, p.product_id, left(p.title,48) title, p.sale_price, p.suggested_price
        FROM cluster_membership_v2 m JOIN products p ON p.product_id=m.product_id JOIN pc ON pc.cluster_id=m.cluster_id
        WHERE m.level='PRODUCT' AND m.build_version='cv2.7' ORDER BY m.cluster_id, p.product_id)
SELECT c.n_suppliers k, pc.rot::bigint rot, pc.users, rep.product_id pid, rep.title, rep.sale_price::bigint precio, rep.suggested_price::bigint sugerido,
       round(w.p_low_saturation::numeric,2) p2, w.is_deliverable entr, COALESCE(w.ranking_breakdown->'gate'->>'failed','') fallos
FROM pc JOIN clusters_v2 c ON c.cluster_id=pc.cluster_id JOIN rep ON rep.cluster_id=pc.cluster_id LEFT JOIN winners_v2 w ON w.cluster_id=pc.cluster_id
ORDER BY pc.rot DESC LIMIT 40;
