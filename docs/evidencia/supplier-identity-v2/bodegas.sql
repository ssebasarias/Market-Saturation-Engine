-- H-455: ¿comparten bodega (raw_data.warehouse_product[].warehouse_id) las cuentas del mismo negocio? Solo lectura.
-- py .claude/skills/mse-contexto/scripts/sql_ro.py -f docs/evidencia/supplier-identity-v2/bodegas.sql
WITH w AS (SELECT DISTINCT p.supplier_id, (x->>'warehouse_id')::bigint wid FROM products p,
             jsonb_array_elements(CASE WHEN jsonb_typeof(p.raw_data->'warehouse_product')='array' THEN p.raw_data->'warehouse_product' ELSE '[]'::jsonb END) x
           WHERE p.is_active AND p.supplier_id IS NOT NULL AND x->>'warehouse_id' IS NOT NULL),
nw AS (SELECT wid, count(DISTINCT supplier_id) n FROM w GROUP BY 1)
SELECT CASE WHEN n = 1 THEN '1 cuenta' WHEN n <= 4 THEN '2-4 cuentas' ELSE '> 4 cuentas' END bodegas_de, count(*) bodegas FROM nw GROUP BY 1 ORDER BY 1;
WITH w AS (SELECT DISTINCT p.supplier_id, (x->>'warehouse_id')::bigint wid FROM products p,
             jsonb_array_elements(CASE WHEN jsonb_typeof(p.raw_data->'warehouse_product')='array' THEN p.raw_data->'warehouse_product' ELSE '[]'::jsonb END) x
           WHERE p.is_active AND p.supplier_id IS NOT NULL AND x->>'warehouse_id' IS NOT NULL),
pares AS (SELECT a.supplier_id sa, b.supplier_id sb FROM supplier_groups a JOIN supplier_groups b
            ON a.group_id = b.group_id AND a.version = b.version AND a.supplier_id < b.supplier_id WHERE a.version = 'sg-v1')
SELECT count(*) parejas_sg1,
       count(*) FILTER (WHERE EXISTS (SELECT 1 FROM w WHERE w.supplier_id = sa) AND EXISTS (SELECT 1 FROM w WHERE w.supplier_id = sb)) con_bodega_las_dos,
       count(*) FILTER (WHERE EXISTS (SELECT 1 FROM w wa JOIN w wb ON wa.wid = wb.wid WHERE wa.supplier_id = sa AND wb.supplier_id = sb)) comparten_bodega
FROM pares;
