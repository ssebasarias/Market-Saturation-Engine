-- Los 7 ganadores del top-100 con un segundo proveedor según b09 (H-538): estado en winners_v2 de cv2.8. Solo lectura.
SELECT m.product_id, w.cluster_id, w.n_suppliers AS k, round(w.p_low_saturation::numeric, 4) AS p_le2,
       round(w.p_le1::numeric, 4) AS p_le1, w.sat_view_m, w.is_candidate, w.is_deliverable, w.rank_v2, w.ranking_version,
       w.explorer_breakdown ->> 'p_source' AS p_source, w.updated_at AT TIME ZONE 'America/Bogota' AS actualizado
FROM cluster_membership_v2 m JOIN winners_v2 w ON w.cluster_id = m.cluster_id AND w.build_version = 'cv2.8'
WHERE m.build_version = 'cv2.8' AND m.level = 'PRODUCT' AND m.product_id IN (1411251, 2007880, 2151144, 947366, 1077069, 1655922, 1716439)
ORDER BY w.rank_v2 NULLS LAST;
