-- Panorama de pair_decisions de cv2.8 para el diagnóstico del enlace (solo lectura).
SELECT band, same_supplier, count(*) FROM pair_decisions WHERE build_version = 'cv2.8' GROUP BY 1, 2 ORDER BY 1, 2;
SELECT reason, band_source, count(*) FROM pair_decisions WHERE build_version = 'cv2.8' AND band = 'ACCEPT' GROUP BY 1, 2 ORDER BY 3 DESC;
SELECT reason, band_source, count(*) FROM pair_decisions WHERE build_version = 'cv2.8' AND veto GROUP BY 1, 2 ORDER BY 3 DESC;
SELECT reason, band_source, count(*) FROM pair_decisions WHERE build_version = 'cv2.8' AND band_source IN ('HUMAN', 'CLAUDE') GROUP BY 1, 2 ORDER BY 3 DESC;
SELECT build_version, status, published_at IS NOT NULL AS pub FROM build_registry ORDER BY build_version;
SELECT count(*) AS winners_cv28 FROM winners_v2 w JOIN clusters_v2 c ON c.cluster_id = w.cluster_id WHERE c.build_version = 'cv2.8';
