-- Idempotencia de score_sellability sobre cv2.8: huella de las columnas sellability_* (solo lectura).
SELECT count(*) AS filas, count(sellability_version) AS medidas,
       md5(string_agg(concat_ws(',', cluster_id, sellability_score, sellability_stock, sellability_private,
                                sellability_price, sellability_category, sellability_breakdown::text), ';' ORDER BY cluster_id)) AS huella
FROM winners_v2 WHERE build_version = 'cv2.8';
