# Estado actual (se sobreescribe)

**Última actualización:** 2026-09-27 23:12 (hora de Bogotá) — orquestador-noche-27 (sesión autónoma noche del 27 + día del 28, Claude Opus 5.5). Traspaso operativo anterior: `.claude/HANDOFF.md` (26 sep 09:30; se reescribe al cerrar). Informe para el dueño en curso: [informe-dia-2026-09-28.md](informe-dia-2026-09-28.md) (se entrega cuando lo pida).

## Foto del sistema
- **Build publicado: `cv2.7`** (sin cambios desde el 26: 49,802 candidatos, 22,710 entregables, todos con k = 1 identidad, H-410). No se repuntúa con `b08` (D-392): todo entra en `cv2.8`.
- **Etiquetas CLAUDE: 2,600** (1,954 `claude-fable-5.1` + 646 `claude-opus-5.5` del lote `b08`, D-390; control 12/12). `b08` (verificación del top-300): 0 SAME, 4 VARIANT (H-412).
- **Datos:** `mse_dev` ≈ 194,600 productos activos (23:00); segunda pasada `deep` reanudada a las 22:17 desde `start=99720`, 0×429, fin estimado ≈ 07:00–08:00 del 28; loader en daemon. Vectorizador con el venv propio de MSE (D-391, paridad H-411) gestionado por `scripts/ops/vectorizer_watch.ps1` (pausado por memoria entre 22:57 y la primera ventana libre).
- **Recursos:** memoria comprometida 50–52 / 60.5 GB (VM de Docker 12.3 GB; contenedores de DropTools encendidos y **no se tocan**); pico de 56 GB a las 22:57 (H-274 de nuevo: un paso pesado a la vez). Disco C: ≈ 73 GB libres.

## Decisiones vigentes de la sesión
D-390 (`labeled_by`), D-391 (venv GPU propio), D-392 (`b08` entra en `cv2.8`), D-393 (`ranking-v3`: margen absoluto ≥ 20,000 COP, sin piso de precio; inventario privado visible en la UI), D-394 (higiene h2). Adoptadas de agentes: D-400, D-404, D-405, D-409 (vía D-393), D-440 (vía D-394).

## Fusionado en `desarrollo` hoy
`docs/research-06` (investigación 06: inventario privado, baratija, nombres distintos) · `fix/listing-kind-3` (higiene h2).

## En curso (agentes)
| Agente | Rama | Qué |
|---|---|---|
| agente-bandas-3 | `feat/bands-v4` | `BANDS_V4` + tests + precisión con 2,600 etiquetas + impacto (D-371) |
| agente-ui-filtros | `feat/saturacion-n` | P(S ≤ m) para m = 1…4, compuerta para k ≤ 4, API y filtros UI; señal de demanda del inventario privado (H-414) |
| agente-proveedores-2 | `feat/supplier-identity-v2` | `sg-v2`: cuentas duplicadas por catálogo compartido (H-413) |
| agente-ranking-3 | `feat/ranking-v3` | `ranking-v3` (D-393) + validación con rotación (D-405) + economía en `winners-v2.md` §12 (D-409) |

## Siguiente
1. Fusionar las cuatro ramas cuando lleguen con tests y medición.
2. Al terminar la pasada (≈ 07:30): vectorizador al día → `cv2.8` con higiene h2, `bands-v3` o `bands-v4` según la medición, `sg-v1` o `sg-v2`, `ranking-v3`, explorador por m, juez en vivo; cola `verif` más estrecha (H-412); lista del tester; `publish_build`.
3. Reintentar la alineación de `image_hashes` (18,829 filas, cayó por memoria a las 22:57) cuando haya margen.

## Pendientes del dueño
1. **Login de Dropi en el navegador del MCP** (el clasificador denegó buscar credenciales a las 22:34): regla de permiso o sesión iniciada a mano. Bloquea D-401, D-403, D-407 y las sondas de verificación contra el buscador.
2. Los de `.claude/HANDOFF.md` §6 que siguen abiertos: `UPDATE product_images` (D-184), DELETE de filas huérfanas (D-350), compactar `docker_data.vhdx`, permisos del scraper (orden estable).
