-- Cabeza por categoría de cv2.8 (ranking-v4f, entregables), para verificarla en Dropi (sondas 2026-09-28 tarde).
WITH h AS (
  SELECT c.category_primary AS cat, w.rank_v2, c.representative_product_id AS pid, c.canonical_title,
         w.value_sale_price AS costo, w.demand_users, w.p_le2, w.n_suppliers,
         row_number() OVER (PARTITION BY c.category_primary ORDER BY w.rank_v2) AS k
  FROM winners_v2 w JOIN clusters_v2 c ON c.cluster_id = w.cluster_id
  WHERE w.build_version = 'cv2.8' AND w.is_deliverable
    AND c.category_primary IN ('Belleza','Bienestar','Salud','Herramientas','Tecnologia','Hogar')
)
SELECT h.cat, h.k, h.rank_v2, h.pid, round(h.costo) AS costo, h.demand_users AS dem, round(h.p_le2::numeric,2) AS p_le2,
       h.n_suppliers AS k_prov, left(p.title, 60) AS titulo
FROM h JOIN products p ON p.product_id = h.pid
WHERE h.k <= 8 ORDER BY h.cat, h.k;
