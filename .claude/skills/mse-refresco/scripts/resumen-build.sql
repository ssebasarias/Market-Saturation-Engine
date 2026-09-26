-- Resumen de un build de clústeres y ganadores frente a otro (lo que usó el agente-refresco para cv2.5 vs cv2.3,
-- docs/evidencia/refresco/resumen-sql-cv2.5.txt). Solo lectura.
-- Uso: py .claude/skills/mse-contexto/scripts/sql_ro.py -f .claude/skills/mse-refresco/scripts/resumen-build.sql \
--          -v b=cv2.5 -v old=cv2.3
-- Clústeres por nivel y fracción de clústeres de un listado
SELECT build_version, level, count(*) AS clusters, sum(n_listings) AS listings,
       count(*) FILTER (WHERE n_listings = 1) AS de_1_listado,
       round(100.0 * count(*) FILTER (WHERE n_listings = 1) / count(*), 1) AS pct_1_listado
FROM clusters_v2 WHERE build_version IN ('{b}', '{old}') GROUP BY 1, 2 ORDER BY 1, 2;
-- Distribución de identidades (n_suppliers) y cuentas (n_accounts) en PRODUCT
SELECT build_version, CASE WHEN n_suppliers >= 5 THEN '5+' ELSE n_suppliers::text END AS n_identidades,
       count(*) AS clusters,
       count(*) FILTER (WHERE n_accounts > n_suppliers) AS con_menos_identidades_que_cuentas
FROM clusters_v2 WHERE build_version IN ('{b}', '{old}') AND level = 'PRODUCT' GROUP BY 1, 2 ORDER BY 1, 2;
-- Ganadores: candidatos, entregables y estados
SELECT build_version, count(*) AS filas, count(*) FILTER (WHERE is_candidate) AS candidatos,
       count(*) FILTER (WHERE is_deliverable) AS entregables,
       count(*) FILTER (WHERE is_candidate AND verification_status = 'VERIFIED') AS verified,
       count(*) FILTER (WHERE is_candidate AND verification_status = 'PENDING') AS pending,
       count(*) FILTER (WHERE is_candidate AND verification_status = 'UNVERIFIED') AS unverified,
       count(*) FILTER (WHERE verification_status = 'REJECTED') AS rejected
FROM winners_v2 WHERE build_version IN ('{b}', '{old}') GROUP BY 1 ORDER BY 1;
-- Candidatos por identidades y listados
SELECT w.build_version, w.n_suppliers, CASE WHEN c.n_listings >= 3 THEN '3+' ELSE c.n_listings::text END AS n_listados,
       count(*) AS candidatos, count(*) FILTER (WHERE w.is_deliverable) AS entregables
FROM winners_v2 w JOIN clusters_v2 c ON c.cluster_id = w.cluster_id
WHERE w.build_version IN ('{b}', '{old}') AND w.is_candidate GROUP BY 1, 2, 3 ORDER BY 1, 2, 3;
