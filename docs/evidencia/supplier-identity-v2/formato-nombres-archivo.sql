-- H-450: ¿cuántas fotos de galería llevan la hora de subida de Dropi (10 dígitos epoch) delante del nombre original?
-- Muestra: productos con product_id % 20 = 0. Solo lectura.
WITH g AS (SELECT p.product_id, regexp_replace(e->>'urlS3', '^.*/', '') fn FROM products p,
             jsonb_array_elements(CASE WHEN jsonb_typeof(p.raw_data->'gallery')='array' THEN p.raw_data->'gallery' ELSE '[]'::jsonb END) e
           WHERE p.product_id % 20 = 0)
SELECT CASE WHEN fn IS NULL THEN 'sin url' WHEN fn ~ '^\d{10}[^\d]' THEN 'hora + nombre' WHEN fn ~ '^\d{10}' THEN 'hora + nombre que empieza por cifra'
            ELSE 'sin hora (uuid u otro)' END formato, count(*) fotos FROM g GROUP BY 1 ORDER BY 1;
