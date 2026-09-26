# HANDOFF · 2026-09-26 08:10 (hora local, UTC−5)

**Escrito por:** agente-ingenieria-2 (rama `fix/ingenieria-2`), por encargo del orquestador, con la foto de
[`estado-actual.md`](../docs/bitacora/estado-actual.md) de las **06:45** (versión de `desarrollo@90956a7`, con las cifras
exactas de la revisión de las 06:51) y los procesos observados hacia las 08:00. **Se sobreescribe** en cada cierre; lo mantiene
el orquestador (D-272). Cifras y porqués: [`docs/bitacora/`](../docs/bitacora/README.md) y
[`docs/evidencia/`](../docs/evidencia/). Empiece por la skill [`mse-contexto`](skills/mse-contexto/SKILL.md).

## 1. En una frase

`cv2.7` está publicado y es el entregable (49,802 candidatos, 22,710 entregables, π 0.69, `bands-v3`, `ranking-v2m`, juez en
vivo, repuntuado con las 1,554 etiquetas CLAUDE); la lista del tester está en `docs/evidencia/tester/cv2.7/`; corren la
segunda pasada `deep` (fin ≈ 18:30, actualizado a las 08:50 en `estado-actual.md`; decía «≈ 17:00» a las 08:10), el loader y el vectorizador; lo siguiente es vectorizar lo nuevo y construir `cv2.8`
con π ≈ 0.86 cuando termine la pasada.

## 2. Procesos vivos (observados hacia las 08:00)

| Proceso | PID | Desde | Log | Estado | Detener sin perder trabajo | Reanudar |
|---|---|---|---|---|---|---|
| Segunda pasada `deep` del scraper (venv de DropTools) | 91508 (lanzador 90304) | 06:40 | `raw_data/logs/scraper-deep-pass2-*resume.log` | reanudada desde la página ≈ 822; 805 MB privados; un bucle bash del orquestador (desde 07:41) vigila «Pasada abortada / orden_inestable / Resumen deep» | Ctrl-C / SIGTERM (`interrumpido`, reanuda desde `start`) | [`mse-scraper-dropi` §3](skills/mse-scraper-dropi/SKILL.md) |
| Loader daemon | 69340 | 25/09 22:20 | `raw_data/logs/loader-daemon-*.log` | activo, 626 MB | matarlo; procesa la cola al volver | [`mse-scraper-dropi` §8](skills/mse-scraper-dropi/SKILL.md) |
| Vectorizador en bucle (`--max-cycles 600`, venv de DropTools) | 92692 (lanzador 91220; bucle bash desde 06:40) | 06:40 | `raw_data/logs/vectorizer-night.log` | 7.0 GB privados; vectoriza lo cargado después del corte de `cv2.7` | matar el bucle; reanuda solo | [`mse-refresco` §1](skills/mse-refresco/SKILL.md) (bucle exacto) |
| Ollama | 16560 | 24/09 | — | servidor arriba; sin juez cargado (el de `cv2.7` se descargó a las 04:53, D-341) | — | — |
| MCP de Playwright (Edge) | — | 25/09 | — | sesión de Dropi en `/dashboard/search` (para sondas) | — | re-login solo con autorización del día |

Máquina (08:00): RAM disponible ≈ 0.5 GB, memoria comprometida libre ≈ 7 GB; la VM de WSL retiene ≈ 12 GB (H-219). **Disco C:
17.6 GB libres** tras la limpieza de las 08:45 (caché de pip y un log viejo; eran 9.4 GB a las 08:00, por debajo del
mínimo de D-187 (4), cuando se escribió este traspaso); la BD pesaba 19 GB.

## 3. Datos y builds

- Publicado **`cv2.7`** (05:59, D-340/D-362; repuntuado 06:39 con `b05`): universo 167,740 vendibles con corte 23:45 del 25;
  `rv2.2` 11.2 M pares; `ps2`/`psb-v2`; `bands-v3`; `sg-v1`; juez en vivo 346 pares; `ranking-v2m`, π 0.6897, `q` +1.73.
  116,310 clústeres PRODUCT (76.5 % de un listado), **49,802 candidatos, 22,710 entregables**, 0 candidatos de 2
  identidades. `cv2.5` queda `ready`. Evidencia: `docs/evidencia/2026-09-26-refresco-cv2.7.md`, `manana/winners-cv2.7-b05.json`.
- `mse_dev` **190,085 productos** (08:50; la cifra «≈ 205,000» de las 06:40 era errónea, ver `estado-actual.md`); catálogo estimado 243,200 ± 1,500 (captura–recaptura).
- Etiquetas: **1,554 CLAUDE** (b01–b05), **0 HUMAN**. Del top-100 de `cv2.7`, 1 perdió la unicidad por `b05`.
- `image_hashes`: 4,626 productos con la misma URL y pHash distintos (07:10); 250 corregidos a las 07:13 por
  `scripts/fix_image_hashes_alignment.py --apply --limit 500` (rama `fix/ingenieria-2`, H-380); el resto espera al
  orquestador.

## 4. Ramas y worktrees (08:05)

| Rama | Worktree | Dueño | Estado |
|---|---|---|---|
| `fix/ingenieria-2` | `../mse-wt-ing2` | agente-ingenieria-2 | `ranking_report --ranking` (H-375), identidades por muestra (H-373), `fix_image_hashes_alignment.py` (H-365), colas `rule:*` (D-314), lote `b06` (D-283), skills; **fusionada en `desarrollo` a las 08:34** (`fa66285`, 303 tests; cronología 08:34), tras que esta sección se escribiera «sin fusionar» a las 08:05 |

Checkout principal: `desarrollo@90956a7`; `main` intacto; nada subido a `origin`.

## 5. A medias (y cómo seguir)

1. **Segunda pasada `deep`** (fin ≈ 18:30, ver §1): al terminar, vectorizar lo nuevo con `--prefer-created-before T` y construir
   `cv2.8` con π ≈ 0.86 ([`mse-refresco`](skills/mse-refresco/SKILL.md), flags vigentes en su tabla).
2. **Lote `b06`** (D-283 + D-314): exportado por el agente-ingenieria-2 en
   `docs/evidencia/etiquetas-claude/batches/b06/` (100 `rule:PRICE_GAP` con la misma foto, 100 `rule:VISUAL_TITLE`,
   100 `rule:LOW_SIGNAL` con visual ≥ 0.68 y título ≥ 0.85), **sin anotar**. Anotarlo con
   [`mse-etiquetado`](skills/mse-etiquetado/SKILL.md) §2–§4 y medir el rescate de `PRICE_GAP` (≥ 30 % SAME/VARIANT).
3. **Hashes desalineados**: `py scripts/fix_image_hashes_alignment.py --apply` (resto de `dup`, ≈ 8,800 filas, ≈ 8 min);
   `--scope gallery` solo corrige ≈ 3 % de sus filas. Las filas huérfanas de `product_images` y el loader que no las
   borra siguen pendientes (H-380, D-350 propuesta).
4. **GPU libre:** E3 (juez con logprobs y doble orden) y E4 (reranker) sobre las 1,554 etiquetas; después, juez con
   presupuesto sobre candidatos.
5. **Tester:** entregar `tester/cv2.7/ganadores.md` cuando el dueño lo pida y recoger su veredicto («Revisión de pares»
   mide el acuerdo humano–Claude, D-194).

## 6. Pendientes del dueño

| # | Qué | Referencia |
|---|---|---|
| 1 | `UPDATE product_images …` del dominio de relleno (opcional; los lectores ya lo resuelven) y, nuevo, **borrar las filas huérfanas de `product_images`** (posiciones que ya no están en la galería: 44,239 filas de 14,296 productos a las 07:05) | D-184, H-380 |
| 2 | `.wslconfig` con memoria acotada y reclamo automático | H-219 |
| 3 | Disco: 17.6 GB libres (tras la limpieza de las 08:45; ver `estado-actual.md`) | H-279 |
| 4 | Permisos del scraper (orden estable / por proveedor / ritmo) | cronología 09:05 del 25 |
| 5 | Significado del «inventario privado» | D-313 |
| 6 | Etiquetar en «Revisión de pares» (≥ 50 pares) | D-194 |
| 7 | Push de `desarrollo` y cualquier cosa hacia `main` | D-001 |

## 7. Primeros pasos de la sesión siguiente

1. Skill `mse-contexto` §1 y comparar esta foto con la realidad (procesos, `state.json` de la pasada,
   `publish_build --list`, cronología desde las 06:45).
2. Si la pasada terminó: cobertura y corte T para `cv2.8`; si abortó: reanudar.
3. `fix/ingenieria-2` ya se fusionó (08:34, `fa66285`); solo falta borrar el worktree `../mse-wt-ing2` si sigue vivo.
4. `py .claude/skills/mse-bitacora/scripts/bitacora_lint.py` tras las fusiones.

## 8. No verificado al escribir este traspaso

- El avance exacto de la segunda pasada (página actual) y del vectorizador (pendientes): no se leyeron sus logs.
- La UI (`runserver` + Vite) no se comprobó.
