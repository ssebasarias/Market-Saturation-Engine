# Muestra de 200 productos para el «Tinder de productos» y análisis de los votos (2026-09-30)

- **Quién:** agente-muestra-votos (Claude Opus 5.5), rango H-635…H-639 / D-615…D-619.
- **Rama:** `feat/muestra-votos` desde `desarrollo@492b6e6`, worktree `../mse-wt-votos`. Sin fusionar ni push.
- **BD:** `mse_dev`, solo lectura (`default_transaction_read_only=on`). No se escribió nada en la BD ni se entró a
  Dropi.
- **Build:** `cv2.8` (publicado). A la vez corría el refresco `cv2.9`; todo se ejecutó con
  `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1` y con la memoria comprometida en 47–49 GB (tope pedido: 52 GB).
- **Encargo:** el dueño aprobó a las 16:09 un «Tinder de productos» multiusuario: él y varios dropshippers votan si
  cada producto es interesante para vender en dropshipping (sí / no / duda), todos sobre los mismos ≈ 200 productos.
  Así se comparan criterios, se ve en qué coinciden todos y se entrena un modelo con criterio humano. La página la
  construye el orquestador; aquí están la muestra y el análisis posterior.

## 1. Archivos

| Qué | Dónde |
|---|---|
| Muestra (200 productos, JSON) | [`muestra-votos/muestra-200.json`](muestra-votos/muestra-200.json) (204 KB) |
| Fotos (480 px de lado mayor, JPEG calidad 80) | `muestra-votos/fotos/<product_id>.jpg`: 200 archivos, 5.65 MB (media 29 KB) |
| Tablas de composición (generadas por el script) | [`muestra-votos/composicion.md`](muestra-votos/composicion.md) |
| Descartes de la selección y motivos | [`muestra-votos/seleccion-log.json`](muestra-votos/seleccion-log.json) |
| Mapa de ids de la página (copia sin editar de `productos.json` del orquestador, 16:53) | [`muestra-votos/pagina-ids.json`](muestra-votos/pagina-ids.json) |
| Script de la muestra | `scripts/analysis/votos_muestra.py` |
| Script del análisis | `scripts/analysis/votos_analisis.py` |
| Prueba con votos simulados | [`muestra-votos/prueba-simulada/`](muestra-votos/prueba-simulada/): con señal (`senal/`) y sin señal (`nula/`); en cada una, `entrada/` en los cuatro formatos de la página y `analisis/` |
| Tests (funciones puras, sin BD) | `tests/test_votos_analisis.py`: 14 tests |

Comandos exactos:

```bash
cd C:/Users/guerr/Documents/mse-wt-votos
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 py scripts/analysis/votos_muestra.py          # 16:30, 163 s
D=docs/evidencia/muestra-votos/prueba-simulada
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 py scripts/analysis/votos_analisis.py --simular $D/senal/entrada \
    --votantes 6 --senal 1 --semilla 20260930 --emb-cache <scratchpad>/emb.npz
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 py scripts/analysis/votos_analisis.py --simular $D/nula/entrada \
    --votantes 6 --senal 0 --semilla 11 --emb-cache <scratchpad>/emb.npz
E=$D/senal/entrada   # y lo mismo con nula
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 py -W ignore scripts/analysis/votos_analisis.py \
    --votos $E/individuales $E/votos-todos.csv $E/codigos.txt $E/votos-coleccion.json \
    --emb-cache <scratchpad>/emb.npz --out-dir $D/senal/analisis                         # ≈ 4 min
py -m pytest -q tests/test_votos_analisis.py                                            # 14 passed
```

## 2. Método de la muestra (`votos_muestra.py`)

1. **Universo:** clústeres de `cv2.8` con `vigencia = 'vista'`. De cada clúster se muestra un listado: el
   representante si cumple, si no otro miembro. El listado debe cumplir:
   - activo, `listing_kind = 'PRODUCT'`, visto en el censo (`last_seen_at` ≥ 2026-09-25 00:00 −05, D-566);
   - costo del proveedor (`products.sale_price`, **no** el sugerido) ≥ 1,000 COP, para dejar fuera los precios de
     relleno de 1 COP y el «envío gratis» a 500;
   - foto principal (`product_images.position = 0`) real: `photo_content` con `foto-siglip-lr-v1` e
     `is_product_photo`, sobre un embedding vigente (`stale_since` nulo, H-566).

   Además se excluye el contenido adulto, porque la página es compartida: las categorías Sex Shop, Cosmetología
   erótica y Bienestar sexual, y los títulos con «erótico», «sexual», «vibrador», etc. Quedan **131,572
   clústeres elegibles, 128,379 sin contenido adulto** (H-635).
2. **Buenos del dueño (`dueno_bueno`, 24):** se toman el listado propio de los únicos confirmados y de los héroes
   rescatados de la página «Verificación en Dropi», versión 3 (`scripts/exp/dropi_probe_page.py`). Son las listas
   CUIDADO, GADGETS y RESCATADOS, sin el «probable» 1924860 y sin los 5 corregidos por `b10` (H-595). Se añade el
   caso fijo de D-555 que no estaba en esas listas: la bolsa térmica peluche para cólicos (1941117). Son 25 y pasan
   los filtros 24: el tirador de mano con cable (2054923) tiene como foto principal `PRIVADO 3.webp`, y el detector
   la rechaza con razón.
3. **Tienda de variedades (`variedades`, 20):** títulos que **empiezan** por balde, cable, control remoto,
   repuesto, cuaderno o planeador. El cupo es parejo por término; «planeador» solo tiene 2 candidatos y el resto se
   reparte entre los términos con más candidatos.
4. **Resto estratificado (156):** selección voraz con semilla 20260930. En cada paso se sortean 400 candidatos y se
   elige el que más reduce el déficit frente a las metas de cinco estratos. Metas y restricciones:
   - **categoría:** 13 grupos, con reparto proporcional a la raíz del tamaño del universo;
   - **banda de costo:** baja < 25,000, media 25,000–60,000, alta ≥ 60,000 COP; son los terciles redondeados del
     universo (25,000 / 39,600 / 59,000);
   - **`type_kind`:** héroe 40 %, catálogo 25 %, insumo 10 %, sin medir 25 %;
   - **nivel de saturación:** la regla de la API (`sat-v1` + piso de marca, D-530/D-561), 20 % por nivel;
   - **demanda:** 35 % con `demand_units` > 0;
   - **restricciones:** ≤ 2 por identidad `sg-v3`, un clúster por grupo de tipo (≤ 5 por grupo de insumo, porque
     `tipo-v2` solo tiene 5 grupos de insumo) y un solo `title_core`.

   Los tres grupos cuentan para las mismas metas.
5. **Fotos:** se descarga la foto principal (dominio de relleno → CloudFront, con `image_url_candidates`), se reduce
   a 480 px y se guarda en JPEG calidad 80. Se descartan:
   - las que no cargan, las diminutas (< 200 px) y las planas;
   - las que repiten otra foto ya elegida: pHash ≤ 8, o coseno SigLIP ≥ 0.93 entre fotos principales.

   Si una foto falla, el candidato queda fuera y la selección sigue.
6. **Revisión a ojo:** se revisaron 4 hojas de contacto de 50 fotos, y después las 16 que entraron al rehacer la
   selección. Se rechazaron 2 fotos que el detector había aceptado (H-636, `REVISION_VISUAL` en el script):
   - el logo de Zococio (1343241, «proyector de puntos láser»);
   - una caja negra cerrada en la mano (2187998, «reloj deportivo Millonarios»).

   Se rechazan al elegirlos y no se quitan del universo, así el sorteo previo no cambia: cada rechazo cambió
   14 y 2 productos de la selección.
7. **Orden de la página:** barajado con la semilla + 1. `id` = `v001…v200` en ese orden, así los grupos no van
   juntos.

La muestra publicada es el JSON. El script la reproduce con la misma semilla solo sobre el mismo estado de la BD:
`photo_content`, `supplier_groups` y `last_seen_at` cambian con cada refresco.

## 3. Composición (tablas generadas por `votos_muestra.py`, copiadas de `composicion.md`)

Descartes durante la selección: 95. Por motivo:

| Motivo | Descartes |
|---|---:|
| grupo de tipo repetido | 60 |
| tope por proveedor | 32 |
| revisión a ojo | 2 |
| duplicado SigLIP | 1 (2125969 frente a 1945846, coseno 0.943) |

Ninguna foto falló al descargar.

**Categoría × grupo**

| categoría | n | meta | dueño | variedades | estratificado | universo |
|---|---|---|---|---|---|---|
| hogar | 25 | 25 | 2 | 4 | 19 | 23255 |
| moda | 25 | 25 | 2 | 1 | 22 | 22533 |
| belleza | 20 | 20 | 3 | 1 | 16 | 14555 |
| tecnologia | 18 | 18 | 1 | 3 | 14 | 12303 |
| deportes | 16 | 16 | 1 | 0 | 15 | 9782 |
| otros | 15 | 15 | 1 | 2 | 12 | 8630 |
| jugueteria | 14 | 14 | 1 | 2 | 11 | 7187 |
| bienestar | 14 | 14 | 5 | 0 | 9 | 7892 |
| vehiculos | 13 | 13 | 0 | 3 | 10 | 6131 |
| herramientas | 13 | 13 | 1 | 2 | 10 | 6626 |
| salud | 12 | 12 | 6 | 0 | 6 | 4967 |
| bebe | 8 | 8 | 0 | 2 | 6 | 2555 |
| mascotas | 7 | 7 | 1 | 0 | 6 | 1963 |

**Resto de estratos** (n / meta)

| Estrato | Valores |
|---|---|
| Banda de costo | baja 67/67 · media 67/67 · alta 66/66 |
| Tipo (`type_kind`, tipo-v2) | héroe 79/80 · catálogo 51/50 · insumo 20/20 · sin medir 50/50 |
| Saturación (regla de la API) | muy baja 40/40 · baja 40/40 · media 40/40 · alta 40/40 · descartable 40/40 |
| Demanda | con 69/70 · sin 131/130 |
| Variedades por término | balde 4 · cable 5 · control remoto 3 · cuaderno 3 · planeador 2 · repuesto 3 |

- Costo: mínimo 2,200, mediana 34,000 y máximo 580,000 COP.
- Verificación final:
  - las 200 fotos cargan;
  - 0 archivos repetidos por sha1;
  - pHash mínimo entre dos fotos: 14 (el umbral de duplicado es ≤ 8);
  - coseno SigLIP máximo entre dos fotos principales: 0.913 (umbral 0.93).

### 3.1 Buenos del dueño incluidos (24)

v001 umex bálsamo · v028 lector de código de barras · v029 Peti Poop · v033 Mammoth · v034 gomitas de guanábana ·
v038 filtro silencioso de acuario · v045 bolsa térmica peluche · v065 rompecabezas de metal · v066 sérum NAD+ ·
v073 espejo joyero LED · v080 extensión multicarga · v090 chaleco moldeador de brazos · v100 pato dispensador de
palillos · v108 gorra Travel Hair · v124 DermaMag · v129 Colvid · v133 spray de algas · v143 masilla de hierro ·
v157 Base Serum 10 · v158 Alpha Bites · v179 arepera 6 puestos · v181 faja Vitality · v190 KE-MA · v197 Glizen.

- 21 son héroe y 2 catálogo.
- En saturación, 21 están en «muy baja», 2 son «descartable» (Mammoth y el filtro de acuario, por la compuerta de
  valor) y 1 en «media».

### 3.2 Tienda de variedades (20)

- **Repuestos:** de guadaña, «repuesto» a secas y filamento para lápiz 3D.
- **Controles remotos:** universal de TV, de juguete para bebé y de Wii.
- **Baldes:** para hielo, plegable, trapero y de pies.
- **Cables:** USB Apple, HDMI 5 m, clutch Discover, clutch Boxer y de arranque de batería.
- **Cuadernos:** mágico, kit de caligrafía y cosido ×10.
- **Planeadores:** con agenda y semanal ecológico.

Ids y costos en el JSON (`estrato.grupo = "variedades"`, `estrato.termino`).

## 4. Formato del JSON

`{"meta": {...}, "productos": [...]}`. `meta` trae el build, la semilla, los filtros, las bandas y las metas, los
parámetros de foto, la verificación y el aviso para la página.

Cada producto trae:

- **Identificación:** `id` (`v001`…), `product_id`, `cluster_id` (de `cv2.8`).
- **Título:** `titulo` limpio (sin emojis ni códigos de referencia, en tipo oración si venía todo en mayúsculas) y
  `titulo_original`.
- **Categoría:** `categoria` (grupo del estrato) y `categoria_dropi`.
- **Costo:** `costo_cop`, el precio del proveedor.
- **Foto:** `foto` (ruta relativa a `muestra-votos/`) y `foto_url` (CloudFront).
- **Estrato:** `estrato` con `grupo`, `categoria`, `banda_costo`, `tipo`, `saturacion`, `demanda`, y `termino` o
  `nota_dueno` según el grupo.
- **Señales del build:** `senales` con proveedores, demanda, niveles de tipo, concepto y marca, compuerta,
  `sat_view_m`, precio sugerido y puntaje del detector de foto.
- **Proveedor:** `proveedor` y `supplier_id`.

## 5. Cómo se usa

1. **Página** (la construyó el orquestador, publicada a las 16:55: «¿Lo venderías?»). La tarjeta muestra solo
   foto, título, categoría y costo; `estrato` y `senales` no se muestran porque sesgan el voto
   (`meta.aviso_pagina`).
   - La página numera los productos `v001…v200` y los baraja por votante.
   - `pagina-ids.json` traduce cada id a `product_id` (`f` = `fotos/<product_id>.jpg`). Hoy coincide 200/200 con
     los `id` de `muestra-200.json`, pero el análisis usa el mapa de la página: si la página cambiara, la muestra
     no se toca.
   - La muestra quedó **congelada** a las 16:30 (D-615): el orquestador pidió no cambiar su composición.
2. **Entradas que lee el análisis** (`--votos`, uno o varios archivos o carpetas, mezclables):

   | Formato | Cabecera o forma |
   |---|---|
   | (a) CSV individual | `producto_id,producto,categoria,costo_cop,voto,ya_lo_vio_anunciado,votante,rol,experiencia` |
   | (b) CSV consolidado del dueño | `votante,rol,experiencia,producto_id,producto,categoria,costo_cop,voto,ya_lo_vio_anunciado` |
   | (c) Códigos de texto | `LV1\|alias\|rol\|exp\|v001S,v002N*,…` (S/N/D; `*` = ya lo vio anunciado), uno por votante, aunque vengan dentro de un mensaje de WhatsApp |
   | (d) JSON de la colección `votos` | documentos `{alias, rol, exp, votos: {v001: "S"}, visto: {v001: true}, total, actualizado, v: 1}`, sueltos, en lista o envueltos (`documents`/`docs` con `data`) |

   - `producto_id` es el id de la página (`v001`); también sirve un `product_id` numérico.
   - Un votante es su alias, sin distinguir mayúsculas, espacios, comas ni «|», porque el código cambia «,» por
     espacio. Si llega por dos vías (su CSV y su código) cuenta una vez.
   - Si un producto tiene dos votos del mismo votante, cuenta el último: por `ts` o `actualizado`; sin hora, el
     último leído.
3. **Análisis:**
   ```bash
   OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 py scripts/analysis/votos_analisis.py \
       --votos votos-todos.csv codigos.txt individuales/ votos-coleccion.json \
       --out-dir docs/evidencia/muestra-votos/analisis-<fecha>
   ```
   - Tarda ≈ 4 min con 100 permutaciones.
   - `--sin-modelo` no usa la BD.
   - `--roles dueno,dropshipper` deja solo esos roles.
   - Escribe `informe.md`, `metricas.json`, `consenso.csv`, `votantes.csv` y `modelo-oof.csv` (probabilidad fuera
     de muestra por producto).
4. **Lectura:**
   - **Acuerdo:** κ de Fleiss y α de Krippendorff, con las tres respuestas y con sí/no. Por debajo de ≈ 0.4 en sí/no
     no hay un criterio compartido para un único modelo (D-616).
   - **Consenso:** los «todos sí» y «todos no» son las etiquetas más limpias.
   - **Perfiles:** un votante con κ ≈ 0 frente a los demás tiene un criterio propio o vota al azar. El perfil
     incluye rol, experiencia y cuánto dice «ya lo vi anunciado».
   - **Por rol:** κ dentro de cada rol, y la mayoría de un rol frente a la de otro (¿el dueño coincide con los
     dropshippers?).
   - **«Ya lo vio anunciado»:** tasa de sí cuando lo vio o no, y fracción que lo vio por nivel de saturación del
     build. Es una señal declarada: sirve para contrastar la saturación, no como rasgo del modelo, porque no existe
     para un producto nuevo.
   - **Rasgos:** p con Holm.
   - **Modelo:** AUC con su dispersión y la permutación.
   - **Grupos de control:** `dueno_bueno` y `variedades` son la prueba directa; para el dueño no son a ciegas.

## 6. Prueba del análisis con votos simulados (H-637)

Todavía no hay votos reales: todo lo de esta sección sale de votos simulados.

**Simulación** (`--simular <carpeta>`):

- **Productos:** cada uno tiene un atractivo latente. Sube con el grupo del dueño, la saturación baja, la demanda y
  una dirección aleatoria del espacio SigLIP; baja con variedades, costo alto, insumo y catálogo.
- **Votantes:** 6, con el rol y la experiencia que pide la página (Sebas `dueno`/3, cuatro `dropshipper` y una
  `comprador`), cada uno con su sesgo y su ruido. El último, «Azar», vota al azar.
- **Votos:** los umbrales ±0.6 dan S / D / N; la cobertura es del 85–100 %.
- **«Ya lo vio anunciado»:** es más probable con saturación alta o descartable, con demanda y con experiencia.
- **Sin señal** (`--senal 0`) solo queda el ruido de cada producto.
- **Formatos:** los votos se escriben en los cuatro formatos de la página (§5) en `prueba-simulada/*/entrada/`.

**Los cuatro formatos dan el mismo análisis.** La tabla sale de un script de comprobación del scratchpad
(`comparar_formatos.py`: corre el análisis `--sin-modelo` con cada entrada y compara κ, consenso y el perfil de
cada votante). El test `test_simulated_formats_give_identical_analysis` hace la misma comprobación con 30
productos.

| caso | formato | filas leídas | sobrescritos | votos válidos | votantes | κ Fleiss sí/no/duda | κ Fleiss sí/no | consenso (todos sí / todos no / dividido) | igual a (a) |
|---|---|---|---|---|---|---|---|---|---|
| senal | (a) individuales | 1096 | 0 | 1096 | 6 | 0.2226 | 0.4132 | 12 / 13 / 102 | sí |
| senal | (b) consolidado | 1096 | 0 | 1096 | 6 | 0.2226 | 0.4132 | 12 / 13 / 102 | sí |
| senal | (c) códigos | 1096 | 0 | 1096 | 6 | 0.2226 | 0.4132 | 12 / 13 / 102 | sí |
| senal | (d) colección | 1096 | 0 | 1096 | 6 | 0.2226 | 0.4132 | 12 / 13 / 102 | sí |
| senal | los cuatro juntos | 4384 | 3288 | 1096 | 6 | 0.2226 | 0.4132 | 12 / 13 / 102 | sí |
| nula | (a) individuales | 1135 | 0 | 1135 | 6 | 0.0309 | 0.0835 | 0 / 2 / 168 | sí |
| nula | (b) consolidado | 1135 | 0 | 1135 | 6 | 0.0309 | 0.0835 | 0 / 2 / 168 | sí |
| nula | (c) códigos | 1135 | 0 | 1135 | 6 | 0.0309 | 0.0835 | 0 / 2 / 168 | sí |
| nula | (d) colección | 1135 | 0 | 1135 | 6 | 0.0309 | 0.0835 | 0 / 2 / 168 | sí |
| nula | los cuatro juntos | 4540 | 3405 | 1135 | 6 | 0.0309 | 0.0835 | 0 / 2 / 168 | sí |

El código cambia la coma del alias por un espacio. El votante es el mismo y solo cambia cómo se escribe su nombre.

**Análisis completo** con las cuatro entradas juntas (`prueba-simulada/{senal,nula}/analisis/informe.md`):

| | con señal | sin señal |
|---|---:|---:|
| Votos válidos (6 votantes) | 1,096 | 1,135 |
| κ Fleiss sí/no/duda [IC 95 %] | 0.223 [0.177, 0.270] | 0.031 [−0.003, 0.064] |
| κ Fleiss sí/no [IC 95 %] | 0.413 [0.331, 0.499] | 0.084 [−0.024, 0.189] |
| κ de «Azar» frente a la mayoría de los demás | −0.099 (los demás 0.52–0.81) | 0.011 (los demás 0.08–0.44: sin señal comparten solo el ruido del producto) |
| κ sí/no entre la mayoría de dropshippers y el dueño | 0.682 (110 productos) | 0.391 (63) |
| AUC estratos (5 × 10) ± sd entre repeticiones | 0.798 ± 0.013 | 0.502 ± 0.028 |
| AUC imagen SigLIP | 0.701 ± 0.018 | 0.513 ± 0.023 |
| AUC título bge-m3 | 0.609 ± 0.021 | 0.564 ± 0.034 |
| AUC todo (bloques 1/√dim) | 0.803 ± 0.017 | 0.490 ± 0.018 |
| Permutación del mejor conjunto (100, máximo de los 5) | «todo», p = 0.0099 | «título», p = 0.495 |
| Rasgos con p de Holm < 0.05 | 6 de 6 | 0 de 6 |
| Fracción que «ya lo vio anunciado»: muy baja → alta | 0.27 → 0.69 | (simulada igual) |

- **Recupera la señal plantada.** El modelo de imagen encuentra la dirección SigLIP (AUC 0.70), y combinar
  estratos, imagen y título con pesos por bloque no empeora a los estratos solos.
- **Sin señal no inventa nada.** Lo mejor es el título, con AUC 0.564, pero es la media de los máximos nulos
  (0.563) y el permutado da p = 0.495. Sin la permutación sobre el máximo, esa AUC parecería algo.
- **Una sola partición no basta.** La AUC varía 0.05–0.10 entre pliegues y 0.01–0.03 entre repeticiones. Por eso
  se repite 5 × 10.
- Con los votos reales, el umbral propuesto para usar el modelo en el orden es AUC p5 ≥ 0.65 y p < 0.05 (D-617).

## 7. Limitaciones

- La muestra está estratificada **a propósito**, así que no representa el catálogo. Para aplicar el modelo a todo
  `cv2.9` hay que reponderar por estrato, o al menos no leer la probabilidad como tasa real de «sí».
- `cluster_id` es de `cv2.8`. Para cruzar con `cv2.9` se usa `product_id`, que es estable.
- El detector de foto dejó pasar 2 de 216 fotos vistas (≈ 1 %). Puede quedar alguna más en el universo; la muestra
  está revisada a ojo.
- «Planeador» solo tiene 2 candidatos en el universo.
- Títulos de marca de imitación (Gucci, Adidas, Chanel, Lacoste): están en el catálogo y los votantes los juzgarán.
  La muestra no los filtra.
- Se excluyó el contenido adulto: el modelo no aprende nada de esas categorías (D-618).
- La página no exporta la hora de cada voto, solo `actualizado` por votante. Por eso «s entre votos» queda vacío y
  no se puede medir si alguien votó a la carrera.
- Los CSV identifican al votante por su alias: dos personas con el mismo alias se funden en una.
