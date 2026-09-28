# Explorador por saturación `sat-v1`: P(S ≤ m) para m = 1…4, filtros y UI (agente-ui-filtros)

- **Fecha:** noche del 27 → 28 de septiembre de 2026 (horas de `date`, UTC−5). Rama `feat/saturacion-n` (worktree
  `mse-wt-saturacion`, desde `desarrollo@56793d7`), **sin fusionar ni push**.
- **BD:** `mse_dev` (docker, puerto 5434). Build medido y escrito: `cv2.7` (publicado; `ranking-v2m`, π = 0.6897,
  `q-logit-shift 1.73`, `ps2`, `sg-v1`).
- **IDs:** H-440…H-446, D-420…D-427 (rango del agente-ui-filtros, tabla del README). Todo es **propuesta**.
- **Pedido del dueño (27 sep, 22:00):** productos con pocos proveedores en Dropi donde «pocos» lo decide cada
  dropshipper (2, 3 o 4), con puntaje, número de proveedores y qué tan interesante es, sin baratijas y con margen real.
- **Documentos:** [winners-v2.md §14](../winners-v2.md) (modelo, reglas, persistencia), [ui-v2.md](../ui-v2.md)
  (parámetros de la API y página). Informe generado por script: [informe-cv2.7.md](explorador-saturacion/informe-cv2.7.md).

## 1. Commits

| commit | qué |
|---|---|
| `1586633` | `stats.p_le`, `stats.s_credible_interval`; `services/winners_v2/explorer.py`; `score_winners_v2 --explorer / --explorer-only`; migración `0025_winner_saturation_explorer`; `tests/test_winners_v2_explorer.py` |
| `358a05f` | API `/api/v2/winners/`: `max_suppliers`, `scope`, `min_p` sobre P(S ≤ m), `suppliers`, `min_margin`, `min_margin_pct`, `min_price`, `max_price`, `min_demand`, órdenes `score_m`, `p_m`, `margin_abs`, `margin_pct`, `demand`; bloque `explorer` en tarjeta y detalle |
| `eb54bd3` | una cota superior (unidades truncadas sin re-puntuar) nunca selecciona para m ≠ 2 |
| `3e0f0c0` | UI: chips, filtros, tarjeta del explorador, ayuda |
| `f2a9fb1` | la re-puntuación de truncados lee solo los `p_same` de sus pares (ver §5) |
| `bb386f4` | ganancia mínima por defecto 20,000 COP (D-393 del orquestador); conteos de los chips con los filtros de valor |
| `fc7c45c` | aviso «sugerido > 5 × costo» (D-395 del orquestador) en API y UI; `scripts/explorer_report.py` |
| `471474c` | panel de detalle: P(S ≤ 1…4), rango probable, demanda, aviso |

## 2. Comandos exactos

```bash
# worktree y entorno
git -C C:/Users/guerr/Documents/market-saturation-engine worktree add ../mse-wt-saturacion -b feat/saturacion-n desarrollo
cp .env ../mse-wt-saturacion/.env
# 22:43 — primera corrida en seco (sin re-puntuar truncados; las cotas aún podían seleccionar: defecto corregido en eb54bd3)
py manage.py score_winners_v2 --build cv2.7 --explorer-only --explorer-no-reload --dry-run --json-out explorer-cv2.7-noreload.json
# 22:47 — migración (solo la mía; 0024 ya estaba aplicada)
py manage.py migrate saturation_engine 0025
# 22:47 — huella de las columnas v1 + ranking de cv2.7 antes de escribir
py .claude/skills/mse-contexto/scripts/sql_ro.py -f fingerprint.sql -v build=cv2.7
# 22:47 → 22:52 — en seco con re-puntuación: MemoryError (§5); 22:54 → 23:00 — repetida tras f2a9fb1
py manage.py score_winners_v2 --build cv2.7 --explorer-only --dry-run --json-out explorer-cv2.7-dryrun.json
# 23:03 → 23:21 — escritura (solo las columnas del explorador)
py manage.py score_winners_v2 --build cv2.7 --explorer-only --json-out explorer-cv2.7-write.json
# 23:21 — huella después; 23:23 — informe
py .claude/skills/mse-contexto/scripts/sql_ro.py -f fingerprint.sql -v build=cv2.7
py scripts/explorer_report.py --build cv2.7 --min-margin 20000 --sample 10 --out docs/evidencia/explorador-saturacion/informe-cv2.7.md
```

`fingerprint.sql` = `md5` agregado, por `id`, de todas las columnas v1 y ranking-v2 de `winners_v2` del build (`id,
cluster_id, n_suppliers, p_low_saturation, s_upper90, margin_est, winner_score, breakdown, is_candidate, rank,
verification_status, verification_log, build_version, created_at, updated_at, is_deliverable, winner_score_v2, rank_v2,
ranking_version, ranking_breakdown`).

Salidas: [dry-run JSON](explorador-saturacion/explorer-cv2.7-dryrun.json), [escritura JSON](explorador-saturacion/explorer-cv2.7-write.json),
[primera corrida con cotas](explorador-saturacion/explorer-cv2.7-primera-corrida-con-cotas.json) (descartada, ver
H-441), logs `log-*.txt` y [huellas](explorador-saturacion/huella-v1-ranking-cv2.7.txt) en `explorador-saturacion/`.

## 3. Resultado en `cv2.7`

### 3.1 La escritura no tocó nada de v1 ni del ranking

| | filas | huella v1 + ranking | filas con explorador |
|---|---:|---|---:|
| antes (22:47) | 116,310 | `2c31f566ced8099900d6bad2d738654c` | 0 |
| después (23:21) | 116,310 | `2c31f566ced8099900d6bad2d738654c` | 114,302 |

API `GET /api/v2/winners/?candidate=1&page_size=96` y `?candidate=1&deliverable=1&ordering=rank_v2&page_size=96`
antes (22:48) y después (23:24): mismo `count` (49,802 y 22,710) y las 96 primeras tarjetas idénticas campo a campo salvo
el bloque nuevo `explorer` / `markup_warning`. **La vista por defecto y la lista del tester no cambian.**

### 3.2 Reconstrucción del posterior desde el `breakdown` guardado

- 114,302 clústeres con 1 ≤ k ≤ 4. **73,723** tienen todas sus unidades pendientes guardadas: su P(S ≤ 2) reconstruida
  difiere de la guardada como mucho en **1.9 × 10⁻⁴** (redondeo de `q` a 4 decimales). **40,579** (35.5 %) tienen más
  de 10 unidades y solo se guardaron 10 (H-441).
- De esos, **3,398** podían entrar en alguna vista según la cota y se **re-puntuaron** (sonda por muestra, 197 s) con los
  parámetros del build fijados: k igual al del build en los 3,398; |P(S ≤ 2) re-puntuada − guardada| mediana 0, p90 0,
  máx. **0.059** (etiquetas `b08` importadas después del build: 88 etiquetas CLAUDE sobre sus pares, 7 decisiones
  cambiadas, 28 pares añadidos). Los otros 37,181 conservan la cota y no entran en ninguna vista salvo la 2.
- Compuerta: 49,802 candidatos reutilizan la evaluación de `ranking-v2m` (`ranking_breakdown`); 64,500 no candidatos
  con k ≤ 4 se evaluaron con los listados de hoy (50 s).

### 3.3 Cuántos productos hay por «≤ m proveedores» (escritura de las 23:21)

| m | seleccionados con P(S ≤ m) (FDR α = 0.10, lfdr ≤ 0.20) | FDR del conjunto | corte de P | **en la vista** | por k | **entregables** | entregables con ganancia ≥ 20,000 | nuevos en m (entregables) |
|---:|---:|---:|---:|---:|---|---:|---:|---:|
| 1 | 34,144 de 72,361 elegibles | 0.100 (la acota α) | 0.837 | **34,144** | k=1 | **15,730** | 12,614 | 15,730 |
| 2 | 49,802 (= candidatos v1) | 0.055 (la acota el tope local) | 0.800 | **49,802** | k=1 | **22,710** | 18,194 | 6,980 |
| 3 | 56,567 de 76,691 | 0.039 | 0.800 | **56,567** | k=1: 55,486 · k=2: 1,081 | **26,166** | 20,896 | 3,456 |
| 4 | 61,303 de 76,803 | 0.030 | 0.800 | **61,303** | k=1: 59,729 · k=2: 1,574 | **28,510** | 22,745 | 2,344 |

- Las vistas quedan anidadas **sin** necesidad de la unión (ningún clúster entra solo por anidamiento: `added_by_nesting
  = 0` en las cuatro); en particular los 34,144 de «1 proveedor» son todos candidatos v1.
- Entregables con k = 2 en la vista 3: **669**; en la vista 4: **959**. **Ningún clúster con k = 3 o 4 entra** en la vista
  4: su P(S ≤ 4) media es 0.049 y 0.008 y ninguno llega a 0.8 (H-440).
- En seco (23:00) salió 26,165 / 28,509 en m = 3 / 4; la escritura (23:21) 26,166 / 28,510: un no candidato cambió de
  compuerta con los listados de hoy entre las dos corridas (límite §12.6.1).
- Demanda (inventarios privados, H-414): 3,608 clústeres con k ≤ 4 tienen dropshippers con inventario y 2,457 rotación
  > 0; entregables con demanda: 355 (m = 1), 524 (m = 2), 621 (m = 3), 687 (m = 4).
- P(S ≤ m) media por k observado (todas las filas; las `upper_bound` sesgan la media hacia arriba):

| k | clústeres | P(S≤1) | P(S≤2) | P(S≤3) | P(S≤4) | con P(S≤4) ≥ 0.8 |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 95,281 | 0.570 | 0.647 | 0.710 | 0.751 | 60,039 |
| 2 | 13,632 | 0.041 | 0.107 | 0.189 | 0.248 | 1,576 |
| 3 | 3,838 | 0.001 | 0.002 | 0.022 | 0.049 | 0 |
| 4 | 1,551 | 0.000 | 0.000 | 0.001 | 0.008 | 0 |

### 3.4 Muestra de 10 por m (para el informe del dueño)

Tablas completas (título, k visto, rango probable, P(S ≤ m), puntaje, costo, sugerido, ganancia, margen, dropshippers con
inventario, si está en la lista del tester) en [informe-cv2.7.md §3–§4](explorador-saturacion/informe-cv2.7.md): por m, los
10 primeros entregables que **añade** ese chip con ganancia ≥ 20,000 COP; y los 10 primeros con k = 2 de la vista 4.
Resumen (título · k · P(S ≤ m) · ganancia COP):

- **m = 1:** reloj kairos dama pulso en acero · 1 · 0.908 · 127,420; reloj reward metal cronógrafo · 1 · 0.908 · 90,000;
  dispensador papel dropi cup · 1 · 0.908 · 160,000; k5 reloj matrix + linterna · 1 · 0.908 · 81,900; smarth g force ·
  1 · 0.908 · 90,000; bolso waterproof niños · 1 · 0.908 · 150,000; bolso para dama · 1 · 0.908 · 83,000; 2 combo reloj +
  perfume · 1 · 0.908 · 125,000; camilla masaje profesional plegable · 1 · 0.908 · 240,100; sábana bambú 400 hilos · 1 ·
  0.908 · 128,470.
- **m = 2 (lo que añade frente a 1):** reloj joefox rin giratorio · 1 · 0.935 · 84,900; billetera cuero castell · 1 ·
  0.935 · 97,600; mocasín confort titanium · 1 · 0.934 · 85,000; reloj g force automatic · 1 · 0.933 · 80,000; chaqueta
  beisbolera california · 1 · 0.933 · 84,500; reloj joefox bambú · 1 · 0.930 · 115,000; zapato ortopédico versalles · 1 ·
  0.927 · 576,000 (sugerido 9.9 × costo: aviso D-395); silla de comedor gongga · 1 · 0.916 · 90,000; carpa doble piscina
  · 1 · 0.909 · 216,800; cepillo de dientes eléctrico sónico · 1 · 0.909 · 90,000.
- **m = 3:** asador tipo barril · 1 · 0.908 · 125,000; reloj y air pods d21 · 1 · 0.922 · 97,500; cascanueces inflable
  navideño · 1 · 0.913 · 115,000; router TP-Link wifi 6 · 1 · 0.906 · 400,000; gummies vi king · 1 · 0.922 · 80,000;
  soplador a gasolina · 1 · 0.913 · 216,000; peluche de panda · 1 · 0.907 · 80,000; «dólar azul-morado» · 1 · 0.907 ·
  109,000; berberine + colágeno · 1 · 0.905 · 86,400; parlante nia 8 · 1 · 0.904 · 90,000. (Lo que añade m = 3 son sobre
  todo k = 1 con parecidos pendientes; los k = 2 de m = 3 quedan detrás por puntaje.)
- **m = 4:** sandalia belevita · **2** · 0.903 · 84,900; creatine x3 · 1 · 0.901 · 116,000; buzo moto ktm · **2** · 0.905 ·
  45,000; lipoblue boost · **2** · 0.903 · 77,450; buzo cuello alto ktm · **2** · 0.906 · 50,000; elefante blanco x7 ·
  **2** · 0.902 · 43,750; aquabus portátil · **2** · 0.909 · 59,450; cojín de lactancia · **2** · 0.913 · 69,500; modelo
  anatómico · **2** · 0.912 · 55,450; vestido de baño dos piezas · **2** · 0.906 · 51,400.
- **k = 2 en la vista 4** (P(S ≤ 4) = 0.955): chaqueta beisbolera ocklajoma (84,250; sus dos cuentas son «King Jackets» y
  «king Jackets COL»: probablemente un solo negocio que `sg-v1` no une, H-413), gummies vi king (192,500), combo batería
  brass (477,000; aviso D-395), «dólar» monopoly / carol g / negro verde (109,000 c/u), alfombra tipo persa (67,500), bolso
  coquette tahima (58,000), buzos cuello alto caterpillar / dominar (52,000 / 50,000).

## 4. API y UI

- Tiempos contra `cv2.7` (runserver local, 23:24): `max_suppliers=1|3|4&deliverable=1&min_margin=20000` 0.89–0.94 s;
  `max_suppliers=4&scope=all&ordering=demand` 1.73 s; `max_suppliers=2&ordering=p_m&min_p=0.95&dominio=hogar_cocina`
  0.76 s. `max_suppliers=4&deliverable=1&min_margin=20000&suppliers=2` → 751 productos.
- UI (`npm run build` OK en cada commit de UI; `npm test` 9 pass). Levantada con `DEMO_OPEN_API=1 py manage.py runserver
  0.0.0.0:8011 --noreload` (worktree) y `npx vite --port 5184` (el 5174 lo ocupa el vite de DropTools) y probada con el MCP
  de Playwright (23:24–23:26):
  - [vista por defecto antes de escribir](explorador-saturacion/ui-01-vista-por-defecto-antes.jpg) (49,802 ganadores, sin
    chips) y [después](explorador-saturacion/ui-02-vista-por-defecto-con-chips.jpg): mismas tarjetas y conteo, más la fila de
    chips «Lista del tester · 1 proveedor 15.730 · hasta 2 22.710 · hasta 3 26.166 · hasta 4 28.510»;
  - [«hasta 3»](explorador-saturacion/ui-03-hasta-3.jpg): 20,896 productos con ganancia ≥ $20.000 y «solo con margen real»
    (= informe §1); tarjeta con proveedores vistos, «probable: 1–2 (90 %)», «Seguridad ≤ 3 99 %», costo / sugerido / ganas;
  - [«hasta 3» + vistos 2 + ayuda abierta](explorador-saturacion/ui-04-hasta-3-vistos-2-ayuda.jpg): 526 productos;
  - [«hasta 4» + vistos 2](explorador-saturacion/ui-05-hasta-4-vistos-2.jpg): 751 productos («probable: 1–4», «Seguridad ≤ 4
    95 %»);
  - [panel de detalle](explorador-saturacion/ui-06-detalle.jpg): P(S≤1) 23 % · P(S≤2) 67 % · P(S≤3) 87 % · P(S≤4) 95 %
    (las vistas que lo contienen en verde) y el rango probable.
  - Consola: solo el 404 de `favicon.ico` y los avisos de React Router que ya existían.
  - **No verificado en el navegador:** los conteos de los chips con filtros de valor (`bb386f4`) y el distintivo
    «sugerido > 5 × costo» (`fc7c45c`): el runserver se levantó con `--noreload` antes de esos commits y el clasificador
    de permisos denegó detenerlo (§5). Los cubren los tests de la API (`test_saturation_explorer_filters_and_order`); la UI
    compila.

## 5. Incidencias

- **22:52, MemoryError** en la primera corrida con re-puntuación: `attach_pair_scores` cargaba las 11.2 M filas de `ps2`
  en vez de las de los 148,075 pares de la muestra, con el vectorizador vivo (6.8 GB) y 2.3 GB de memoria comprometida
  libre; `bash` tampoco podía crear procesos. Corregido en `f2a9fb1` (`only_evidence_pairs=True`, liberar las filas
  leídas) con test. El orquestador paró el vectorizador a las 22:57.
- **Denegado por el clasificador** («Interfere With Workloads»): detener mi propio `runserver` (PID 16496, ≈ 1.1 GB) para
  liberar memoria. No se reintentó por otra vía. Quedan vivos, míos: `runserver 0.0.0.0:8011 --noreload` (worktree) y
  `vite --port 5184`; los puede parar el orquestador.
- La primera corrida en seco (22:43) dejaba seleccionar a las filas con cota superior: m = 3 / 4 salían 57,608 / 63,332
  (frente a 56,567 / 61,303 correctos). Corregido en `eb54bd3` con test; ese JSON queda como
  `explorer-cv2.7-primera-corrida-con-cotas.json`.

## 6. Tests

- `py -m pytest -q tests/test_winners_v2_explorer.py` → 17 passed (estadística, vistas, cota, reconstrucción, rotación,
  base de datos: `--explorer`, `--explorer-only` que solo toca sus columnas, re-puntuación de truncados, dry-run).
- `py -m pytest -q tests/test_api_v2.py` → 66 passed (incluye `test_saturation_explorer_filters_and_order`).
- Suite completa: ver §7.

## 7. Suite completa

`py -m pytest -q -p no:warnings` en el worktree (commit `471474c`, BD de pruebas propia), 23:26 → 23:28:
**1201 passed** en 80.48 s.

## 8. Prueba de fusión con `desarrollo` (23:31)

`git merge-tree --write-tree desarrollo feat/saturacion-n` (con `desarrollo@6288036`, que ya trae `ranking-v3`, D-393/D-395,
y `sg-v2`): **sin conflictos**; ninguna otra rama numeró una 0025. En un worktree temporal del árbol fusionado (borrado
después): `tests/test_winners_v2_explorer.py tests/test_api_v2.py tests/test_winners_v2_ranking.py tests/test_winners_v2_db.py`
→ **131 passed**, y una prueba ad hoc (no versionada) de `score_winners_v2 --ranking ranking-v3 --explorer` seguida de
`--explorer-only` → 1 passed: la compuerta del explorador sale `computed:ranking-v3` y el listado de 3,000 COP con 27,000
de ganancia deja de fallar `precio_bajo` (la versión se lee del build, no está fijada).

## 9. Qué falta para usarlo en `cv2.8`

1. Fusionar `feat/saturacion-n` en `desarrollo` (orquestador) y aplicar `migrate saturation_engine 0025` donde falte
   (en `mse_dev` ya está aplicada desde las 22:47).
2. Puntuar `cv2.8` con `score_winners_v2 … --ranking ranking-v3 --explorer` (exacto, sin truncado); luego
   `scripts/explorer_report.py --build cv2.8` para las cifras por m y la muestra.
3. Revisar con el dueño/tester la vista «hasta 3» y «hasta 4» (los k = 2 entran ahí) y si π nuevo o `sg-v2` cambian H-440.
4. Opcional: `cv2.7` ya tiene las columnas escritas (D-426); con `ranking-v3` adoptado, repetir
   `--explorer-only --explorer-gate ranking-v3` si se quiere la compuerta nueva en los no candidatos de `cv2.7`.

