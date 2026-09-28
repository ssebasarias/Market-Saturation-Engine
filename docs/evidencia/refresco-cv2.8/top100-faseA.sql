-- Foto del top-100 entregable de cv2.8 en la fase A (ranking-v3, antes de repuntuar con b09), para comparar.
SELECT w.rank_v2, w.cluster_id, w.n_suppliers AS k, w.verification_status AS estado, round(w.p_low_saturation::numeric, 4) AS p_le2,
       w.is_candidate, w.is_deliverable, w.sat_view_m, w.ranking_version, left(c.canonical_title, 50) AS titulo
FROM winners_v2 w JOIN clusters_v2 c ON c.cluster_id = w.cluster_id
WHERE w.build_version = 'cv2.8' AND w.is_deliverable AND w.rank_v2 <= 100 ORDER BY w.rank_v2;
