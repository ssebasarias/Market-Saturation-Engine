-- Destino en cv2.8 de los 100 primeros entregables de cv2.7 (rank_v2), por el clúster de cv2.8 que más miembros comparte.
WITH t AS (SELECT w.cluster_id, w.rank_v2 FROM winners_v2 w WHERE w.build_version = 'cv2.7' AND w.is_deliverable AND w.rank_v2 <= 100),
mo AS (SELECT t.cluster_id AS c7, t.rank_v2 AS r7, m8.cluster_id AS c8, count(*) AS n
       FROM t JOIN cluster_membership_v2 m7 ON m7.cluster_id = t.cluster_id AND m7.level = 'PRODUCT'
       JOIN cluster_membership_v2 m8 ON m8.product_id = m7.product_id AND m8.build_version = 'cv2.8' AND m8.level = 'PRODUCT'
       GROUP BY 1, 2, 3),
best AS (SELECT DISTINCT ON (c7) c7, r7, c8, n FROM mo ORDER BY c7, n DESC, c8),
j AS (SELECT b.*, w.n_suppliers AS k8, w.is_candidate AS cand8, w.is_deliverable AS ent8, w.rank_v2 AS r8,
             w.verification_status AS st8, round(w.p_low_saturation::numeric, 4) AS p8,
             (w.ranking_breakdown -> 'gate' -> 'failed') AS fallo8
      FROM best b JOIN winners_v2 w ON w.cluster_id = b.c8 AND w.build_version = 'cv2.8')
SELECT CASE WHEN ent8 AND r8 <= 100 THEN '1 sigue en el top-100'
            WHEN ent8 THEN '2 entregable fuera del top-100'
            WHEN cand8 THEN '3 candidato no entregable'
            WHEN k8 > 2 THEN '5 deja de ser candidato: k > 2'
            WHEN k8 = 2 THEN '4b deja de ser candidato: k = 2'
            ELSE '4 deja de ser candidato: P < 0.80 con k = 1' END AS destino,
       count(*) AS n, min(r8) AS mejor_puesto, max(r8) AS peor_puesto
FROM j GROUP BY 1 ORDER BY 1;
