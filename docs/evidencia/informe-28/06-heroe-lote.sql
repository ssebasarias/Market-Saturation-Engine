-- Vista previa de candidatos «héroe» (D-473, D-515) sobre cv2.7: 1-2 proveedores vistos, P(S<=2) >= 0.85,
-- costo 15k-150k, sin tipos de catálogo evidentes (exclusión provisional por palabras del título) y sin copias
-- SAME/VARIANT etiquetadas con otro proveedor fuera del clúster. Orden: demanda (unidades rotadas), luego P(S<=2).
WITH w AS (
  SELECT w.cluster_id, w.n_suppliers k, w.p_le2, w.value_sale_price costo, COALESCE(w.demand_units,0) dem_u, COALESCE(w.demand_users,0) dem_n
  FROM winners_v2 w
  WHERE w.build_version='cv2.7' AND w.n_suppliers<=2 AND w.p_le2>=0.85 AND w.value_sale_price BETWEEN 15000 AND 150000
), rep AS (
  SELECT DISTINCT ON (m.cluster_id) m.cluster_id, p.product_id, p.title, p.title_clean
  FROM cluster_membership_v2 m JOIN products p ON p.product_id=m.product_id JOIN w ON w.cluster_id=m.cluster_id
  WHERE m.level='PRODUCT' AND m.build_version='cv2.7' AND p.listing_kind='PRODUCT'
  ORDER BY m.cluster_id, p.product_id
), copia AS (
  SELECT DISTINCT m.cluster_id
  FROM cluster_membership_v2 m JOIN w ON w.cluster_id=m.cluster_id
  JOIN pair_labels l ON (l.pid_a=m.product_id OR l.pid_b=m.product_id) AND l.label IN ('SAME','VARIANT')
  WHERE m.level='PRODUCT' AND m.build_version='cv2.7'
    AND NOT EXISTS (SELECT 1 FROM cluster_membership_v2 m2 WHERE m2.cluster_id=m.cluster_id AND m2.level='PRODUCT'
                    AND m2.product_id = CASE WHEN l.pid_a=m.product_id THEN l.pid_b ELSE l.pid_a END)
)
SELECT w.k, w.p_le2, w.costo::bigint, w.dem_u::bigint, w.dem_n, rep.product_id, left(rep.title,60) titulo
FROM w JOIN rep ON rep.cluster_id=w.cluster_id
WHERE w.cluster_id NOT IN (SELECT cluster_id FROM copia)
  AND rep.title_clean !~* '(reloj|smartwatch|camis|blusa|jean|pantal|jogger|legging|falda|vestido|conjunto|tenis|zapat|bota|sandal|chancl|bolso|morral|cartera|mochila|maleta|billetera|perfum|colonia|fragan|sabana|cobij|tendido|edredon|gorra|sombrer|collar|arete|anillo|pulsera|cadena|gafas de sol|brasier|panty|boxer|pijama|chaqueta|buso|saco |cuadro|lienzo|vinilo|poster|sudadera|bikini|vestido de bano|body |lenceria|combo|calzado|sujetador|faja|bra top|top |pandora|munequera|privado|mayorista|balon|jbr|libro|morir|millonario|dias de viaje|tecnologia ca|casa del tiempo|^[a-z]{1,3}[0-9]+$|^[0-9])'
ORDER BY w.dem_u DESC, w.p_le2 DESC, w.costo
LIMIT 48;
