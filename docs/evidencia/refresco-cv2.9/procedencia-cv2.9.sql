-- Procedencia de las tablas que usa cv2.9 (agente-refresco-cv29, 2026-09-30). Solo lectura.
-- Uso: py .claude/skills/mse-contexto/scripts/sql_ro.py -f docs/evidencia/refresco-cv2.9/procedencia-cv2.9.sql
SELECT to_char(now() AT TIME ZONE 'America/Bogota', 'YYYY-MM-DD HH24:MI:SS') AS hora_local;
-- 1) pares candidatos y puntuaciones: una sola versión de pares y ps2 solo de ella
SELECT build_version, count(*) AS candidate_pairs, min(created_at) AS desde, max(created_at) AS hasta FROM candidate_pairs GROUP BY 1;
SELECT model_version, pairs_build_version, count(*) AS pair_scores, max(scored_at) AS puntuado FROM pair_scores GROUP BY 1, 2 ORDER BY 1, 2;
-- 2) identidad de proveedor: versión única, motivos
SELECT version, count(*) AS cuentas, count(DISTINCT group_id) AS identidades, max(created_at) AS escrito FROM supplier_groups GROUP BY 1;
SELECT reason, count(*) AS cuentas FROM supplier_groups GROUP BY 1 ORDER BY 2 DESC;
SELECT count(*) AS cuentas_sin_fila FROM suppliers s WHERE NOT EXISTS (SELECT 1 FROM supplier_groups g WHERE g.supplier_id = s.id);
-- 3) registro del build y versión de identidad de sus clústeres
SELECT build_version, kind, status, started_at, finished_at, published_at FROM build_registry WHERE build_version IN ('cv2.8', 'cv2.9') ORDER BY 1;
SELECT build_version, supplier_identity_version, level, count(*) AS clusters FROM clusters_v2 WHERE build_version = 'cv2.9' GROUP BY 1, 2, 3;
-- 4) n_suppliers y n_accounts recontados desde las membresías con la identidad sg-v3 (solo listados activos vendibles)
WITH m AS (
  SELECT m.cluster_id, p.supplier_id, COALESCE(g.group_id, p.supplier_id) AS ident
  FROM cluster_membership_v2 m JOIN products p ON p.product_id = m.product_id
  LEFT JOIN supplier_groups g ON g.supplier_id = p.supplier_id AND g.version = 'sg-v3'
  WHERE m.build_version = 'cv2.9' AND m.level = 'PRODUCT'),
r AS (SELECT cluster_id, count(DISTINCT ident) AS k, count(DISTINCT supplier_id) AS a FROM m GROUP BY 1)
SELECT count(*) AS clusters, count(*) FILTER (WHERE c.n_suppliers <> r.k) AS dif_identidades,
       count(*) FILTER (WHERE c.n_accounts <> r.a) AS dif_cuentas,
       count(*) FILTER (WHERE r.k < r.a) AS con_menos_identidades_que_cuentas
FROM clusters_v2 c JOIN r ON r.cluster_id = c.cluster_id WHERE c.build_version = 'cv2.9';
-- 5) universo: miembros creados después del corte (debe ser 0)
SELECT count(*) AS miembros_posteriores_al_corte
FROM cluster_membership_v2 m JOIN products p ON p.product_id = m.product_id
WHERE m.build_version = 'cv2.9' AND p.created_at >= '{T}';
-- 6) decisiones de pares del build: versión del scorer y fuente de la banda
SELECT scorer_version, band_source, band, count(*) AS pares FROM pair_decisions WHERE build_version = 'cv2.9' AND NOT same_supplier GROUP BY 1, 2, 3 ORDER BY 1, 2, 3;
-- 7) ganadores: parámetros registrados
SELECT ranking_version, explorer_version, count(*) AS filas, count(*) FILTER (WHERE is_candidate) AS candidatos,
       count(*) FILTER (WHERE is_deliverable) AS entregables,
       min(breakdown -> 'params' ->> 'pi') AS pi, min(breakdown -> 'params' ->> 'q_gray_logit_shift') AS q_shift, min(breakdown -> 'params' ->> 'supplier_identity_version') AS sg,
       min(breakdown -> 'params' ->> 'q_gray_source') AS q_fuente
FROM winners_v2 WHERE build_version = 'cv2.9' GROUP BY 1, 2;
SELECT type_version, concept_version, brand_version, vigencia_version, count(*) FROM winners_v2 WHERE build_version = 'cv2.9' GROUP BY 1, 2, 3, 4 ORDER BY 5 DESC;
