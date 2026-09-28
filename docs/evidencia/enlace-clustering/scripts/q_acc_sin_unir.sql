-- ACCEPT de cv2.8 entre clústeres distintos, por motivo; y tamaño de los clústeres de cada lado (solo lectura).
WITH m AS (SELECT product_id, cluster_id FROM cluster_membership_v2 WHERE build_version = 'cv2.8' AND level = 'PRODUCT'),
     sz AS (SELECT cluster_id, count(*) AS n FROM m GROUP BY 1),
     a AS (
       SELECT d.reason, ma.cluster_id = mb.cluster_id AS same_cl, least(sa.n, sb.n) AS nmin, greatest(sa.n, sb.n) AS nmax
       FROM pair_decisions d
       JOIN m ma ON ma.product_id = d.pid_a JOIN m mb ON mb.product_id = d.pid_b
       JOIN sz sa ON sa.cluster_id = ma.cluster_id JOIN sz sb ON sb.cluster_id = mb.cluster_id
       WHERE d.build_version = 'cv2.8' AND d.band = 'ACCEPT')
SELECT reason, count(*) AS n, sum((NOT same_cl)::int) AS entre_clusteres,
       round(avg(CASE WHEN NOT same_cl THEN nmin END), 2) AS nmin_medio,
       round(avg(CASE WHEN NOT same_cl THEN nmax END), 2) AS nmax_medio,
       sum((NOT same_cl AND nmin = 1 AND nmax = 1)::int) AS entre_dos_singletons
FROM a GROUP BY 1 ORDER BY 2 DESC;
