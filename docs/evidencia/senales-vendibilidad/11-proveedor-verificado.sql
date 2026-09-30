-- Señal 4: ¿de dónde viene suppliers.user_verified y a quién cubre? Solo lectura.
SELECT (created_at < '2026-09-25') AS importado_junio, user_verified, count(*) AS cuentas,
       min(enriched_at) AS enriquecido_min, max(enriched_at) AS enriquecido_max
FROM suppliers GROUP BY 1, 2 ORDER BY 1, 2;
-- entregables de cv2.8 con algún listado vendible de un proveedor verificado
SELECT count(DISTINCT w.cluster_id) AS entregables_con_verificado
FROM winners_v2 w JOIN cluster_membership_v2 m ON m.cluster_id = w.cluster_id AND m.level = 'PRODUCT'
JOIN products p ON p.product_id = m.product_id JOIN suppliers s ON s.supplier_id = p.supplier_id
WHERE w.build_version = 'cv2.8' AND w.is_deliverable AND s.user_verified AND p.is_active;
-- entregables con título «Dropi Cup»
SELECT count(DISTINCT w.cluster_id) AS entregables_dropi_cup
FROM winners_v2 w JOIN cluster_membership_v2 m ON m.cluster_id = w.cluster_id AND m.level = 'PRODUCT'
JOIN products p ON p.product_id = m.product_id
WHERE w.build_version = 'cv2.8' AND w.is_deliverable AND p.is_active AND p.title ~* 'dropi\s*cup';
