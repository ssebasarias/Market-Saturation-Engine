# Evidencia · UI/API v2 sobre datos reales (build `cv2.1`) — 2026-09-25

**Agente:** agente-ui-evidencia · **Rama:** `docs/ui-evidence` (worktree `../mse-wt-uievid`, base `desarrollo@1187c12`)
**BD:** `mse_dev` (docker `market-saturation-engine-db-1`, puerto 5434), solo lectura · **Servidores:** `py manage.py runserver 0.0.0.0:8011`
y `npm run dev -- --port 5174` (Vite 5.4, proxy `/api` → 8011), `DEMO_OPEN_API=1`.

Este documento reemplaza la evidencia visual de la fase 5, que se tomó con el build `demo` (15 clústeres, 8 ganadores;
[`2026-09-25-ui-v2.md`](2026-09-25-ui-v2.md) §4). Aquí la API y la UI se revisan con el build real `cv2.1`, que ya
tiene clústeres con juez y ganadores puntuados. No se cambió código. No se crearon etiquetas: `pair_labels` tenía 0 filas
antes y sigue con 0. No se usó la GPU ni Ollama.

## 1. Estado de la base durante la revisión

| Dato | Valor (`GET /api/v2/overview/`) |
|---|---|
| Build activo | `cv2.1` (24,214 clústeres). También existen `cv2.1-nj` (24,220) y `demo` (21) |
| Listados | 25,958 (25,904 vendibles) · 3,554 proveedores con oferta vendible |
| Clústeres | 21,464 PRODUCT · 2,750 FAMILY · 14,598 PRODUCT sin familia |
| Tiers (PRODUCT) | Único 18,881 · Baja 1,934 · Media 621 · Alta 28 · Saturado 0 |
| Filas `winners_v2` | 21,464 (una por clúster PRODUCT) · 13,427 candidatos (`is_candidate`) |
| Estados | VERIFIED 4,346 · PENDING 14,619 · UNVERIFIED 2,496 · REJECTED 3 |
| Concepto | 1,806 → 1,939 fichas durante la sesión (la extracción de concepto sigue corriendo) · 47 conceptos · 0.31 % de cobertura |
| `candidate_pairs` / `pair_judgments` / `pair_labels` | 746,806 / 848 / 0 |

## 2. API (curl contra `127.0.0.1:8011`)

Las respuestas están en [`ui-v2/api-real/`](ui-v2/api-real/). Cada archivo guarda las primeras 60 líneas del JSON
formateado y termina con una línea `… [recortado: …]` que da el tamaño total. El de overview va completo porque tiene 76
líneas. Hay tres mediciones por endpoint, tomadas seguidas; el detalle está en
[`00-tiempos.txt`](ui-v2/api-real/00-tiempos.txt).

| Archivo | Petición | HTTP | Tiempo (3 corridas) | Tamaño |
|---|---|---|---|---|
| `01-overview.json` | `GET /api/v2/overview/` | 200 | 0.25 · 0.24 · 0.24 s | 1 KB |
| `02-winners-verified-rank.json` | `GET /api/v2/winners/?status=VERIFIED&ordering=rank&page_size=24` | 200 | 0.10 · 0.09 · 0.09 s | 16 KB |
| `03-winners-tier-low.json` | `GET /api/v2/winners/?tier=LOW` | 200 | 0.11 · 0.09 · 0.07 s | 17 KB |
| `04-families.json` | `GET /api/v2/families/` | 200 | 0.33 · 0.21 · 0.16 s | 170 KB |
| `05-cluster-rank1-123882.json` | `GET /api/v2/clusters/123882/` (ganador rank 1) | 200 | 0.08 · 0.08 · 0.07 s | 4 KB |
| `06-cluster-high-128095.json` | `GET /api/v2/clusters/128095/` (primera fila del SQL `n_suppliers>=6`, Alta) | 200 | 0.11 · 0.07 · 0.09 s | 27 KB |
| `07-cluster-astronauta-126849.json` | `GET /api/v2/clusters/126849/` (proyector astronauta, Alta, 9 proveedores) | 200 | 0.12 · 0.09 · 0.08 s | 38 KB |
| `08-review-winners.json` | `GET /api/v2/review/pairs/?strategy=winners&limit=5` | 200 | **19.8 · 17.1 · 18.0 s** | 8 KB |
| `09-review-stats.json` | `GET /api/v2/review/stats/` | 200 | 0.05 · 0.03 · 0.03 s | 0.2 KB |
| `10-winners-q-astronauta.json` | `GET /api/v2/winners/?q=proyector%20astronauta` | 200 | 0.19 · 0.20 · 0.20 s | 4 KB |

Todas las respuestas dieron 200. Todas tardaron ≤ 0.35 s, salvo la cola `winners` de la revisión de pares, que tardó 16–20 s
con cualquier `limit`. Las otras colas, medidas igual con `limit=20`: `gray` 0.69 s y `random` 0.22 s (H-150).

Extractos:

```jsonc
// GET /api/v2/winners/?status=VERIFIED&ordering=rank&page_size=24  → count 4346; las 24 tarjetas tienen el mismo puntaje
{"rank": 1, "cluster_id": 123882, "canonical_title": "pastillas goji + ginger", "n_suppliers": 1,
 "n_suppliers_verified": null, "competition_tier": "UNIQUE", "p_low_saturation": 0.999493, "s_upper90": 1.0,
 "verification_status": "VERIFIED", "winner_score": 0.998999, "margin_est": 0.735336, "is_candidate": true}

// GET /api/v2/clusters/126849/  (proyector astronauta)
{"level": "PRODUCT", "n_suppliers": 9, "n_suppliers_verified": null, "competition_tier": "HIGH",
 "price_min": 45.99, "price_max": 60000.0, "parent": {"cluster_id": 121889, "canonical_title": "proyector de estrellas"},
 "winner_detail": {"verification_status": "PENDING", "rank": null, "is_candidate": false, "p_low_saturation": 0.0},
 "evidence": {"pair_signals": 36, "outside_candidates": 12, "judgments": 0}}   // conteos

// GET /api/v2/review/pairs/?strategy=winners&limit=5  → 4 vecinos fuera + 1 par interno
140853-589323    outside_neighbor  ganador #124604 (no candidato, PENDING)   visual 0.92  pHash 0
1628996-2102833  outside_neighbor  ganador #133156 (no candidato, PENDING)   visual 1.00  pHash 0  «Diversi Store RN» ↔ «Nb clic y compra.»
1628996-2103649  outside_neighbor  ganador #133156 (no candidato, PENDING)   visual 1.00  pHash 0  «Diversi Store RN» ↔ «AW UPC»
1688758-2102833  outside_neighbor  ganador #134069 (no candidato, PENDING)   visual 1.00  pHash 0  «Priv Naturvital u» ↔ «Nb clic y compra.»
2074309-2126398  intra_cluster     ganador #142805 (candidato rank 9248)     visual 0.92  pHash 2  OXYLAKY PETS ánimo ↔ articulaciones
```

## 3. Capturas (Playwright MCP, Chromium, 1280×900)

Las capturas son PNG cuantizados a 256 colores y pesan 79–150 KB. La consola del navegador solo mostró los dos avisos
de React Router que ya existían y un 404 de `/favicon.ico`.

| Captura | Qué muestra |
|---|---|
| [`real-1-resumen-v2.png`](ui-v2/real-1-resumen-v2.png) | Overview con la fila «Resumen v2»: build `cv2.1`, 25.904 listados vendibles, 21.464 clústeres producto / 2.750 familias, «Ganadores v2 21.464» (H-151), 0.31 % de cobertura de concepto, 746.806 pares, barra de tiers. Debajo, los KPI v1 en 0 (el pipeline v1 no corrió en `mse_dev`) |
| [`real-2-ganadores-v2.png`](ui-v2/real-2-ganadores-v2.png) | «Ganadores v2» sin filtros, orden por puntaje: «21464 ganadores»; las tarjetas #1…#8 son todas Único · 1 proveedor · verificado · ★ 1.00 · P(S≤2) 100 % (H-153) |
| [`real-3-ganadores-verificado-unico.png`](ui-v2/real-3-ganadores-verificado-unico.png) | Mismo listado filtrado a «verificado (4346)» + «Único»: 4275 ganadores. La cabeza es idéntica a la de la vista sin filtros |
| [`real-4-detalle-proyector-astronauta.png`](ui-v2/real-4-detalle-proyector-astronauta.png) | Búsqueda `proyector astronauta` → panel del clúster #126849: Alta, «pendiente», familia «proyector de estrellas», 9 proveedores / 9 listados, precio «$46 – $60.000» (listado #511195 a 45.99), puntaje 0.30 «sin rank», P(S≤2) 0 %, listados con método de unión |
| [`real-5-detalle-duplicados-fuera.png`](ui-v2/real-5-detalle-duplicados-fuera.png) | El mismo panel más abajo, en «Posibles duplicados fuera del clúster»: 12 proyectores astronauta de otros proveedores con visual 0.92–0.98 (pHash 0 en #1720895) repartidos en los clústeres #133067, #130874, #126302, #128459, #132203 y #142716. Es la fragmentación de H-068 vista en la UI |
| [`real-6-detalle-rank1.png`](ui-v2/real-6-detalle-rank1.png) | Panel del rank 1 (#123882). La insignia dice «verificado» y la bitácora dice «proveedores verificados: 1», pero la tarjeta «Proveedores» dice «sin verificar» (H-154). «Evidencia entre miembros» queda vacía |
| [`real-7-familias.png`](ui-v2/real-7-familias.png) | Familias con la búsqueda `proyector astronauta` (4 familias). «proyector astronauta parlante bluetooth» desplegada: 3 productos, 8 proveedores, «3 ganadores» en verde aunque ninguno es candidato (H-151). Dentro, el producto #129085 desplegado muestra sus 4 listados |
| [`real-8-revision-ganadores.png`](ui-v2/real-8-revision-ganadores.png) | «Revisión de pares» con la cola Ganadores, cargada en 32 s (H-150). Primer par: vecino fuera del clúster #124604, marcado con la insignia verde «ganador» aunque no es candidato; visual 0.92, pHash 0, «ONE STEP + MINI PLANCHA» ↔ «Plancha Mini Viajera». No se pulsó ningún botón de etiqueta |

## 4. Defectos observados (H-150 … H-154)

### H-150 · La cola `winners` de la revisión de pares tarda 16–20 s (Alto)
**Reproducir:**
1. `curl -s -o NUL -w "%{http_code} %{time_total}\n" "http://127.0.0.1:8011/api/v2/review/pairs/?strategy=winners&limit=5"` → `200 17–20 s`.
   Con `limit=1` tarda 18.3 s y con `limit=20` 16.3 s. En las mismas condiciones, `gray` tarda 0.69 s y `random` 0.22 s.
2. En la UI, abrir `/v2/revision` y elegir «Ganadores»: «Buscando pares…» durante unos 32 s. En dev, `React.StrictMode`
   dispara dos peticiones idénticas: la primera tardó 16.2 s y se descarta; la segunda tardó 31.9 s y es la que se muestra.
   Como no hay `AbortController` (H-138), la petición descartada sigue ocupando el servidor y la BD.

**Causa probable** (`saturation_engine/views/v2/review.py`, `_winner_members` / `winner_pairs`): «ganadores» son todas las filas
`WinnerV2` del build, 21,464, una por cada clúster PRODUCT. Por eso la lista de pids miembro tiene 25,904 elementos:
todos los listados vendibles. Solo `_winner_members` tarda 4.4 s, porque carga las 21,464 filas con sus JSON. El SQL
luego filtra 746,806 `candidate_pairs` con `pid_a = ANY(25 904 ids) OR pid_b = ANY(…)`. Con el demo (8 ganadores)
esto no se notaba.

### H-151 · La UI llama «ganador» a todo clúster PRODUCT (Medio)
`score_winners_v2` escribe una fila `WinnerV2` por cada clúster PRODUCT, también para los no elegibles. De esas filas,
8,037 tienen `is_candidate = false`, y 649 de ellas son clústeres Media/Alta con 3–9 proveedores (648 en PENDING)
(«no elegible: 9 proveedores (> 2)»). La UI trata la fila como si fuera un ganador:

1. Overview → «Resumen v2»: «Ganadores v2 **21.464**», igual al número de clústeres producto. Los 13,427 candidatos
   que devuelve la API (`winners.candidates`) no aparecen.
2. `/v2/ganadores` sin filtros: «21464 ganadores». Con «Competencia = Alta», los 28 clústeres de 6–9 proveedores salen como
   «ganadores» con la insignia «pendiente», aunque no esperan ninguna verificación: son no elegibles. La casilla «solo candidatos»
   viene desmarcada.
3. `/v2/familias`, buscar `proyector astronauta` → la familia #122229 muestra «**3 ganadores**» en verde, con
   `candidates_inside = 0`. `winners_inside` cuenta hijos con fila `WinnerV2`, así que la etiqueta «no ganador» de
   `ProductRow` no aparece nunca en `cv2.1`.
4. `/v2/revision`, cola Ganadores: el clúster #124604 (puntaje 0.37, sin rank, PENDING) lleva la insignia verde «ganador»,
   con el estilo `st-VERIFIED`.

### H-152 · La cola `winners` no prioriza a los ganadores candidatos y la encabezan imágenes de marcador de posición (Medio)
**Reproducir:** `GET /api/v2/review/pairs/?strategy=winners&limit=5` (archivo `08-review-winners.json`).
- Los 4 vecinos «fuera del clúster» salen de clústeres **no candidatos** (#124604, #133156 ×2, #134069; todos PENDING y
  sin rank). El único par interno es de #142805, que tiene rank 9,248. Ningún par toca los primeros puestos del rank.
  El SQL ordena los vecinos solo por `strength DESC` sobre todo el catálogo, sin tener en cuenta la prioridad del
  ganador. `docs/ui-v2.md` describe el orden como «fuerza de la señal / prioridad del ganador», pero con 21,464
  «ganadores» (H-151) el rank no interviene en los vecinos externos, así que la cola funciona como «los pares entre
  clústeres más fuertes de todo el catálogo».
- 3 de los 5 pares enfrentan la **misma imagen de marcador de posición** (`…PRIVADO.png` / `descarga (13|14).png`,
  visual 1.00 y pHash 0). Son listados privados de Nutravida y LIFE & NATURA con títulos como «Diversi Store RN»,
  «Nb clic y compra.», «AW UPC» y «Priv Naturvital u». Etiquetarlos no aporta nada a la verificación de ganadores.

### H-153 · Los 245 primeros del rank empatan; el orden entre ellos es el `cluster_id` (Medio)
**Reproducir:** `GET /api/v2/winners/?status=VERIFIED&ordering=rank&page_size=24` → las 24 tarjetas tienen
`winner_score = 0.998999`, `p_low_saturation = 0.999493` y `s_upper90 = 1.0`, y los `cluster_id` van en orden ascendente
(123882, 123933, 124029 …). En SQL, 245 candidatos comparten el puntaje máximo (ranks 1–245). En la UI se ven unas 10
páginas de tarjetas idénticas (★ 1.00, P(S≤2) 100 %, «Único · 1 proveedor · verificado»), y el «#1» sale del desempate por
id. La causa es la fórmula de §5 de `docs/winners-v2.md`: el tramo de `p_low_lb` más el tope de margen en 0.70 saturan
en todos los productos de un solo proveedor con margen ≥ 70 % y stock. Además, el rank 1 (#123882, listado #6805) no tiene
ninguna fila en `candidate_pairs`: está VERIFIED porque «no había ningún par gris», no porque se haya revisado.

### H-154 · Detalles de la UI con datos reales (Bajo)
1. **«sin verificar» en ganadores verificados.** En el panel del rank 1, la tarjeta «Proveedores» dice «sin verificar»
   mientras la insignia dice «verificado» y la bitácora dice «proveedores verificados: 1». `ClusterDrawer` lee
   `ClusterV2.n_suppliers_verified`, que es `null` en 21,463 de los 21,464 clústeres PRODUCT de `cv2.1`, en vez del
   resultado de la verificación del ganador. Por la misma razón, la marca «→ N» de la tarjeta de ganador nunca aparece.
2. **Búsqueda sensible al orden de las palabras.** `?q=proyector astronauta` y `?q=astronauta proyector` devuelven cada
   una 5 clústeres distintos; `?q=astronauta` devuelve 39. `icontains` compara la frase entera. Buscar el producto
   no muestra sus fragmentos (#128459 «astronauta proyector parlante y control», #133067 «astronauta bluetooth con control»).
3. **Formato de números inconsistente.** «21464 ganadores» (píldora), «4346 verificados · 14619 pendientes» (Resumen) y
   «verificado (4346)» (selector) salen sin separador de miles, junto a «21.464» y «25.904» con separador. «0.31 %» usa
   punto decimal, y hay plurales como «1 listados».
4. **Sección vacía.** En un clúster de un solo listado, «Evidencia entre miembros» muestra el título sin contenido
   ni mensaje.

## 5. Observaciones de datos (no son defectos de la UI)

- **Precio atípico:** el listado #511195 (Everyday Needs) cuesta 45.99, así que el clúster del proyector astronauta muestra
  «$46 – $60.000» y en los duplicados externos aparece `precio 0.00` (razón con ese listado).
- **Un mismo negocio como dos proveedores** (H-037): en `?tier=LOW` hay ganadores «2 proveedores · verificado» cuyos dos
  proveedores tienen el mismo nombre («Alimentos Nutricionales Natural Health SAS» ×2, «GRAVIFLY» ×2,
  «IPBK MOTORS» / «IPBK_MOTORS»).
- **Fragmentación del proyector astronauta** (H-005, H-068): el producto de H-005 queda repartido en al menos 7 clústeres
  PRODUCT y 4 familias. El panel lo muestra bien en «Posibles duplicados fuera del clúster».
- **Sin dominio:** `overview.dominios` está vacío y todas las tarjetas dicen «sin dominio», porque la cobertura de
  concepto es de 0.31 % mientras corre la extracción.
- El campo «Etiquetador» de la revisión mostraba `agente-ui-prueba`, un valor guardado en `localStorage` en la sesión
  anterior del mismo navegador de Playwright. No se cambió.

## 6. Qué no se hizo

- No se modificó código ni la BD. Las consultas SQL fueron solo de lectura y el desglose de tiempos se hizo con
  `manage.py shell` llamando a funciones de lectura.
- No se pulsó ningún botón de etiqueta ni ninguna tecla 1–4 en «Revisión de pares»: `select count(*) from pair_labels` → 0.
- No se usó la GPU ni Ollama.
