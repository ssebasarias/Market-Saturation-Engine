# Tendencias y necesidades con Google Trends (`tr-v1`) — 2026-09-30

- **Actor:** agente-tendencias (rango H-640…H-644 / D-620…D-624).
- **Rama:** `feat/tendencias` (worktree `../mse-wt-tendencias`), desde `desarrollo@492b6e6`.
- **BD:** `mse_dev` (docker, puerto 5434). Única escritura: la tabla nueva `concept_trends` (migración
  `0034_concept_trends`, aplicada con `py manage.py migrate saturation_engine 0034`).
- **Datos crudos:** `docs/evidencia/tendencias/`.
- **Qué pidió el dueño (16:09):** saber si la gente en Colombia busca el producto o el problema que resuelve, y si
  ese interés sube, para priorizar a los candidatos. El sistema ya da la competencia en Dropi por clúster; faltaba la
  demanda.

<!-- RESUMEN -->

## 1. Acceso: qué funciona hoy sin pagar

Pocas peticiones por prueba; horas de `date` (Bogotá).

| Opción | Probado | Resultado | Costo / requisitos |
|---|---|---|---|
| `pytrends` 4.9.2 (no oficial; ya estaba instalado en `py`, no se instaló nada) | 16:1x, 3 peticiones: `TrendReq(hl="es-CO", tz=300)`, `build_payload(["cepillo alisador"], geo="CO", timeframe="today 12-m")`, `interest_over_time()` | **200**, 53 semanas, cookie `NID` sin credenciales | Gratis. Repositorio archivado desde el 17-04-2025 (última versión 2023): quien la mantenga somos nosotros |
| Mismos endpoints con `requests` (`explore`, `widgetdata/multiline`, `widgetdata/relatedsearches`, `autocomplete`) | 16:18, ≈ 6 peticiones (`probe_raw.py` en el scratchpad) | **200** en los tres; consultas relacionadas «top» y «rising» con `formattedValue` («+250%», «Aumento puntual» = *Breakout*) | Gratis. **Elegida** (§3) |
| API oficial de Google Trends (alfa) | No se puede probar: acceso por formulario | Anunciada el 24-07-2025; sigue en alfa con acceso por solicitud (la página de Google dice «now accepting applications for alpha testers» y prioriza a quien «knows what they want to do»). 5 años de datos (1,800 días), agregación diaria/semanal/mensual/anual, país y subregión y **datos con escala consistente** entre peticiones (no haría falta el ancla) | Gratis, pero **pendiente del dueño**: solicitar con su cuenta de Google |
| SerpApi (`engine=google_trends`) | No (exige clave) | `data_type` TIMESERIES (hasta 5 consultas por petición), RELATED_QUERIES y RELATED_TOPICS (una consulta), GEO_MAP | Plan gratis: 250 búsquedas/mes y 50/hora; 25 USD/mes 1,000; 75 USD/mes 5,000. Cada petición = 1 búsqueda (las de caché no cuentan). Exige registro y clave |
| DataForSEO Google Trends API | No (exige registro y depósito) | Hasta 5 palabras por tarea | 0.0027 USD/tarea en cola estándar (hasta 45 min) y 0.011 USD en vivo; depósito mínimo **no verificado** en la página |

Fuentes: [Google Trends API (alfa)](https://developers.google.com/search/apis/trends),
[anuncio de la alfa](https://developers.google.com/search/blog/2025/07/trends-api),
[SerpApi, precios](https://serpapi.com/pricing), [SerpApi, Google Trends](https://serpapi.com/google-trends-api),
[DataForSEO, Google Trends API](https://dataforseo.com/apis/google-trends-api),
[estado de pytrends en 2026](https://apiserpent.com/blog/pytrends-dead-google-trends-data-2026) (dice que
`pytrends` da 429 en la primera llamada; hoy no fue así).

**Elección:** cliente propio mínimo sobre los endpoints públicos de la web (los mismos de `pytrends`), en
`saturation_engine/services/trends/client.py`. Funciona ya, sin credenciales ni pago, y nos deja controlar el ritmo y
los reintentos; `pytrends` está archivado y fija la forma de pandas. **Alternativa documentada:** la API oficial
cuando el dueño consiga acceso (datos con escala consistente: se quitaría el ancla), o SerpApi si hace falta volumen
(el plan gratis de 250 búsquedas/mes alcanza para ≈ 80 conceptos al mes con 3 peticiones cada uno).

<!-- LIMITES -->

## 2. El término ancla

Trends normaliza **cada petición** a 0–100 (la semana más alta de la palabra más buscada vale 100): dos consultas
pedidas por separado no se comparan. Por eso cada consulta se pide también junto a un término fijo y se guarda
`interés = 100 × Σ consulta / Σ ancla` en los mismos 12 meses.

Sonda de las 16:24 (`docs/evidencia/tendencias/sonda-ancla.txt`, 5 peticiones), 12 meses, Colombia:

| término | media | máx. | semanas con dato |
|---|---:|---:|---:|
| termo | 62.3 | 100 | 52/52 |
| lonchera | 15.8 | 37 | 52/52 |
| **humidificador** | **8.1** | **11** | **52/52** |
| balaclava | 3.5 | 5 | 52/52 |
| carillas dentales | 1.5 | 3 | 43/52 |

En otra petición con «lonchera» = 100, «cabezote carga» tuvo 2 semanas con dato y «volcan burbujas», «sosten
espalda» y «king wax», ninguna.

**Ancla: «humidificador».** Serie plana (máx./media = 1.4) y del orden de los conceptos candidatos (≈ 2.3 ×
«balaclava», ≈ 5 × «carillas dentales»); «lonchera» se descartó por estacional (enero–febrero, máx./media = 2.4) y
el doble de grande. Con el ancla cerca de los conceptos, la consulta no redondea a 0 en la petición conjunta
(`anchor_resolution` = su máximo semanal en esa petición; < 5 = índice grueso).

## 3. Diseño de `tr-v1`

- **Módulo** `saturation_engine/services/trends/`: `client.py` (endpoints, ritmo, reintentos), `metrics.py`
  (funciones puras), `needs.py` (reglas), `queries.py` (qué consulta, candidatos), `service.py` (pedir, guardar,
  leer), `config.py` (`TRENDS_V1`).
- **Tabla** `concept_trends` (migración `0034_concept_trends`, después de la hoja `0033_merge_20260928_1713`): una
  fila por (consulta, país, versión) con las métricas, las series (12 meses, 5 años, consulta + ancla), las consultas
  relacionadas clasificadas, el contexto del candidato y las peticiones gastadas. No depende de ningún build.
- **Comando** `fetch_trends`: candidatos desde la API (`--api`, `--n`, `--categories`) o un JSON
  (`--candidates-file`), consultas sueltas (`--query`), caché de 7 días (`--max-age-days`), `--dry-run`.
- **Consulta por candidato:** la primera búsqueda de concepto (`concept_competition.queries[0]`, «cabezote carga»,
  «lluvia oro»); sin concepto, el título limpio. Trends sin comillas cuenta las búsquedas que contienen todas las
  palabras en cualquier orden, así que «lluvia oro» incluye «lluvia de oro».
- **Peticiones por consulta:** 12 meses sola (`explore` + serie + relacionadas), 12 meses con el ancla (`explore` +
  serie), 5 años sola (`explore` + serie): **7** con datos y **2** sin datos (se corta tras la primera serie).
- **Métricas** (`metrics.py`; la semana parcial de hoy se descarta):
  - `anchor_index` («interés»): 100 × Σ consulta / Σ ancla, 12 meses; comparable entre consultas.
  - `level_12m`: media en su propia escala 0–100 (dice qué tan pareja es la serie, no cuánto se busca).
  - `slope_3m`: media de las últimas 13 semanas / media de las 52 − 1 («↑ 35 % en 3 meses»).
  - `recent_yoy`: últimas 13 semanas / las mismas 13 un año antes − 1 (la pendiente sin la temporada).
  - `yoy`: últimas 52 semanas / las 52 anteriores − 1.
  - `peak_months_12m`: mes con la media más alta en 12 meses.
  - `season`: perfil mensual de 5 años (media de mes/año sobre los años naturales completos 2022–2025), meses pico
    (≥ 1.25 × el promedio), fuerza y consistencia (años con el pico a ±1 mes); `seasonal` si la fuerza ≥ 1.6 y la
    consistencia ≥ 50 %.
  - `sparse`: menos del 50 % de las semanas con dato (la pendiente no es fiable). `sin_datos`: todas en 0.
- **Ritmo:** pausa aleatoria entre peticiones (4–7 s en la primera corrida, 10–16 s después, H-641), esperas de 1, 3
  y 7 min ante un 429 con cookie nueva, pausa de 15 min tras 3 conceptos seguidos fallidos (dos como máximo, luego la
  corrida se detiene). Cada consulta se guarda al terminar; un fallo queda `fallido` con el error y se sigue.

<!-- CORRIDAS -->

## 8. Sentimiento: qué cubre Trends y qué no

Trends mide **búsquedas**, no opiniones: no hay texto de quien compra, ni polaridad (le gustó / no le gustó).

| Pregunta del «análisis de sentimientos» | ¿Con Trends? | Cómo, o con qué fuente |
|---|---|---|
| ¿Hay interés por el producto en Colombia, y cuánto frente a otros? | **Sí** | `anchor_index` frente a «humidificador» |
| ¿Sube o baja? ¿Es moda pasajera? | **Sí** | `slope_3m`, `recent_yoy`, `yoy`; una subida sin historia (serie escasa) no se distingue de ruido |
| ¿Cuándo se vende (temporada)? | **Sí** | `season` de 5 años (meses pico, fuerza, consistencia) |
| ¿Qué problema o necesidad hay detrás? | **En parte** | consultas relacionadas en ascenso y principales clasificadas como `necesidad` (problema, uso, pregunta); solo existen para consultas con volumen |
| ¿Le importa el precio? ¿Dónde lo compra hoy? | **En parte** | clases `precio` y `compra` (tiendas, «mercado libre», ciudades) |
| ¿Desconfía? («estafa», «funciona», «opiniones», «efectos secundarios») | **Solo como señal de duda** | aparece como `necesidad/pregunta`; no dice si la respuesta es buena o mala |
| ¿Qué opinan quienes lo compraron (calidad, talla, entrega, «no funciona»)? | **No** | texto: reseñas y preguntas de Mercado Libre, comentarios de anuncios y publicaciones (Meta), YouTube |
| ¿Qué promesa usan los anuncios que ya venden y cuánto llevan activos? | **No** | Biblioteca de anuncios de Meta (texto del anuncio, fecha de inicio, variantes) |
| ¿Hay quejas de entrega o de contraentrega? | **No** | comentarios de anuncios; reseñas |

Para el plan del orquestador con la Biblioteca de anuncios (agente-investigacion-anuncios, H-645…):

1. La Biblioteca da el **texto del anuncio** y cuánto lleva activo (una señal de que vende), no los comentarios: los
   comentarios viven en la publicación de Facebook o Instagram. Hasta donde sé, la API de la Biblioteca solo devuelve
   todos los anuncios comerciales en la UE; fuera de ella, los de temas sociales, elecciones o política. **No
   verificado hoy**: lo debe confirmar ese agente.
2. El sentimiento propiamente dicho (polaridad y aspectos: calidad, funciona, talla, entrega, precio) necesita
   texto de clientes: reseñas y preguntas de Mercado Libre del mismo concepto, comentarios de anuncios o videos.
   Un clasificador local (`qwen3:8b`, cuando la GPU esté libre) puede etiquetarlo por aspecto.
3. Trends sirve para **escoger** a quién buscarle texto (concepto con interés y necesidades en ascenso) y para dar
   las palabras de la necesidad («para el dolor», «cómo quitar») que luego se buscan en anuncios y reseñas.

## 9. Exposición: bloque `trends` y línea de la tarjeta (sin cambiar el orden)

- **API** (`views/v2/builders.py:winner_trends_map`): cada tarjeta de `/api/v2/winners/` y el `winner_detail` de
  `/api/v2/clusters/<id>/` llevan `trends` (`TrendsSerializer`): consulta y papel (`concepto` / `titulo`), estado
  (`ok` / `sin_datos` / `fallido`), `interest` (índice frente al ancla), `interest_resolution`, `level_own`,
  `slope_3m`, `recent_yoy`, `yoy`, `sparse`, `peak_months_12m`, `season_peak_months`, `seasonal`,
  `season_strength`, hasta 8 consultas en ascenso con su clase, el resumen de necesidades y `fetched_at`. `null`
  si ninguna consulta del ganador está medida.
- La tarjeta busca **la consulta principal del concepto y el título limpio** (`queries.trend_queries`), nunca el
  sustantivo suelto (H-642). Una sola consulta SQL por página (`trends_by_query`); si la tabla no existe o está
  vacía, `trends` es `null` (`OptionalTables.has_rows`).
- **Orden:** no cambia (`test_card_and_detail_carry_the_trends_block_without_changing_the_order`).
- **UI** (`SaturationExplorer.jsx:TrendsLine`, debajo de la línea del concepto; también en el cajón del clúster con
  las consultas en ascenso): «Google Trends (CO, 12 m): interés 12 · ↑ 26 % en 3 meses · pico en febrero». La
  pendiente va en verde si sube ≥ 15 % y en rosa si baja ≥ 15 %. Con serie escasa dice «búsquedas escasas (muchas
  semanas en cero)» en vez de la pendiente; sin datos, «Google Trends (CO): sin búsquedas · «consulta»». El título
  emergente explica el ancla, el trimestre frente al año anterior, el año frente al anterior, la temporada y las
  consultas en ascenso con su clase.
- Captura (API del worktree en :8024 con `DEMO_OPEN_API=1` solo en ese proceso, Vite en :5194, búsqueda «lluvia de
  oro», 16:54): `docs/evidencia/tendencias/captura-tarjeta-lluvia-oro.png`.

<!-- TESTS -->

