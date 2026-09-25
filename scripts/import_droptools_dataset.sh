#!/usr/bin/env bash
# Copia el dataset scrapeado de DropTools (docker droptools_db) a una BD de
# desarrollo de MSE (docker market-saturation-engine-db-1, BD $DST_DB, por
# defecto mse_dev). Solo tablas crudas + embeddings; NO copia clústeres.
# No borra nada: la BD destino debe estar vacía (creada con el esquema).
# Uso: DST_DB=mse_dev bash scripts/import_droptools_dataset.sh
set -euo pipefail
DST_DB="${DST_DB:-mse_dev}"
SRC="docker exec -i droptools_db psql -U droptools_admin -d droptools_db -v ON_ERROR_STOP=1"
DST="docker exec -i market-saturation-engine-db-1 psql -U mse_admin -d $DST_DB -v ON_ERROR_STOP=1"

common_cols() { # $1 table -> columnas presentes en ambas BD (orden de origen)
  local t=$1 src dst out=()
  src=$($SRC -At -c "select column_name from information_schema.columns where table_name='$t' order by ordinal_position")
  dst=$($DST -At -c "select column_name from information_schema.columns where table_name='$t'")
  for c in $src; do echo "$dst" | grep -qx "$c" && out+=("$c"); done
  (IFS=,; echo "${out[*]}")
}

n=$($DST -At -c "select count(*) from products")
if [ "$n" != "0" ]; then echo "La BD destino $DST_DB ya tiene $n productos; abortando (no se borra nada)."; exit 1; fi

for t in suppliers warehouses categories; do
  cols=$(common_cols $t); echo ">> $t ($cols)"
  $SRC -c "\copy (select $cols from $t) to stdout" | $DST -c "\copy $t($cols) from stdin"
done
pc=$(common_cols products)
echo ">> products ($pc + app_description)"
$SRC -c "\copy (select $pc, dropi_app_description from products) to stdout" | $DST -c "\copy products($pc,app_description) from stdin"
for t in product_images product_categories product_embeddings product_text_embeddings image_embeddings; do
  cols=$(common_cols $t); echo ">> $t ($cols)"
  $SRC -c "\copy (select $cols from $t) to stdout" | $DST -c "\copy $t($cols) from stdin"
done
echo ">> conteos destino ($DST_DB)"
$DST -c "select 'products' t, count(*) from products union all select 'suppliers', count(*) from suppliers union all select 'product_embeddings', count(*) from product_embeddings union all select 'product_text_embeddings', count(*) from product_text_embeddings union all select 'image_embeddings', count(*) from image_embeddings union all select 'product_images', count(*) from product_images union all select 'categories', count(*) from categories union all select 'product_categories', count(*) from product_categories;"
