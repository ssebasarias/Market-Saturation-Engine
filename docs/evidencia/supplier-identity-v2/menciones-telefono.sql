-- Cuentas cuyas descripciones o títulos traen el teléfono de otra cuenta (solo ids; los teléfonos no salen). Solo lectura.
-- py .claude/skills/mse-contexto/scripts/sql_ro.py -f docs/evidencia/supplier-identity-v2/menciones-telefono.sql
WITH m AS (
  SELECT p.supplier_id, p.product_id, regexp_replace(mm[1], '\D', '', 'g') ph
  FROM products p, regexp_matches(coalesce(p.description,'') || ' ' || coalesce(p.title,''), '(?:\+?57[\s\.-]?)?(3\d{2}[\s\.-]?\d{3}[\s\.-]?\d{4})', 'g') mm
  WHERE p.is_active AND p.supplier_id IS NOT NULL),
sp AS (SELECT supplier_id, regexp_replace(store_phone, '\D', '', 'g') ph FROM suppliers WHERE store_phone IS NOT NULL),
sp2 AS (SELECT supplier_id, CASE WHEN length(ph)=12 AND ph LIKE '57%' THEN substr(ph,3) ELSE ph END ph FROM sp),
x AS (SELECT m.supplier_id menciona, sp2.supplier_id duena, count(DISTINCT m.product_id) productos
      FROM m JOIN sp2 ON sp2.ph = m.ph WHERE sp2.supplier_id <> m.supplier_id GROUP BY 1,2)
SELECT x.*, coalesce(ga.group_id, x.menciona) = coalesce(gb.group_id, x.duena) ya_en_sg1
FROM x LEFT JOIN supplier_groups ga ON ga.supplier_id=x.menciona AND ga.version='sg-v1'
       LEFT JOIN supplier_groups gb ON gb.supplier_id=x.duena AND gb.version='sg-v1'
ORDER BY productos DESC, menciona;
