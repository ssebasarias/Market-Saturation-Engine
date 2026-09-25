# Concepto v2 — qué es un producto y para qué sirve

> Rama `feat/concept-v2` · fase 1 del [plan maestro v2](bitacora/plan-v2.md) · reemplaza al clasificador v1 (H-013, H-020).
> Evidencia medida: [`evidencia/2026-09-24-concept-v2.md`](evidencia/2026-09-24-concept-v2.md).

## 1. Para qué existe esta etapa

Contar competidores exige comparar productos que **sirven para lo mismo**. Un peluche térmico para cólicos (salud) no compite con un oso teddy de juguete (juguetes) ni con un peluche para perro (mascotas). En cambio, el oso, el conejo y la jirafa de una misma línea de peluches sí son el mismo concepto ("peluche de juguete"), igual que una camiseta en varios colores y tallas.

El clasificador v1 nunca guardó un concepto: 0 de 3000 en el seed y 0 de 25.958 en `mse_dev`. Además usaba texto libre en inglés y copiaba etiquetas de un solo vecino visual. v2 extrae una **ficha de concepto** con un LLM local, la **canoniza** (une sinónimos dentro de cada dominio) y la **propaga** con cuidado a los productos que el LLM no vio.

## 2. Modelo de datos (migración `0007_product_concepts`)

### `product_concepts` (`ProductConcept`, una fila por producto)

| Campo | Qué guarda |
|---|---|
| `product` (PK, 1:1) | producto |
| `dominio_uso` | dominio de **uso**, de una lista cerrada de 25 (§3). `no_clasificado` solo aparece cuando la respuesta no se pudo validar |
| `tipo_objeto` | objeto físico genérico ("peluche", "cepillo secador") |
| `funcion_principal` | para qué se usa ("aliviar cólicos con calor") |
| `usuario_objetivo` | `ninos`, `bebes`, `adultos`, `mujeres`, `hombres`, `mascotas` o `general` |
| `concepto` | nombre canónico de la línea de producto, en minúsculas, **sin** color, talla, medida, personaje ni cantidad ("peluche de juguete", "cepillo secador") |
| `atributos_variante` | `{color, talla, personaje, cantidad, otro}`; `null` cuando no aplica |
| `marca_modelo` | marca o referencia si aparece ("W26 Pro Max") |
| `es_combo` | junta dos o más productos distintos (reloj + audífonos) |
| `es_producto_vendible` / `motivo_no_vendible` | `false` para cobros de envío, seguros, servicios… (dominio `no_producto`) |
| `source` | `LLM`, `PROPAGATED_TITLE` (mismo título normalizado que un representante) o `PROPAGATED_KNN` (vecinos de título concordantes) |
| `model`, `prompt_version`, `raw_json` | trazabilidad: modelo, versión del prompt, respuesta cruda y `_meta` (error, tokens, tiempos) |
| `concept_key` (FK → `concepts`) | concepto canónico; lo llena `canonicalize_concepts` |

### `concepts` (`Concept`)

`concept_key` (PK, `{dominio}|{slug}`), `dominio_uso`, `nombre_canonico` (la cadena más frecuente del grupo), `n_products`, `aliases` (las cadenas que se fusionaron), `embedding` (vector(1024) bge-m3, centroide ponderado) y las marcas de tiempo.

## 3. Vocabulario fijo (`services/concept_taxonomy.py`)

Son 25 dominios de uso:
`salud_bienestar`, `belleza_cuidado_personal`, `hogar_cocina`, `decoracion`, `iluminacion`, `limpieza_organizacion`, `herramientas_ferreteria`, `electronica_accesorios`, `audio_video`, `celulares_accesorios`, `computacion_oficina`, `juguetes_juegos`, `bebes_maternidad`, `mascotas`, `deportes_fitness`, `ropa_calzado`, `bolsos_accesorios_moda`, `joyeria_relojes`, `automotriz_motos`, `jardin_exterior`, `papeleria_arte`, `fiestas_eventos`, `bienestar_sexual`, `alimentos_suplementos` y `no_producto`.

- El LLM elige uno obligatoriamente, porque el JSON Schema lleva `enum`.
- `no_clasificado` es un valor que solo se usa al guardar; el LLM no puede elegirlo.
- Las respuestas libres se convierten con alias ("Salud y bienestar" → `salud_bienestar`). Si no hay una correspondencia inequívoca, la ficha queda `no_clasificado`: **nunca se adivina**.

Cada dominio lleva una descripción de qué entra en él y esa descripción va en el prompt. Por ejemplo, los proyectores de estrellas van en `iluminacion`, los relojes inteligentes en `electronica_accesorios` y las cosmetiqueras en `bolsos_accesorios_moda`.

## 4. Extractor (`services/concept_extractor.py`)

- **Ollama `/api/chat`** con `format` = JSON Schema. Parámetros: `think:false` (qwen3), `temperature:0`, `num_predict:250`, `num_ctx:6144`, `keep_alive:"30m"` y timeout de 180 s. La carga en frío de qwen3:8b tarda ~28 s.
- **Prompt en español** (versión vigente `concept-v2.4`):
  - Reglas explícitas: la función separa conceptos, las variantes no, los personajes y formas van a `variante.personaje`, se ignora el texto de garantía o envío, y "sin identificar" en lugar de inventar.
  - **10 ejemplos fijos** como turnos de chat: peluche térmico → salud; oso teddy, jirafa y peluche gigante de gato → el mismo "peluche de juguete"; peluche para perro → mascotas; mochila de peluche → bolsos; "COMBO W26 PRO MAX + AIRPODS" → combo; "ENVIO PRIORITARIO" → no_producto; código críptico → "sin identificar"; camiseta con color y talla.
  - La parte estática va primero y no cambia entre llamadas, así Ollama reutiliza la caché del prefijo.
- **Entrada:**
  - título;
  - precio;
  - categorías de `raw_data`;
  - resumen de variaciones (`Color: Negro, Azul; Talla: S, M`);
  - descripción sin HTML, recortada a 300 caracteres.
- **Salida con claves cortas** (`tipo`, `funcion`, `usuario`, `dominio`, `concepto`, `variante`, `combo`, `vendible`, `marca`, `motivo`):
  - las claves vacías se omiten;
  - el parser las traduce a los campos del modelo;
  - así la salida baja de ~130 a ~57 tokens por producto y el rendimiento se duplica (ver evidencia).
- **Validación:**
  - JSON, también dentro de bloques de código;
  - claves obligatorias;
  - conversión de `enum`;
  - coherencia: si no es vendible, el dominio es `no_producto` y viceversa.
- **Reintentos:**
  - una respuesta inválida se reintenta una vez con temperatura 0,3;
  - los errores de red se reintentan con espera creciente y resolviendo de nuevo la URL de Ollama.
- **Lotes:** `extract_batch` manda hasta 5 productos numerados y lee un arreglo `items`; un ítem roto se repite en modo individual. **No es el modo por defecto**: ver D-054.

## 5. Comandos

```bash
# ¿cuánto trabajo queda? (no llama al LLM)
py manage.py extract_concepts --plan --only-missing

# extracción (reanudable): un LLM por grupo de título normalizado, los más grandes primero
py manage.py extract_concepts --only-missing --max-minutes 480 --model qwen3:8b

# reintentar solo las fichas que fallaron validación
py manage.py extract_concepts --retry-failed

# otra corrida a CSV sin tocar la tabla (p. ej. para comparar modelos)
py manage.py extract_concepts --ids-file ids.txt --model gemma3:4b --csv-out gemma.csv

# canonizar (bge-m3 + aglomerativo por dominio, coseno >= 0.90) y enlazar concept_key
py manage.py canonicalize_concepts

# propagar a productos sin ficha por vecinos de título concordantes
py manage.py propagate_concepts --min-sim 0.92 --min-agreement 0.67
py manage.py propagate_concepts --replace-knn       # vuelve a votar las fichas kNN existentes
py manage.py propagate_concepts --evaluate          # precisión leave-one-out, no escribe

# acuerdo entre modelos + hoja de revisión para el dueño
py manage.py compare_concepts --b gemma.csv --label-a qwen3 --label-b gemma3 --out review.csv
```

### Garantías de `extract_concepts`

- **Grupos por título.** `dedup_key(title)` aplica NFKC, minúsculas, quita tildes y puntuación y colapsa espacios.
  - Hay una llamada al LLM por grupo. El representante es el miembro con la descripción más larga.
  - El resultado se copia a los demás miembros con `PROPAGATED_TITLE`.
  - Es una clave local y deliberadamente conservadora. El orquestador la reemplazará por el normalizador compartido de `feat/data-hygiene`.
- **Reanudable:**
  - `--only-missing` salta lo hecho.
  - Un grupo con un hermano ya etiquetado se completa **sin** LLM.
  - `--max-minutes` corta limpio entre lotes.
  - `--limit` limita los grupos que van al LLM.
- **Fallos:**
  - Una respuesta inválida se guarda como `no_clasificado` con el motivo en `raw_json._meta.error`. No bloquea la cola, que era el problema del v1 (H-013), y `--retry-failed` la reprocesa.
  - Los errores de transporte (timeout, Ollama caído, GPU ocupada por otro modelo) **no se guardan**. Tras 3 seguidos la corrida aborta y los grupos quedan pendientes.
  - Si el modelo no carga en el precalentamiento, el comando termina con un mensaje claro.
- **Métricas:** cada 10 lotes y al final, más una línea `METRICS {json}` con:
  - productos/h de reloj;
  - productos/h de cómputo GPU, que no cuenta la espera tras otros clientes;
  - tasa de JSON fallido al primer intento;
  - fallos finales;
  - tokens por producto;
  - "sin identificar" y "no_producto".

## 6. Canonización y propagación

- **Canonización:**
  - Embebe cada par (`dominio_uso`, `concepto`) con bge-m3. Usa lotes de 64 y caché en `datasets/cache/concept_bge_m3.npy`.
  - Agrupa con aglomerativo de enlace promedio y coseno ≥ 0,90 **dentro de cada dominio**. Así "peluche térmico" (salud) nunca se fusiona con "peluche de juguete" (juguetes).
  - La clave es `dominio|slug` de la cadena más frecuente del grupo, **salvo** que el grupo herede la clave de un
    concepto existente de su dominio cuyos alias cubran ≥ 50 % de sus fichas: entonces conserva esa clave (y su
    nombre, si sigue siendo una de sus cadenas) aunque cambie la cadena más frecuente (H-196, D-173).
    `--fresh-keys` vuelve al comportamiento anterior; la salida cuenta `claves_conservadas`.
  - Es idempotente y no depende del orden de las filas. Los conceptos que se quedan sin productos pasan a
    `n_products=0`, o se borran con `--prune`.
  - "sin identificar" y `no_clasificado` nunca se canonizan: son candidatos para una pasada con VLM.
- **Propagación:**
  - Solo desde semillas `LLM` o `PROPAGATED_TITLE` que ya tengan `concept_key`. Nunca desde otras propagaciones kNN, para no encadenar errores.
  - El título se embebe en NFKC y minúsculas, porque bge-m3 distingue mayúsculas: "ENVIO PRIORITARIO" frente a "envio prioritario" da 0,871 (H-057).
  - Por cada producto sin ficha se toman los 10 vecinos de título más cercanos (bge-m3, caché en `datasets/cache/title_bge_m3.npy`).
  - Se asigna solo si se cumplen tres condiciones:
    - el mejor vecino tiene coseno ≥ 0,92;
    - la mayoría (entre vecinos con coseno ≥ 0,80) llega a ≥ 0,67;
    - el vecino más parecido está en esa mayoría: un solo vecino parecido pero con otra función veta la asignación.
  - Lo demás queda sin asignar para el LLM.

## 7. Límites conocidos

- El título de Dropi viene truncado a 40 caracteres en ~15 % de los avisos, así que la descripción importa. Algunas descripciones son solo texto de garantía; el prompt pide ignorarlo.
- La agrupación por título idéntico ahorra poco en este catálogo: 25.958 productos → **24.924 grupos** (H-051). El costo real depende de la velocidad del modelo y de la propagación kNN.
- `dominio_uso` es plano. El mapeo a la Google Product Taxonomy (research 03 §1) queda para después y se haría **por concepto** (cientos), no por aviso.
- Varios ejemplos fijos son casi iguales a productos de la muestra de validación ("ENVIO PRIORITARIO", "COMBO W26…"). En esos casos el acierto no prueba generalización; la evidencia lo marca.

## 8. Corrida masiva recomendada (D-055, H-058)

Requisito: la GPU queda para un solo modelo durante la corrida. Si otro agente usa Ollama a la vez, el tiempo de reloj se multiplica ×4 a ×8 y los cambios de modelo pueden bloquearse (H-054).

```bash
# ventana 1 y siguientes, con el mismo comando: reanuda solo
py manage.py extract_concepts --only-missing --model qwen3:8b --order groups     --max-minutes 480 --unload-others --progress-every 50
# al terminar todos los grupos (~15 h de GPU dedicada para 24.9k grupos):
py manage.py extract_concepts --retry-failed --model qwen3:8b
py manage.py canonicalize_concepts                  # recalibrar --threshold (~0.87) con compare/evaluate
py manage.py propagate_concepts --evaluate          # precisión de kNN a escala
```

- Una sola noche con cobertura total: `--model gemma3:4b` (~7,8 h). Calidad menor: une peor las variantes y marca algunos `no_producto` falsos (H-055).
- Para dar prioridad a los candidatos a ganador, pasar `--ids-file` con sus `product_id` antes de la corrida general.
- **No** reinicie `product_concepts` con un `DELETE` sin filtro: la tabla ya guarda miles de fichas LLM de horas de GPU (4,066 filas a las 04:40 del 2026-09-25). Para repetir una muestra, borre solo sus ids (`DELETE FROM product_concepts WHERE product_id IN (...)`) o use `--csv-out`, que no toca la tabla. `--only-missing` reutiliza las fichas LLM y reemplaza las kNN (H-199).
