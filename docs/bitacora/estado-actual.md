# Estado actual (se sobreescribe)

**Última actualización:** 2026-09-25 22:05 (hora real) — orquestador, segunda noche autónoma en curso (plan D-186). Informe de la mañana en preparación: `informe-dia-2026-09-25.md` (se entrega solo a petición del dueño).

## Foto del sistema
- **Build publicado: `cv2.7`** (2026-09-26 05:59, D-340): 167,740 listados vendibles cargados antes del corte 2026-09-25 23:45 (π = 0.6897 del catálogo de Dropi, N̂ ≈ 243,200). 11.2 M pares `rv2.2` (enriquecimiento dentro), `pair_scores` `ps2` (10.4 M), **`bands-v3`**, identidades `sg-v1` (7,341 cuentas → 7,209 identidades en el universo), juez **en vivo** 60 min (346 pares; 1.84 M pares siguen GRAY), ganadores `wv2.4` con 1,262 etiquetas CLAUDE, π 0.6897, `q` +1.73, **`ranking-v2m`**: 116,310 clústeres PRODUCT (76.5 % de un listado), 24,856 FAMILY, **49,803 candidatos, 22,711 entregables** (0 de 2 identidades). Lista para el tester: `docs/evidencia/tester/cv2.7/` (top-100 entregables; 91 VERIFIED; réplicas de marca y suplementos sin filtrar, H-264). Cola `verif` `b05` (292 pares) exportada, sin anotar. Evidencia: `docs/evidencia/2026-09-26-refresco-cv2.7.md`.
- **Comparación con `cv2.5`** (corte 15:00, π = 1, ahora `ready`): con 57 % más universo, candidatos 51,298 → 49,803 y entregables 24,791 → 22,711; del top-100 de `cv2.5` siguen 70, 21 bajan a PENDING, 5 pierden la unicidad por `b04` (H-371).
- **Etiquetas CLAUDE: 900** (b01, b02 sobre `cv2.3`; b03 sobre `cv2.5` con 104 positivos). `ps2` acierta 97 % de las bandas que decide; en `cv2.5` quedan 41 positivos etiquetados en GRAY (duplicados de candidatos sin fusionar). `ps3` en entrenamiento con las 900.
- **Datos:** `mse_dev` ≈ 145,000 productos a las 22:00 y subiendo ≈ 15,000/h (pasada `deep` reanudada desde el offset 105,000 a las 13:56 tras un 400 transitorio; fin ≈ 23:00; después, segunda pasada completa desde 0 para recuperar el ≈ 20 % que el orden aleatorio omite, H-217). Loader daemon activo. Vectorizador GPU (Python del venv de DropTools) en ciclos de 90 min (fuga de memoria H-218), arranca cuando la RAM libre supera 2.5 GB. Hashes y embeddings de título al día hasta las 18:40.
- **Restricciones de la máquina:** RAM 15.6 GB (la VM de Docker retiene ≈ 12 GB tras los builds; los pasos de pares/enriquecimiento paginan), **disco C: 15 GB libres** (la BD pasó de 6.5 a 15 GB; el build de 240k necesitará ≈ 8 GB más; H-279), GPU 8 GB (un solo modelo a la vez).

## Fusionado hoy en `desarrollo` (1,020+ tests en verde; migraciones hasta `0024`)
`feat/claude-labels` · `feat/calibracion-etiquetas` (ps2, bands-v2, sg-v1 propuesta) · `feat/supplier-identity` (0023) · `fix/image-cdn-placeholder` (H-216) · `feat/ranking-v2` (0024) · `fix/refresco-corte-catalogo` (`--created-before`). Decisiones vigentes del día: D-180…D-186.

## En curso (noche 25→26)
| Qué | Quién | Rama / salida |
|---|---|---|
| Revisión bibliográfica con citas (`docs/research/05`) | agente-investigacion | `desarrollo` (solo docs) |
| Auditoría 2 del pipeline: pasos que faltan, plan de experimentos | agente-arquitectura | `docs/auditoria-pipeline-2` (`../mse-wt-arq`) |
| `.claude/` con skills, agentes y handoff | agente-skills | `docs/claude-skills` (`../mse-wt-skills`) |
| Ingeniería: enriquecimiento dentro de `build_candidate_pairs` (D-246), informes con el scorer del build (H-278), fuga del vectorizador (H-218), prioridad por corte | agente-ingenieria | `fix/refresco-2` (`../mse-wt-ing`) |
| Scorer `ps3` con 900 etiquetas, umbrales `psb-v3` | agente-ps3 | `desarrollo` (modelos + evidencia) |
| Revisión de consistencia de la bitácora | revisor-bitacora (Sonnet) | `docs/evidencia/revisiones-bitacora/` |

## Plan de la noche (GPU por ventanas)
1. Vectorizador hasta alcanzar la cola de productos nuevos.
2. Benchmark del juez (modelos/prompts de Ollama sobre las 900 etiquetas) y juez en vivo sobre la cola GRAY de candidatos.
3. Conceptos solo para productos de clústeres candidatos.
4. ≈ 05:30: build de la mañana con todo el catálogo cargado, `ps3` si mejora, juez cacheado y etiquetas; exportación para el tester; publicación si las cifras cuadran; informe de la mañana.

## Pendientes del dueño
- `UPDATE product_images SET url = replace(url, 'https://cdn.example.com/', 'https://d39ru7awumhhs2.cloudfront.net/') WHERE url LIKE 'https://cdn.example.com/%';` (D-184; los lectores ya resuelven el dominio al leer).
- Reglas de permiso si quiere: fijar orden estable / acelerar la pasada `deep` (denegadas al agente hoy).
- Etiquetar en «Revisión de pares» para medir el acuerdo humano–Claude (D-194).
- Liberar disco en C: antes de builds de 240k (o mover la BD a otro disco).
