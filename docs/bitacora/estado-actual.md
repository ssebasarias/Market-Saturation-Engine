# Estado actual (se sobreescribe)

**Última actualización:** 2026-09-26 09:32 (hora real) — orquestador, **parada ordenada a petición del dueño** (09:21). Traspaso operativo: `.claude/HANDOFF.md`. Informe para el dueño: [informe-dia-2026-09-25.md](informe-dia-2026-09-25.md) (entregado a las 09:32).

## Foto del sistema
- **Build publicado: `cv2.7`** (05:59; repuntuado 06:39 con 1,554 etiquetas): universo 167,740 listados vendibles antes del corte 23:45 del 25 (π = 0.69 de un catálogo de 243,200 ± 1,500); `rv2.2` 11.2 M pares; `ps2`/`psb-v2`; `bands-v3`; `sg-v1`; juez en vivo 346 pares; `ranking-v2m` con `q` recalibrada (+1.73): **49,802 candidatos, 22,710 entregables**, 0 candidatos con 2 identidades. Lista del tester: `docs/evidencia/tester/cv2.7/ganadores.md` (top-100 verificado con `b05`).
- **Etiquetas CLAUDE: 1,954** (b01…b07). Precisión de las reglas de `bands-v3` medida hoy (`precision-reglas-cv2.7-b07.md`): `VISUAL_HIGH` ACCEPT 90 % (H-393), `PHASH` 90 %, `TITLE_EXACT` 75 %, **`VISUAL_TITLE` ACCEPT 43 %** (H-390: 80,000–130,000 fusiones falsas en `cv2.7`), `LOW_SIGNAL` REJECT 96–98 %, `PRICE_GAP` misma foto REJECT 64 % (H-391). Convención D-370 (original vs réplica = DIFFERENT). `feat/bands-v4` a medias (H-400, H-401; D-371 parcial). Lote `b08` (verif top-300) exportado y sin anotar.
- **Datos:** `mse_dev` 190,085 productos (08:50) + 11 archivos `.jsonl` sin cargar (≈ 9,000). Segunda pasada `deep` **parada en la página 1,671/≈ 4,688** (35.6 %, 0×429 en todo el día); estado guardado (`cursor` 100,260), reanuda con el mismo comando. Vectorizador al día. Alineación de `image_hashes` interrumpida (idempotente).
- **Recursos:** ningún proceso vivo a las 09:23; GPU 1.2 GB; Ollama vacío; RAM del host ≈ 400–550 MB disponibles con la VM de Docker reteniendo 12 GB (H-219, confirmado 08:47); disco C: 17.6 GB libres (vhdx de Docker 234.6 GB: pendiente del dueño).

## Fusionado en `desarrollo` (25→26 sep; migraciones hasta `0024`)
`feat/claude-labels` · `feat/calibracion-etiquetas` · `feat/supplier-identity` · `fix/image-cdn-placeholder` · `feat/ranking-v2` · `fix/refresco-corte-catalogo` · `docs/claude-skills` · `docs/auditoria-pipeline-2` · `fix/refresco-2` · `feat/verif-queue` · `exp/fusion-psf2` · `feat/bands-v3` · `fix/ingenieria-2` (08:34). Investigación `docs/research/05`. Decisiones vigentes de la sesión: D-180…D-189, D-360…D-364, D-370…D-371. Sin fusionar: `feat/bands-v4` (a medias). Scraper `deep` en DropTools `feat/scraper-catalog-deep` (sin fusionar allí).

## En curso
Nada. Todo parado a las 09:22 (ver `.claude/HANDOFF.md` §2 para reanudar: loader → scraper → vectorizador).

## Siguiente
1. Reanudar loader, scraper y vectorizador; decidir con el dueño si se completa `bands-v4` antes de `cv2.8` (D-371).
2. Anotar `b08` (verif top-300) e importar.
3. Al terminar la segunda pasada: `cv2.8` (π ≈ 0.86) con `mse-refresco`, cola `verif` del top-100, exportación para el tester, `publish_build`.
4. Alineación de `image_hashes` (repetir `--apply --scope gallery`); E3/E4 con GPU libre.

## Pendientes del dueño
Ver `.claude/HANDOFF.md` §6: `UPDATE product_images` (D-184); DELETE de filas huérfanas (D-350); `.wslconfig` (H-219); compactar `docker_data.vhdx`; permisos del scraper; fusionar la rama del scraper en DropTools; «inventario privado»; etiquetar en «Revisión de pares»; decidir `bands-v4`.
