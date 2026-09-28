-- Top-100 entregable de cv2.8 tras la fase B (ranking-v4 + etiquetas b09) frente a la foto de la fase A (top100-faseA.txt).
-- {ids} = los cluster_id del top-100 de la fase A, en orden.
WITH a AS (SELECT cluster_id, ord AS rank_a FROM unnest(ARRAY[{ids}]::bigint[]) WITH ORDINALITY AS t(cluster_id, ord)),
b AS (SELECT cluster_id, rank_v2 AS rank_b FROM winners_v2 WHERE build_version = 'cv2.8' AND is_deliverable AND rank_v2 <= 100)
SELECT 'fase A en el top-100 de B' AS medida, count(*) FROM a JOIN b USING (cluster_id)
UNION ALL SELECT 'nuevos en el top-100 de B', count(*) FROM b WHERE cluster_id NOT IN (SELECT cluster_id FROM a)
UNION ALL SELECT 'fase A que dejan de ser entregables', count(*) FROM a JOIN winners_v2 w ON w.cluster_id = a.cluster_id AND w.build_version = 'cv2.8' WHERE NOT w.is_deliverable
UNION ALL SELECT 'fase A que dejan de ser candidatos', count(*) FROM a JOIN winners_v2 w ON w.cluster_id = a.cluster_id AND w.build_version = 'cv2.8' WHERE NOT w.is_candidate
UNION ALL SELECT 'fase A ahora con k = 2', count(*) FROM a JOIN winners_v2 w ON w.cluster_id = a.cluster_id AND w.build_version = 'cv2.8' WHERE w.n_suppliers = 2;
