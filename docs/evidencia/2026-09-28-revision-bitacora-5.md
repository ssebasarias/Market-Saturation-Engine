# Revisión periódica de bitácora 5 (28 sep, madrugada)

Cubre lo escrito **después** de la revisión 4 (`docs/evidencia/2026-09-28-revision-bitacora-4.md`, hasta ≈ 23:10 del
27): cronología desde la fila de las 23:12 del 27 hasta la de las 03:10 del 28 (última fila, `5324772`); H-402…H-409,
H-440…H-444, H-450…H-458, H-462, H-465…H-469, H-470…H-474, H-475…H-479, H-480…H-486, H-495…H-498, H-500…H-503,
H-505…H-509, H-510…H-514; D-380…D-382, D-395…D-399, D-420…D-427, D-430…D-434, D-441, D-445, D-450…D-456, D-460…D-470,
D-475, D-480, D-485…D-494; `estado-actual.md` (23:12), `informe-dia-2026-09-28.md` (última actualización 02:32) y
`.claude/HANDOFF.md` (intermedio de las 00:12).

## 1. Lint mecánico

```
py .claude/skills/mse-bitacora/scripts/bitacora_lint.py --extra docs/runbook-v2.md docs/architecture-v2.md
```

- IDs duplicados: 1 → `H-003` (`hallazgos.md:18`/`:92`). **Preexistente** (README línea 91 ya lo documenta), no es de
  esta sesión.
- Filas repetidas en `cronologia.md`: 0. IDs citados sin encabezado propio: 0.
- Enlaces relativos rotos: 1 → `cronologia.md:274 → ../evidencia/bands-v3/pytest-trozos.log`. **Preexistente**
  (señalado ya en revisiones anteriores), de una fila del 25/26 sep, ajena a esta sesión.
- Propuestas sin decisión vigente que las cite: 25 de 136. 18 son backlog antiguo ya conocido (`D-080…D-087,
  D-140…D-143, D-146, D-163, D-314, D-350…D-352`). **Nuevas de esta sesión: `D-441`, `D-475`, `D-480`, `D-485`,
  `D-487`, `D-488`, `D-489`.** De ellas, `D-480/D-485/D-487/D-488/D-489` están legítimamente diferidas (D-469, vigente,
  dice explícitamente «el filtro del juez visual no se integra aún»): no es un error, son experimentos en espera. `D-441`
  y `D-475` **sí** son huérfanas problemáticas — ver tabla, filas 2 y 4.
- Horas UTC/estimadas: no se encontró ningún patrón `0[3-8]:MM` sin corregir en los encabezados o cuerpos de
  `hallazgos.md`/`decisiones.md` de esta sesión (búsqueda dirigida en las líneas 1970…2378 de `hallazgos.md` y
  1785…2153 de `decisiones.md`); las tres correcciones de UTC de la revisión 4 (H-460, H-461, D-440) siguen en pie y
  no se repitió el patrón. Todos los commits de esta sesión llevan offset `-0500` real (`git log
  --date=format-local:'%Y-%m-%d %H:%M %z'`); el cambio de fecha 27→28 en las filas de medianoche en adelante es
  correcto (hora de Bogotá real, no UTC arrastrada).
- Datos personales: no se encontraron nombres de usuario, teléfonos ni cédulas en el rango revisado (H-472 usa
  nombres de **tiendas** — TIENDAS TOP, MAEVA SHOP, PERLAZA SHOP, Discomercial —, no de personas; consistente con el
  uso ya aceptado de nombres de tienda en H-457/H-461).
- Rangos de ID (README): ninguno de los actores de esta sesión se salió de su rango reservado; verificado uno a uno
  contra la tabla (orquestador-noche-27 ampliado a H-485…H-494/D-465…D-474, agente-verif-3 H-495…H-499/D-475…D-479,
  agente-ranking-4 H-500…H-504/D-480…D-484, agente-vlm H-505…H-509/D-485…D-489 completo, agente-ux H-510…H-514/
  D-490…D-494 completo).

## 2. Tabla de notas

| # | tipo | dónde | qué | por qué importa | propuesta |
|---|---|---|---|---|---|
| 1 | contradicción de cifras | `docs/evidencia/2026-09-28-supplier-identity-v2.md:179,181` (23:16, = H-456) frente a `:283` (23:54–23:56, tabla del ajuste de diciembre-2023, citada por H-458 y `cronologia.md:371`) | La misma magnitud («`sg-v2` del 27, sin ajuste» frente a `cv2.7`) se mide dos veces con resultados distintos sin nota: **4,062 clústeres bajan de k / 2,129 llegan a k = 1** (23:16) vs **4,068 / 2,131** (23:54–23:56, re-medido como línea base de la tabla del ajuste). H-458 arrastra la segunda cifra («bajan de k 4,059 clústeres **en vez de 4,068**») y la cronología (`:348` con 4,062, `:371` con 4,068) reproduce las dos sin reconciliarlas. | El mismo archivo **sí** explica una deriva de magnitud parecida dos líneas más abajo (línea 293: «frente a los 86 enlaces de §4 (23:16), el `sg-v2` del 27 tiene hoy 87 porque…»), pero no dice nada sobre el salto de 4,062→4,068 / 2,129→2,131. Sin esa nota, un lector no sabe si es deriva de datos (probable: loader en daemon, catálogo creciendo) o un error de la segunda medición. | Añadir una línea junto a la tabla de la 283 («deriva de datos entre las 23:16 y las 23:54, mismo motivo que los 86→87 enlaces») o, si se prefiere, remedir H-456 al mismo instante que la tabla del ajuste para que quede una sola cifra citable. |
| 2 | documento de fase desactualizado | `docs/ui-v2.md:275,385-386`; `docs/winners-v2.md:613` (encabezado §14) | Ambos documentos siguen diciendo que la vista por defecto de `/v2/ganadores` es «Lista del tester» (`ui-v2.md:275`: «la vista de siempre, por defecto»; `:385-386`, dentro de la revisión UX: «**No se tocó**… Cuál vista carga por defecto») y que el explorador `sat-v1` es solo «propuesta» (`winners-v2.md:613`: «(**propuesta**, D-420…D-429)»). Pero **D-470** (vigente, orquestador-noche-27, 02:53) cambió el valor por defecto al explorador «hasta 2» y ya está fusionado (`7e1250b`/`40144f5`, 02:57–02:58); el propio código lo confirma (`frontend/src/views/v2/WinnersV2.jsx:102-103`: «// D-470: default '2' (the explorer, "hasta 2")»). Además `winners-v2.md` ya fue tocado una vez más después de que D-397 (23:19) adoptara el explorador como vigente (commit `29d659c`, 00:55, §12.9.1) sin corregir el encabezado de §14. | Es justo lo que pide el encargo: un documento de fase que no refleja lo fusionado. Alguien que lea `ui-v2.md` ahora mismo entendería que el comportamiento por defecto de la página sigue siendo el de antes, cuando ya cambió en `desarrollo`. | Actualizar `ui-v2.md:275` («la vista de siempre, por defecto» → «desde D-470, el explorador "hasta 2"; `?vista=tester` abre la lista de siempre») y `:385-386` (mover ese punto de «no se tocó» a «resuelto por D-470», o borrarlo); cambiar `winners-v2.md:613` de «(**propuesta**, D-420…D-429)» a «(D-420…D-429, vigente para `cv2.8` por D-397/D-470)». |
| 3 | propuesta ya ejecutada sin decisión de adopción | `docs/bitacora/decisiones.md:2150-2153` (D-441) | D-441 sigue con **«Estado: propuesta; sin fusionar, sin push»**, pero `cronologia.md:399` (03:05) confirma que `fix/listing-kind-4` se fusionó y `cronologia.md:400` (03:10) que `normalize_products --only-missing` (higiene h3) ya corrió sobre **todo el catálogo** — exactamente lo que D-441 proponía. Es el mismo patrón que D-440 (mismo autor, misma noche), que sí recibió una decisión explícita de adopción (D-394); D-441 nunca la recibió. | El registro de decisiones queda describiendo como pendiente algo que ya es efecto en `mse_dev`; alguien que filtre por «vigente» se lo saltaría creyendo que la higiene h3 sigue sin aplicar. | Añadir una línea de adopción (dentro de D-470 o un D-471 nuevo: «D-470(2) implementada; D-441 fusionada 03:05, `normalize_products` aplicada 03:10») y cambiar el «Estado» de D-441 a «vigente (fusionada, aplicada)». No se edita D-441 directamente (es de otro agente); que lo haga el orquestador. |
| 4 | propuesta adoptada en la práctica sin decirlo | `docs/bitacora/decisiones.md:2074` (D-475) frente a `:2107-2110` (D-469) | D-475 («se implementa la sub-cola `verif:nbr`… se recomienda `--verif-nbr-visual 3 --verif-nbr-title 3`») sigue marcada «(propuesta)» y el lint la señala huérfana. Pero D-469 (vigente, 02:30) ya configura `verif:nbr` con parámetros concretos para el top-100 de `cv2.8` (`--verif-nbr-visual 5 --verif-nbr-title 5 --verif-per-candidate 22`, K = 5 en vez de K = 3), es decir, adopta el mecanismo de D-475 con otro valor de K, sin citar su ID. | Cifra la misma trampa que el punto 3, a menor escala: una propuesta que en los hechos ya se usó (con ajuste) queda huérfana para cualquier lectura automática o manual por ID. | Añadir «(adopta D-475, con K = 5 en vez de 3)» al cuerpo de D-469, o poner el estado de D-475 en «adoptada parcialmente por D-469». |
| 5 | estado desfasado | `docs/bitacora/estado-actual.md:1-32` | Sigue fechado «2026-09-27 23:12» (la propia hora a la que la revisión 4 lo reescribió) y describe solo 4 agentes en curso (`agente-bandas-3`, `agente-ui-filtros`, `agente-proveedores-2`, `agente-ranking-3`) que llevan fusionados desde hace horas; no menciona `ranking-v3` fusionada (D-395), `sg-v2` adoptada con el ajuste de diciembre-2023 (D-399/D-434), `bands-v4pg` (D-398), el explorador como vista inicial (D-470), la higiene h3 (D-441/D-470(2)), la auditoría de recobrado (D-467/D-468), `verif:nbr` (D-469) ni el juez visual local (D-485…D-489). Casi 4 horas de trabajo (23 commits de fusión) no están reflejadas. | Es el primer documento que el README (§1, paso 2) manda leer al retomar la sesión; con esta foto, cualquiera creería que solo hay 4 ramas en vuelo. | Sobreescribir con la foto de las 03:10 antes de cerrar la sesión o de entregar el informe al dueño (no es edición ajena: el propio README dice que este archivo se sobreescribe, D-270/§3). |
| 6 | informe del dueño con estado interno desactualizado | `docs/bitacora/informe-dia-2026-09-28.md:32-35` (bullet 4 de §1) y tabla §2, filas «Corregir la regla que fusionaba productos distintos» y «Detectar cuentas de proveedor que son el mismo negocio» | El informe se editó tres veces más (23:23, 00:33, 02:32) sin refrescar dos filas de la tabla §2: «Corregir la regla que fusionaba productos distintos (acertaba 43 %) → en construcción y medición» (bands-v4 se fusionó y decidió a las 23:46, D-398, **23 min después** de la edición de las 23:23 que dejó esa fila así, pero antes de las otras dos ediciones) y «Detectar cuentas… → hecho…; verificando los dudosos» (la verificación terminó a las 23:50/00:01, D-399/D-434, también antes de la edición de las 00:33). El bullet 4 de §1 («Cruzando esa demanda… Se está corrigiendo») usa presente continuo para algo ya decidido y ampliado (D-395 a las 23:18, D-468/D-480 a las 00:56) antes de la última actualización declarada (02:32). | Es el documento que el dueño lee; decirle que algo «se está corrigiendo» o «verificando» cuando ya está fusionado y decidido subestima el avance real de la noche. | En la próxima edición del informe, cambiar esas dos filas a «hecho» (con la decisión que las cierra) y el bullet 4 a pretérito («ya se corrigió: `cv2.8` subirá esos 792 clústeres de 117 a 129, D-395»). |

## 3. Comprobaciones que no dieron hallazgo

- Cifras de `ranking-v3` (22,710 → 20,457 entregables; 792 clústeres, 117 → 129) consistentes entre H-415, H-465,
  H-466, D-393, D-395, `winners-v2.md:496`, `cronologia.md:332/342/343` y `informe-dia-2026-09-28.md:33`.
- Auditoría de recobrado (11/60, ≈ 32 %, IC 13–51 %) consistente entre H-480, `cronologia.md:376/378` e
  `informe-dia-2026-09-28.md:8-18`; la cifra «39 de 40 / 17 de 20» del informe **sí cuadra** con H-486 (top-20 19/20 +
  puestos 21–2,000 20/20 = 39/40; puestos 2,001–22,710 17/20): es una agregación correcta de dos estratos, no un dato
  suelto.
- Acuerdo Sonnet/Opus (54/58 = 93.1 %) consistente entre H-485 y D-466.
- Rangos de ID de esta sesión: ningún actor se salió de su rango reservado (detalle en §1).
- No se detectó ninguna propuesta que repita algo ya denegado (orden estable del scraper, acelerar la pasada,
  `UPDATE`/`DELETE` masivo, exportar la sesión de Dropi, propagación kNN de conceptos finos, prompt `pj-v1`).
- `.claude/HANDOFF.md` (00:12) se declara «intermedio, sesión aún viva, se reescribe al cerrar»: queda desfasado
  frente a lo que pasó después (ranking-v3-demanda, `verif:nbr`, juez visual, UX, higiene h3), pero es el
  comportamiento esperado de un traspaso intermedio (mismo criterio que la revisión 4 dio como «baja prioridad»); no
  se repite aquí como hallazgo nuevo, solo como recordatorio para el cierre.

## 4. Nota de cronología

Fila sugerida (no se añade en este commit; el encargo pide tocar solo este archivo):

`| <hora de date> | agente-revisor-bitacora | Revisión de bitácora 5: contradicción de cifras de sg-v2 sin explicar (4,062/2,129 vs 4,068/2,131 para la misma línea base), ui-v2.md/winners-v2.md sin reflejar D-470 (vista inicial) ni D-397 (explorador vigente), D-441 y D-475 ya ejecutadas/adoptadas en los hechos sin decisión formal, estado-actual.md desfasado ~4 h, informe-dia con dos filas y un bullet en presente cuando ya está decidido. | [evidencia](../evidencia/2026-09-28-revision-bitacora-5.md) |`
