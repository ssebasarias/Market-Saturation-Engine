-- H-456: tasa de candidatos de cv2.7 entre los clústeres PRODUCT con k ≤ 2, por número de listados y por si ya
-- tienen más cuentas que identidades (sg-v1). Referencia para los que sg-v2 lleva a k = 1 (no se re-puntúa). Solo lectura.
SELECT w.n_suppliers k, CASE WHEN c.n_listings = 1 THEN '1' WHEN c.n_listings = 2 THEN '2' ELSE '3+' END listados,
       count(*) clusteres, count(*) FILTER (WHERE w.is_candidate) candidatos,
       round(avg(w.p_low_saturation)::numeric, 3) p_media,
       count(*) FILTER (WHERE c.n_accounts > c.n_suppliers) mas_cuentas_que_identidades,
       count(*) FILTER (WHERE c.n_accounts > c.n_suppliers AND w.is_candidate) de_ellos_candidatos
FROM winners_v2 w JOIN clusters_v2 c USING (cluster_id)
WHERE w.build_version = 'cv2.7' AND c.level = 'PRODUCT' AND w.n_suppliers <= 2
GROUP BY 1, 2 ORDER BY 1, 2;
SELECT count(*) FILTER (WHERE c.n_accounts > c.n_suppliers) mas_cuentas, count(*) FILTER (WHERE c.n_accounts > c.n_suppliers AND w.is_candidate) mas_cuentas_candidatos
FROM winners_v2 w JOIN clusters_v2 c USING (cluster_id)
WHERE w.build_version = 'cv2.7' AND c.level = 'PRODUCT' AND w.n_suppliers = 1;
