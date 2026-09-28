# Revisión de usabilidad de `/v2/ganadores` para el dropshipper (agente-ux)

- **Fecha:** noche del 27 → 28 de septiembre de 2026 (horas de `date`, UTC−5). Rama `feat/ux-explorador` (worktree
  `../mse-wt-ux`, desde `desarrollo@a703d8b`), **sin fusionar ni push**.
- **BD:** `mse_dev` (docker, puerto 5434), solo lectura. Build activo: `cv2.7` (publicado). Servidores propios:
  API `py manage.py runserver 0.0.0.0:8012 --noreload`, frontend `npx vite --port 5186` con
  `VITE_API_TARGET=http://localhost:8012` (no se tocaron los de `mse-wt-saturacion` en :8011/:5184 ni los de
  DropTools).
- **IDs:** H-510…H-514, D-490…D-494 (rango del agente-ux, tabla del README). D-490…D-493 son arreglos
  implementados; D-494 fue propuesta y **D-470 (orquestador-noche-27) adopta su punto (1)**: el explorador
  «hasta 2» pasa a ser la vista inicial (§9).
- **Pedido del dueño:** ver productos con pocos proveedores en Dropi (1–4, a elección del dropshipper), con
  puntaje, número de proveedores y qué tan interesante es, sin baratijas; «1 proveedor» debe leerse como
  «observado», no como una garantía (H-480, D-467).
- **Documento:** [ui-v2.md §«Revisión de usabilidad…»](../ui-v2.md).

## 1. Método

Recorrido con el MCP de Playwright de `/v2/ganadores` contra la API propia (puerto 8012): vista por defecto
(«Lista del tester»), chips del explorador sat-v1 («1 proveedor» … «hasta 4»), panel de detalle de un clúster,
ayuda desplegable, y el mismo recorrido a 390×844 (móvil). Comparación de campo a campo contra la API
(`curl`/`py -c`) para separar «se ve igual porque el dato es igual» de «se ve igual porque el formato lo
esconde» (H-512 vs. H-513).

## 2. Hallazgos (H-510…H-514) — resumen

| H | Qué | Severidad para el dropshipper |
|---|---|---|
| H-510 | El `<nav>` compartido por toda la app fuerza scroll horizontal de la página entera en móvil (`scrollWidth` 1152 px a 390 px de viewport); no es específico de esta página (comprobado también en `/overview`) | Alta: la página no se usa en el teléfono |
| H-511 | La vista por defecto («Lista del tester», lo primero que se ve) no tenía las traducciones que ya tiene el explorador sat-v1: `excluido: precio_bajo` crudo, «sin dominio», «1 proveedor» sin «visto»; el panel de detalle decía «verificado» junto a duplicados posibles al 90 %+ sin fusionar | Alta: falla la prueba de «se entiende en 10 segundos» y roza la honestidad pedida por el dueño (D-467) |
| H-512 | El puntaje ★ de la vista por defecto se redondeaba a 2 decimales; en `cv2.7` las primeras ~20 tarjetas por puntaje se ven todas «★1,01» aunque el valor real varía (1,0105–1,0138) | Media: parece que el orden no sirve de nada |
| H-513 | El empate de `score_m` del explorador sat-v1 en la cabeza (`3.5301` idéntico en los 15 primeros de `ordering=score_m`) es real, no de formato (coherente con H-483/H-501) | Informativo: no se tocó, es del ranking |
| H-514 | Candidato #1 por puntaje de `cv2.7` es una fila de prueba («prueba 4 duplicación», foto = logo «GGP»); varias tarjetas de la cabeza usan banners promocionales como foto | Media-alta: primera impresión de la lista es ruido, no producto |

Detalle completo de cada hallazgo (evidencia citada línea a línea): `docs/bitacora/hallazgos.md` H-510…H-514.

## 3. Capturas (antes / después), `docs/evidencia/ux-explorador/`

| # | Archivo | Qué muestra |
|---|---|---|
| 1 | `01-lista-tester-antes.jpg` | Vista por defecto, 1366 px, antes: 4 tarjetas con «★1,01» idéntico, «excluido: precio_bajo» crudo, «sin dominio»; tarjeta #1 = «prueba 4 duplicación» (logo GGP) |
| 2 | `02-card-completa.jpg` | Página completa (24 tarjetas): banners promocionales como foto en #9/#10 («uro gomitas», «oro liquido capilar»); filas 13–24 con imagen vacía porque el `loading="lazy"` no llegó a disparar en la captura de página completa (falso positivo: confirmado en #3 que cargan al hacer scroll de verdad) |
| 3 | `03-scroll-imagenes.jpg` | Scroll real (no captura de página completa): las fotos de las filas 13–24 sí cargan; descarta H-510-bis (no hay fotos rotas, solo el artefacto de captura) |
| 4 | `04-movil-390-lista-tester.jpg` | 390 px, antes: `nav` cortado a la derecha y scrollbar horizontal visible al pie de la página |
| 5 | `05-hasta-2-antes.jpg` | Chip «hasta 2», 1366 px: productos reales (relojes, termo, multiherramienta), ★3,53 en las 4 primeras (empate genuino, H-513) |
| 6 | `06-detalle-antes.jpg` | Panel de detalle, antes: «PROVEEDORES 1 · verificado (Claude)» encima de «posibles duplicados fuera del clúster» al 93 %/91 %/91 % |
| 7 | `07-movil-detalle-antes.jpg` | Panel de detalle a 390 px: el contenido del panel ya era responsive; el problema es el `nav` de fondo (scrollbar horizontal visible) |
| 8 | `08-movil-explorer-filtros-antes.jpg` | Chips y filtros del explorador a 390 px: envuelven bien (`flex-wrap`); no era la causa del scroll horizontal |
| 9 | `09-lista-tester-despues.jpg` | Vista por defecto, después: ★1,014/1,013/1,012/1,012 diferenciadas |
| 10 | `10-card-detalle-despues.jpg` | Tarjetas, después: «excluido: precio bajo (baratija)», «sin categoría», «1 proveedor visto» |
| 11 | `11-detalle-vistos-despues.jpg` | Panel de detalle, después: «PROVEEDORES VISTOS» |
| 12 | `12-movil-despues.jpg` | 390 px, después: sin scrollbar horizontal de la página (`docScrollWidth` 375 ≤ 390); el `nav` scrollea solo internamente |

## 4. Medición del móvil (antes/después)

```js
// antes (04): / v2/ganadores, 390×844
{ docScrollWidth: 1152, innerWidth: 390, bodyScrollWidth: 1152 }
// causante único (los demás elementos ya cabían):
{ tag: 'NAV', cls: 'nav', w: 1152 }

// después (12): /v2/ganadores, 390×844
{ docScrollWidth: 375, innerWidth: 390, navScrollWidth: 1208 }  // el nav scrollea solo, la página ya no
// /overview, 390×844 (misma cabecera compartida, sin regresión):
{ docScrollWidth: 375, innerWidth: 390 }
```

## 5. Puntaje: formato vs. empate real

```
# vista por defecto, ordering=score, top 20 (winner_score real, no redondeado)
1.013768039 prueba 4 duplicación        # antes: "★1,01"  → después: "★1,014"
1.012735005 balinera koy koy dtj        # antes: "★1,01"  → después: "★1,013"
1.012391594 caiman mini                 # antes: "★1,01"  → después: "★1,012"
...                                      # 20 valores distintos, todos "★1,01" antes de D-493

# explorador, max_suppliers=2&deliverable=1&min_margin=20000&ordering=score_m, top 15 (explorer.score_m)
3.5301  reloj kairos dama pulso en acero
3.5301  reloj reward metal cronografo
...                                      # 15 valores IDÉNTICOS — empate real del ranking (H-513), no se tocó
```

## 6. Cambios (commits, rama `feat/ux-explorador`)

| Archivo | Qué |
|---|---|
| `frontend/src/styles.css` | `html, body { overflow-x: hidden }` (defensivo) |
| `frontend/src/views/v2/v2.css` | `@media (max-width: 700px)` para que `.nav` scrollee horizontalmente sin ensanchar la página |
| `frontend/src/views/v2/shared.jsx` | `GATE_LABEL`/`gateLabel` movidos aquí (fuente única) con `margen_absoluto_bajo` añadido |
| `frontend/src/views/v2/SaturationExplorer.jsx` | importa `GATE_LABEL` de `shared.jsx` en vez de declararlo local |
| `frontend/src/views/v2/WinnersV2.jsx` | `WinnerCard`: traduce `gate_failed`, «sin categoría», «proveedor(es) visto(s)», puntaje ★ a 3 decimales |
| `frontend/src/views/v2/ClusterDrawer.jsx` | stat «Proveedores» → «Proveedores vistos» |
| `docs/ui-v2.md` | sección nueva «Revisión de usabilidad…» |
| `docs/bitacora/hallazgos.md`, `decisiones.md`, `cronologia.md` | H-510…H-514, D-490…D-494 |

## 7. Verificación

- `npm run build` (worktree, `frontend/`): OK, sin advertencias nuevas.
- `npm test`: 9 passed (sin relación con los cambios; no hay test que fije el formato de `WinnerCard`/`ClusterDrawer`,
  se revisó a mano que ninguno referenciara los textos cambiados).
- No se tocó el backend: no aplica `py -m pytest -q tests/test_api_v2.py`.
- Consola del navegador durante el recorrido: 0 errores tras los cambios (antes, 1 error = 404 de `favicon.ico`,
  ajeno a esta revisión).

## 8. Qué falta (D-494, propuesta; punto (1) adoptado por D-470, ver §9)

1. ~~Evaluar con el dueño si el explorador sat-v1 debería ser la vista inicial~~ — **D-470 lo adopta, implementado
   en §9.**
2. Backend/datos: excluir del build publicado las filas de prueba/depuración (H-514) — D-470 (2) lo asigna al
   agente-higiene-3 (higiene h3), fuera del alcance del agente-ux.
3. Backend/modelo: más granularidad en `winner_score_v2`/`score_m` para deshacer el empate de la cabeza (H-513).
4. Backend/datos: ampliar el filtro de fotos genéricas más allá de pHash exacto (limitación ya documentada en
   `ui-v2.md`) para que los banners promocionales no queden como foto principal.

## 9. D-470: el explorador «hasta 2» como vista inicial (implementado)

- **Pedido del orquestador** (mensaje tras la fusión `0294c96` en `desarrollo`, D-470): vista inicial = explorador
  sat-v1 con «hasta 2» preseleccionado (mismo conjunto que «Lista del tester», D-397); «Lista del tester» a un
  clic y con URL directa.
- **Cambio:** `git merge desarrollo` en el worktree (fast-forward `140db70→c93f205`, sin conflictos) y luego
  `WinnersV2.jsx`: `maxSup` inicial pasa de `''` a `'2'` salvo que la URL traiga `?vista=tester` (leído con
  `useSearchParams` de `react-router-dom`, ya usado en el proyecto vía `BrowserRouter`); el chip «Lista del
  tester» sigue siendo el primero de la fila (un clic) y, al elegirlo, la URL pasa a `?vista=tester` (para
  compartir/recargar en ese estado); al volver a un chip del explorador la URL se limpia sola
  (`setSearchParams(..., { replace: true })`, sin ensuciar el historial).
- **Verificado con Playwright** (servidores propios en :8012/:5186): `http://localhost:5186/v2/ganadores` abre
  directo en «hasta 2» (captura `13-vista-inicial-hasta-2.jpg`, 18.194 productos, filtros de margen activos);
  `http://localhost:5186/v2/ganadores?vista=tester` abre «Lista del tester» directo (captura
  `14-url-tester-directa.jpg`, 49.802 ganadores, mismas tarjetas que antes de D-470); clic en «hasta 2» desde ahí
  limpia el query string de vuelta a `/v2/ganadores`.
- **Verificación:** `npm run build` y `npm test` (9 passed) en verde tras el cambio. No se tocó el backend.
- Commit: `7e1250b` (`feat/ux-explorador`, sobre `desarrollo@c93f205`).
