-- Señal 4: banderas de presentación por producto activo PRODUCT, para cruzarlas con la rotación. Solo lectura.
WITH pi AS (SELECT product_id, count(*) AS n FROM product_images GROUP BY product_id),
     pc AS (SELECT product_id, bool_or(NOT is_product_photo) AS foto_no_producto FROM photo_content
            WHERE detector_version = 'foto-siglip-lr-v1' GROUP BY product_id)
SELECT p.product_id,
       (p.title ~* 'dropi\s*cup')::int AS dropi_cup,
       (p.title ~* 'premium|exclusiv|original')::int AS insignia_titulo,
       coalesce(s.user_verified, false)::int AS proveedor_verificado,
       coalesce(pi.n, 0) AS fotos,
       (length(coalesce(p.description_clean, '')) > 50)::int AS con_descripcion,
       coalesce(pc.foto_no_producto::int, -1) AS foto_no_producto,
       (p.created_at < '2026-09-25')::int AS importado_junio
FROM products p
LEFT JOIN suppliers s ON s.supplier_id = p.supplier_id
LEFT JOIN pi ON pi.product_id = p.product_id
LEFT JOIN pc ON pc.product_id = p.product_id
WHERE p.is_active AND p.listing_kind = 'PRODUCT';
