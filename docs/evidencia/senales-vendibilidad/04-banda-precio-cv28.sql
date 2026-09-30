-- Señal 3 (banda de precio que paga la pauta) sobre los entregables de cv2.8. Solo lectura.
-- Costo = value_sale_price (mediana del precio del proveedor de los listados vendibles, COP; lo escribe sat-v1).
-- Banda propuesta: costo 15,000–60,000 (precio de venta típico 2.5–4× → 37,500–240,000 COP).
SELECT coalesce(c.category_primary,'(sin categoría)') AS categoria, count(*) AS entregables,
       count(*) FILTER (WHERE w.value_sale_price IS NULL) AS sin_costo,
       count(*) FILTER (WHERE w.value_sale_price < 15000) AS bajo_15k,
       count(*) FILTER (WHERE w.value_sale_price BETWEEN 15000 AND 60000) AS en_banda,
       count(*) FILTER (WHERE w.value_sale_price > 60000 AND w.value_sale_price <= 100000) AS de_60_a_100k,
       count(*) FILTER (WHERE w.value_sale_price > 100000) AS sobre_100k,
       round(100.0*count(*) FILTER (WHERE w.value_sale_price BETWEEN 15000 AND 60000)/count(*),1) AS pct_banda,
       percentile_disc(0.5) WITHIN GROUP (ORDER BY w.value_sale_price) AS costo_p50
FROM winners_v2 w JOIN clusters_v2 c ON c.cluster_id = w.cluster_id
WHERE w.build_version='cv2.8' AND w.is_deliverable
GROUP BY ROLLUP(coalesce(c.category_primary,'(sin categoría)')) ORDER BY entregables DESC;
-- Rotación del inventario privado por banda de costo (entregables y todos los k 1–4): ¿la banda separa demanda?
SELECT CASE WHEN w.value_sale_price IS NULL THEN '0 sin costo' WHEN w.value_sale_price < 15000 THEN '1 <15k'
            WHEN w.value_sale_price <= 60000 THEN '2 15-60k' WHEN w.value_sale_price <= 100000 THEN '3 60-100k'
            WHEN w.value_sale_price <= 150000 THEN '4 100-150k' ELSE '5 >150k' END AS banda,
       count(*) AS clusters_k1a4,
       round(100.0*count(*) FILTER (WHERE w.demand_users > 0)/count(*),2) AS pct_con_inv_privado,
       round(100.0*count(*) FILTER (WHERE w.demand_units >= 50)/count(*),2) AS pct_rot_ge50,
       count(*) FILTER (WHERE w.is_deliverable) AS entregables
FROM winners_v2 w WHERE w.build_version='cv2.8' AND w.demand_users IS NOT NULL GROUP BY 1 ORDER BY 1;
