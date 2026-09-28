# Estado actual (se sobreescribe)

**Última actualización:** 2026-09-28 03:20 (hora de Bogotá) — orquestador-noche-27 (sesión autónoma noche del 27 + día del 28, Claude Opus 5.5). Traspaso intermedio: `.claude/HANDOFF.md` (00:12). Informe para el dueño: [informe-dia-2026-09-28.md](informe-dia-2026-09-28.md) (se entrega cuando lo pida).

## Foto del sistema
- **Build publicado: `cv2.7`** (49,802 candidatos, 22,710 entregables, todos k = 1). Tiene además las columnas del explorador `sat-v1` (escritas con `--explorer-only`, D-426). La API arranca en el explorador «hasta 2» (D-470).
- **Etiquetas CLAUDE: 2,658** (1,954 `claude-fable-5.1` + 704 `claude-opus-5.5`: `b08` 646 y auditoría de recobrado 58).
- **Calidad medida de la lista (`cv2.7`):** auditoría de recobrado (H-480, H-486): ≈ 32 % de los entregables tienen otra identidad con el mismo artículo no emparejada; para la regla del dueño (≤ 2 proveedores) acierta 19/20 en el top-20, 20/20 en los puestos 21–2,000 y 17/20 en la cola.
- **Datos:** ≈ 208,900 productos activos (03:10); segunda pasada `deep` en la página ≈ 3,000/4,688 a las 02:31, 0×429, fin ≈ 07:00. Loader en daemon; vectorizador (venv `.venv`) gestionado por `scripts/ops/vectorizer_watch.ps1`, relanzado a las 02:30. `image_hashes` alineados (5,295 corregidas); hashes, títulos e higiene h3 de `cv2.8` adelantados.
- **Recursos:** memoria comprometida 43–52 / 60.5 GB; contenedores de DropTools encendidos (no se tocan); `runserver :8011` y `vite :5184` del agente-ui-filtros siguen vivos (pendiente del dueño).

## Decidido para `cv2.8` (vigente)
Higiene h2 + h3 (D-394, D-471) · `bands-v4pg` (D-398) · `sg-v2` con ajuste de diciembre 2023 (D-399, D-434) · `ps2` · `ranking-v3` con margen crudo, aviso de sugerido > 5 × y desempate por demanda (D-393, D-395, D-468) · explorador `sat-v1` (D-397) · verificación del top-100 con `verif` estrecha + `verif:nbr` K = 5, anotación Opus (D-465, D-466, D-469, D-471) · lista del tester dirá «proveedor observado» (D-467).

## Fusionado en `desarrollo` esta sesión
`docs/research-06` · `fix/listing-kind-3` · `feat/ranking-v3` · `feat/supplier-identity-v2` · `feat/saturacion-n` · `feat/bands-v4` · `fix/sg-v2-dic2023` · `feat/verif-queue-2` · `feat/ranking-v3-demanda` · `feat/verif-nbr` · `exp/vlm-judge` · `feat/ux-explorador` · `fix/listing-kind-4`. Suite: 1,362 passed (03:04, rama de higiene 4).

## En curso
Nada salvo procesos de fondo (scraper, loader, vigilante del vectorizador). Siguiente: `cv2.8` al terminar la pasada (skill `mse-refresco`, agente-refresco-cv28).

## Pendientes del dueño
1. Login de Dropi en el navegador del MCP (denegado buscar credenciales, 22:34): bloquea sondas y D-401/D-403/D-407.
2. Parar `runserver :8011` / `vite :5184` del agente-ui-filtros (el clasificador se lo denegó al agente).
3. `UPDATE product_images` (D-184), DELETE de huérfanas (D-350), compactar `docker_data.vhdx`, orden estable del scraper, limpieza de ramas fusionadas de sesiones anteriores.
