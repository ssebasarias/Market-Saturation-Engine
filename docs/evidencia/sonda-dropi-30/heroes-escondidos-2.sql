-- Cola «posibles héroes escondidos» (D-555), segunda tanda: entregables de cv2.8 con 1 proveedor, vistos en el censo,
-- concepto ≥ 7, sin piso de marca, sin catálogo, con demanda (inventario privado > 0), puestos 26–80 por rank_v2.
SELECT c.representative_product_id AS pid, w.rank_v2, w.concept_suppliers AS conc, left(w.concept_queries::text, 45) AS consultas,
       round(w.value_sale_price) AS costo, w.demand_units AS uds, left(p.title, 55) AS titulo
FROM winners_v2 w JOIN clusters_v2 c ON c.cluster_id = w.cluster_id JOIN products p ON p.product_id = c.representative_product_id
WHERE w.build_version = 'cv2.8' AND w.is_deliverable AND w.n_suppliers = 1 AND w.vigencia = 'vista'
  AND w.concept_suppliers >= 7 AND coalesce(w.brand_suppliers, 0) < 3 AND coalesce(w.type_kind, '') <> 'catalog'
  AND coalesce(w.demand_units, 0) > 0
ORDER BY w.rank_v2 LIMIT 40;
