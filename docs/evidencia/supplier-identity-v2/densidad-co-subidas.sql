-- H-450: diferencia de hora de subida (primera foto de cada galería, epoch del nombre de archivo de Dropi) entre
-- pares de productos de cuentas distintas con un pHash exacto común (pHash de 2–10 cuentas). Solo lectura.
-- py .claude/skills/mse-contexto/scripts/sql_ro.py -f docs/evidencia/supplier-identity-v2/densidad-co-subidas.sql
WITH pr AS (
  SELECT p.product_id, p.supplier_id,
         (SELECT min(substring(regexp_replace(e->>'urlS3','^.*/','') from '^(\d{10})')::bigint)
            FROM jsonb_array_elements(CASE WHEN jsonb_typeof(p.raw_data->'gallery')='array' THEN p.raw_data->'gallery' ELSE '[]'::jsonb END) e) ts
  FROM products p WHERE p.is_active AND p.supplier_id IS NOT NULL),
h AS (SELECT DISTINCT ih.phash, pr.supplier_id, pr.product_id FROM image_hashes ih JOIN pr USING (product_id) WHERE ih.phash IS NOT NULL),
ph AS (SELECT phash FROM h GROUP BY 1 HAVING count(DISTINCT supplier_id) BETWEEN 2 AND 10),
pp AS (SELECT DISTINCT a.product_id pa, b.product_id pb, a.supplier_id sa, b.supplier_id sb
       FROM h a JOIN h b ON a.phash=b.phash AND a.supplier_id<b.supplier_id WHERE a.phash IN (SELECT phash FROM ph)),
f AS (SELECT pp.*, abs(x.ts-y.ts) dts FROM pp JOIN pr x ON x.product_id=pa JOIN pr y ON y.product_id=pb),
g AS (SELECT f.*, coalesce(ga.group_id, sa)=coalesce(gb.group_id, sb) sg1 FROM f
      LEFT JOIN supplier_groups ga ON ga.supplier_id=sa AND ga.version='sg-v1'
      LEFT JOIN supplier_groups gb ON gb.supplier_id=sb AND gb.version='sg-v1'),
b AS (SELECT *, CASE WHEN dts IS NULL THEN 'z sin hora' WHEN dts<=60 THEN 'a 0-1 min' WHEN dts<=600 THEN 'b 1-10 min'
                     WHEN dts<=3600 THEN 'c 10-60 min' WHEN dts<=21600 THEN 'd 1-6 h' WHEN dts<=86400 THEN 'e 6-24 h'
                     WHEN dts<=604800 THEN 'f 1-7 d' WHEN dts<=2592000 THEN 'g 7-30 d' WHEN dts<=31536000 THEN 'h 30-365 d'
                     ELSE 'i > 1 año' END tramo,
                CASE WHEN dts IS NULL THEN NULL WHEN dts<=60 THEN 60 WHEN dts<=600 THEN 540 WHEN dts<=3600 THEN 3000
                     WHEN dts<=21600 THEN 18000 WHEN dts<=86400 THEN 64800 WHEN dts<=604800 THEN 518400
                     WHEN dts<=2592000 THEN 1987200 WHEN dts<=31536000 THEN 28944000 END ancho_s FROM g)
SELECT tramo, count(*) FILTER (WHERE NOT sg1) pares_no_sg1, count(DISTINCT (sa,sb)) FILTER (WHERE NOT sg1) cuentas_no_sg1,
       round(count(*) FILTER (WHERE NOT sg1)::numeric / nullif(max(ancho_s),0), 5) pares_por_segundo_no_sg1,
       count(*) FILTER (WHERE sg1) pares_sg1, count(DISTINCT (sa,sb)) FILTER (WHERE sg1) cuentas_sg1
FROM b GROUP BY tramo ORDER BY tramo;
