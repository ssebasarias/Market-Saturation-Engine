# Revisión de bitácora #4 — sesión orquestador-noche-27 (27→28 sep)

**Cuándo:** 2026-09-27 23:20 (hora de Bogotá, `date`). **Rama:** `desarrollo`. **Rol:** revisor de bitácora (solo
notas; no edito hallazgos, decisiones, cronología ni evidencia de otros).

**Alcance:** lo escrito desde la fila de cronología «Inicio de sesión autónoma (noche del 27 + día del 28)»
(2026-09-27 22:09) hasta el commit `5aed0c2` (23:04): H-410…H-415, H-420…H-429, H-460…H-461, D-390…D-394,
D-400…D-409, D-440, README (rangos nuevos); y su coherencia con `.claude/HANDOFF.md` (26 sep), `estado-actual.md`,
H-281, H-390…H-401, D-370, D-371.

## 1. Lint mecánico

```
py .claude/skills/mse-bitacora/scripts/bitacora_lint.py --extra docs/runbook-v2.md docs/architecture-v2.md
```

- IDs duplicados: 1 → `H-003` (`hallazgos.md:18` y `:92`). **Preexistente**, ya documentado en el README (línea 83:
  «ya pasó con H-003, ver H-146»); no se originó en esta sesión.
- Filas repetidas en `cronologia.md`: 0.
- IDs citados sin encabezado propio: 0.
- Enlaces relativos rotos: 3, **todos preexistentes** (ya señalados en revisiones anteriores, `2026-09-26-0900.md`):
  `cronologia.md:274 → ../evidencia/bands-v3/pytest-trozos.log`, `README.md:71` y `README.md:73 →
  ../evidencia/2026-09-26-bands-v4.md`. Ningún enlace nuevo de esta sesión (H-410…H-429, H-460…H-461, D-390…D-409,
  D-440) apunta a un archivo faltante; verificado a mano que los 5 archivos de evidencia que citan existen.
- Propuestas sin decisión vigente que las cite: 18 de 101, todas de rangos anteriores a esta sesión (`D-080…D-087,
  D-140…D-143, D-146, D-163, D-314, D-350…D-352`). Las propuestas nuevas de esta sesión (D-400…D-409, D-440) **sí**
  están todas resueltas: D-393 adopta D-400/D-404/D-405/D-409, bloquea D-401/D-403/D-407 y pasa D-402/D-406/D-408 a
  «experimentos sin fecha»; D-394 adopta D-440. Ninguna huérfana.

## 2. Tabla de notas

| # | hallazgo | dónde | corrección sugerida | prioridad |
|---|---|---|---|---|
| 1 | `H-460`, `H-461` y `D-440` llevan fecha de cabecera **2026-09-28**, pero todo el trabajo de `agente-higiene-3` ocurrió el 27 en hora de Bogotá: los commits `9422fa8` (23:03 -0500) y `615b4f4` (23:04 -0500) son del 27, y la propia fila de cronología equivalente (23:04) ya fue corregida en el commit `5aed0c2` de «2026-09-28 03:56 (UTC)» a «22:56» — pero esa corrección no tocó los tres encabezados de `hallazgos.md`/`decisiones.md`, que siguen en UTC. | `docs/bitacora/hallazgos.md:2049` (H-460), `:2055` (H-461); `docs/bitacora/decisiones.md:1854` (D-440) | Cambiar `· 2026-09-28 ·` por `· 2026-09-27 ·` en los tres encabezados (mismo criterio que ya se aplicó en la fila de cronología de las 23:04). | Alta |
| 2 | Dentro del cuerpo de `H-422` aparece «SQL de solo lectura sobre `cv2.7` (28 sep)», aunque el propio encabezado del hallazgo dice `2026-09-27` y los commits de la rama `docs/research-06` (`0ddadf1` 22:51, `aced9ea` 22:52) son del 27 en hora de Bogotá. Es el mismo patrón de arrastre de hora UTC que motivó las dos correcciones anteriores de esta sesión. | `docs/bitacora/hallazgos.md:2010` | Cambiar `(28 sep)` por `(27 sep)`. | Alta |
| 3 | `docs/bitacora/estado-actual.md` sigue fechado «Última actualización: 2026-09-26 09:32» y su sección «En curso» dice «Nada. Todo parado a las 09:22» — 14 h después, la cronología muestra scraper, loader, vectorizador y cinco agentes corriendo a la vez (fila 22:18), `cv2.7` con 2,600 etiquetas CLAUDE (no 1,954) y `ranking-v3` ya adoptada (D-393/D-394) para `cv2.8`. Es el primer documento que el README manda leer (§1, paso 2) y hoy da una foto obsoleta. | `docs/bitacora/estado-actual.md:1,3,7,14` | Sobreescribir `estado-actual.md` con la foto de esta sesión (build publicado, conteo de etiquetas, procesos vivos, decisiones vigentes D-390…D-394/D-440) antes de cerrar o entregar el informe del dueño; no es una edición «ajena» porque el propio README dice que este archivo se sobreescribe y no es de unión. | Alta |
| 4 | `D-393 (3)` dice «**Se adopta D-409**» (documentar en `winners-v2.md §12` la economía externa de H-424: flete, comisión, CPA, tasa de entrega) como si ya estuviera hecho, pero `docs/winners-v2.md` (§12, línea 286) no menciona `H-424`, `ranking-v3`, `margin_abs_min_cop` ni la economía del contraentrega: el artefacto prometido por la decisión «vigente» todavía no existe. | `docs/bitacora/decisiones.md:1852` (D-393, punto 3); `docs/winners-v2.md:286` (§12, sin cambios) | Antes de dar D-409 por completada en la cronología, añadir el párrafo a `winners-v2.md §12` (o marcar D-409 como «vigente, pendiente de redactar» en vez de darla por hecha dentro de D-393). | Media |
| 5 | Convención de nombre de archivo con «fecha real» (README §5.2) incumplida: `docs/evidencia/2026-09-28-listing-kind-3.md` y `docs/research/06-inventario-privado-baratijas-nombres-2026-09-28.md` llevan `2026-09-28` en el nombre, pero el contenido y los commits que los crean (`0ddadf1`, `aced9ea`, `9422fa8`) son del 27 antes de medianoche Bogotá. Distinto de `informe-dia-2026-09-28.md`, que sí declara explícitamente cubrir «noche del 27 y día del 28» (informe para el dueño, con fecha de entrega prevista el 28). | `docs/evidencia/2026-09-28-listing-kind-3.md` (nombre de archivo); `docs/research/06-inventario-privado-baratijas-nombres-2026-09-28.md` (nombre de archivo) | Si se renombran, actualizar los 3 enlaces que ya apuntan a ellos (`cronologia.md:330`, `:331` y el README de rangos) en el mismo commit; si no vale la pena por el riesgo de romper enlaces, dejar nota aquí y no repetir el patrón en el próximo documento de fase. | Baja |
| 6 | `.claude/HANDOFF.md` sigue fechado «2026-09-26 09:30» y describe el estado de cierre de la sesión anterior (scraper en la página 1,671, vectorizador con venv de DropTools, `bands-v4` a medias con commit `3b11fdf`): nada de esto es cierto ahora (venv propio `.venv` desde D-391, scraper reanudado con otro comando, `bands-v4` en manos de `agente-bandas-3`). Esto es **esperado** mientras la sesión sigue viva (D-272: se sobreescribe «al cerrar»), pero si la sesión se corta sin traspaso, quien la retome leerá información de hace más de 24 h como si fuera el último estado. | `.claude/HANDOFF.md:1` | No es una acción para ahora mismo (el orquestador ya sabe que lo reescribe al cerrar); dejar como recordatorio para el cierre de esta sesión. | Baja |

## 3. Comprobaciones que no dieron hallazgo

- Cifras cruzadas entre `H-414`/`H-415`/`H-422`/`H-423`/`H-425`/`H-429` y `D-393`/`D-404` (792 clústeres, 20,457
  entregables simulados, 40,121 candidatos del pool, 43,900 y 5,699 COP de margen absoluto de los dos casos):
  consistentes entre sí.
- Conteo de etiquetas CLAUDE: 1,954 (b07) + 646 (`b08`: 622+20+4+0) = 2,600, igual en `H-412` y en la fila de
  cronología de las 22:31.
- Conteo de productos activos creciendo de forma plausible con el loader como daemon: 193,601 (H-415, 22:41) →
  193,870 (H-420, ~22:50) → 194,566 (H-460, 22:56).
- Rangos de ID de esta sesión (README): ninguno se salió de su rango reservado (orquestador-noche-27 H-410…H-415/
  D-390…D-394 dentro de H-410…H-419/D-390…D-399; agente-investigacion-3 H-420…H-429/D-400…D-409 completo;
  agente-higiene-3 H-460…H-461/D-440 dentro de H-460…H-464/D-440…D-444). `agente-bandas-3`, `agente-ui-filtros` y
  `agente-refresco-cv28` no han escrito hallazgos/decisiones todavía (reservados, sin usar); no es un error, están en
  curso.
- No se encontraron datos personales (nombres, teléfonos, cédulas) copiados en los hallazgos/decisiones/cronología
  de esta sesión.
- No se detectó ninguna propuesta que repita algo ya denegado (orden estable del scraper, acelerar la pasada,
  `UPDATE`/`DELETE` masivo, exportar la sesión de Dropi, propagación kNN de conceptos finos, prompt `pj-v1`): D-401
  (sonda con MCP) y D-403 (diccionario de sinónimos) son enfoques nuevos, correctamente marcados como bloqueados o
  pendientes de medición, no repeticiones.

## 4. Nota de cronología

No añado fila a `cronologia.md` en este documento: el encargo pide un commit que toque **solo** este archivo. Si el
orquestador quiere la fila de cronología de esta revisión, el texto sugerido es:

`| <hora de date> | agente-revisor-bitacora | Revisión de bitácora 4: 3 encabezados con fecha UTC sin corregir (H-460, H-461, D-440), `estado-actual.md` desfasado desde el 26, D-393 da por hecha la redacción de D-409 en `winners-v2.md §12` sin que exista. | [evidencia](../evidencia/2026-09-28-revision-bitacora-4.md) |`
