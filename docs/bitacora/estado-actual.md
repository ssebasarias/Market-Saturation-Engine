# Estado actual (se sobreescribe)

**Última actualización:** 2026-09-26 08:50 (hora real) — orquestador, mañana del 26. Informe para el dueño: [informe-dia-2026-09-25.md](informe-dia-2026-09-25.md) (se entrega cuando lo pida).

## Foto del sistema
- **Build publicado: `cv2.7`** (05:59; repuntuado a las 06:39 con la capa de 1,554 etiquetas): universo 167,740 listados vendibles cargados antes del corte 23:45 del 25 (π = 0.69 de un catálogo estimado en 243,200 ± 1,500); pares `rv2.2` 11.2 M (con enriquecimiento dentro, 15 min); `ps2`/`psb-v2`; `bands-v3`; identidades `sg-v1` (tabla completa 7,547 cuentas → 7,415 identidades; en el universo del build 7,341 → 7,209, H-373); juez en vivo 346 pares (qwen3:8b `pj-v2`, 10.4 s/par) + caché; `ranking-v2m` con `q` recalibrada (+1.73 logit): 116,310 clústeres PRODUCT (76.5 % de un solo listado), 24,856 FAMILY, **49,802 candidatos, 22,710 entregables**, 0 candidatos con 2 identidades. Bases de verificación de candidatos (`winners-cv2.7-b05.json`): VERIFIED `claude` 118, `mixed` 44, `scorer` 4,174, `none` 23,169; PENDING `claude` 88, `judge` 2, `mixed` 114, `scorer` 9,060, `none` 9,959; UNVERIFIED `scorer` 500, `none` 2,574 (total 49,802). Evidencia: `docs/evidencia/2026-09-26-refresco-cv2.7.md`, `manana/winners-cv2.7-b05.json`.
- **Lista para el tester:** `docs/evidencia/tester/cv2.7/ganadores.md` (top-100 entregables, reexportada 06:39 con `b05`; 91 VERIFIED / 9 PENDING antes de `b05`) + `hoja-de-etiquetado.md`. Cabeza: reloj Kairos dama, reloj Reward cronógrafo, dispensador de papel «Dropi Cup» (título de campaña), reloj K5 + linterna, Smarth G-Force, bolso waterproof niños, bolso dama, combo reloj + perfume, camilla de masaje, sábana bambú 400 hilos… Réplicas de marca y suplementos sin filtrar (H-264).
- **Etiquetas CLAUDE: 1,854** (b01–b03 colas `winners/gray/random`; b04 y b05 = verificación de los top-100 de `cv2.5` y `cv2.7`; b06 = 100 pares por regla: `LOW_SIGNAL` REJECT 96 %, **`VISUAL_TITLE` ACCEPT 43 %** (H-390), `PRICE_GAP` misma foto REJECT 64 % (H-391)). `b07` (100 `VISUAL_HIGH`) en anotación. Del top-100 de `cv2.5`, 5 perdieron la unicidad por `b04`; del top-100 de `cv2.7`, 1 por `b05` (colchoneta para mascotas). `ps3` no mejora a `ps2` (D-363).
- **Datos:** `mse_dev` **190,085 productos** a las 08:50 (22,094 posteriores al corte de las 23:45; la cifra «≈ 205,000» de las 06:45 era errónea). Primera pasada `deep` completa (23:05); **segunda pasada en curso** (página 1,442/≈4,688 a las 08:41, 0×429; fin ≈ 18:30; captura–recaptura: dos pasadas → ≈ 86 % del catálogo). Loader daemon activo. Vectorizador (código sin fuga, `--max-cycles 600`) activo para los productos posteriores al corte.
- **Recursos:** RAM 15.6 GB con la VM de WSL reteniendo ≈ 12 GB (H-219): un solo proceso pesado a la vez; disco C: 17.6 GB libres tras la limpieza de las 08:45 (caché de pip y un log viejo); el `docker_data.vhdx` ocupa 234.6 GB y solo se encoge parando Docker (pendiente del dueño); BD 19 GB (H-279).

## Fusionado en `desarrollo` (25→26 sep; 1,151 tests; migraciones hasta `0024`)
`feat/claude-labels` · `feat/calibracion-etiquetas` · `feat/supplier-identity` · `fix/image-cdn-placeholder` · `feat/ranking-v2` · `fix/refresco-corte-catalogo` · `docs/claude-skills` (`.claude/`) · `docs/auditoria-pipeline-2` · `fix/refresco-2` · `feat/verif-queue` · `exp/fusion-psf2` · `feat/bands-v3`. Investigación `docs/research/05`. Decisiones vigentes de la sesión: D-180…D-189 y D-360…D-364 (renumeradas por colisión, D-364). Fusionada también `fix/ingenieria-2` (08:34: `ranking_report --ranking`, informe de identidades por muestra, alineación de `image_hashes`, cola `rule`, lote `b06`). Scraper `deep` en DropTools `feat/scraper-catalog-deep` (sin fusionar allí).

## En curso
| Qué | Estado |
|---|---|
| Segunda pasada `deep` (DropTools worktree) | reanudada 06:40 desde el estado guardado |
| Vectorizador GPU (rondas de 600 ciclos) | activo desde 06:41 |
| Loader daemon | activo |
| Sesión Dropi del MCP (Edge) | abierta en `/dashboard/search` (para sondas) |
| Alineación de `image_hashes` (`--apply --scope gallery`, 18,695 filas) | en segundo plano desde 08:48 |
| Anotación del lote `b07` (100 pares `VISUAL_HIGH`, 2 anotadores) | desde 09:02 |
| agente-bandas-2: `bands-v4` (`feat/bands-v4`, worktree `../mse-wt-bandas2`; D-371) | desde 09:02 |

## Siguiente (día 26)
1. Adoptar o no `bands-v4` con los números del agente-bandas-2 (D-371) y anotar `b07`; revisión de bitácora 3 en curso; borrado de 44,239 filas huérfanas de `product_images` (D-350, decisión del dueño).
2. Con GPU libre: E3 (juez con logprobs y doble orden) y E4 (reranker) sobre las 1,554 etiquetas; después, juez con presupuesto sobre candidatos.
3. Cuando termine la segunda pasada: vectorizar lo nuevo y build `cv2.8` con π ≈ 0.86; entregar al tester y recoger su veredicto («Revisión de pares» mide el acuerdo humano–Claude).

## Pendientes del dueño
- `UPDATE product_images …` (D-184). DELETE de filas huérfanas de `product_images` (D-350). Compactar `docker_data.vhdx` (234.6 GB) parando Docker. `.wslconfig` con memoria acotada y reclamo automático (H-219). Disco. Permisos del scraper (orden estable / por proveedor / ritmo). Significado del «inventario privado». Etiquetar en «Revisión de pares».
