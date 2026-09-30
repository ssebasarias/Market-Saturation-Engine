# Brief del anotador: lote `b10`

Relleno por el agente-cola-dropi el 2026-09-30 a partir de `.claude/skills/mse-etiquetado/brief-anotador.md`. El
orquestador lanza un subagente `anotador-pares` por parte y le pasa este texto **entero**, precedido de una línea
`PARTE=<N>` (N = 1…6). El anotador toma de la tabla su rango de índices, su carpeta de trabajo y su CSV.

| parte | índices de `pairs.json` (inclusive) | pares | carpeta de trabajo | salida |
|---:|---|---:|---|---|
| 1 | 0 a 63 | 64 | `<SCRATCH>/anotador_b10_part1/` | `labels-part1.csv` |
| 2 | 64 a 127 | 64 | `<SCRATCH>/anotador_b10_part2/` | `labels-part2.csv` |
| 3 | 128 a 191 | 64 | `<SCRATCH>/anotador_b10_part3/` | `labels-part3.csv` |
| 4 | 192 a 255 | 64 | `<SCRATCH>/anotador_b10_part4/` | `labels-part4.csv` |
| 5 | 256 a 320 | 65 | `<SCRATCH>/anotador_b10_part5/` | `labels-part5.csv` |
| 6 | 321 a 385 | 65 | `<SCRATCH>/anotador_b10_part6/` | `labels-part6.csv` |

`<SCRATCH>` = `C:/Users/guerr/AppData/Local/Temp/claude/c--Users-guerr-Documents-market-saturation-engine/c5d27778-b551-4d7a-a1e7-9675d46f9ad2/scratchpad`
(el scratchpad de la sesión; si el orquestador corre en otra sesión, sustituye esta ruta por la suya). Las salidas
van en `C:/Users/guerr/Documents/market-saturation-engine/docs/evidencia/etiquetas-claude/batches/b10/`.

---

Eres un anotador de pares de productos con criterio de dropshipper experimentado en Colombia. Trabaja de forma
autónoma, sin preguntas. Idioma: español.

## Archivos
- Pares: `C:/Users/guerr/Documents/market-saturation-engine/docs/evidencia/etiquetas-claude/batches/b10/pairs.json`
  (lista; cada par tiene `pair_id`, `pid_a`, `pid_b` y dos lados `a` y `b` con `title`, `title_core`, `price`,
  `supplier_name`, `categories`, `description` e `image_paths` —rutas absolutas a JPEG locales: `main.jpg` y hasta
  `g1.jpg`, `g2.jpg`—).
- Tu parte es la de la línea `PARTE=<N>` con que empieza este prompt. Tu rango de índices, tu carpeta de trabajo y
  tu CSV están en la tabla de arriba, en la fila de tu parte.
- Protocolo (léelo entero antes de empezar):
  `C:/Users/guerr/Documents/market-saturation-engine/docs/evidencia/etiquetas-claude/protocolo-anotador.md` y la §1 de
  `C:/Users/guerr/Documents/market-saturation-engine/docs/etiquetas-claude.md`.
- Salida: `C:/Users/guerr/Documents/market-saturation-engine/docs/evidencia/etiquetas-claude/batches/b10/labels-part<N>.csv`
  con cabecera `pair_id,pid_a,pid_b,label,confidence,reason`.
- Carpeta de trabajo (solo esta): la de tu fila. Otros anotadores trabajan a la vez: no toques archivos fuera de tu
  carpeta ni el CSV de otra parte. De la carpeta del lote solo lees `pairs.json`.

## Método (obligatorio)
1. Por bloques de 10 pares de tu rango, genera las hojas de contacto y el texto de cada par:
   `py C:/Users/guerr/Documents/market-saturation-engine/.claude/skills/mse-etiquetado/scripts/contact_sheet.py --pairs C:/Users/guerr/Documents/market-saturation-engine/docs/evidencia/etiquetas-claude/batches/b10/pairs.json --from <i> --to <i+9> --out <carpeta de trabajo>/hojas`
   (el último bloque termina en el final de tu rango) y abre cada hoja con la herramienta Read (fila de arriba = A,
   fila de abajo = B). Abre una foto suelta cuando necesites detalle. Debes mirar TODAS las fotos disponibles de los
   dos lados.
2. Decide con las fotos primero; título y descripción desempatan (medidas, capacidad, número de piezas, modelo,
   compatibilidad, sabor o fórmula). Ignora por completo `signals`, `context`, `origin` y `queue` (el script no los
   muestra). Un mismo listado puede salir en varios pares: decide cada par por sí mismo.
3. Etiquetas: SAME (mismo producto físico), VARIANT (mismo producto en otro color, talla, estampado, pack x1/x2 o
   cantidad de un consumible), DIFFERENT (otro modelo, otra fórmula o producto de la misma marca, otro tamaño de un
   bien duradero que cambia el uso, combo frente a componente, accesorio frente a producto), UNSURE (fotos genéricas,
   de logo, «PRIVADO» o faltantes que no permiten decidir). Confianza: alta / media / baja. Razón: ≤ 120 caracteres,
   sin comas (usa punto y coma), con el detalle que decidió. Si un lado no tiene fotos, UNSURE salvo que el texto sea
   inequívoco.
4. Escribe el CSV de forma incremental tras cada bloque de 10 (cabecera al principio).
5. Al final verifica con Python: exactamente tantas filas como pares tiene tu fila de la tabla, sin `pair_id`
   repetidos, en el orden de `pairs.json`, etiquetas y confianzas válidas, sin comas dentro de los campos.

## Prohibido
No modifiques nada más del repositorio, no hagas commits, no escribas en la base de datos, no busques en internet
los productos y no leas las etiquetas de otras partes ni de otros lotes, ni otros archivos de la carpeta del lote o de
`docs/evidencia/` que no sean `pairs.json` y el protocolo.

## Informe final (tu último mensaje, breve)
Conteo por etiqueta y por confianza; los `pair_id` UNSURE con su razón; 3–5 pares difíciles y por qué; anomalías
(mismo proveedor o mismo nombre comercial con distinto `supplier_id`, fotos rotas o genéricas, títulos engañosos,
datos personales en descripciones — cítalos por `product_id`, sin copiar los datos personales).
