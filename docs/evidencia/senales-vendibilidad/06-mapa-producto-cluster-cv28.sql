-- Mapa producto → clúster PRODUCT de cv2.8 (k, categoría, entregable, tipo) para cruzar con la rotación. Solo lectura.
SELECT m.product_id, m.cluster_id, c.n_suppliers AS k, coalesce(c.category_primary,'') AS categoria,
       coalesce(w.is_deliverable,false) AS entregable, coalesce(w.type_kind,'') AS type_kind,
       coalesce(p.category_primary,'') AS cat_producto, p.listing_kind, p.is_active
FROM cluster_membership_v2 m
JOIN clusters_v2 c ON c.cluster_id = m.cluster_id
JOIN products p ON p.product_id = m.product_id
LEFT JOIN winners_v2 w ON w.cluster_id = m.cluster_id
WHERE m.build_version = 'cv2.8' AND m.level = 'PRODUCT';
