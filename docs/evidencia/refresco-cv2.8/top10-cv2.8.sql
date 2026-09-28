-- Top-10 entregables de cv2.8 (rank_v2) y su puesto en cv2.7 (clúster de cv2.7 que más miembros comparte).
WITH t AS (SELECT w.cluster_id, w.rank_v2, w.n_suppliers, w.verification_status, round(w.p_low_saturation::numeric, 4) AS p,
                  w.value_sale_price, w.value_margin_abs, round(w.value_margin_rel::numeric, 3) AS mrel, w.demand_users, w.demand_units,
                  c.canonical_title, c.n_accounts, c.n_listings
           FROM winners_v2 w JOIN clusters_v2 c ON c.cluster_id = w.cluster_id
           WHERE w.build_version = 'cv2.8' AND w.is_deliverable AND w.rank_v2 <= 10),
mo AS (SELECT t.cluster_id AS c8, m7.cluster_id AS c7, count(*) AS n
       FROM t JOIN cluster_membership_v2 m8 ON m8.cluster_id = t.cluster_id AND m8.level = 'PRODUCT'
       JOIN cluster_membership_v2 m7 ON m7.product_id = m8.product_id AND m7.build_version = 'cv2.7' AND m7.level = 'PRODUCT'
       GROUP BY 1, 2),
best AS (SELECT DISTINCT ON (c8) c8, c7 FROM mo ORDER BY c8, n DESC, c7)
SELECT t.rank_v2, t.cluster_id, left(t.canonical_title, 45) AS titulo, t.value_sale_price AS costo, t.value_margin_abs AS ganancia,
       t.mrel, t.n_suppliers AS k, t.n_accounts AS cuentas, t.n_listings AS listados, t.p, t.verification_status AS estado,
       t.demand_users, t.demand_units, w7.rank_v2 AS puesto_cv27, w7.is_deliverable AS ent_cv27
FROM t LEFT JOIN best b ON b.c8 = t.cluster_id LEFT JOIN winners_v2 w7 ON w7.cluster_id = b.c7 AND w7.build_version = 'cv2.7'
ORDER BY t.rank_v2;
