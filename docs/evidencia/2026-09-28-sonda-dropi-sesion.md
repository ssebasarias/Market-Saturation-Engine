# Verificación de candidatos en el buscador de Dropi con sesión real (2026-09-28, 13:08–14:22)

- **Quién:** orquestador-noche-27 (Claude Opus 5.5), rama `desarrollo`, BD `mse_dev`.
- **Sesión:** el dueño abrió la sesión de Dropi a mano en el navegador del MCP de Playwright (msedge) y pidió usarla para verificar los candidatos. Prueba del panel: `informe-28/12-dropi-sesion-activa.png` (13:01). No se leyeron ni guardaron credenciales ni el estado de sesión.
- **Datos crudos:** [`sonda-dropi-28/`](sonda-dropi-28/): `lote1-cuidado.json`, `lote2-herramientas.json`, `lote3-imagen.json`, `lote4-cv28-cuidado.json`, `lote5-cv28-herramientas-hogar-tec.json` y `lote6-cv28-imagen.json`. Por consulta traen `pid` del candidato, modo, texto, `n` y filas `[product_id, supplier_id, proveedor, precio proveedor, stock, título]`. Se extrajeron del registro de la sesión con el `extract_probe.py` del scratchpad; no hay copia a mano.
- **Candidatos:** 30 del lote héroe con demanda de `cv2.7` (`informe-28/06-heroe-lote.txt`) y 40 de la cabeza por categoría de `cv2.8` (`ranking-v4f`; SQL en `sonda-dropi-28/cabeza-cv2.8-por-categoria.sql`, salida `.txt`). Categorías: Belleza, Bienestar, Salud, Herramientas, Hogar y Tecnología.
- **Scripts:**
  - `scripts/exp/dropi_probe_compare.py`: cruce con `mse_dev`, cobertura local e identidades `sg-v2`. Salida: `sonda-dropi-28/cruce-cv2.7.json`.
  - `scripts/exp/dropi_probe_summary.py`: tabla por candidato en `sonda-dropi-28/resumen-por-candidato.md`.
  - `scripts/exp/dropi_probe_page.py` y `.tpl.html`: la página para el dueño.

## 1. Qué ofrece el buscador de Dropi (H-539)

| Modo | Cómo se pide | Qué devuelve |
|---|---|---|
| Clásica | `POST /api/products/v4/index` con `search_type: "simple"`, `keywords` | hasta 60 por página (`objects` = lista); por frase casi exacta |
| IA | igual con `search_type: "semantic"` | `objects.products` (hasta 60, con `total_stock` e `image_ia`), `filters`, `clean_query`; encuentra el mismo tipo de producto dicho con otras palabras |
| Por imagen | igual con `imageBase64` (JPG/PNG ≤ 10 MB) | 20–30 productos parecidos a la foto |
| Por ID | pestaña «# ID» | no probado |

- Filtros visibles: Favoritos, Privado, **«Con órdenes»**, tipo de proveedor, rango de precio del proveedor, stock, categorías y ciudad. El orden por defecto es «Aleatorio»; la lista de órdenes no se pudo abrir.
- Cada búsqueda desde la barra de la página es **una** llamada a `v4/index`. Una recarga por URL añade 5–6 llamadas (usuario, categorías, proveedores).
- `X-RateLimit-Remaining` del navegador se mantuvo en 35–50/50 con 7–11 s entre búsquedas. A la vez, el scraper veía su propio contador (44–49/50): el cupo es por sesión.
- H-215 decía que la búsqueda simple da 0–4 tarjetas. La API devuelve hasta 60: aquel límite venía de extraer las tarjetas del DOM.

## 2. Resultado (H-540, H-541)

Tabla automática por candidato: [`sonda-dropi-28/resumen-por-candidato.md`](sonda-dropi-28/resumen-por-candidato.md), con las identidades `sg-v2` distintas de la del candidato. Veredicto a mano del orquestador, leyendo los títulos:

- **Falsos únicos (19):** el mismo producto está en varias identidades. Todos tenían `n_suppliers = 1` en el build.

  | Producto | Identidades |
  |---|---:|
  | Proyector astronauta | 42 |
  | Mini shaver | 33 |
  | Tapete antideslizante | 31 |
  | Bolso manos libres | 29 |
  | Truly | 28 |
  | Medias térmicas | 24 |
  | Vacumterapia | 21 |
  | Ultrapods | 21 |
  | Mata cucarachas | 14 |
  | Mini joyero | 13 |
  | Rainbow Light | 9 |
  | Chao Canas | 7 |
  | Ceelike | 6 |
  | Barra magnética para cuchillos (IA) | 6 |
  | Love Bombed | 5 |
  | Brasier reafirmante sin varilla (IA, mismo título) | 5 |
  | Henna para cejas | 5 |
  | Extractor de golpes | 4 |
  | Shampoo en barra | 4 |

- **Únicos confirmados (28):** una sola identidad por nombre, y la foto no trae el mismo producto de otra identidad.
  - Cuidado personal (14): Mammoth (2 cuentas Unmerco = 1), Colla Smile, umex Bálsamo, Serum NAD+ Peptide, Faja piernas hinchadas Vitality, DermaMag, Alpha Bites, Glizen, gorra Travel Hair, KE-MA, Colvid, Gummies Soursop, Magnesio + ashwagandha, Base Serum 10.
  - Herramientas y gadgets (14): filtro silencioso de acuario, lector de código de barras Bluetooth, extensión multicarga enrollable, tirador de mano con cable, esqueleto humano armable, arepera 6 puestos (ALUCASA, 2 cuentas), pato dispensador de palillos, tiras colorantes x10, rompecabezas de metal, masilla de hierro, espejo joyero LED, vaso snack dúo, spray de algas, cortador de cerámica (parecido en Unimarket).
- **Único el modelo pero el tipo saturado (5):**

  | Producto | Identidades en IA |
  |---|---:|
  | Ventilador FAN-20 | 15 |
  | Reloj GT1 | 16 |
  | Lonchera YBH-13 | 20 |
  | Set Cleanhome | 18 |
  | Matacucarachas La Patrona | 20 |

- **Únicos de nicho o insumo:** herbicidas e insumos de Zupertools (Grinot, Multiquat, Zoo-Hemostat, Katori), amarres y muelas de berbiquí de ENAVII, semillas de hostas de Decoplantas y memorias G-MASS (el dueño de la marca y 1 revendedor).
- **Sin concluir:** Fort Plus (la puntuación del nombre impide la búsqueda), Dexpar (0 resultados), edredón navideño (0), cojín de viaje, trampas para ratón y kit moldeador (se buscaron solo por IA).
- **Cobertura local:**
  - Casi todas las publicaciones que devolvió Dropi en los lotes 1 y 2 ya están en `mse_dev`: 22/23 de «chao canas», 27/30 de «rainbow light», 53/59 de «truly» y 25/26 de «medias termicas» (`cruce-cv2.7.json`).
  - Los falsos únicos no vienen de huecos del censo: el emparejamiento no une la misma marca cuando cambian la foto y el título.
- **Búsqueda por imagen:** el propio candidato aparece en 25 de 34 búsquedas. Tiende a devolver productos del mismo proveedor, por el estilo de la foto. Sirve para encontrar el mismo producto con otro título, pero no para contar competencia.
- **Frente a `concepto-v1`** (agente-concepto, `busqueda-concepto/sonda-dropi-cv2.7.md`):
  - 9/17 dentro de ±30 %.
  - Falla con marcas buscadas por su nombre: Truly 7 frente a 28, Rainbow Light 1 frente a 9.

## 3. Incidencia con el scraper (H-542)

- La tercera pasada (`scraper-deep-pass3-20260928-074953.log`) terminó a las 14:16:33 con «Página vacía en start=108480 → fin del catálogo». Iba en el 38 % de una lista que termina hacia 282,000.
- En esos minutos el navegador del MCP, con la misma cuenta, cargaba el catálogo **sin** palabra clave para la búsqueda por imagen.
- Hipótesis no probada: una carga sin palabra clave rehace el orden «Aleatorio» de la cuenta y deja vacía la página que el scraper pedía.
- Se reanudó a las 14:19 con `SCRAPER_DEEP_START=108480`. La copia previa del estado está en `raw_data/deep_state/state-pass3-corte-108480.json`, y la página 1809 trajo 54 productos.
- Desde entonces el navegador solo hace búsquedas con palabra clave mientras corre el scraper.

## 4. Tamaño del catálogo (H-543)

Consultas en `mse_dev` a las 14:05; los SQL están en el scratchpad y los resultados en la cronología.

- 229,901 productos distintos y 8,090 cuentas. 221,221 aparecieron en los últimos 7 días y 8,680 activos llevan más de 7 días sin verse.
- La lista de Dropi para Colombia acaba en ≈ 282,000 posiciones (`start_final=282240` de la pasada 2).
- Cada pasada sigue sumando productos viejos que nunca habíamos visto: +51,187 altas el 26 y +37,575 el 28 hasta las 14:05. Sus IDs están repartidos en todos los tramos.
- IDs por encima del máximo conocido: 102 el 26 y 470 el 28.
- Estimación: 280,000–320,000 productos. **No está medida.** El cuerpo de `v4/index` lleva `no_count: true`; pedir el conteo daría la cifra exacta, pero no se ha probado.
