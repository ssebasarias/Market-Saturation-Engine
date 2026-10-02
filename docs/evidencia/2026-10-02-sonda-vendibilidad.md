# Cabeza de `cv2.8` por vendibilidad `vend-v1`, cruzada con Dropi (2026-10-02)

- **Quién:** orquestador-02oct (Claude Opus 5.5), rama `desarrollo`, BD `mse_dev`.
- **Sesión de Dropi:** la inició el dueño en el navegador del MCP a las ≈ 13:10. Prueba: `informe-02oct/02-dropi-sesion-iniciada.png`.
- **Pregunta:** ¿la vendibilidad `vend-v1` (H-630…H-634, propuesta) sube productos de dropshipping («venta en caliente») en vez de los de tienda de variedades? ¿Siguen siendo únicos cuando se buscan en Dropi?

## Método

1. **Selección:** `sonda-dropi-02oct/top-vendibilidad-cv2.8.sql` con [`sql_ro.py`](../../.claude/skills/mse-contexto/scripts/sql_ro.py).
   - Toma los 30 primeros de `cv2.8` por `sellability_score` dentro de la vista por defecto de la API: entregable, vigente y `type_kind` distinto de `catalog`/`insumo`.
   - Además exige 1–4 proveedores y alguna evidencia de demanda: baja de stock entre pasadas o inventario privado.
   - Salida en `top-vendibilidad-cv2.8.txt`.
2. **Sondas:** 60, dos por producto, por navegación a `/dashboard/search?search=<q>&search_type=<t>` con 9–11.5 s de espera. Se capturó la respuesta de `POST /api/products/v4/index`.
   - **Clásica** (`simple`): las 3 primeras palabras útiles del título (`title_query` de `scripts/exp/dropi_probe_plan.py`).
   - **IA** (`semantic`): una descripción genérica del concepto, escrita a mano y guardada en `plan.json`.
   - **Resultado:** 60/60 con estado 200. `X-RateLimit-Remaining` estuvo entre 42 y 50 de 50; no hubo ningún 429.
   - **Datos crudos:** `sonda-dropi-02oct/lote1.json` y `lote2.json`. Cada fila lleva `[id, cuenta, tienda, precio, stock, nombre]`.
3. **Conteo de identidades:** por producto y modo se cuentan las identidades `sg-v3` distintas de la del candidato.
4. **Clasificación:** la hizo el orquestador leyendo los títulos devueltos y tres capturas. Es una clasificación **a mano**.

## Resultado

**Composición:**
- 30 de 30 son de consumo personal o de hogar con un uso claro.
- 24 son de Bienestar o Salud (suplementos, bálsamos, colágeno, probióticos), 4 de Herramientas y 2 de Navidad.
- Ninguno es un balde, un cable, un control remoto, un cuaderno ni un repuesto.

**Posición en el orden actual:** `rank_v2` va de 54 a 36,820, con mediana ≈ 7,100; la mayoría queda muy lejos de la cabeza que ve el dueño. La vendibilidad aporta información que el orden actual no usa (correlación 0.07, informe del agente-senales).

| Clase (a mano) | n | Productos (pid) |
|---|---|---|
| **Único confirmado**: Dropi no devuelve el mismo artículo de otra identidad y el concepto no está lleno | 9 | kit reparador de bisagras (2061076), kit microinfusión capilar (2131469), bálsamo Barubt PDRN pink (2228224, **agotado**), magicrelax yesnap (2280062), afilador de cadena de motosierra (1190988), spray de algas (2039946), adhesivos para uñas mmm (2246213), Umex bálsamo (2137858), instant virgin (1565338) |
| **Marca única, concepto lleno**: nadie más vende esa marca, pero ≥ 5 identidades venden la misma función | 11 | thyroid support (2269433), testosterone 15 en 1 (2269508), mascarilla labial Glizen (2151741), Rainbow Light (2146601), Colla Smile (2181660), yeast infection (2273152), hair + Bigvital (1847935), detox digestivo (2174929), magnesio L-treonato (1656357; la IA de Dropi devolvió ruido), yacón 500 ml (2213871), luces de hada 20 m (2257581) |
| **Mismo artículo en otras identidades (falso único)** | 7 | Lingo Leap (2163428: 5 identidades venden el mismo gotero), gomas de fenogreco (1847189: GREENSOFG en ≥ 3), guantes de compresión para artritis (2253773: ≥ 6), luces cascada estrella (2271955: ≥ 3), berberina en gotas (2266875: ≥ 4 goteros genéricos), cayenne pepper (2265079: ≥ 4), saw palmetto (2162297: ≥ 6) |
| **Pocos proveedores, pero mercancía común** | 1 | multímetro digital (2125791: ≥ 7 multímetros parecidos) |
| **Dos identidades** (cuadra con el sistema o casi) | 2 | omega kids DHA (2201196: Bodega de Belleza vende el mismo), combo raches + cargador (1951497: Tienda Oshop vende un combo casi igual) |

**Capturas** (`docs/evidencia/informe-02oct/`):
- `03-unico-balsamo-pdrn.png`: un solo proveedor y **agotado**, lo que cuadra con su baja de stock de 0.98;
- `04-falso-unico-lingo-leap.png`: el mismo producto en Bodega de Belleza, Suplem, Market Latam y Botania;
- `05-concepto-lleno-guantes-artritis.png`.

## Lectura

1. **Qué productos sube:** `vend-v1` sí sube la clase de producto que el dueño llama «venta en caliente».
   - Es la misma que más votos «sí» recibió en el Tinder (Bienestar, Salud y Belleza, 31–37 %).
   - Además saca de la cabeza lo de tienda de variedades.
2. **Unicidad:** 9 de 30 (30 %) son únicos confirmados, 7 de 30 (23 %) son falsos únicos y 11 de 30 (37 %) tienen la marca única pero el concepto lleno.
   - Los falsos únicos son de dos tipos:
     - suplementos importados de marca, revendidos por varias cuentas con títulos y fotos distintos;
     - productos genéricos (goteros, guantes), donde el clúster no une las copias.
   - Con la vendibilidad como orden, la verificación de concepto (`concept_level`) y la sonda Clásica en Dropi siguen haciendo falta.
3. **Señal de demanda:** la baja de stock coincide con lo que se ve en Dropi; el bálsamo PDRN aparece agotado.
   - Pero un agotado no se puede vender hoy. Propuesta: mostrarlo como «agotado, vigilar» en vez de subirlo.

## Siguiente

- **Pendiente del dueño:** decidir si `vend-v1` entra en el orden. Propuesta del orquestador: un orden mixto que combine la vendibilidad con el filtro de concepto (`concept_level` distinto de `saturated`) y la sonda Clásica, sin quitar la vista actual.
- **Calibración:** los pesos se calibran con los votos del Tinder (D-613) cuando haya más de dos votantes.
