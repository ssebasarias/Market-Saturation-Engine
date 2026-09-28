# Conteo manual de competencia por concepto (búsqueda de dropshipper)

## Qué se mide

Un dropshipper colombiano no ve nuestros clústeres: entra a Dropi, escribe en la barra de búsqueda el **concepto** del
producto («pasta dental hidroxiapatita», «cojín coxis», «irrigador oral») y cuenta **cuántos proveedores distintos**
lo venden. Si son muchos, el producto está saturado aunque nuestro clúster diga «1 proveedor».

Para cada producto de su parte, usted hace esa búsqueda a mano en la copia local del catálogo de Dropi
(225,747 listados activos del 28-09-2026) y cuenta las **identidades de proveedor** que venden el mismo concepto.

## Definiciones

- **Concepto** = lo que el dropshipper escribiría: el **tipo de producto** (sustantivo) + el **atributo que lo hace
  este producto** (el gancho): «depiladora doble cabezal», «brasier reafirmante», «medias térmicas», «shampoo en barra».
  Sin marca, código de modelo, color, talla, cantidad ni ruido («Dropi Cup», «promo», «envío gratis», «original»).
  Si el producto se vende por su **nombre propio** porque así lo conoce el público (p. ej. un producto de marca viral),
  el concepto es ese nombre, más las copias evidentes con otro nombre.
- **Mismo concepto (cuenta)**: un cliente lo vería como la misma cosa o como alternativa directa: misma función y mismo
  gancho, **de cualquier marca**. Cuentan también los combos/kits cuyo artículo principal es el concepto y los paquetes
  de varias unidades del mismo artículo.
- **No cuenta**: repuestos o accesorios del concepto (boquillas de repuesto para un irrigador), productos que solo
  comparten una palabra (irrigador de jardín frente a irrigador oral; crema reafirmante frente a brasier reafirmante),
  el mismo tipo sin el gancho cuando el gancho es lo que lo distingue (una pasta dental cualquiera no compite con la de
  hidroxiapatita), productos para otro público claramente distinto.
- **Combos «A + B»**: el concepto es el del artículo principal (normalmente A, el primero), salvo que el título o la
  foto muestren que el gancho es B. Dígalo en las notas.
- **Identidad**: la columna `id` de la salida de `buscar.py` (cuentas del mismo proveedor ya agrupadas). Cuente
  identidades, no listados.

## Herramienta

`py buscar.py` en la carpeta `C:/Users/guerr/AppData/Local/Temp/claude/c--Users-guerr-Documents-market-saturation-engine/c5d27778-b551-4d7a-a1e7-9675d46f9ad2/scratchpad/concepto`
(lea su docstring: `py buscar.py -h`). Busca con expresiones regulares de Python sobre el título en minúsculas y sin
tildes; `\b` marca límite de palabra; varias expresiones = unión; `--not` y `--drop` quitan resultados; la última
línea dice `LISTADOS n · IDENTIDADES m`. `--cluster <id>` muestra los listados de un clúster.

Busque como un dropshipper: pruebe **sinónimos** (brasier / bra / brassier / sostén / top), **inglés** (hydroxyapatite,
coccyx cushion, water flosser), **variantes de escritura** (nanohidroxiapatita, hidroxiapatita, hydroxyap…),
singular/plural y el orden de las palabras. Mire la foto del producto (`fotos/<cluster_id>.jpg`, con la herramienta
Read) cuando el título sea críptico.

Revise los resultados y quite a mano lo que no es el mismo concepto (`--not` o `--drop`). Cuando un concepto tenga más
de ≈ 60 identidades no hace falta revisar uno por uno: revise ≈ 30 al azar, estime la fracción correcta y dé el conteo
corregido en `n_identidades` (dígalo en las notas).

**No abra** documentos del repositorio (`docs/`, bitácora, investigación) ni consulte la base de datos: el conteo
tiene que ser ciego e independiente.

## Salida

Un archivo `conteo-part<N>.json` en su carpeta con una lista de objetos, uno por producto:

```json
{"cluster_id": 531573,
 "concepto": "pasta dental con hidroxiapatita",
 "consultas": ["pasta dental hidroxiapatita", "crema dental nano hydroxyapatite", "hidroxiapatita"],
 "regex_final": ["h[iy]dro?x[iy]?a?p[ae]t", "aptatite"],
 "not_regex": null,
 "drop_ids": [],
 "n_listados": 18,
 "n_identidades": 13,
 "rango": [12, 14],
 "confianza": "alta",
 "notas": "Incluye la marca Ceelike y otras; sin pastas genéricas."}
```

- `consultas`: 2–4 búsquedas tal como las escribiría un dropshipper en Dropi.
- `regex_final`, `not_regex`, `drop_ids`: lo que reproduce su conteo con `buscar.py` (su `n_identidades` debe ser la
  última línea de esa llamada, salvo la corrección por muestreo de los conceptos grandes, que se explica en notas).
- `rango`: mínimo y máximo razonables si hay casos dudosos. `confianza`: alta / media / baja.
- `notas`: por qué ese concepto, qué quitó y qué dudas quedaron (una o dos frases).
