-- H-471 / D-434: por bloques de 50,000 product_id (activos), cuántos tienen la primera hora de galería en los 6 días
-- de la migración de diciembre de 2023 (hora de Bogotá) y la fecha mediana de los demás. Solo lectura.
WITH g AS (
  SELECT p.product_id,
         (SELECT min(substring(regexp_replace(e->>'urlS3', '^.*/', '') from '^(\d{10})')::bigint)
            FROM jsonb_array_elements(CASE WHEN jsonb_typeof(p.raw_data->'gallery')='array' THEN p.raw_data->'gallery' ELSE '[]'::jsonb END) e) ts
  FROM products p WHERE p.is_active),
d AS (SELECT product_id, ts, to_char(to_timestamp(ts) AT TIME ZONE 'America/Bogota', 'YYYY-MM-DD') dia FROM g WHERE ts IS NOT NULL)
SELECT (product_id/50000)*50000 id_desde, count(*) n, count(*) FILTER (WHERE dia IN ('2023-12-06','2023-12-07','2023-12-11','2023-12-12','2023-12-19','2023-12-20')) mig,
       to_char(to_timestamp(percentile_disc(0.5) WITHIN GROUP (ORDER BY ts) FILTER (WHERE dia NOT IN ('2023-12-06','2023-12-07','2023-12-11','2023-12-12','2023-12-19','2023-12-20'))) AT TIME ZONE 'America/Bogota', 'YYYY-MM-DD') mediana_fecha_fuera
FROM d WHERE product_id < 700000 GROUP BY 1 ORDER BY 1;
