# 2026-10-05 · Competencia real en el mercado `comp-v0` (fase 2, agente-competencia)

- **Rama:** `feat/competencia` (desde `desarrollo@b472cbd`), worktree `C:/Users/guerr/Documents/mse-wt-competencia`.
- **BD:** `mse_dev` (puerto 5434). Migración `0037_market_competitors` aplicada **solo esa** (tablas nuevas
  `market_scans` y `market_competitors`; ninguna tabla existente cambia).
- **Build:** `cv2.9` (publicado), orden «éxito» `exito-v0`.
- **Hallazgos:** H-680…H-689. **Decisiones (propuestas):** D-660…D-669.
- Horas de `date` (Bogotá, UTC−5).

## 1. Buscador: qué se probó y qué se eligió

| Opción | Clave | Términos / robots | Prueba de hoy | Veredicto |
|---|---|---|---|---|
| **Brave Search API** | sí (`BRAVE_SEARCH_API_KEY`) | API oficial; desde feb. 2026 el plan gratis pasó a **5 USD de crédito al mes ≈ 1,000 consultas**, con tarjeta (anti-fraude). Guardar resultados exige un plan con derecho de almacenamiento (FAQ). | no probada (sin clave; no se leen credenciales) | **Recomendado** para la corrida automática diaria: 50 productos × 2 consultas = 100/día ≈ 3,000/mes → ≈ 10 USD/mes por encima del crédito; con 1 consulta por producto, ≈ 1,500/mes. **Pendiente del dueño.** |
| **DuckDuckGo HTML** (`html.duckduckgo.com`) | no | `robots.txt` del subdominio: `Allow: /` (el de `duckduckgo.com` prohíbe `/html` y `/lite`). Términos y Política de uso aceptable: no prohíben consultas automáticas; sí «interferir con el rendimiento del servicio». | 13:12 POST → reto anti-bots (HTTP 202 «Unfortunately, bots use DuckDuckGo too»); 13:14 GET con `curl` y UA honesto → **200, 10 resultados de Colombia** (Falabella, MercadoLibre, Locatel, Homecenter, Farmatodo, Leonisa…); 13:14 `lite` → reto; 13:28 y 13:31 corrida de prueba (`requests`, UA honesto, 1 consulta cada 3 min) → **reto las dos veces, alto por 2 bloqueos seguidos**; 13:34 una consulta de diagnóstico → reto. | **No fiable con UA honesto.** Queda como opción (`--engine ddg`) con alto automático; no se probó esquivar el reto (regla del dueño). |
| Brave web (`search.brave.com/search`), Mojeek, Startpage, Yahoo, Bing | no | `robots.txt` **prohíbe** `/search` a todos los agentes (leído 13:33) | — | Descartados. |
| Google Custom Search JSON API | sí | cerrada a clientes nuevos (anuncio de Google, 2025) | — | Descartado. |
| Bing Search API | sí | retirada el 11-08-2025 | — | Descartado. |
| Biblioteca de anuncios de Meta | — | sus términos prohíben automatizarla (dueño, 5 oct) | — | Fuera. La señal de pauta sale del píxel (§4). |
| **Resultados ya buscados** (`--engine file --serp-file`) | — | — | se usó para la medición de hoy (§5) con la búsqueda web del agente | Para medir sin buscador propio y para importar resultados de otro medio. **No es automático.** |

Fuentes: <https://brave.com/search/api/> (leída 13:10), <https://www.implicator.ai/brave-drops-free-search-api-tier-puts-all-developers-on-metered-billing/>,
<https://duckduckgo.com/terms>, <https://duckduckgo.com/acceptable-use>, `robots.txt` de cada buscador (salida en esta sesión).

## 2. Cómo se reconoce una tienda y su precio (automático, `services/competition/stores.py`)

Para cada URL de resultado (sin marketplaces, redes, Dropi ni grandes droguerías: `config.EXCLUDED_DOMAINS`), un dominio
por producto, máx. 8, respetando `robots.txt` y con 2–4 s entre peticiones:

1. URL `/products/<handle>` → `GET /products/<handle>.js`: título, precio en centavos, precio tachado, fotos. Un JSON
   con `handle` y `price` **confirma Shopify** sin más.
2. Si no, la página: Shopify si lleva `cdn.shopify.com`, `Shopify.shop`/`Shopify.theme`, `myshopify.com` o la cabecera
   `x-shopid`; entonces `GET /products.json?limit=250` (catálogo público) y se quedan los 4 productos con más palabras
   en común. Otras plataformas (WooCommerce, VTEX, Tiendanube, Wix, Jumpseller…) por sus huellas, y el precio del JSON-LD
   `Product.offers` o de `og:price:amount` / `product:price:amount`.
3. `GET /meta.json` de Shopify: país y moneda (solo cuentan precios en COP).
4. **Tiendas muertas:** Shopify responde **402** cuando la tienda está cerrada o sin pagar, y muchos dominios de
   dropshipping ya no resuelven. Se guardan como `cerrada` / `sin_dns` en `market_scans.stores`.

## 3. Precio competitivo con margen real (`services/competition/economics.py`, `econ-v0`)

Por **pedido despachado** (ya confirmado) con tasa de entrega `e`:
`π(P) = e·(P − C − F − 5 %·C − recaudo(P)) − (1 − e)·R − (CPA / 0.85 + 2,000)`.

| Supuesto | Valor | Rango en las fuentes | Fuente |
|---|---|---|---|
| Flete `F` (hasta 1 kg) | 14,000 | 10,500–15,000 urbano; 18,000–25,000 zona especial; 12,000 a Bogotá | research 06 §2.2 (H-424); Andrey Business, «Tarifas Dropi 2026» |
| Comisión de la plataforma | 5 % del costo | 3–7 % | Andrey Business, «Tarifas Dropi 2026» |
| Recaudo contraentrega | 4 % del precio, mín. 3,000 | 3–5 %, mín. ≈ 3,000 | research 06 §2.2 |
| CPA por pedido (Meta/TikTok) | 20,000 | 15,000–30,000 | research 06 §2.2; Andrey Business (ejemplo 20,000) |
| Pedidos que pasan la confirmación | 85 % | — | supuesto propio (la pauta de los cancelados la pagan los despachados) |
| Costo de confirmar | 2,000 | 1,000–5,000 | research 06 §2.2 |
| Entrega efectiva `e` | 75 % | 65–80 % con confirmación; Andrey 78–83 %; Dropi 73.2 % | research 07 §1.5; Talkyria |
| Devolución `R` | 14,000 (= flete) | 15,000–35,000; un blog dice que desde 2024 Dropi no cobra el flete de devolución contraentrega (**no verificado**) | research 06 §2.2; mcodform/talkyria (resultado de búsqueda) |
| Margen neto objetivo `m` | 20 % del precio entregado | 10–18 % intermedios, 25 % en el ejemplo de Andrey | Andrey Business |

- **Piso de equilibrio** `P₀` (π = 0) y **piso con margen** `P_m` (margen neto 20 %).
- **Precio sugerido:** con competidores, el precio …900 más alto que no pasa de su **mediana**; si queda por debajo de
  `P_m` se sube a `P_m` y la etiqueta es `margen_bajo` (aún ≤ el máximo de la competencia) o `no_rentable`. Sin
  competidores: `P_m` redondeado hacia arriba, etiqueta `sin_competidores`.
- Se devuelve también la utilidad por pedido entregado, el margen y el **CPA de equilibrio** al precio sugerido.
- Ejemplo (cálculo del módulo): costo 16,000 → `P₀` ≈ 72,400 y `P_m` ≈ 91,500 (5.7× el costo): con un CPA de 20,000 la
  pauta pesa más que el producto en los baratos. Es lo que dicen los supuestos; se cambian en `ECON_V0` sin volver a
  buscar (la API aplica la economía al leer).
- El precio sugerido del proveedor **nunca** se usa (D-472 (a)).

## 4. Píxeles de anuncios (pedido del dueño, 5 oct)

En el HTML público de la página de cada tienda hallada (la misma petición que ya se hace; nada más):

- **Meta:** `fbq(`, `fbevents.js` (`connect.facebook.net/…/fbevents.js`) o la configuración de la app «Facebook &
  Instagram» de Shopify: `"pixel_type":"facebook_pixel"` dentro de `webPixelsConfigList` (esas tiendas **no** llevan
  `fbq(` en la página: se comprobó con `innovalifestore.com`, 13:39, que tiene el píxel 2866280913750252 solo así).
- **TikTok:** `analytics.tiktok.com`, `ttq.load(` o `"pixelCode"` de la app de Shopify.
- Se guardan por competidor (`has_meta_pixel`, `has_tiktok_pixel`, `pixel_ids`) y se suman en el bloque `market`
  (`n_meta_pixel`, `n_tiktok_pixel`). Los ids sirven para ver tiendas de un mismo dueño.
- La Biblioteca de anuncios de Meta no se toca.

## 5. Medición sobre `cv2.9`, orden «éxito» (49 productos)

- **Lista:** `GET /api/v2/winners/?orden=exito&page_size=50` (API :8013, 13:12–13:19, 388 s por la RAM corta), sin el
  #38 «combo macho k-brio» (concepto `saturated`): la cola por defecto pedida por el dueño. Archivo:
  [`competencia/candidatos-cv2.9-exito50.json`](competencia/candidatos-cv2.9-exito50.json) (puesto, costo, concepto,
  marca, nivel de concepto). **Esta es la lista de productos sobre los que corrió la detección.**
- **Búsqueda:** DuckDuckGo bloqueó (§1) y no hay clave de Brave, así que la consulta principal de cada producto
  («`<título corto>` contra entrega colombia») se buscó con la herramienta de búsqueda web del agente (índice ubicado en
  EE. UU.) y se pasó al comando con `--engine file`: [`serp-websearch-b1…b4.json`](competencia/). Todo lo demás
  (lectura de tiendas, precios, píxeles, coincidencia, economía) lo hizo el comando, sin pasos manuales.
- **Comandos** (worktree, Ollama con bge-m3 levantado a las 13:27 y detenido a las 14:40; bge-m3 descargado al final de
  cada corrida):

  ```
  py manage.py fetch_competitors --candidates-file <1–30> --engine file --serp-file <serp 1–30>   # 13:43:57–14:10:21
  py manage.py fetch_competitors --candidates-file <31–50> --engine file --serp-file <serp 31–50> # 14:10:46–14:25:24
  py manage.py fetch_competitors --candidates-file <#23> --engine file --serp-file <serp> --max-age-days 0  # 14:25
  py manage.py fetch_competitors --candidates-file competencia/candidatos-cv2.9-exito50.json --refine-photos # 14:28, 14:30
  py scripts/analysis/competencia_medicion.py --candidates competencia/candidatos-cv2.9-exito50.json \
      --out competencia/medicion.md --json competencia/medicion.json                                   # 14:34
  ```

  Logs: [`run-1-30.log`](competencia/run-1-30.log), [`run-31-50.log`](competencia/run-31-50.log) (≈ 57 s por producto;
  60 + 38 búsquedas leídas del archivo, 391 + 205 peticiones a tiendas, 37 negadas por `robots.txt`, 0 bloqueos).
- **Resultado** ([`medicion.md`](competencia/medicion.md), generado por el script):

| Cifra | Valor |
|---|---|
| Productos buscados | 49 |
| Con ≥ 1 tienda que vende el **mismo** producto en COP | **6 (12 %)**: collar abrazo eterno, Well Fresh, Alpha Bites, pechera porta celular, inositol Microingredients, Effaclar |
| … con competidor **Shopify** | 5 |
| … con competidor con **píxel de Meta** | 6 (TikTok: 4) |
| Sin competidores hallados | 43 |
| Tiendas visitadas | 258 (Shopify 59; con píxel de Meta 93) |
| Tiendas **cerradas o sin DNS** | 14 (5 de las 8 de Well Fresh) |
| Precio mediano de la competencia / costo Dropi | mediana **4.75×**, p25 2.57×, p75 6.29× (n = 6) |
| Etiqueta del precio | competitivo 3 · margen bajo 1 · no rentable 2 · sin competidores 43 |

### 5.1 Ejemplos (precio de la competencia frente al sugerido)

| Producto | Costo Dropi | Competencia | Sugerido | Margen | A la mediana de la competencia |
|---|---|---|---|---|---|
| Effaclar sérum ultra 30 ml (La Roche-Posay) | 68,000 | 3 tiendas, 157,455–175,000 (píxel Meta 3) | **174,900** | 25 % | — (el sugerido es la mediana) · CPA máx. 47,921 |
| Inositol Microingredients | 15,909 | 1 tienda Shopify, 179,000 | **178,900** | 57 % | CPA máx. 85,299 |
| Alpha Bites gomas | 25,000 | 1 importador, 123,543 | **122,900** | 32 % | CPA máx. 45,274 |
| Well Fresh gotas (mal aliento) | 11,900 | 2 Shopify vivas, 69,900–79,900 (y 5 tiendas ya cerradas) | 85,900 | 20 % | a 74,900: margen 8.9 %, CPA máx. 24,271 → `margen_bajo` |
| Collar abrazo eterno | 14,900 | 1 Shopify, 67,900 (píxel Meta y TikTok) | 90,900 | 21 % | a 67,900: margen −5 %, CPA máx. 17,800 → `no_rentable` con CPA 20,000 |

### 5.2 Revisión a ojo de las coincidencias

Hoja de fotos (nuestra | competidor): [`revision-pares.jpg`](competencia/revision-pares.jpg). 13 filas `mismo`:

| # | Nuestro | Tienda | Veredicto a ojo |
|---|---|---|---|
| 12 | collar abrazo eterno | zeajewerly.com | mismo |
| 23 | Well Fresh | tiendamax.com.co | mismo |
| 23 | Well Fresh | innovalifestore.com | mismo |
| 50 | Effaclar sérum | laskin.com.co | mismo |
| 50 | Effaclar sérum | beautycalia.com | mismo (con regalo) |
| 50 | Effaclar sérum | puntoscolombia.com | mismo |
| 10 | limpiador hígado y vesícula | manteniendotusalud.com (USD) | mismo |
| 24 | KittySupps taurina | kittysupps.com (USD) | mismo |
| 25 | Alpha Bites | encarguelo.com | misma marca, otra presentación (1,500 mg frente a 1,050 mg) |
| 41 | Inositol Microingredients | lascositasdemariae.com / microingredients.com | misma marca, cápsulas frente a polvo |
| 27 | pechera porta celular | zonabiker.com.co | dudoso: chaleco porta celular, foto distinta |

- **Precisión de `mismo`:** 10 de 13 el mismo producto exacto, 2 de la misma marca en otra presentación, 1 dudoso.
- **Lo que se escapa (`parecido` que sí era el mismo):** limpiador de hígado en encarguelo.com (misma foto, pHash 20),
  Papaya Cleanse en dalaven.com (otra presentación) y el spray Timilk GumRelief en amblefy.com (pHash 32): el pHash 64
  bits no reconoce la misma foto recortada o re-renderizada.

## 6. Captura

[`competencia/ui-competencia.png`](competencia/ui-competencia.png) (14:37–14:39): tres tarjetas de `/v2/ganadores?orden=exito`
(collar, Well Fresh, Effaclar) con la línea «Competencia: N tiendas (k Shopify) a $min–$max · píxel Meta · TikTok ·
sugerido $P (margen)» y, abajo, la sección del detalle de Effaclar con cada tienda enlazada. API y web del worktree en
:8014 y :5188 (`VITE_API_TARGET`), detenidas después; `node_modules` del worktree es una unión (junction) al del
checkout principal.

## 7. Límites

- **El buscador manda.** El índice de la búsqueda web del agente está en EE. UU.: varias consultas devolvieron basura
  («gelivr gol» → fútbol; «medias terapia magnética» → «medios magnéticos» de la DIAN). Con Brave (`country=CO`) o con
  DuckDuckGo `kl=co-es` el resultado será otro; **el 12 % es una cota inferior**, no la saturación real.
- **Títulos de Dropi:** muchos son nombres internos («priv menoybiotic vil», «vysion plus privado c») que nadie busca;
  la consulta por concepto (2.ª plantilla) no se probó hoy (el archivo solo tenía la principal).
- **Lista móvil:** a las 14:36 el orden «éxito» de :8014 ya no era el de las 13:12 (13 de los 24 primeros están
  medidos): relanzar cada día busca los nuevos.
- **Economía:** cifras de blogs, no de Dropi; el CPA de 20,000 decide casi todas las etiquetas de los baratos.
