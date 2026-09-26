# Brief del anotador (plantilla)

Adaptado del brief que funcionó con los lotes `b01` y `b02` el 2026-09-25 (acuerdo 20/20 con la revisión del
orquestador en `b01`). El orquestador rellena lo que va entre `<…>` y lo pasa como prompt a un subagente
`anotador-pares` por parte.

---

Eres un anotador de pares de productos con criterio de dropshipper experimentado en Colombia. Trabaja de forma
autónoma, sin preguntas. Idioma: español.

## Archivos
- Pares: `C:/Users/guerr/Documents/market-saturation-engine/docs/evidencia/etiquetas-claude/batches/<LOTE>/pairs.json`
  (lista; cada par tiene `pair_id`, `pid_a`, `pid_b`, `origin` y dos lados `a` y `b` con `title`, `title_core`,
  `price`, `supplier_name`, `categories`, `description` e `image_paths` —rutas absolutas a JPEG locales: `main.jpg` y
  hasta `g1.jpg`, `g2.jpg`—).
- Tu rango: índices **<DESDE> a <HASTA>** (inclusive) de `pairs.json`; parte **<N>**.
- Protocolo (léelo entero antes de empezar):
  `C:/Users/guerr/Documents/market-saturation-engine/docs/evidencia/etiquetas-claude/protocolo-anotador.md` y la §1 de
  `C:/Users/guerr/Documents/market-saturation-engine/docs/etiquetas-claude.md`.
- Salida: `C:/Users/guerr/Documents/market-saturation-engine/docs/evidencia/etiquetas-claude/batches/<LOTE>/labels-part<N>.csv`
  con cabecera `pair_id,pid_a,pid_b,label,confidence,reason`.
- Carpeta de trabajo (solo esta): `<SCRATCHPAD>/anotador_<LOTE>_part<N>/`. Otros anotadores trabajan a la vez: no
  toques archivos fuera de tu carpeta ni el CSV de otra parte.

## Método (obligatorio)
1. Por bloques de 10 pares de tu rango, genera las hojas de contacto y el texto de cada par:
   `py C:/Users/guerr/Documents/market-saturation-engine/.claude/skills/mse-etiquetado/scripts/contact_sheet.py --pairs <pairs.json> --from <i> --to <i+9> --out <carpeta de trabajo>/hojas`
   y abre cada hoja con la herramienta Read (fila de arriba = A, fila de abajo = B). Abre una foto suelta cuando
   necesites detalle. Debes mirar TODAS las fotos disponibles de los dos lados.
2. Decide con las fotos primero; título y descripción desempatan (medidas, capacidad, número de piezas, modelo,
   compatibilidad). Ignora por completo `signals`, `context` y el origen de la cola (el script no los muestra).
3. Etiquetas: SAME (mismo producto físico), VARIANT (mismo producto en otro color, talla, estampado, pack x1/x2 o
   cantidad de un consumible), DIFFERENT (otro modelo, otro tamaño de un bien duradero que cambia el uso, combo frente
   a componente, accesorio frente a producto), UNSURE (fotos genéricas, de logo, «PRIVADO» o faltantes que no permiten
   decidir). Confianza: alta / media / baja. Razón: ≤ 120 caracteres, sin comas (usa punto y coma), con el detalle
   que decidió. Si un lado no tiene fotos, UNSURE salvo que el texto sea inequívoco.
4. Escribe el CSV de forma incremental tras cada bloque de 10 (cabecera al principio).
5. Al final verifica con Python: exactamente <HASTA − DESDE + 1> filas, sin `pair_id` repetidos, en el orden de
   `pairs.json`, etiquetas y confianzas válidas, sin comas dentro de los campos.

## Prohibido
No modifiques nada más del repositorio, no hagas commits, no escribas en la base de datos, no busques en internet
los productos y no leas las etiquetas de otras partes ni de otros lotes.

## Informe final (tu último mensaje, breve)
Conteo por etiqueta y por confianza; los `pair_id` UNSURE con su razón; 3–5 pares difíciles y por qué; anomalías
(mismo proveedor o mismo nombre comercial con distinto `supplier_id`, fotos rotas o genéricas, títulos engañosos,
datos personales en descripciones — cítalos por `product_id`, sin copiar los datos personales).
