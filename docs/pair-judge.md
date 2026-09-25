# Juez de pares LLM/VLM (`saturation_engine/services/pair_judge.py`)

> Fase 0d del plan v2 (`docs/bitacora/plan-v2.md`). Rama `feat/pair-judge`, agente `agente-juez`.
> Evidencia del benchmark: [`docs/evidencia/2026-09-24-judge-benchmark.md`](evidencia/2026-09-24-judge-benchmark.md)
> (datos crudos en `docs/evidencia/judge-benchmark/`).

## 1. Para qué sirve

En la cascada "recuperar → emparejar → escalar" (DoorDash 2026, research 01 §4), la mayoría de los pares se
resuelven con señales baratas (coseno visual, texto, hash, reglas). El **juez** se usa solo en la **zona gris**
y en la **verificación de candidatos a ganador**: recibe dos publicaciones de Dropi (o una publicación objetivo
y hasta 8 candidatas) y decide si venden el **mismo producto físico**.

Qué cuenta como "mismo producto" (lo mismo que busca el negocio: contar proveedores distintos por producto):

| Relación | Significado | `same_product` |
|---|---|---|
| `SAME` | El mismo artículo (tipo, modelo, forma, función y capacidad); cambian título, fotos, precio o proveedor. | sí |
| `VARIANT` | Misma línea; solo cambia color, talla, estampado, personaje/animal, sabor/aroma o nº de unidades del mismo artículo. | sí |
| `DIFFERENT_MODEL` | Mismo tipo, otro modelo: otra referencia ("T500" vs "T800"), otra capacidad o clase de tamaño, otro mecanismo, o combo frente a artículo suelto. | no |
| `DIFFERENT` | Otro tipo de objeto, otra función u otro usuario objetivo. | no |
| `UNSURE` | La información no alcanza. | no (confianza ≤ 0.5) |

## 2. Uso

```python
from saturation_engine.services.pair_judge import judge_pair, judge_listwise, ListingView

v = judge_pair(1486377, 1486454)                               # product_id, modo texto, modelo por defecto
v = judge_pair(prod_a, prod_b, mode="vision", model="qwen2.5vl:7b")  # Product o ListingView
v.same_product, v.relation, v.confidence, v.reasoning          # veredicto
v.attributes_a, v.attributes_b, v.comparison, v.conflicts      # evidencia estructurada

vs = judge_listwise(target_pid, candidate_pids, model="qwen3:8b")   # un Verdict por candidata, mismo orden
```

`a`/`b` pueden ser `ListingView`, `Product` o `product_id`. El resultado es un `Verdict`:

| Campo | Descripción |
|---|---|
| `same_product` | `relation ∈ {SAME, VARIANT}` (derivado, nunca lo decide el modelo por separado) |
| `relation` | relación final (tras la regla de coherencia) |
| `relation_raw` | decisión del modelo antes de la regla |
| `guard` | motivo si la regla cambió la relación (p. ej. `comparación: mismo_modelo`) |
| `confidence` | confianza verbalizada 0–1 (**no calibrada**); `UNSURE` ≤ 0.5; con regla aplicada ≤ 0.6 |
| `reasoning`, `matches`, `conflicts` | explicación corta, coincidencias y conflictos |
| `attributes_a`, `attributes_b` | tipo, marca_modelo, función, usuario, capacidad, material, cantidad, variantes, es_combo |
| `comparison` | lista de comprobación: mismo_tipo, misma_funcion, mismo_modelo, misma_capacidad, combo_vs_suelto, solo_variantes |
| `model`, `mode`, `prompt_version` | trazabilidad |
| `latency_s`, `compute_s`, `load_s` | reloj de pared, cómputo según Ollama (sin cola ni carga) y carga del modelo |
| `json_ok`, `error`, `cached` | calidad de la respuesta y si vino de la caché |

El orden de los argumentos no importa: el prompt siempre muestra primero el `product_id` menor (caché y
resultado estables) y el `Verdict` se devuelve orientado como lo pidió el llamador.

## 3. Diseño del prompt (versión `pj-v1`; lista `pjl-v1`)

Basado en research 01 §2.2 (reglas explícitas suben 3–17 F1 a modelos abiertos; "explicar y luego decidir";
atributos antes de la decisión), research 02 §5 (variante vs producto distinto) y la auditoría §3.4 (el árbitro
viejo era solo texto, con prompt contradictorio y decisión antes que justificación).

1. **Sistema en español** con las 5 relaciones y 6 reglas sin contradicciones:
   combo/kit con otro artículo ≠ artículo suelto; título genérico no basta; dato ausente = desconocido;
   ratio de precio > 3 es sospechoso (pero el precio solo no decide); peso/medidas poco fiables;
   ignorar marketing.
2. **Publicaciones limpias** (`ListingView`): título, descripción sin HTML ni emojis (≤ 400 caracteres),
   categorías, precio proveedor y sugerido, resumen de variaciones (`Color: Rojo, Azul | Talla: S, M`), peso y
   medidas **solo si no son placeholders** (peso 1.00; cubos 0/1/10), foto principal (URL del CDN).
   El **ratio de precios se calcula en código** y se entrega como dato (los modelos pequeños calculan mal).
3. **Orden forzado por el esquema JSON** (Ollama `format` = JSON Schema; se respeta el orden de propiedades):
   `atributos_a` → `atributos_b` → `comparacion` (enums si/no/desconocido) → `coincidencias` → `conflictos` →
   `razonamiento` → `relacion` (enum) → `confianza`. `maxLength`/`maxItems` los impone la gramática: acotan
   la salida y la latencia.
4. **Modo visión**: mismas instrucciones + las dos fotos principales (≤ 512 px, JPEG) y un párrafo: misma foto en
   dos proveedores ⇒ evidencia fuerte; fotos distintas no implican productos distintos; ignorar fondos y
   marcas de agua.
5. **Modo lista** (`judge_listwise`): objetivo T + hasta 8 candidatas numeradas; por candidata, atributos clave,
   comparación compacta, coincidencias/diferencias, relación y confianza. Más de 8 ⇒ varios prompts. La
   latencia de cada `Verdict` es la del prompt dividida entre sus candidatas. Hay sesgo de posición
   (ComEM): pasar las candidatas ordenadas por similitud.

## 4. Regla de coherencia (`consistency_guard`)

Si el modelo responde `SAME`/`VARIANT` pero **su propia comparación** dice otro tipo u otra función ⇒ `DIFFERENT`;
otro modelo, otra capacidad o combo frente a suelto ⇒ `DIFFERENT_MODEL` (confianza ≤ 0.6). Nunca convierte un
"distinto" en "igual" y "desconocido" no dispara nada. Se conserva `relation_raw`. Se desactiva con
`JUDGE_CONSISTENCY_GUARD=0`. Su efecto medido (a favor y en contra) está en el reporte del benchmark §6–§7.

## 4b. Versión `pj-v2` (D-083, D-088)

Se elige con `judge_pair(..., prompt_version="pj-v2")` o con `JUDGE_PROMPT_VERSION=pj-v2`. `pj-v1` sigue disponible
y sus textos no cambiaron (su caché sigue válida). Cambios frente a `pj-v1`:

1. **La duda va a UNSURE.** Un título genérico no basta ni para SAME/VARIANT ni para DIFFERENT_*.
2. **Conflicto concreto obligatorio.** El esquema tiene un campo `conflicto` (antes de `relacion`). Un
   DIFFERENT_MODEL o DIFFERENT sin conflicto concreto (vacío, «ninguno», «N/A»…) se convierte en `UNSURE` (confianza
   ≤ 0.5; `relation_raw` conserva la decisión del modelo y `guard` lo explica). El conflicto queda en `Verdict.conflict`.
3. **Señales calculadas en el prompt** (`pair_signals`): coseno visual SigLIP de los centroides
   (`product_embeddings`), distancia pHash mínima entre las fotos de ambos (`image_hashes`, Hamming en SQL) y
   Jaccard de palabras del título. Se pueden pasar con `signals={...}`; si falta una, el prompt dice «desconocida».
   Van en `Verdict.signals` y en `pair_judgments.evidence.senales`.
4. **Regla de coherencia ligera**: solo otro tipo u otra función contradicen un SAME/VARIANT.
5. Sin `solo_variantes` en la comparación.

**Resultado medido (qwen3:8b texto, 65 pares; evidencia §14 y §8b):**

| | `pj-v1` | `pj-v2` | objetivo |
|---|---|---|---|
| Título idéntico entre proveedores → «mismo» | 60 % | 70 % | ≥ 90 % ✗ |
| Negativos duros del mismo proveedor → «mismo» | 5 % | 10 % | ≤ 10 % ✓ |
| Banda visual ≥ 0.95 → «mismo» | 20 % | 40 % | — |
| Cómputo medio por par | 11.77 s | 12.57 s | — |

`pj-v2` **no** cumple ambos objetivos, así que **`pj-v1` sigue siendo el valor por defecto** (D-089). `pj-v2` duplica el
recall en la banda ≥ 0.95 y es la opción explícita para verificar ganadores. Su falla principal: qwen3:8b nombra
«conflictos» que no lo son («X vs desconocido», «medidas y peso»).

## 5. Caché (`pair_judgments`, migración `0005_pair_judgments`)

- Clave única `(pid_a, pid_b, mode, model, prompt_version)` con `pid_a < pid_b` (restricción CHECK).
- `judge_pair` y `judge_listwise` leen la caché antes de llamar al modelo (`use_cache=False` para saltarla).
- `input_hash` = SHA-1 del prompt (y URLs de imagen en visión): si la publicación cambió, el veredicto se
  considera obsoleto y se recalcula (se actualiza la fila).
- **Nunca se cachean fallos**: JSON inválido, relación ausente, imagen no descargable. (El árbitro viejo
  cacheaba para siempre una resolución fallida de Ollama.)
- `evidence` guarda coincidencias, conflictos, comparación, relación cruda y regla aplicada.

## 6. Fallos: qué pasa en cada caso

| Situación | Resultado |
|---|---|
| Modelo no instalado (HTTP 404) | `OllamaModelNotFound` (excepción: falla fuerte, con el `ollama pull` sugerido) |
| Ollama caído / timeouts agotados | `OllamaUnavailable` tras reintentos (la resolución fallida **no** se cachea) |
| Petición inválida (4xx) | `OllamaRequestError` |
| Texto extra alrededor del JSON | se extrae el primer objeto JSON balanceado |
| JSON ilegible, `relacion` ausente o fuera del enum | `UNSURE`, `json_ok=False`, `error` explicado, no se cachea |
| Imagen no descargable (modo visión) | `UNSURE`, `error="imagen_no_disponible: …"`, sin llamar al modelo, no se cachea |

Un error de infraestructura **nunca** se convierte en "no match" (causa raíz nº 1 de la auditoría).

## 7. Cliente Ollama (`saturation_engine/services/ollama_llm.py`)

- `generate_json(model, prompt, images, schema, temperature=0, num_predict=400, timeout=120, think=False)` → dict
  (o `OllamaInvalidJSON` con el texto crudo); `chat_json(...)` → `LLMResult` con `data`, `raw`, tokens,
  `load_s`, `prompt_eval_s`, `eval_s`, `compute_s`.
- `/api/chat` con `format` = esquema, `keep_alive`, `think` (obligatorio `false` en `qwen3:8b`), `seed=0`,
  `num_ctx` opcional. Reintentos con backoff en conexión, timeout, 408/429/5xx.
- `list_models()`, `model_available()`, `ensure_model()` sobre `/api/tags`.
- URL base: `OLLAMA_BASE_URLS` (lista) o `OLLAMA_BASE_URL` + `localhost`/`127.0.0.1`/`host.docker.internal`/`ollama`.

## 8. Configuración

| Variable | Defecto | Uso |
|---|---|---|
| `JUDGE_TEXT_MODEL` | `qwen3:8b` | modelo de texto por defecto (pares y lista) |
| `JUDGE_VISION_MODEL` | `qwen2.5vl:7b` | modelo de visión por defecto |
| `JUDGE_NUM_CTX` | `6144` | contexto; igual al del extractor de conceptos para no forzar recargas al compartir modelo |
| `JUDGE_PROMPT_VERSION` | `pj-v1` | versión de prompt por defecto (`pj-v1` o `pj-v2`; ver §4b) |
| `JUDGE_CONSISTENCY_GUARD` | `1` | regla de coherencia activa (completa en `pj-v1`, ligera en `pj-v2`) |
| `JUDGE_IMAGE_CACHE_DIR` | (vacío) | caché en disco de imágenes reescaladas |
| `IMAGE_CDN_BASE` | `https://d39ru7awumhhs2.cloudfront.net/` | prefijo de URLs de imagen relativas |
| `OLLAMA_BASE_URL(S)`, `OLLAMA_KEEP_ALIVE` | `localhost:11434`, `10m` | servidor Ollama |

## 9. Benchmark y recomendación

Ver [`docs/evidencia/2026-09-24-judge-benchmark.md`](evidencia/2026-09-24-judge-benchmark.md). Muestra: 160 pares
reales (4 bandas de coseno visual × 25 + 3 grupos de etiquetas libres × 20). gemma3:4b y qwen3:8b en texto sobre
los 160; qwen2.5vl:7b en visión sobre 40 (10 por banda), porque el orquestador pidió liberar la GPU. El reporte trae
kappa entre modelos, acuerdo con etiquetas libres, costo por 1.000 pares y 15 desacuerdos para revisión humana.

Resultados clave (`pj-v1`):

| | gemma3:4b texto | qwen3:8b texto | qwen2.5vl:7b visión (n = 39) |
|---|---|---|---|
| JSON inválido | 0 % | 0 % | 0 % |
| Cómputo por par (media / p90) | 9.13 / 11.29 s | 13.35 / 18.35 s | 16.72 / 17.66 s |
| GPU·h y kWh por 1.000 pares | 2.54 · 0.141 | 3.71 · 0.220 | 4.64 · 0.268 |
| «Mismo» en bandas 0.80–0.95 (con regla / crudo) | 1.3 % / 69.3 % | 1.3 % / 1.3 % | 0 % / 26.7 % |
| «Mismo» en banda ≥ 0.95 | 24 % / 88 % | 20 % / 20 % | 11 % / 22 % |
| Título idéntico entre proveedores → «mismo» | 65 % / 95 % | 60 % / 70 % | no medido |
| Negativos duros del mismo proveedor → «distinto» | 95 % / 35 % | 95 % / 90 % | no medido |
| UNSURE emitidos | 0 | 0 | 0 |

Lectura:
- gemma3:4b no sirve como juez: es liberal en crudo y su lista de comprobación colapsa.
- qwen3:8b es el juez de texto más coherente, pero **todas** las configuraciones se inclinan a «distinto» y
  convierten la duda en DIFFERENT_MODEL: qwen3 lo hizo 40 veces con un razonamiento que admite falta de información.
- Recomendación (propuesta D-084):
  - qwen3:8b texto en la zona gris 0.85–0.95;
  - en ≥ 0.95, aceptar primero por evidencia determinista; un «distinto» sin conflicto concreto no rechaza;
  - en 0.80–0.85, rechazo sin juez salvo señales de texto fuertes;
  - candidatos a ganador: consenso qwen3 texto + qwen2.5vl visión con revisión humana de desacuerdos;
  - siguiente versión de prompt: `pj-v2` (D-083).

## 10. Limitaciones conocidas

- **Sin gold set humano**: el benchmark mide acuerdo y coherencia, no exactitud. Las etiquetas libres son
  ruidosas (título idéntico ≠ siempre mismo producto; "mismo proveedor, título casi idéntico" incluye modelos
  distintos como "Curren 8482" vs "8490").
- La confianza es verbalizada y no está calibrada; calibrarla con el gold set (research 01 §6).
- Solo se envía la foto principal; galerías y collages quedan fuera.
- Modelos de 4–8B: research 01 §2.2 reporta ~53 F1 por pares sin ejemplos en WDC Products; por eso el juez va solo
  en la zona gris y se recomienda consenso de dos modelos para etiquetar.

## 11. Pruebas

`py -m pytest -q` — `tests/test_ollama_llm.py` (cliente con `requests` simulado) y `tests/test_pair_judge.py`
(juez con el LLM simulado: parseo tolerante, sinónimos, confianza, regla de coherencia, orientación, visión,
lista, caché en PostgreSQL de pruebas).
