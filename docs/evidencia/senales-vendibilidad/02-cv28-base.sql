-- Base de cv2.8: ganadores, entregables, vistas del explorador, versiones escritas. Solo lectura.
SELECT build_version, count(*) AS ganadores,
       count(*) FILTER (WHERE is_candidate) AS candidatos,
       count(*) FILTER (WHERE is_deliverable) AS entregables,
       count(*) FILTER (WHERE sat_view_m IS NOT NULL) AS en_vista_sat,
       count(*) FILTER (WHERE gate_passed) AS compuerta_ok,
       count(*) FILTER (WHERE demand_users IS NOT NULL) AS con_demand,
       min(ranking_version) AS ranking, min(explorer_version) AS explorer, min(type_version) AS tipo,
       min(concept_version) AS concepto, min(vigencia_version) AS vig, min(brand_version) AS marca
FROM winners_v2 GROUP BY build_version ORDER BY build_version;
SELECT type_kind, count(*) FROM winners_v2 WHERE build_version='cv2.8' AND is_deliverable GROUP BY 1 ORDER BY 2 DESC;
