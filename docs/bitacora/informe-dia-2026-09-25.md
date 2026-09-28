# Informe del día y la noche del 25 al 26 de septiembre de 2026 (para el dueño)

> Borrador vivo: se actualiza en cada hito y se entrega cuando el dueño lo pida. Última actualización: 2026-09-26 09:32 (cierre a petición tuya; ver §10).
> Todo lo que se afirma tiene evidencia en `docs/evidencia/` o en la bitácora (`docs/bitacora/`). Lenguaje llano; los detalles técnicos están enlazados.

> **Actualización 09:32:** paré todo de forma segura cuando lo pediste (§10). La lista que hay que probar sigue siendo la de `cv2.7` (§2 y §8). Lo nuevo de esta mañana está en §9 y §10: medimos las reglas automáticas con 400 pares más y una de ellas (la que fusiona por «foto parecida y título parecido») acierta solo 43 %; ya está diagnosticada y hay una rama a medias para corregirla.

## 1. En una página

- **Entramos de verdad a Dropi.** El scraper de DropTools hace login con contraseña y 2FA; además abrí una sesión real en el navegador del MCP y te envié las capturas (08:20 del 25).
- **El catálogo de Dropi es ~10 veces más grande de lo que teníamos.** Anoche trabajábamos con 26,000 productos; con el scraper en modo profundo (un solo login, paginación de la API interna, ritmo humano, **cero bloqueos 429 en 24 horas**) hoy hay **≈ 200,000 productos en la base**. Por captura-recaptura el catálogo real tiene **243,200 ± 1,500 productos** y ≈ 7,200 cuentas de proveedor; una pasada completa ve ≈ 63 % (el orden "aleatorio" repite ítems), por eso corre una segunda pasada.
- **Consecuencia inmediata:** el 27 % de los "ganadores" de anoche dejaron de serlo al aparecer más proveedores del mismo producto. La lista de anoche (`cv2.3`, 11 % del catálogo) no era fiable; `cv2.5` (21:43, 45 %) mejoró; **`cv2.7` (mañana, ≈ 66 %)** es la que hay que probar.
- **Entrené el sistema con mi criterio de dropshipper:** **1,262 pares etiquetados** (mismo producto / variante / distinto) mirando todas las fotos, con anotadores en paralelo y revisión mía por muestreo (20 de 20 coincidencias). Con esas etiquetas medimos y corregimos: las reglas automáticas fusionaban mal 1 de cada 3 pares difíciles; ahora aciertan ≈ 96 % y el modelo de puntuación 97 %. **Además verificamos uno por uno los 100 primeros de la lista** (lote b04): 5 perdieron la unicidad (otro proveedor vende lo mismo) y 1 tenía como foto una captura de pantalla; esas etiquetas ya deciden en el build de la mañana.
- **Descubrimos cosas que deformaban el conteo de proveedores:** proveedores con varias cuentas (mismo teléfono o tienda), catálogos espejo (tiendas que clonan fotos y precios), fotos marcador («PRODUCTO PRIVADO») que se emparejaban entre sí, y precios de paquete (x10, docena) que rompían fusiones correctas. Todo eso ya está corregido en el pipeline.
- **La lista ya no premia baratijas:** compuerta de valor (precio, margen, stock, foto, título) y orden explicable; el top pasó de "pin de uñas, control remoto, removedor" a productos de 58,000 a 500,000 COP con margen real. Réplicas de marca y artículos para adultos siguen apareciendo: los verás señalados para que el tester los juzgue.
- **Corregimos la certeza de "único":** el sistema puntuaba como si viéramos el 100 % del catálogo; ahora usa la cobertura medida (π) y una probabilidad recalibrada de duplicado pendiente (el modelo la subestimaba 3.4 veces). Con eso, en `cv2.5` los candidatos bajarían de 51,298 a ≈ 37,600 y los entregables de 24,791 a ≈ 17,500, sin tocar el top-100.
- **Investigación:** 35 fuentes científicas y técnicas revisadas con citas (`docs/research/05`); de sus 8 propuestas probamos 4 esta noche con datos: 2 se adoptaron (cobertura π, recalibración) y 2 se descartaron por no mejorar (fusión de evidencia, features anti-hubness). La auditoría 2 del pipeline midió tu intuición: un vecino visual solo es el mismo producto con similitud ≥ 0.95 (97 %); entre 0.78 y 0.85 casi nunca (4.5 %).

## 2. Qué hay para que pruebes (cuando lo pidas)
- Lista para el tester: `docs/evidencia/tester/cv2.7/ganadores.md` (top-100 entregables con foto, precios, margen, proveedores/cuentas, base de verificación, inventario privado, enlace a Dropi y columnas para tu veredicto) y `hoja-de-etiquetado.md`. Si `cv2.7` no se publica a tiempo, la de `cv2.5` está en `docs/evidencia/tester/cv2.5/`.
- Interfaz: «Ganadores v2» con filtros «entregables» y «Resueltos por» (incluye «verificado (claude)»), orden «Ranking v2 (valor)»; «Revisión de pares» con la pestaña «Verificación» para que tú o el tester etiqueten (mide el acuerdo humano-Claude).

## 3. Pasos nuevos respecto a tu lógica inicial (entre el "clasificador" y el "clusterizador")
1. Scraping profundo por API con un solo login y reanudable (repo DropTools, rama `feat/scraper-catalog-deep`); segunda pasada para el 20 % que el orden aleatorio omite.
2. Etiquetas de Claude como verdad-terreno; calibración de reglas, scorer y bandas (`bands-v3`, `ps2`); cola de **verificación de la cabeza de la lista** antes de cada entrega.
3. Identidad de proveedor (`sg-v1`): teléfono, tienda o nombre+ciudad unen cuentas; se cuentan identidades, no cuentas.
4. Guardas de precisión: códigos de modelo, títulos genéricos, precio consciente de paquetes, fotos marcador.
5. Cobertura medida (π) y recalibración de la probabilidad de duplicado en el cálculo de "≤ 2 proveedores".
6. Compuerta de valor y ranking v2 (`ranking-v2m`) para la lista entregable; columna de inventario privado (posible señal de demanda, por confirmar contigo).
7. Corte por fecha para builds reproducibles mientras el catálogo crece; enriquecimiento de pares dentro de la construcción (de 86 min a 15 min).
8. Carpeta `.claude/` con 7 skills, 8 agentes y handoff para que cualquier sesión retome el trabajo; revisor de bitácora.

## 4. Lo que aprendimos de Dropi (hechos medidos)
- Límite de 50 peticiones por ventana; a 12 por minuto no hubo ningún bloqueo en 24 h. Errores 400 transitorios en offsets profundos (reintentables).
- El orden "aleatorio" del catálogo se comporta como muestreo con reemplazo: una pasada ve ~63 %; dos, ~86 %. Un recorrido proveedor por proveedor daría 100 % (≈ 24 h) pero requiere tu autorización de permisos.
- El índice no trae ventas ni fecha; sí stock por bodega e inventario privado (2.4 % de productos; se correlaciona con más proveedores).
- La búsqueda por texto de Dropi no sirve como censo (0-4 resultados por frase).

## 5. Números (con fuente)
| Qué | Anoche | Ahora | Fuente |
|---|---|---|---|
| Productos en la base | 25,958 | 190,085 (+ segunda pasada en curso; corregido, ver §9) | logs del loader, `estado-actual.md` |
| Catálogo real estimado | desconocido | 243,200 ± 1,500 | H-280, `05-anexo-mediciones` |
| Cobertura del build | 11 % (`cv2.3`) | 45 % (`cv2.5`) → **69 % (`cv2.7`)** | H-214, H-280, refresco |
| Etiquetas de pares | 0 | 1,554 (CLAUDE; 654 de ellas verifican los top-100 de `cv2.5` y `cv2.7`) | `2026-09-25-etiquetas-claude.md` |
| Precisión de fusiones automáticas (pares difíciles) | 67 % | 96 % (`bands-v2vt`/`v3`) | calibración, bands-v3 |
| Candidatos / entregables | 16,961 / — | 51,298 / 24,791 (`cv2.5`, π = 1) → **49,802 / 22,710 (`cv2.7`, π = 0.69, `q` recalibrada)** | refresco cv2.5 / cv2.7 |
| Cuentas → identidades de proveedor | — | 7,341 → 7,209 en el universo de `cv2.7` (7,547 → 7,415 en toda la tabla) | H-373, supplier-identity |
| Tiempo pares + enriquecimiento | 86 min (cv2.5) | 15 min (cv2.7, 11.2 M pares) | manana-tiempos |
| Tests del proyecto | 827 | 1,151 | cronología |

## 6. Pendientes que necesitan tu decisión
- `UPDATE product_images …` (D-184) cuando estés en el PC (las URL con dominio de relleno se resuelven al leer, pero la base sigue sucia).
- RAM: la VM de Docker retiene ≈ 12 GB y frenó toda la noche; añade en `%USERPROFILE%\.wslconfig` `[wsl2] memory=8GB` y `autoMemoryReclaim=gradual` y reinicia WSL/Docker (H-219).
- Disco C: a las 08:45 quedaban 9 GB; limpié cachés y un log viejo (9 GB recuperados, quedan 17.6 GB). El consumidor real es el disco virtual de Docker (`docker_data.vhdx`, 235 GB para una base de 19 GB): solo se encoge parando Docker y compactándolo (`Optimize-VHD` o `diskpart`), cosa que no hago sin ti. También sobran modelos de Ollama que el proyecto no usa (`llama3.1:8b`, `llama3.2`, ≈ 7 GB) si quieres borrarlos.
- Borrar 44,239 fotos «huérfanas» en la base (filas de `product_images` de productos que Dropi ya no muestra con esa posición): es un `DELETE` que dejo a tu decisión (D-350).
- Permisos para orden estable / recorrido por proveedor / ritmo del scraper (denegados al agente).
- Confirmar qué significa el «inventario privado» en Dropi.
- Etiquetar 50-100 pares en «Revisión de pares» para medir el acuerdo contigo o con el tester.

## 7. Cronología de la noche
- 21:43 `cv2.5` publicado · 21:52 plan D-186 · 22:03 lote b03 (900 etiquetas) · 22:25 `.claude/` · 22:30 revisión bibliográfica (35 fuentes) · 23:05 primera pasada completa (188k únicos en el día) · 23:09 segunda pasada (abortó por RAM, reanudada 00:00) · 23:45 ingeniería del refresco (pares 6× más rápidos, vectorizador sin fuga) · 23:52 cola de verificación y lote b04 (362 pares del top-100) · 00:02 `ps3` descartado con datos · 01:05 experimentos (π, `q`) · 02:36 `bands-v3` · 02:37 build de la mañana en marcha (pares 15 min, `ps2` 8 min, clústeres con juez desde 03:50) …

- 05:59 **`cv2.7` publicado** (cadena de 3 h 22 min; juez en vivo 346 pares) · 05:57 cola `b05` (292 pares del nuevo top-100) · 06:04 `b05` anotada e importada (1 SAME, 16 UNSURE: solo 1 candidato pierde la unicidad) · 06:39 `cv2.7` repuntuado con 1,554 etiquetas y lista final para el tester · 06:40 segunda pasada y vectorizador reanudados.

## 8. Resultado final de la mañana (`cv2.7`)
- **Universo:** 167,740 productos vendibles (69 % del catálogo). **49,802 candidatos** y **22,710 entregables**; **ninguno con 2 proveedores** (con la cobertura real y la probabilidad recalibrada, «2 proveedores vistos» ya no alcanza la certeza exigida).
- **Frente a `cv2.5`:** el universo creció 57 % y aun así los candidatos bajaron; 70 de los 100 primeros de `cv2.5` siguen en el top-100, 21 pasan a «pendiente» (ya no alcanzan la certeza), 8 dejan de ser candidatos: 5 porque la verificación con fotos encontró otro proveedor (LipoBlue, kit KR-718, cama antiestrés, peluche Lucifer, Puma Palermo) y 3 por la nueva certeza.
- **Verificación de la cabeza:** los 100 primeros de `cv2.7` se revisaron con fotos (292 pares): 1 pierde la unicidad (colchoneta ortopédica para mascotas) y 16 pares quedaron sin decidir por fotos genéricas (cortina blackout, pistola de impacto solo con estuche). El tester verá en cada fila la base de verificación (`claude`, `mixed`, `scorer`, `none`).
- **Top-10 entregable:** reloj Kairos dama (97,580 / 225,000), reloj Reward cronógrafo (90,000 / 180,000), dispensador de papel «Dropi Cup» (título de campaña, 40,000 / 200,000), reloj K5 + linterna (58,000 / 139,900), Smarth G-Force (190,000 / 280,000), bolso waterproof niños (60,000 / 210,000), bolso dama (67,000 / 150,000), combo reloj + perfume (105,000 / 230,000), camilla de masaje plegable (359,900 / 600,000), sábana bambú 400 hilos (175,430 / 303,900). Todos con 1 proveedor (1 cuenta) y P(≤ 2) = 0.978.
- **Límites que debes saber:** el juez local decide solo ≈ 350 pares por hora (no escala a los 1.8 M de pares dudosos): por eso la verificación de la cabeza se hace con anotación; los 21 productos que pasaron a «pendiente» pueden volver cuando se verifiquen; el 31 % del catálogo no visto (segunda pasada en curso) puede traer proveedores nuevos para cualquier candidato; réplicas de marca y suplementos no se filtran (los juzgas tú o el tester).

## 9. Mañana del 26 (en curso; se actualiza)
- 08:34 fusioné el trabajo de ingeniería 2: el informe de ranking ya usa exactamente los mismos 22,710 entregables que la base; hay un informe de identidades de proveedor por muestra (1,083 grupos de 2 cuentas son en realidad una sola empresa); se encontró por qué ≈ 18,700 huellas de fotos estaban desalineadas (el cargador reordena fotos sin invalidar la huella) y a las 08:48 se lanzó la corrección.
- 08:45 disco y memoria medidos (ver pendientes): la VM de Docker no devuelve memoria a Windows aunque se le vacíe la caché; sigue haciendo falta tu `.wslconfig`.
- 08:49 lote `b06`: 300 pares para medir tres reglas que hoy descartan pares sin mirar (misma foto con precios muy distintos; fotos parecidas con títulos distintos; poca señal). Cinco anotadores en paralelo; con el resultado se decide si esas reglas se relajan o se mantienen.
- Segunda pasada del catálogo: página 1,442 de ≈ 4,688 a las 08:41, cero bloqueos; termina hacia las 18:30. Después: vectorizar lo nuevo y construir `cv2.8` con ≈ 86 % del catálogo.
- Cifra corregida: la base tiene 190,085 productos (no «≈ 205,000» como decía el borrador de las 06:45).

- 09:02 **hallazgo importante del lote `b06`**: de las tres reglas automáticas medidas, la que descarta pares con poca señal acierta 96 % (bien), pero la que **fusiona** dos productos por «foto parecida y título parecido» acierta solo **43 %**: en el build actual eso son del orden de 80,000–130,000 fusiones falsas, que restan unicidad a candidatos reales. La regla que descarta «misma foto con precios muy distintos» acierta 64 %: falla sobre todo con perfumes originales frente a réplicas (misma foto, precio 4–7×) y con precios absurdos. Ya hay un agente ajustando las reglas (`bands-v4`) con estas 1,854 etiquetas; si mejora con datos, el build de la tarde (`cv2.8`) sale con las reglas nuevas. Nueva convención: original y réplica con la misma foto se etiquetan como productos distintos.

- 09:11 lote `b07`: la otra regla de fusión automática («fotos casi idénticas») acierta 90 %: se mantiene. El foco queda en la regla de «foto parecida y título parecido» (43 %). Etiquetas acumuladas: 1,954.

## 10. Cierre (09:32, a petición tuya)

**Qué paré y cómo queda (todo reanudable sin perder trabajo):**
- **Scraper (segunda pasada del catálogo):** iba por la página 1,671 de ≈ 4,688 (36 %), con 79,396 productos vistos en esta pasada y **cero bloqueos** en dos días. Guarda su posición cada 20 páginas; al relanzarlo sigue solo. Le quedan ≈ 9 horas de recorrido.
- **Cargador a la base:** parado entre ciclos; quedan 11 archivos (≈ 9,000 productos) que entrarán en el primer ciclo cuando se relance.
- **Vectorizador (fotos → vectores en la GPU):** estaba al día; nada pendiente.
- **Corrección de huellas de fotos:** interrumpida a la mitad; se puede repetir sin riesgo (solo toca lo que falta).
- **Sesión en Dropi del navegador:** cerrada. No queda ningún proceso corriendo en el PC (comprobado a las 09:23).
- **Agentes:** el que ajustaba las reglas de fusión se detuvo con un informe parcial guardado en su rama (`feat/bands-v4`); no se fusionó nada a medias.

**Estado de los resultados:**
- La lista para el tester es la de `cv2.7` (§8): 22,710 productos «entregables», top-100 verificado foto a foto. No cambió esta mañana.
- Etiquetas: 1,954 pares etiquetados con mi criterio (400 más que a las 06:45). Con ellas medimos por primera vez cada regla automática del sistema: las de «fotos casi idénticas» (90 %), «huella de foto igual» (90 %) y «poca señal, descartar» (96–98 %) funcionan; **la de «foto parecida + título parecido» fusiona mal más de la mitad de las veces** (43 %) y es el siguiente arreglo; la de «misma foto, precio muy distinto» descarta mal 1 de cada 3 (64 %), sobre todo con perfumes originales frente a réplicas y con precios absurdos.
- Cifra corregida: la base tiene 190,085 productos (no ≈ 200,000 como decía este informe antes).

**Lo que sigue cuando digas (en este orden):** relanzar cargador → scraper → vectorizador; anotar el lote `b08` (verificación de los 300 primeros candidatos, ya exportado); cuando acabe la segunda pasada, construir `cv2.8` con ≈ 86 % del catálogo; decidir si antes se completa la corrección de la regla de fusión (`bands-v4`).

**Decisiones que solo puedes tomar tú:** están en §6 más dos nuevas de hoy: compactar el disco virtual de Docker (235 GB) y decidir si se completa `bands-v4` antes de `cv2.8`.
