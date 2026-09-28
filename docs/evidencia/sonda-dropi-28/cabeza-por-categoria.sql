-- Cabeza de héroes entregables por categoría en cv2.7 (orden rank_v2), para verificarlos en Dropi.
WITH h AS (
  SELECT c.category_primary AS cat, w.rank_v2, c.representative_product_id AS pid, c.canonical_title,
         w.value_sale_price AS costo, w.demand_users, w.p_le2, w.type_suppliers, w.type_level,
         row_number() OVER (PARTITION BY c.category_primary ORDER BY w.rank_v2) AS k
  FROM winners_v2 w JOIN clusters_v2 c ON c.cluster_id = w.cluster_id
  WHERE w.build_version = 'cv2.7' AND w.is_deliverable AND w.type_kind = 'hero'
    AND c.category_primary IN ('Belleza','Bienestar','Salud','Herramientas','Tecnologia','Hogar')
)
SELECT cat, k, rank_v2, pid, round(costo) AS costo, demand_users AS dem, round(p_le2::numeric,2) AS p_le2,
       type_suppliers AS tipo_prov, left(canonical_title, 60) AS titulo
FROM h WHERE k <= 12 ORDER BY cat, k;
