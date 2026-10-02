# HANDOFF · 2026-10-02 15:50 (hora de Bogotá) — intermedio, sesión viva

**Escrito por:** orquestador-02oct (Claude Opus 5.5, rama `desarrollo`). Las cifras y el porqué están en
[`docs/bitacora/`](../docs/bitacora/README.md): cronología del 2 oct, H-640…H-644, H-650…H-655, D-620…D-622 y D-630…D-633.

## 1. En una frase

**`cv2.9` está publicado** (D-633, 20:33 UTC) después de cruzar su cabeza con Dropi (H-654). Todas las ramas del 30 sep y
del 2 oct están fusionadas en `desarrollo`, sin push y con `main` intacto. No queda ningún proceso pesado vivo. El dueño
tiene que decidir sobre los insumos de Herramientas y el orden por vendibilidad.

## 2. Procesos vivos (15:50)

| Proceso | Cómo reanudar si muere |
|---|---|
| API `:8013` y web `:5187`, que sirven `cv2.9` | `iniciar.ps1 -Solo api` y luego `-Solo web`, un valor por llamada (`-Solo api,web` llega como un solo texto y no lanza nada) |
| Navegador del MCP: pestaña 0 Dropi con la sesión que el dueño inició a las 13:10; pestaña 1 la UI local | el dueño vuelve a iniciar sesión si caduca (captura como prueba) |
| Docker: `market-saturation-engine-db-1` y los contenedores de DropTools | `docker start market-saturation-engine-db-1` |

**Detenidos a propósito:**
- **Scraper:** la pasada 3 está `completo`; queda el incremental nocturno o el censo por proveedor cuando el dueño confirme.
- **Loader:** no hay JSONL nuevos.
- **Vigilante del vectorizador:** ya está corregido (H-650, D-630). Lanzarlo solo cuando haga falta vectorizar productos nuevos:
  ```
  powershell -File scripts/ops/vectorizer_watch.ps1 -StartBelowGB 50.5 -StopAboveGB 58.5 -IntervalSec 120
  ```

## 3. Hecho hoy

- **Fusiones:**
  - `fix/refresco-scorer-memoria`, `feat/vendibilidad`, `feat/muestra-votos` y `feat/tendencias`, con la migración
    `0035_merge_…` aplicada;
  - `fix/vigilante-2`;
  - `feat/tendencias-2`.
- **`cv2.9`:**
  - la cadena `scripts/ops/flujo/cadena-cv29.sh` corrió de 12:59 a 15:08;
  - faltaba la categoría de los clústeres (H-655). Se corrió `compute_category_rollup` y se repitieron tipo-v2 y vend-v1;
  - se añadió el paso 3.9 a la skill `mse-refresco`;
  - se publicó.
- **Sondas en Dropi:** 120 en total, ninguna con 429.
  - **Cabeza por vendibilidad de `cv2.8` (H-653):** 30 de 30 son de consumo personal; solo 9 son únicos de verdad y 7 son falsos únicos.
  - **Recién llegados a la cabeza de `cv2.9` (H-654):** no hay retroceso.
- **Trends:** medido en 60 candidatos más la lista manual. Solo el 10–15 % tiene una serie útil, así que queda como dato informativo en la tarjeta (D-620, propuesta).

## 4. Pendientes del dueño

1. **Insumos de Herramientas:** ¿el balde recolector, la careta, el cautín, el disco de lija y la pala cuentan como insumo
   (D-594)? Con su sí, se amplía tipo-v2.
2. **Orden por vendibilidad:** ¿se añade a la UI, combinado con el filtro de concepto y la sonda Clásica (H-653)?
3. **Censo por proveedor:** confirmar la rama del censo (DropTools) y la prueba con 3 proveedores.
4. **Meta (research 08):** quién consulta y cuántas horas; confirmar que no se automatiza; la prueba de Dropkiller.
5. **Votos:** los del dropshipper en la página del Tinder (https://claude.ai/artifact/EgcXMnPTWb5sRNtR6THFPC). Hoy hay 2
   votantes (dueño y comprador).

## 5. Ideas sin lanzar (esperan decisión o turno)

- **Aviso de precio anómalo:** p. ej. un «xiaomi redmi note 15» a 60k en `cv2.9`, cuando Dropi lo vende a 750k.
- **Trends:**
  - D-621: una segunda consulta escrita a mano para los héroes;
  - D-622: que `fetch_trends` pare tras dos 429 seguidos;
  - H-643 y H-644: verificar el artefacto de las series escasas y la temporada.
- **IDs sin escribir:** H-620…629 y D-600…609 del agente-refresco-cv29; la evidencia está en `2026-09-30-refresco-cv2.9.md`.
