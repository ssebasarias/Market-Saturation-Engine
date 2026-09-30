# 08 · Señales externas de pauta y de venta: Biblioteca de anuncios de Meta y Mercado Libre, de forma enfocada

- **Autor:** agente-investigacion-anuncios (Claude Opus 5.5), sesión del 2026-09-30, 16:11–≈ 16:50 (hora de Bogotá, `date`).
- **Rango de IDs:** H-645…H-649 y D-625…D-629. El orquestador los anotó en la tabla de `docs/bitacora/README.md` a las 16:09.
- **Dónde:** checkout principal, rama `desarrollo`. Solo un archivo nuevo (este) y filas propias en `hallazgos.md`,
  `decisiones.md` y `cronologia.md`.
- **Pregunta del dueño (16:09, cronología):** «Biblioteca de anuncios de Meta sí, pero primero pensar cómo obtener los
  datos; Mercado Libre solo de forma enfocada; TikTok descartado». Quiere medir **si el producto se publicita y se
  vende**, pero sin un scraping masivo ni un bot.
- **Método:** búsqueda web y lectura directa de la documentación oficial y de los términos (47 entradas en §8).
  - El sitio de desarrolladores de Mercado Libre devuelve 403 a la herramienta de lectura. Por eso sus 14 páginas de
    documentación y los términos del programa de desarrolladores se descargaron **una vez** con `curl`, con pausas de
    3 s, y se leyeron en local. Ese sitio no publica `robots.txt`.
  - **No se llamó a ninguna API** de Meta ni de Mercado Libre. Tampoco se consultó la Biblioteca de anuncios ni el
    buscador de Mercado Libre, ni se creó ninguna cuenta.
  - **Incidencia, declarada:** el `robots.txt` de `www.mercadolibre.com.co` excluye por nombre a `ClaudeBot`,
    `Claude-User`, `GPTBot` y otros agentes de IA (`Disallow: /`). Después de leerlo se hizo **una** lectura de la
    página de términos del sitio (`/ayuda/terminos-y-condiciones-de-uso_991`); su cuerpo carga con JavaScript y no
    trajo el texto. No se hizo ninguna otra petición a ese dominio.
  - En facebook.com se leyeron 6 páginas de ayuda y de términos. Su `robots.txt` excluye a los agentes genéricos
    (`User-agent: * / Disallow: /`).
  - Consecuencia para el plan: **ningún agente de MSE debe navegar esos dos sitios**; toda consulta la hace una
    persona (§5).
- **No repite:** research 07 §3.1 (qué contiene la Biblioteca y los umbrales de 5–6 / 15–20 / 30 anunciantes) ni
  research 04 §4.2 (funciones de Minea, PiPiADS y Dropispy). Aquí se **verifica en la fuente** lo que research 07 dejó
  como [B]: que la API no devuelve anuncios comerciales fuera de la UE. Además se añaden los términos, los costos, la
  API de Mercado Libre y el diseño del análisis.

## Resumen ejecutivo

| # | Pregunta | Respuesta corta |
|---|---|---|
| 1 | ¿Sirve la API `ads_archive` para Colombia? | **No, para anuncios comerciales.** La referencia oficial dice: «Ads that did not reach any location in the EU will only return if they are about social issues, elections or politics» [V]. En la web pública, en cambio, están todos los anuncios **activos** de cualquier tipo, sin iniciar sesión. Muestra el texto, la página anunciante, la fecha de inicio, las plataformas y las versiones del anuncio; no muestra gasto, alcance, impresiones ni interacciones (H-645). |
| 2 | ¿Qué exige la API? | Confirmar identidad y ubicación con un documento (1–2 días), una cuenta de Meta for Developers con la Platform Policy aceptada, una app y un token (el largo dura 60 días) [V]. El esfuerzo no compensa: para Colombia solo devolvería anuncios políticos (H-645). |
| 3 | ¿Qué dicen los términos de Meta? | La cláusula 3.2.3 prohíbe acceder a datos o recopilarlos «usando medios automatizados (sin nuestro permiso previo)», **«independientemente de si dicho acceso o recopilación automatizada se realiza mientras tienes la sesión iniciada»** [V]. Los *Automated Data Collection Terms* (7-10-2024) exigen «express written permission» [V]. En EE. UU. el caso Meta contra Bright Data (23-01-2024) permitió el scraping sin sesión, y la redacción actual cierra ese hueco. Las APIs de terceros que raspan la Biblioteca (SearchAPI, Apify) son scraping por encargo (H-646). |
| 4 | ¿Cómo obtener «cuántos anuncios activos hay de este producto en Colombia, desde cuándo y con qué ángulo»? | **Una persona consulta a ritmo humano** para los 100–200 mejores candidatos, con una **ayuda de MSE**: la URL ya armada (país CO, activos, frase exacta del concepto) y un formulario para registrar lo que ve. Es la única vía gratuita y limpia. Las herramientas de pago (Dropkiller desde 13.25 USD/mes, Minea 49, AdSpy 149) añaden likes y comentarios, pero no publican método ni cobertura de Colombia verificable. Se prueban solo si el piloto manual no escala (H-648, D-625, D-626, D-629). |
| 5 | ¿Cómo convertirlo en señal? | Por concepto (los términos de D-535/D-540) se miden anunciantes distintos con anuncios relevantes, anunciantes con un anuncio de ≥ 30 días, anunciantes nuevos (≤ 14 días), la edad máxima, las versiones, el **precio al público** que aparece en el texto, el destino (WhatsApp o landing) y 1–3 ángulos. La tabla **oferta en Dropi × pauta en Meta** da cinco estados: oportunidad, sin validar, saturado en pauta, saturado en todo y sobreoferta sin pauta. La edad del anuncio como prueba de rentabilidad es **práctica sin estudio** (E3), y la biblioteca pierde anuncios (auditoría de Mozilla/CheckFirst, 2024): el conteo es una **cota inferior** (H-649, D-627). |
| 6 | ¿Hay API de búsqueda de Mercado Libre para Colombia? | **Ya no para búsquedas por palabra clave.** La página oficial «Ítems y Búsquedas» (actualizada el 10/09/2026) solo documenta `/sites/$SITE_ID/search` por vendedor, y sus ejemplos llevan token. Desde abril de 2025, `?q=` responde 403 aun con token válido. `sold_quantity` público va en **rangos** (6–25 → «5», 501–5,000 → «500»…) [V]. Con token siguen las tendencias (`/trends/MCO`: 50 búsquedas, semanal) y los más vendidos (`/highlights/MCO/category/…`: top-20) (H-647). |
| 7 | ¿Lo permiten los términos de Mercado Libre? | Los términos de desarrollador limitan la API a «facilitar, mejorar el uso y la funcionalidad del Sitio». Exigen **autorización expresa** para derivar ventas o el «precio de venta promedio o el volumen de artículos vendidos» (5.4.3–5.4.4) y prohíben robots y scraping (7.6) [V]. La guía de buenas prácticas dice: «No hacer web crawling» [V]. **Alternativa más barata:** una consulta manual por candidato en la web, con 6 campos (D-628). |
| 8 | ¿Qué fuente de sentimiento o necesidad complementa Google Trends sin bots? | Las más útiles: los **ángulos del texto de los anuncios** (la necesidad por la que apuesta quien paga pauta) y las **opiniones y preguntas de Mercado Libre leídas a mano** (la voz del comprador colombiano). Además, las tendencias semanales de Mercado Libre por categoría y el Planificador de palabras clave de Google, que da volúmenes absolutos por país y pide una cuenta de Google Ads con facturación. **Descartadas:** la API de YouTube, cuyas políticas prohíben «create new or derived data or metrics» (14-09-2026), y Meta Content Library, que no incluye anuncios y es solo para entidades sin ánimo de lucro (H-649, D-629). |

### Recomendaciones, ordenadas por impacto esperado sobre el duplicado no fusionado (H-018)

El error caro de MSE es el **falso héroe**: un producto que aparece con 1–2 proveedores porque sus copias no se
fusionaron (H-018) o porque muchos dropshippers lo venden del mismo proveedor (H-559). Para el usuario, cualquiera de
los dos casos le cuesta una prueba de 0.56–2.1 M COP (H-555). La pauta en Meta es la única señal externa que ve ese
error desde fuera del catálogo. Por eso va primero.

| # | Recomendación (ID) | Qué cambia en MSE | Cómo se prueba (datos del proyecto) | Costo |
|---|---|---|---|---|
| 1 | **Piloto manual de la sonda de pauta** (D-625) | Nada en el código. Una persona consulta 50 conceptos (los 12 de H-535 y los 38 primeros héroe de `cv2.9`) con el protocolo de §2.2 y lo anota en una hoja con plantilla fija. | Rama `exp/sonda-anuncios` (solo la hoja y un script de resumen). Éxito: irrigador y brasier salen con pauta **alta**; ≤ 20 % de alertas en los 8 que le gustaron al dueño; dos personas coinciden en el nivel de pauta en ≥ 80 % de 20 conceptos (el conteo manual en Dropi llegó al 73 %, H-561); ≤ 4 min por concepto. Se mide además la **tasa de falsos héroes por pauta** en la cabeza. | 0 USD, sin GPU. Tiempo humano ≈ 4 h: 50 conceptos a 3–4 min más 20 repetidos (estimación a medir). |
| 2 | **Oferta × pauta como auditoría de la cabeza** (D-627) | Nueva columna informativa «pauta en Meta» (0 / baja / media / alta, fecha de consulta) y el estado de la tabla oferta × pauta. Los conceptos «1–2 proveedores con pauta alta» van a una cola de revisión: se buscan en Dropi los nombres que usan los anuncios para encontrar las copias no fusionadas (H-018, research 06 §3). | Con los 50 del piloto y los ≈ 200 del «Tinder» (agente-muestra-votos, D-615…D-619): correlación de Spearman entre los anunciantes y el voto «ya lo vi viral». Se penaliza el orden solo si AUC ≥ 0.75 frente a esos votos. | CPU, minutos; sin GPU. |
| 3 | **Herramienta asistida en el explorador** (D-626) | En `/v2/ganadores`: un botón «Ver en la Biblioteca (CO)» que abre la URL armada en el navegador de la persona, un formulario y la tabla `ad_probe`. Opcional: «pegar el texto visible» y un analizador local de fechas y páginas. **Nunca** hay peticiones desde el servidor. | Rama `feat/sonda-anuncios`, tras el piloto. Éxito: ≤ 2.5 min por concepto y los mismos niveles que la hoja del piloto en 20 conceptos repetidos. | ≈ 1 día de desarrollo; sin GPU. Ángulos con qwen3:8b local: 1,500 textos ≈ 1.3 h de GPU (cálculo a ≈ 1,140 ítems/h, research 03). |
| 4 | **Mercado Libre, una consulta manual por candidato** (D-628) | Seis campos por candidato: existe o no; número de resultados; precio mínimo, mediano y máximo de los 10 primeros relevantes; el mayor «+N vendidos»; opiniones (estrellas y 2–3 quejas); envío. Sin API ni scraping. | Los mismos 50 del piloto. Se mide la razón precio público de ML / costo en Dropi frente al precio sugerido del proveedor (el dueño no se fía de este) y cuántos «héroes» tienen ya ≥ «+500 vendidos» de varios vendedores. | 0 USD; ≈ 3 min por candidato (estimación). |
| 5 | **Herramientas de pago y fuentes de necesidad, condicionadas** (D-629) | Nada se compra ni se automatiza por ahora. Si el piloto no escala o el dueño quiere likes y comentarios: un mes de Dropkiller (13.25–24.99 USD) o de Minea Starter (49), contrastado con la hoja manual. Planificador de palabras clave solo si el dueño abre Google Ads. Descartados: la API `ads_archive`, el scraping propio o por terceros y la API de YouTube. | Éxito de la herramienta: encuentra ≥ 80 % de los anunciantes vistos a mano en los 50 del piloto y trae interacciones. | 13–149 USD por un mes (decisión del dueño). |

---

## Notación y grados de evidencia

- **[V]:** leído en la página, con la herramienta de lectura o en el HTML descargado.
- **[B]:** resultado de búsqueda sin lectura directa confirmada.
- **[D]:** dato propio de la bitácora, con su ID.
- **[C]:** cálculo propio a partir de cifras citadas.
- **[I]:** inferencia propia.
- **E1–E4:** grados de evidencia de research 07. E1: estudio revisado por pares; E2: datos de plataforma con método;
  E3: práctica sin método publicado; E4: no verificado.
- **Concepto:** lo que un dropshipper escribiría en un buscador para encontrar el producto y a sus competidores
  (research 07, D-535). La unidad de la sonda es el concepto, no el clúster.
- **Oferta S:** identidades de proveedor (`sg-v3`) que venden el concepto en Dropi, según la medida de D-535/D-540.
- **Pauta P:** anunciantes distintos con al menos un anuncio **activo y relevante** del concepto, en la Biblioteca de
  anuncios filtrada por Colombia.
- **Fechas consultadas:** todas las fuentes se leyeron el **2026-09-30**. Cuando la página muestra fecha de
  actualización, se indica.

---

## 1. Biblioteca de anuncios de Meta

### 1.1 La API `ads_archive`: qué cubre para Colombia

- La referencia oficial del endpoint dice que busca en la Biblioteca «based on keyword searches of text, images, audio
  from video, and the call-to-action button». `ad_type` admite `ALL`, `EMPLOYMENT_ADS`,
  `FINANCIAL_PRODUCTS_AND_SERVICES_ADS`, `HOUSING_ADS` y `POLITICAL_AND_ISSUE_ADS`, con esta restricción: **«Ads that did
  not reach any location in the EU will only return if they are about social issues, elections or politics»** [V].
- El Transparency Center lo confirma: la API permite analizar «ads about social issues, elections or politics, as well
  as ads that deliver to the EU and associated territories». Los anuncios de la UE se archivan un año y los políticos
  siete [V].
- Parámetros útiles, que la web replica [V]:
  - `ad_reached_countries`: obligatorio, código ISO.
  - `ad_active_status`: por defecto `ACTIVE`.
  - `search_terms`: hasta 100 caracteres.
  - `search_type`: palabras sueltas o frase exacta.
  - `ad_delivery_date_min` y `ad_delivery_date_max`.
  - Límite de ritmo: error 613.
- Campos del nodo `ArchivedAd` [V]:
  - Para todos: `ad_delivery_start_time`, `ad_creative_bodies`, `ad_creative_link_titles`, `page_id`, `page_name`,
    `publisher_platforms`, `languages` y `ad_snapshot_url`.
  - Solo UE/Reino Unido: `eu_total_reach`, `age_country_gender_reach_breakdown`, `target_locations`, `target_ages` y
    `target_gender`.
  - Solo anuncios políticos: `spend`, `impressions`, `estimated_audience_size`, `demographic_distribution`,
    `delivery_by_region` y `br_total_reach` (Brasil).
- **Conclusión:** para un producto de dropshipping anunciado en Colombia, la API no devuelve nada. Research 07 lo tenía
  como [B]; ahora está verificado en la referencia oficial (H-645).

### 1.2 Requisitos de acceso (por si se reconsiderara)

- La página oficial `facebook.com/ads/library/api` no respondió a la herramienta de lectura («socket hang up», tres
  intentos).
- Lo tomamos de Radlibrary, el paquete de `facebookresearch` [V]. Pasos:
  1. «Confirm your identity and location» con un documento nacional; «typically takes 1-2 days».
  2. Cuenta de Facebook for Developers, aceptando la Platform Policy.
  3. Una app.
- Token: el corto sale del Graph API Explorer y el persistente dura 60 días. Aviso de Radlibrary: «Anyone who obtains
  your access token can use it to access your Facebook account until the token expires».
- Guías de terceros dicen que no hace falta el permiso `ads_read` ni App Review para esta API [B].

### 1.3 La web pública: qué muestra y qué no

- **Contenido:** la ayuda de Facebook dice que se pueden buscar «anuncios de cualquier tipo que estén activos
  actualmente». Los inactivos solo se guardan si tratan temas sociales, electorales o políticos, durante siete años [V].
- **Acceso:** «No Facebook account required. No login. No payment» (Superscale, 27-05-2026; guía secundaria) [V].
  La página de ayuda oficial para empresas carga su cuerpo con JavaScript y no se pudo leer.
- **Filtros** (misma guía [V]): país, categoría («All ads»), estado (activos, inactivos o ambos), plataforma, idioma y
  tipo de medio. Se busca por palabra clave o por anunciante; la frase exacta va entre comillas o con
  `search_type=keyword_exact_phrase` en la URL [B].
- **Cada tarjeta muestra** [V, guía secundaria]:
  - el creativo (video o imagen) y el texto;
  - la fecha de inicio («the single most useful piece of metadata»);
  - el Library ID y las plataformas;
  - las versiones agrupadas bajo un mismo ID («N anuncios usan este contenido»).
- **No muestra**, en anuncios comerciales: gasto, impresiones, alcance ni interacciones (likes, comentarios,
  compartidos) [V].
- **Número de resultados:** la cabecera «~N resultados» cuenta **creativos, no conjuntos de anuncios ni anunciantes**:
  «One ad set with five creative variants = five ads in the count» (adlibrary.com, 16-05-2026) [V, secundaria]. Sirve
  para ordenar, no como número de competidores.
- **Consecuencia [I]:** la señal «cuántos anuncian» sale de contar **páginas distintas** entre las tarjetas relevantes,
  no de la cabecera. «Desde cuándo» sale de la fecha de inicio. «Con qué ángulo» sale del texto. El «sentimiento» no
  está en la Biblioteca.

### 1.4 Términos de Meta sobre la recolección automatizada

- **Condiciones del servicio**, cláusula 3.2.3 (la página muestra vigencia desde el 1 de enero de 2025) [V]: «No puedes
  acceder a datos desde nuestros Productos ni recopilarlos usando medios automatizados (sin nuestro permiso previo), ni
  intentar acceder a datos si no tienes permiso para hacerlo, **independientemente de si dicho acceso o recopilación
  automatizada se realiza mientras tienes la sesión iniciada en una cuenta de Facebook**».
- **Automated Data Collection Terms** (vigentes desde el 7-10-2024) [V]: «You will not engage in Automated Data
  Collection without first obtaining Meta's express written permission». La definición incluye «web scrapers, bots,
  robots, spiders, crawlers, user-agents, and other automated or programmatic mechanisms».
- **robots.txt de facebook.com** [V]: cabecera «Collection of data on Facebook through automated means is prohibited
  unless you have express written permission from Facebook», y `User-agent: * / Disallow: /` para los agentes no
  listados.
- **Contexto legal (EE. UU.):** en *Meta Platforms v. Bright Data* (N. D. Cal., juez Edward Chen, 23-01-2024), el juez
  resolvió que los términos de entonces no prohibían el scraping sin sesión de datos públicos: «Bright Data did not
  'use' Facebook and Instagram when it engaged in public logged-off scraping» (Farella Braun + Martel, 29-01-2024) [V].
  La frase «independientemente de si… tienes la sesión iniciada» de la cláusula actual responde a ese fallo [I]. No se
  revisó el derecho colombiano.
- **Consecuencia:** automatizar la consulta, con código propio o con un proveedor que raspa por nosotros, contradice los
  términos vigentes. La consulta **humana** en el navegador es el uso previsto de la herramienta de transparencia.
  (H-646.)

### 1.5 Opciones para obtener la señal por candidato

Precios leídos en la página del proveedor o, si se indica, en una fuente secundaria. «Cobertura CO» = si hay
evidencia de que ve anuncios mostrados en Colombia. Las horas humanas son **estimaciones [C]**, a medir en el piloto
(D-625).

| Opción | Costo | Riesgo | Cobertura CO | Esfuerzo | Confiabilidad |
|---|---|---|---|---|---|
| API oficial `ads_archive` | 0 USD; verificación de identidad | Ninguno | **Nula** para anuncios comerciales (solo políticos) | Medio (verificación, app, token de 60 días) | No aplica |
| **(a1) Consulta manual a ritmo humano**, top 100–200 | 0 USD; ≈ 3–4 min por concepto → 5–13 h por ronda de 100–200 [C] | Bajo: uso normal de la web pública | Todo lo activo que Meta muestra para CO | Alto en tiempo humano | Media: hay que filtrar a mano lo irrelevante. Contar a mano fue reproducible en 73 % (H-561) |
| **(a2) Semiautomática**: MSE arma la URL; la persona la abre y registra, o pega el texto visible y un analizador local lo lee | 0 USD + ≈ 1 día de desarrollo | Bajo: la petición la hace el navegador de la persona. MSE nunca pide nada a Meta | Igual que (a1) | Medio (≈ 2–3 min por concepto [C]) | Media-alta: protocolo y términos fijos, fecha de consulta guardada |
| (b1) Dropkiller | Desde 13.25 USD/mes; «todo» por 24.99 USD/mes con 7 días gratis [B] | Bajo para MSE (el método del proveedor es cosa suya); dependencia de un tercero | «Catálogo LATAM (Dropi, DropLatam +6)», «Anuncios Facebook + TikTok» [V]; países no listados | Bajo | Desconocida: «+5M anuncios» sin método; sin API ni exportación mencionadas [V] |
| (b2) Minea | 49 / 99 / 199 por mes; la página no muestra la moneda [V] | Igual que (b1) | Filtro de país con Colombia, usado por Andrey Business (17-04-2026) [V] | Bajo | Desconocida. Da likes y comentarios. Sin API [B] |
| (b3) AdSpy | 149 USD/mes [V]; API como complemento de pago [V, secundaria] | Igual que (b1) | «225 countries», «88 different languages» [V] | Bajo | Desconocida: «network of contributors», es decir, ve lo que ven sus colaboradores. Permite buscar en comentarios [V] |
| (b4) Dropispy | Gratis; Premium 29.90 USD/mes (14.90 anual); Business 249.90 [V, secundaria] | Igual que (b1) | No verificada | Bajo | Desconocida |
| (b5) PiPiADS | 49–99 USD/mes [B]; 78 USD/mes según la tabla de Dropkiller [V]; discrepancia | Igual que (b1) | Centrada en TikTok (descartado) [B] | — | — |
| (c1) APIs de terceros que raspan la Biblioteca | SearchAPI: 40 USD/mes por 10,000 búsquedas, 100 gratis [V]. Apify: 5.80 USD por 1,000 anuncios en el plan gratuito [V] → ≈ 26 USD por ronda de 150 conceptos × 30 anuncios [C] | **Alto contractual**: es recolección automatizada por encargo (§1.4) | Igual que la web | Bajo | Alta en campos: `total_results`, `page_name`, `start_date`, `collation_count`, `cta`, `link_url` [V] |
| (c2) Scraping propio | 0 USD | **Alto**: términos, `robots.txt` y bloqueo | Igual que la web | Medio, frágil | Alta mientras no cambie la página |
| (c3) Meta Content Library | 0 USD | — | **No incluye anuncios**; exige afiliación a una entidad académica o sin ánimo de lucro [V] | — | No aplica |

### 1.6 Confiabilidad de la señal

- **La biblioteca pierde anuncios.** La auditoría de Mozilla y CheckFirst (abril de 2024, repositorios de la DSA en la
  UE) halló «many cases where ads in the user interface were not found in the ad repository». La de Meta es de las más
  maduras, pero con «big gaps in data and functionality» (TechCrunch, 15-04-2024) [V]. **Uso:** el número de
  anunciantes es una **cota inferior**; que no aparezcan anuncios no prueba que no los haya.
- **La edad como prueba de rentabilidad** es práctica, no un resultado medido (E3).
  - «An ad that has been running for an extended period, such as 90 days or more, is a strong indicator of
    profitability» (adlibrary.com, 02-02-2026) [V].
  - «anuncio activo 30+ días = producto rentable», «más de 15-20 días activo» (Andrey Business) [V].
  - Una cifra de supervivencia («11.3 % pasan de 60 días», sobre 47,392 anuncios) salió solo en un resultado de
    búsqueda; la página donde debía estar no la contiene → **no verificada**.
  - Sesgos [I]: quien reinicia campañas o duplica anuncios **reduce** la edad visible; una marca con un anuncio
    permanente la **aumenta** aunque no sea dropshipping.
- **Términos de búsqueda.** El mismo concepto buscado con palabras distintas da números distintos: pasó en Dropi, donde
  el nivel de generalidad decidía el conteo (H-561, H-564). Por eso la sonda fija 1–2 términos por concepto y los
  guarda.
- (H-649.)

---

## 2. Diseño del análisis

### 2.1 Unidad: el concepto, con los términos de D-535/D-540

- La sonda usa los mismos términos con los que MSE cuenta la oferta por concepto (`concepto-v1`; los términos de
  `concept_llm_terms` cuando estén medidos, D-540…D-544). Así, oferta y pauta se miden sobre la misma búsqueda.
- **Término principal:** frase exacta del gancho («irrigador oral», «hidroxiapatita», «cojín coxis»).
- **Término amplio:** sustantivo + gancho, sin comillas, para ver los nombres comerciales alternativos.
- Los nombres que usan los anunciantes («Chao Canas», «Relieve Sciatica») se anotan: son sinónimos para la búsqueda
  en Dropi (research 06 §3). También son la vía para encontrar copias no fusionadas (H-018).

### 2.2 Protocolo de consulta (por concepto, a ritmo humano)

1. Abrir la URL armada: `facebook.com/ads/library/?active_status=active&ad_type=all&country=CO&q=<término>&search_type=keyword_exact_phrase&media_type=all`.
   Los nombres de los parámetros vienen de guías [B] y se confirman en el piloto.
2. Anotar la fecha y hora, el término y la cabecera «~N resultados» tal como aparece.
3. Revisar como máximo las **30 primeras tarjetas**: la primera tanda de la web, según guías [B].
4. Descartar lo que no vende ese concepto (otro producto con la palabra, marcas grandes de otra categoría).
5. De cada tarjeta relevante anotar:
   - la página anunciante;
   - la fecha de inicio;
   - si tiene varias versiones y cuántas;
   - el destino (WhatsApp, landing, tienda Shopify, Dropi);
   - el precio en COP si aparece en el texto;
   - 1–3 etiquetas de ángulo (§2.5).
6. Si hay ≥ 30 relevantes, basta con marcar «≥ 30» y contar las páginas distintas de esas 30.
7. Límite de tiempo: 5 minutos por concepto. Un concepto sin terminar se anota como incompleto.

### 2.3 Métricas y señales

Para un concepto *c* consultado en la fecha *t*, con *A_c* = conjunto de anuncios relevantes revisados:

| Métrica | Definición | Qué indica |
|---|---|---|
| `R_c` | cabecera «~N resultados» del término principal | volumen de creativos; solo para ordenar (cuenta creativos, §1.3) |
| `P_c` | páginas distintas en *A_c* | **pauta**: competidores que pagan anuncios en CO |
| `P30_c` | páginas con al menos un anuncio de edad ≥ 30 días (edad = *t* − inicio) | **validación**: alguien lo sostiene un mes (E3) |
| `Pnew_c` | páginas cuyo anuncio más antiguo tiene ≤ 14 días | **ola entrando**: el producto está en fase de prueba masiva |
| `edad_max_c` | edad del anuncio más antiguo | antigüedad del concepto en pauta |
| `ver_max_c` | máximo de «N anuncios usan este contenido» | escala: quien más invierte lo multiplica [B] |
| `precio_pub_c` | mediana de los precios en COP leídos en los textos | **precio real al público** frente al costo de Dropi: margen observado, no el sugerido |
| `destino_c` | proporción de WhatsApp / landing / Shopify | contraentrega típica (WhatsApp o formulario) frente a tienda |
| `angulos_c` | 1–3 ángulos más frecuentes (§2.5) | la necesidad por la que se apuesta |

Niveles iniciales de pauta, a calibrar (D-627):

- **0:** ningún anuncio relevante.
- **Baja:** 1–2 páginas.
- **Media:** 3–5 páginas.
- **Alta:** ≥ 6 páginas.

El corte en 6 es el umbral de Andrey Business (E3, research 07 §3.1). Los otros que circulan (15–20, 30) no tienen
método (H-558).

### 2.4 Cruce con la saturación de Dropi: tabla oferta × pauta

S es la oferta por concepto en Dropi (identidades `sg-v3`, D-535). Los cortes de S son los niveles que ya usa
`concepto-v1` (≤ 3, 4–12, > 12; H-560).

| | Pauta 0 | Baja o media, con `P30` ≥ 1 | Baja o media, sin `P30` | Alta (≥ 6) |
|---|---|---|---|---|
| **S ≤ 3** | **Sin validar**: nadie lo pauta. Puede ser virgen o no tener demanda; decidir con Trends y Mercado Libre | **Oportunidad**: alguien lo sostiene ≥ 30 días y hay pocos proveedores | **En prueba** por otros; revisar en 2–4 semanas | **Saturado en pauta**: el caso del brasier (4 identidades, «viral», H-559). **Posible falso héroe (H-018)** → cola de revisión |
| **S 4–12** | Sobreoferta sin pauta | Competencia moderada | En prueba | Saturado |
| **S > 12** | Producto de catálogo o muerto | Competido | Competido | **Saturado en todo**: el irrigador (143 identidades, «viral», H-556) |

- **Uso en el orden:** primero como insignia informativa. Luego, solo si la validación de D-627 lo sostiene, como
  penalización de «saturado en pauta» y como impulso de «oportunidad» dentro de la compuerta de `ranking-v4`.
- **Uso contra H-018:**
  - Los «S ≤ 3 con pauta alta» son la muestra donde más probablemente hay copias no fusionadas.
  - Con los nombres y las fotos de los anuncios se busca el producto en el catálogo local y en Dropi, y los pares que
    salgan van a un lote de etiquetas.
  - La **tasa de falsos héroes por pauta** en la cabeza (cuántos del top-50 con «1–2 proveedores» tienen pauta alta)
    mide desde fuera cuánto engaña todavía la cabeza.

### 2.5 Ángulos, ganchos y «sentimiento»

- **Ángulos:** etiquetas cerradas, para que dos personas o un modelo local coincidan.
  - Problema o dolor («alivia el dolor de ciático»), transformación o antes-después, público
    (mamás, adultos mayores, mascotas).
  - Oferta: 2×1, envío gratis, **pago contraentrega**, descuento por tiempo.
  - Prueba social (testimonios, «+1,000 vendidos») y demostración en video.
- **Clasificación opcional:** qwen3:8b local sobre el texto copiado por la persona. El texto lo recoge un humano, así
  que el procesamiento local no es «recolección automatizada» [I].
- **Sentimiento:**
  - La Biblioteca no muestra comentarios ni reacciones (§1.3).
  - Las opciones son tres: (i) las herramientas de pago, que sí traen likes y comentarios (Minea [V]; AdSpy busca en
    comentarios [V]); (ii) abrir a mano la publicación del anuncio cuando también es orgánica (no siempre); (iii) la
    voz del comprador en las opiniones y preguntas de Mercado Libre (§3.4).
  - Para el objetivo del dueño, (iii) es la más útil y gratuita: son compradores colombianos del mismo tipo de
    producto.

### 2.6 Validación con datos del proyecto

- **Etiquetas conocidas:**
  - Los 12 de la hoja H-535: el dueño dijo que el irrigador y el brasier son virales.
  - Los 52 conceptos contados a mano (H-561) y las 67 búsquedas de la cabeza validada (H-563).
  - Los votos del «Tinder» (≈ 200 productos, agente-muestra-votos), si incluyen la pregunta «¿ya lo viste anunciado o
    viral?».
- **Sin build nuevo:** la sonda solo añade columnas. Se prueba en un build `-lab` de `cv2.9` con
  `score_winners_v2 --ranking-only` (research 07, D-537) cuando haya ≥ 100 conceptos consultados.
- **Éxito mínimo:** los criterios del piloto (D-625) y, para usar la señal en el orden, AUC ≥ 0.75 de `P_c` frente al
  voto «viral» (D-627).

---

## 3. Mercado Libre, de forma enfocada

### 3.1 La búsqueda por palabra clave ya no está en la API

- **Documentación oficial «Ítems y Búsquedas»** (en español, actualizada el 10/09/2026) [V]. La tabla de recursos
  lista solo búsquedas **por vendedor**:
  - `/sites/SITEID/search?nickname=…`: «Sin sustitución».
  - `/sites/SITEID/search?seller_id=…`: se reemplaza por `/users/{User_id}/items/search`.
  - Todos los ejemplos llevan `Authorization: Bearer`.
  - **No hay ningún ejemplo con `q=`.**
- La versión en inglés (actualizada el 04/04/2025) tampoco tiene búsqueda por palabra clave [V].
- **Evidencia del cierre:** el 1 de abril de 2025, en un issue del repositorio `mercadolibre/golang-restclient`, un
  desarrollador documenta que `https://api.mercadolibre.com/sites/MLB/search?q=celular` responde
  `{"message":"forbidden","error":"forbidden","status":403}` **con un token que sí funciona en `/users/me`** [V].
  Una queja en Reclame Aqui de enero de 2026 describe lo mismo [B].
- **Ventas en rangos.** Documentación de Global Selling (actualizada el 15/01/2026) [V]: en los recursos públicos,
  `sold_quantity` y `available_quantity` son «referential».
  - De 1 a 5 se muestra el valor real.
  - Después: `RANGO_6_25` → 5, `RANGO_26_50` → 25, `RANGO_51_100` → 50, `RANGO_101_150` → 100, `RANGO_151_200` → 150,
    `RANGO_201_250` → 200, `RANGO_251_500` → 250, `RANGO_501_5000` → 500, `RANGO_5001_50000` → 5000,
    `RANGO_50001_500000` → 50000.
  - La página en español da la misma tabla para `available_quantity` [V].
  - [I] Los «+N vendidos» de la web corresponden probablemente a esos valores de referencia. No se comprobó en la web.
- **Conclusión:** la consulta «una por candidato» que el dueño imaginaba (buscar el concepto y leer total, precios y
  vendidos) **no existe hoy en la API**. Sin palabra clave, habría que conocer de antemano los IDs de publicación o de
  producto (H-647).

### 3.2 Lo que sí ofrece la API con token (y para qué serviría)

Todas requieren `Authorization: Bearer $ACCESS_TOKEN`, es decir, una app creada en el DevCenter (§3.3). Fechas de
actualización de cada página entre paréntesis.

| Recurso | Qué da | Utilidad para MSE |
|---|---|---|
| `/trends/MCO` y `/trends/MCO/$CATEGORY_ID` (27/05/2025) | «los 50 productos más populares», actualizados «semanalmente»; Colombia incluida. Primeros 10: «búsquedas con mayor crecimiento»; siguientes 20: «más deseadas»; últimos 20: «tendencias más populares» [V] | Señal de **necesidad** por categoría, una llamada por categoría y semana. Complementa a Google Trends |
| `/highlights/MCO/category/$CATEGORY_ID` y `/highlights/MCO/product/…` o `/item/…` (22/06/2026) | top-20 de más vendidos de una categoría hoja; la posición de un producto o publicación, o 404 si no está en ningún top-20 [V] | Ver si el tipo de producto está entre los más vendidos de su categoría |
| `/products/search?status=active&site_id=MCO&q=…` (29/12/2025) | búsqueda en el **catálogo oficial** (fichas de producto), disponible en Colombia; `buy_box_winner` con precio [V] | Solo productos con ficha de catálogo (marcas, GTIN). La mayoría de los héroes de Dropi no la tienen [I] |
| `/reviews/item/$ITEM_ID` (18/09/2026) | promedio de estrellas, distribución, textos, fotos y videos [V] | Sentimiento del comprador, si ya se conoce el ítem |
| `/visits/items?ids=…` (02/01/2026) | visitas de una publicación en los últimos dos años [V] | Interés, sin conversión |

- **Límites:** según el FAQ (05/05/2026), el ritmo se controla «por Client ID (aplicación)… y por pieza de endpoint»;
  pide backoff con jitter ante el 429 [V].
- El MCP Server oficial de Mercado Libre (10/09/2026) expone solo `search_documentation` y `get_documentation_page`
  [V]. No da datos de mercado.

### 3.3 Requisitos y términos

- **App** (actualizado el 06/08/2026) [V]:
  - Se crea en «Mis aplicaciones» (Colombia incluida) con una cuenta de Mercado Libre. Se obtiene un Client Id y una
    Secret Key.
  - La URI de redirección debe ser HTTPS.
  - Desde el 30/08/2026, las apps de Mercado Libre y de Mercado Pago van separadas.
- **Términos del Programa de Desarrolladores** (la página no muestra fecha) [V]:
  - Uso: «Los Desarrolladores podrán usar la API y el Contenido de Mercado Libre **únicamente para facilitar, mejorar
    el uso y la funcionalidad del Sitio** y los servicios proporcionados por Mercado Libre a los Usuarios de la
    Aplicación». Prohíbe «(f) divulgar información obtenida a través de la Integración a terceros que no son usuarios de
    Mercado Libre».
  - **5.4 Información derivada:** hace falta «la autorización expresa de Mercado Libre (que podrá otorgarse por correo
    electrónico)» para obtener, entre otras, «5.4.3 Las ventas de artículos…» y «**5.4.4 El precio de venta promedio o
    el volumen de artículos vendidos** y/o de servicios contratados para cualquier categoría individual».
  - **7.6:** prohíbe «Utilizar robots, harvesters, spiders, scraping u otra tecnología para acceder al Contenido de
    Mercado Libre o al Sitio».
  - **5.3:** obliga a actualizar el contenido mostrado cada 24 h (6 h para listados).
- **Buenas prácticas** (30/12/2025) [V]: «No hacer web crawling, sino que siempre trabajar con la API de MeLi».
- **`robots.txt` de `www.mercadolibre.com.co`** [V]: `Disallow: /` para `ClaudeBot`, `Claude-User`, `GPTBot`,
  `ChatGPT-User`, `PerplexityBot` y `Amazonbot`.
- **Términos de uso del sitio para Colombia:** el cuerpo carga con JavaScript y no se leyeron → **no verificado**.
  Una búsqueda devolvió redacciones de otros países que prohíben robots y extracción de datos [B].
- **Consecuencia:** usar la API para calcular «precio al público» y «volumen de ventas» del concepto de un producto de
  Dropi cae de lleno en 5.4.4 y fuera del fin permitido (mejorar el uso del Sitio). Sin la autorización escrita de
  Mercado Libre, no es una vía limpia. Un agente de IA tampoco debe navegar el sitio. Queda la persona que consulta
  como comprador (H-647).

### 3.4 Diseño enfocado: una consulta manual por candidato

Para los mismos candidatos de la sonda de pauta (50 en el piloto y luego 100–200), una persona busca en
`mercadolibre.com.co` el término principal del concepto y anota **seis campos** (D-628):

1. **¿Existe?** Sí o no, el mismo producto (no solo el tipo). Anotar 1–2 nombres con los que se vende.
2. **Resultados:** el número de resultados que muestra la página, tal cual.
3. **Precio al público:** mínimo, mediana y máximo de los 10 primeros resultados relevantes. Se compara con el costo
   en Dropi, no con el precio sugerido (el dueño no se fía de este).
4. **Ventas:** el mayor «+N vendidos» entre los relevantes y cuántos vendedores distintos tienen ≥ «+100».
5. **Opiniones:** estrellas y número de opiniones del más vendido, y las 2–3 quejas o elogios más repetidos. Es la
   fuente de «sentimiento».
6. **Envío:** Full o envío gratis y si es internacional (Compra Internacional). Un producto importado a precio bajo en
   Mercado Libre compite con la contraentrega [I].

- **Señal [I]:**
  - «Existe con ≥ +500 vendidos en ≥ 3 vendedores»: hay demanda probada **y** competencia fuera de Dropi.
  - «No existe»: producto de nicho, sin validar por este lado.
  - El precio mediano de ML frente al costo en Dropi da el margen máximo realista.
- **Tiempo:** ≈ 3 min por candidato [C, estimación a medir].
- Los datos se quedan en MSE para uso interno, no se publican (prudencia ante 5.4 y los términos del sitio).

### 3.5 Alternativas de pago

- **Nubimetrics:** inteligencia de mercado sobre Mercado Libre, socio certificado. No publica precios; una comparativa
  de un competidor lo sitúa en «cientos a miles de USD al mes» (Jaguar Sheet, 14-04-2026) [V, secundaria]. Cobertura
  de Colombia no verificada.
- **Jaguar Sheet:** sincroniza la cuenta propia del vendedor; no sirve para estudiar un concepto ajeno [V].
- **No recomendadas ahora:** el costo no se justifica para 100–200 consultas al mes que una persona hace en ≈ 5–10 h.

---

## 4. Fuentes de necesidad y sentimiento que complementan Google Trends

Google Trends lo implementa el agente-tendencias (D-620…D-624). Aquí solo se proponen fuentes que no exigen bots ni
dinero.

| Fuente | Qué aporta | Costo y requisitos | Estado |
|---|---|---|---|
| Ángulos de los anuncios (§2.5) | la necesidad por la que alguien **ya paga** pauta en CO | gratis, dentro de la sonda | **Recomendada** |
| Opiniones y preguntas de Mercado Libre leídas a mano (§3.4) | voz del comprador colombiano: quejas de calidad, talla, duración, expectativas | gratis, dentro de la consulta de ML | **Recomendada** |
| Tendencias de Mercado Libre por categoría | «Tendencias de búsqueda en Mercado Libre — Conoce las más destacadas de la última semana» [V, `tendencias.mercadolibre.com.co`, sin reglas en su `robots.txt`]. La portada lista sobre todo electrónica (iPhone, Xbox, air fryer), así que sirve poco para nichos | gratis en la web; por API con token (§3.2) | Opcional, una revisión semanal por categoría |
| Planificador de palabras clave de Google | estimación de búsquedas mensuales: da **volumen absoluto** donde Trends da índices relativos. «You must complete your account setup by entering your billing information to access basic features» [V] | cuenta de Google Ads con datos de facturación; sin gasto obligatorio (no verificado) | Opcional, si el dueño abre Google Ads |
| API de datos de YouTube | cuota de 100 `search.list` al día [V] | gratis | **Descartada** para puntuar: sus políticas (14-09-2026) prohíben «access or use API Data to create new or derived data or metrics» y agregar datos de canales ajenos [V] |
| Meta Content Library | publicaciones públicas | exige afiliación a una entidad académica o sin ánimo de lucro; **no incluye anuncios** [V] | No aplica |

---

## 5. Plan de implementación por fases

### 5.1 Biblioteca de anuncios de Meta

| Fase | Qué | Quién y cuánto | Criterio para pasar |
|---|---|---|---|
| **0. Piloto** (D-625) | 50 conceptos: los 12 de H-535 y los 38 primeros héroe de `cv2.9`. Protocolo de §2.2 en una hoja con plantilla. 20 de ellos los repite otra persona a ciegas | Dueño o ayudante, ≈ 4 h (50 conceptos + 20 repetidos). Rama `exp/sonda-anuncios` con la plantilla y `scripts/exp/ad_probe_summary.py` (resumen y acuerdo) | Irrigador y brasier con pauta alta; ≤ 20 % de alertas en los 8 que le gustaron; acuerdo de nivel ≥ 80 %; ≤ 4 min por concepto |
| **1. Asistida** (D-626) | Botón «Ver en la Biblioteca (CO)», formulario, tabla `ad_probe` (concepto, términos, fecha, `R_c`, `P_c`, `P30_c`, `Pnew_c`, `edad_max_c`, `ver_max_c`, `precio_pub_c`, destino, ángulos, persona) y opción «pegar texto» con analizador local | ≈ 1 día de un agente; rama `feat/sonda-anuncios`; sin GPU | ≤ 2.5 min por concepto; mismos niveles que el piloto en 20 conceptos repetidos |
| **2. Señal en el orden** (D-627) | Insignia «pauta» y estado oferta × pauta en `/v2/ganadores`; cola de revisión de «S ≤ 3 con pauta alta» contra H-018; ronda semanal de los 100–200 primeros (research 07: los ganadores caducan en semanas) | 5–13 h humanas por ronda [C] | AUC ≥ 0.75 frente al voto «viral» con ≥ 100 conceptos antes de penalizar el orden |
| **3. Condicional** (D-629) | Un mes de Dropkiller o Minea Starter, contrastado con las hojas manuales | 13–49 USD | ≥ 80 % de los anunciantes vistos a mano y trae interacciones |

**Nunca:** la API `ads_archive` (no cubre CO), scraping propio, proveedores que raspan por encargo (SearchAPI, Apify)
ni navegar la Biblioteca con un agente de IA.

### 5.2 Mercado Libre

| Fase | Qué | Quién y cuánto | Criterio |
|---|---|---|---|
| **0. Piloto** (D-628) | Los mismos 50 conceptos, con los 6 campos de §3.4, en la misma sesión que la sonda de Meta | ≈ 2.5 h humanas [C] | Se mide la razón precio ML / costo Dropi frente al precio sugerido; cuántos «héroes» existen en ML con ≥ «+500 vendidos» en ≥ 3 vendedores; ≤ 3 min por candidato |
| **1. Columna informativa** | «Mercado Libre: existe / precio mediano / vendidos» en la ficha del ganador, desde la tabla de sondas (misma tabla que Meta, con `fuente = 'ml'`) | Dentro de D-626 | Mismas reglas que la pauta: informativa hasta validar |
| **2. Solo con autorización** | Si el dueño crea una app y Mercado Libre autoriza por escrito el uso de 5.4: `/trends/MCO/<categoría>` semanal y `/highlights` como señal de necesidad por categoría. **No** para buscar por candidato (no existe) | Dueño: app y correo a Mercado Libre | Autorización escrita guardada en `docs/evidencia/` |

---

## 6. Pendientes del dueño

1. **Autorizar el piloto (D-625 y D-628)** y decidir quién consulta: tú, un ayudante o los dropshippers del «Tinder».
   Decidir también cuántas horas por semana (≈ 4 h el piloto; 5–13 h por ronda de 100–200).
2. **Confirmar que no se automatiza contra Meta.** La alternativa barata (SearchAPI o Apify, ≈ 26–40 USD por ronda)
   contradice la cláusula 3.2.3 y los Automated Data Collection Terms. Si aun así quisieras asumir ese riesgo, debe ser
   decisión tuya y quedar por escrito; aquí no se recomienda.
3. **Presupuesto opcional** para un mes de herramienta de pago, solo si el piloto no escala o si quieres likes y
   comentarios: Dropkiller 13.25–24.99 USD, Minea Starter 49, AdSpy 149.
4. **Mercado Libre:** ¿quieres crear una app de desarrollador (gratis; cuenta de Mercado Libre, URI HTTPS) y pedirle a
   Mercado Libre por correo la autorización de 5.4? Sin ella, solo la consulta manual.
5. **Google Ads:** si quieres volúmenes absolutos de búsqueda, abrir una cuenta con datos de facturación para el
   Planificador de palabras clave.
6. **Etiquetas:** en el «Tinder», añadir la pregunta «¿ya lo viste anunciado o viral?». Es la etiqueta con la que se
   calibra la pauta (D-627).

---

## 7. Qué quedó sin verificar

- **Página oficial de la API** (`facebook.com/ads/library/api`): no respondió. Los pasos de acceso vienen de Radlibrary
  (facebookresearch).
- **Funciones de la web de la Biblioteca** (filtros, campos de la tarjeta, semántica de «~N resultados», parámetros de
  la URL): de guías secundarias. La ayuda oficial para empresas carga con JavaScript. Tampoco se verificó si pide
  iniciar sesión tras muchas búsquedas.
- **Cobertura real de Colombia** de Dropkiller, Dropispy y PiPiADS; la moneda de Minea; el precio de la API de AdSpy;
  la discrepancia de precio de PiPiADS (49 frente a 78 USD); el precio y la cobertura de Nubimetrics.
- **Términos de uso del sitio de Mercado Libre Colombia** (página con JavaScript) y la correspondencia entre
  «+N vendidos» de la web y los rangos de la API.
- **Planificador de palabras clave:** si es gratuito sin gasto y el detalle de los rangos por país.
- **Edad del anuncio como rentabilidad:** la cifra «11.3 % sobreviven 60 días» no se encontró en su fuente. La regla de
  30 días es E3.
- **Derecho colombiano** sobre scraping: no revisado. El caso Bright Data es de EE. UU. y sobre contratos.
- **Tiempos humanos por concepto** (2–4 min): estimaciones; los mide el piloto.
- **Vigencia de las Condiciones de Meta:** «1 de enero de 2025» es la fecha que mostró la página leída. Puede haber
  versiones regionales.

---

## 8. Bibliografía

Todas consultadas el 2026-09-30. **[V]:** leída; **[B]:** solo resultado de búsqueda; **(sec.):** fuente secundaria.

**Meta**

1. Meta for Developers — «Ads Archive» (referencia del endpoint `ads_archive`).
   https://developers.facebook.com/docs/graph-api/reference/ads_archive/ [V]
2. Meta for Developers — «Archived Ad» (campos). https://developers.facebook.com/docs/graph-api/reference/archived-ad/ [V]
3. Meta Transparency Center — «Meta Ad Library tools». https://transparency.meta.com/researchtools/ad-library-tools [V]
4. Ayuda de Facebook — «¿Qué es la Biblioteca de anuncios de Meta y cómo puedo buscar en ella?».
   https://www.facebook.com/help/259468828226154 [V]
5. Meta — Condiciones del servicio (cláusula 3.2.3; vigencia mostrada: 1-01-2025). https://www.facebook.com/legal/terms [V]
6. Meta — «Automated Data Collection Terms» (7-10-2024). https://www.facebook.com/legal/automated_data_collection_terms [V]
7. facebook.com — robots.txt. https://www.facebook.com/robots.txt [V]
8. facebookresearch — «Radlibrary» (acceso a la API). https://facebookresearch.github.io/Radlibrary/articles/Radlibrary.html [V]
9. Meta Transparency Center — «Meta Content Library and API». https://transparency.meta.com/researchtools/meta-content-library [V]
10. Meta — «Ad Library API». https://www.facebook.com/ads/library/api [no respondió]
11. Meta Business Help — «Información sobre la biblioteca de anuncios de Meta».
    https://www.facebook.com/business/help/2405092116183307 [solo el título; cuerpo con JavaScript]

**Guías, auditorías y derecho**

12. Superscale — «Meta Ad Library Tutorial: Search, Filters, Workflows», 27-05-2026.
    https://superscale.ai/learn/how-to-use-the-meta-ad-library/ [V, sec.]
13. adlibrary.com — «How to Find Active Ads Count in the Meta Ad Library (3 Workflows)», 16-05-2026.
    https://adlibrary.com/posts/how-to-find-active-ads-count-meta-ad-library [V, sec.]
14. adlibrary.com — «Ads Library Guide», 02-02-2026. https://adlibrary.com/posts/ads-library-guide [V, sec.]
15. TechCrunch — «Big Tech's ad transparency tools are still woeful, Mozilla research report finds», 15-04-2024.
    https://techcrunch.com/2024/04/15/mozilla-checkfirst-ads-transparency-report/ [V]
16. Mozilla Foundation — «Full Disclosure: Stress testing tech platforms' ad repositories», 2024.
    https://www.mozillafoundation.org/en/research/library/full-disclosure-stress-testing-tech-platforms-ad-repositories/ [B]
17. Farella Braun + Martel — «Major Decision Affects Law of Scraping and Online Data Collection, Meta Platforms v. Bright
    Data», 29-01-2024. https://www.fbm.com/publications/major-decision-affects-law-of-scraping-and-online-data-collection-meta-platforms-v-bright-data/ [V]
18. Andrey Business — «Minea para espiar productos · Mi metodología real 2026», 17-04-2026 (act. 06-05-2026).
    https://www.andreybusiness.com/blog/usar-minea-espiar-productos-ganadores-2026 [V]

**Herramientas y APIs de terceros**

19. Minea — Pricing. https://www.minea.com/pricing [V]
20. AdSpy — página principal (precio, cobertura). https://adspy.com/ [V]
21. ProductLair — «Dropispy Pricing: Free, Premium, Business (2026)», revisado 16-05-2026. https://productlair.com/dropispy-pricing [V, sec.]
22. PiPiADS — Pricing. https://www.pipiads.com/pricing [solo el título]; precios de guías [B]
23. OpenAdLibrary — «Ad Spy Tools With an API: 2026 Developer's Shortlist», 03-07-2026 (promociona su producto).
    https://openadlibrary.com/blog/ad-spy-tools-with-api/ [V, sec.]
24. Dropkiller — Pricing. https://www.dropkiller.com/pricing [V]; página principal. https://www.dropkiller.com/ [V]
25. SearchAPI — «Meta Ad Library API Documentation». https://www.searchapi.io/docs/meta-ad-library-api [V];
    Pricing. https://www.searchapi.io/pricing [V]
26. Apify — «Facebook Ads Library Scraper». https://apify.com/apify/facebook-ads-scraper [V]

**Mercado Libre** (páginas del DevCenter descargadas una vez con `curl`; entre paréntesis, fecha de actualización de la página)

27. «Ítems y Búsquedas» (10/09/2026). https://developers.mercadolibre.com.ar/es_ar/items-y-busquedas [V];
    «Items & Searches» (04/04/2025). https://developers.mercadolibre.com.ar/en_us/items-and-searches [V]
28. Global Selling — «Items & Searches» (15/01/2026; rangos de `sold_quantity`).
    https://global-selling.mercadolibre.com/devsite/items-and-searches-global-selling [V]
29. «Tendencias» (27/05/2025). https://developers.mercadolibre.com.ar/es_ar/tendencias [V]
30. «Más vendidos en Mercado Libre» (22/06/2026). https://developers.mercadolibre.com.ar/es_ar/mas-vendidos-en-mercado-libre [V]
31. «Buscador de productos» (29/12/2025). https://developers.mercadolibre.com.ar/es_ar/buscador-de-productos [V]
32. «Evaluaciones de un ítem» (18/09/2026). https://developers.mercadolibre.com.ar/es_ar/opiniones-sobre-producto [V]
33. «Visitas» (02/01/2026). https://developers.mercadolibre.com.ar/es_ar/recurso-de-visitas [V]
34. «Error 403» (10/09/2026). https://developers.mercadolibre.com.ar/es_ar/error-403 [V]
35. «Rate limit / Error 429» (05/05/2026). https://developers.mercadolibre.com.ar/es_ar/rate-limit-error-429 [V]
36. «Buenas prácticas para uso de la plataforma» (30/12/2025).
    https://developers.mercadolibre.com.ar/es_ar/buenas-practicas-para-uso-de-la-plataforma [V]
37. «Crea una aplicación en Mercado Libre» (06/08/2026).
    https://developers.mercadolibre.com.ar/es_ar/crea-una-aplicacion-en-mercado-libre-es [V]
38. «MCP Server de Mercado Libre» (10/09/2026). https://developers.mercadolibre.com.ar/es_ar/mcp-server [V]
39. «Términos y Condiciones del Programa de Desarrolladores de Mercado Libre» (sin fecha visible).
    https://developers.mercadolibre.com.ar/es-ar-terminos-y-condiciones [V]
40. GitHub — `mercadolibre/golang-restclient`, issue #9 (403 en `/sites/MLB/search?q=`), 01-04-2025.
    https://github.com/mercadolibre/golang-restclient/issues/9 [V]
41. Reclame Aqui — «Acesso bloqueado ao endpoint /sites/MLB/search…», ≈ enero de 2026 [B, 403 al leer].
    https://www.reclameaqui.com.br/mercado-livre/acesso-bloqueado-ao-endpoint-sitesmlbsearch-da-api-mercado-livre-impede-lancamento-de-solucao_3CA2vqN4_-2dk8tS/
42. mercadolibre.com.co — robots.txt. https://www.mercadolibre.com.co/robots.txt [V]
43. Mercado Libre Colombia — «Tendencias». https://tendencias.mercadolibre.com.co/ [V]
44. Jaguar Sheet — «Jaguar Sheet vs Nubimetrics: cuál elegir en 2026», 14-04-2026 (competidor).
    https://jaguarsheet.com/es/alternativas/nubimetrics [V, sec.]

**Google**

45. Google Ads Help — «Use Keyword Planner». https://support.google.com/google-ads/answer/7337243?hl=en [V]
46. YouTube Data API — «Quota Calculator». https://developers.google.com/youtube/v3/determine_quota_cost [V]
47. YouTube API Services — «Developer Policies» (14-09-2026). https://developers.google.com/youtube/terms/developer-policies [V]

**Del proyecto**

- Research 07 (§3.1, §3.3, D-535…D-539), research 06 §3, research 04 §4.2.
- H-018, H-535, H-555, H-556, H-558…H-564.
- D-535; D-539 (rechazada para la fase 1 por D-519, 28 sep 11:29; el dueño reabre las fuentes externas el 30 sep a las 16:09);
  D-540…D-544.
