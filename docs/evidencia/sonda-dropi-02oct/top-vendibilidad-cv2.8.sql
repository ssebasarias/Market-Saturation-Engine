-- Cabeza de cv2.8 por vendibilidad vend-v1 (agente-senales, propuesta) para cruzarla con Dropi (orquestador-02oct).
-- Filtro = vista por defecto de la API (entregable, vigente, sin catálogo ni insumos) + 1–4 proveedores +
-- alguna evidencia de demanda (baja de stock entre pasadas o inventario privado).
SELECT w.cluster_id, c.representative_product_id AS pid, w.n_suppliers AS prov, w.type_kind,
       round(w.sellability_score::numeric, 1) AS vend, round(w.sellability_stock::numeric, 2) AS stock,
       round(w.sellability_private::numeric, 2) AS priv, c.category_primary AS cat, c.price_min AS costo,
       w.rank_v2, left(c.canonical_title, 70) AS titulo
FROM winners_v2 w JOIN clusters_v2 c ON c.cluster_id = w.cluster_id
WHERE w.build_version = 'cv2.8' AND w.is_deliverable AND coalesce(w.vigencia, 'vista') = 'vista'
  AND coalesce(w.type_kind, '') NOT IN ('catalog', 'insumo') AND w.n_suppliers BETWEEN 1 AND 4
  AND (coalesce(w.sellability_stock, 0) > 0 OR coalesce(w.sellability_private, 0) > 0)
ORDER BY w.sellability_score DESC NULLS LAST
LIMIT 30;
