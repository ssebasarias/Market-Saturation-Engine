# Bitácora de desarrollo — market-saturation-engine

Esta carpeta es la memoria del proyecto. Cualquier sesión (humana o agente) debe
leerla **antes** de tocar código, y actualizarla **después** de cada decisión o
hito. Objetivo: que no se repitan decisiones ya tomadas y que el contexto
sobreviva entre sesiones.

| Archivo | Qué contiene |
|---|---|
| [cronologia.md](cronologia.md) | Línea de tiempo: qué se hizo, cuándo, por quién (agente/rol), con enlace a la evidencia. |
| [decisiones.md](decisiones.md) | Registro de decisiones (estilo ADR): contexto, opciones, decisión, evidencia, estado (vigente / propuesta / revertida). |
| [estado-actual.md](estado-actual.md) | Foto del estado del sistema: qué funciona, qué no, qué está a medias. Se sobreescribe. |
| [hallazgos.md](hallazgos.md) | Hallazgos técnicos (bugs, causas raíz, números medidos) que sustentan las decisiones. |
| [plan-v2.md](plan-v2.md) | Plan maestro del pipeline v2: fases, ramas, presupuesto de GPU, criterios de éxito. |
| [informe-noche-2026-09-25.md](informe-noche-2026-09-25.md) | Informe de la noche v2 para el dueño: qué se construyó, resultados, bloqueos y qué revisar. |

Convenciones:
- Fechas en formato `YYYY-MM-DD HH:MM` (hora local de la máquina).
- Toda afirmación de "funciona" debe apuntar a evidencia en `docs/evidencia/`
  (salida de tests, métricas, capturas, consultas SQL).
- Toda decisión tiene un ID `D-NNN`; todo hallazgo un ID `H-NNN`.
- Rama de trabajo: `desarrollo`. `main` solo recibe lo que el dueño apruebe.

## Rangos de IDs por actor

Cada actor escribe solo en su rango, para que dos ramas nunca creen el mismo ID al fusionar. Los rangos
originales los fijó D-012; los de las filas marcadas con † se asignaron después, al lanzar esas fases, y no
estaban en D-012 (H-145).

| Actor | Hallazgos | Decisiones | Documento de fase |
|---|---|---|---|
| orquestador | H-001…H-029 | D-001…D-019 | [plan-v2.md](plan-v2.md) |
| scraper (sin uso: login bloqueado, D-008) | — | D-020…D-029 | [scraping-technique.md](../scraping-technique.md) |
| agente-higiene | H-030…H-039 | D-030…D-039 | [hygiene.md](../hygiene.md) |
| agente-similitud | H-040…H-049 | D-040…D-044 | [evidencia](../evidencia/2026-09-24-similarity-study.md) |
| agente-hashes | H-080…H-089 | D-045…D-049 | [image-hashes.md](../image-hashes.md) |
| agente-concepto | H-050…H-059 | D-050…D-059 | [concept-v2.md](../concept-v2.md) |
| agente-cluster | H-060…H-069 | D-060…D-069 | [cluster-v2.md](../cluster-v2.md) |
| agente-ganadores | H-070…H-079 | D-070…D-079 | [winners-v2.md](../winners-v2.md) |
| agente-juez | H-090…H-099 | D-080…D-089 | [pair-judge.md](../pair-judge.md) |
| agente-recuperacion † | H-100…H-109 | D-100…D-109 | [retrieval-v2.md](../retrieval-v2.md) |
| agente-ui † | H-110…H-119 | D-110…D-119 | [ui-v2.md](../ui-v2.md) |
| agente-revision (revisión de código 1) † | H-120…H-139 | D-120…D-129 | [evidencia](../evidencia/2026-09-25-code-review-1.md) |
| agente-docs † | H-140…H-149 | D-130…D-134 | [architecture-v2.md](../architecture-v2.md), [runbook-v2.md](../runbook-v2.md) |
| agente-ui-evidencia (QA de la UI sobre `cv2.1`) † | H-150…H-154 | — | [evidencia](../evidencia/2026-09-25-ui-v2-datos-reales.md) |
| agente-uifix (correcciones H-150…H-154) † | — (anota «corregido» en H-150…H-154) | D-150…D-159 | [evidencia](../evidencia/2026-09-25-ui-v2-fixes.md), [ui-v2.md](../ui-v2.md) |
| agente-scorer (Decider v2, `ps1`) † | H-160…H-169 | D-140…D-146 | [pair-scorer-v2.md](../pair-scorer-v2.md) |
| agente-cv22 (scorer en clustering y ganadores, build `cv2.2`) † | H-170…H-176 | D-147…D-149 | [cluster-v2.md §9](../cluster-v2.md), [winners-v2.md §10](../winners-v2.md) |
| agente-revision2 (revisión de código 2) † | H-180…H-199 | D-160…D-165 | [evidencia](../evidencia/2026-09-25-code-review-2.md) |
| agente-hardening (recomendaciones de las revisiones 1 y 2) † | H-200…H-209 | D-170…D-179 | [evidencia](../evidencia/2026-09-25-hardening-1.md) |
| agente-etiquetas (fuente `CLAUDE` en `pair_labels`, lotes para el anotador) † | H-220…H-229 | D-190…D-199 | [etiquetas-claude.md](../etiquetas-claude.md) |
| orquestador-día (sesión diurna 2026-09-25: scraping, etiquetas, validación) † | H-210…H-219 | D-180…D-189 | [informe-dia-2026-09-25.md](informe-dia-2026-09-25.md) |
| agente-scraper-profundo (modo `deep` del scraper, repo DropTools) † | H-230…H-239 | D-020…D-029 | [evidencia](../evidencia/2026-09-25-scraper-deep.md) |
| agente-cdn † (URLs de imagen con el dominio de relleno del loader; IDs cedidos del rango del orquestador-día) | H-216 | D-184 | [evidencia](../evidencia/2026-09-25-image-cdn.md) |
| agente-calibracion (calibración con las 600 etiquetas CLAUDE: precisión por regla, `ps2`, `bands-v2`, proveedores duplicados) † | H-240…H-249 | D-210…D-219 | [evidencia](../evidencia/2026-09-25-calibracion-etiquetas.md) |
| agente-proveedores (identidad de proveedor `sg-v1` materializada, conteo de identidades en clústeres y ganadores, `bands-v2vt`) † | H-250…H-259 | D-220…D-229 | [supplier-identity.md](../supplier-identity.md), [evidencia](../evidencia/2026-09-25-supplier-identity.md) |
| agente-ranking (compuerta de valor `ranking-v2`, `is_deliverable`/`rank_v2`, exportación para el tester) † | H-260…H-269 | D-230…D-239 | [winners-v2.md §12](../winners-v2.md), [evidencia](../evidencia/2026-09-25-ranking-v2.md) |
| agente-refresco (refresco del pipeline sobre el catálogo ampliado: pares, `ps2`, build `cv2.5`, ganadores, publicación) † | H-270…H-279 | D-240…D-249 | [evidencia](../evidencia/2026-09-25-refresco-cv2.5.md) |
| agente-investigacion † (revisión bibliográfica 05: pasos entre el clasificador y el clusterizador) | H-280…H-289 | D-250…D-259 | [research 05](../research/05-revision-bibliografica-2026-09-25.md) |
| agente-skills † (`.claude/`: skills, agentes, handoff; rama `docs/claude-skills`) | H-300…H-309 | D-270…D-279 | [.claude/README.md](../../.claude/README.md) |
| agente-arquitectura † (auditoría 2 del pipeline con `cv2.5`, pasos faltantes; rama `docs/auditoria-pipeline-2`) | H-310…H-319 | D-280…D-289 | [evidencia](../evidencia/2026-09-25-auditoria-pipeline-2.md) |
| agente-ingenieria † (enriquecimiento dentro de los pares, informes con el scorer del build, fuga del vectorizador; rama `fix/refresco-2`) | H-320…H-329 | D-290…D-299 | [evidencia](../evidencia/2026-09-26-ingenieria-refresco-2.md) |
| agente-ps3 † (scorer `ps3` con 900 etiquetas, umbrales `psb-v3`) | H-330…H-339 | D-300…D-309 | [evidencia](../evidencia/2026-09-26-scorer-ps3.md) |
| agente-verif † (cola `verif` para verificar la cabeza de la lista y base de verificación `claude`; rama `feat/verif-queue`) | H-350…H-359 | D-320…D-329 | [evidencia](../evidencia/2026-09-26-verif-queue.md), [etiquetas-claude.md §2.5](../etiquetas-claude.md), [winners-v2.md §13](../winners-v2.md) |
| agente-experimentos † (experimentos E1, E2, E5, E6, E7 de la revisión 05: fusión de evidencia, `psf-v2`, π medido, inventario privado, captura–recaptura; rama `exp/fusion-psf2`) | H-340…H-349 | D-310…D-319 | [evidencia](../evidencia/2026-09-26-experimentos-fusion-psf2.md) |
| agente-refresco-manana † (cadena completa de la mañana del 2026-09-26: `rv2.2`, `ps2`, `sg-v1`, `cv2.7` con juez en vivo, ganadores con π medido y `q` recalibrada, lista del tester, cola `verif` `b05`; checkout principal, sin cambios de código) | H-370…H-379 | D-340…D-349 | [evidencia](../evidencia/2026-09-26-refresco-cv2.7.md) |
| agente-bandas † (`bands-v3`: `PRICE_GAP` consciente de paquetes, fotos marcador; `ranking-v2m`; rama `feat/bands-v3`) | H-360…H-369 | D-330…D-339 | [evidencia](../evidencia/2026-09-26-bands-v3.md) |
| orquestador-noche (25→26 sep: adopciones D-360…D-364; hallazgos en el rango diurno H-217…H-219) † | — | D-360…D-369 | [informe-dia-2026-09-25.md](informe-dia-2026-09-25.md) |
| agente-ingenieria-2 † (`ranking_report --ranking`, informe de identidades por muestra, alineación de `image_hashes`, cola `rule`, lote `b06`; rama `fix/ingenieria-2`) | H-380…H-389 | D-350…D-359 | [evidencia](../evidencia/2026-09-26-ingenieria-2.md) |
| orquestador-mañana (26 sep: disco, VM de WSL, lote `b06`, reglas medidas, `b07`) | H-390…H-399 | D-370…D-379 | [cronología](cronologia.md) |
| agente-bandas-2 † (`bands-v4`: `VISUAL_TITLE`, `PRICE_GAP` misma foto, marcadores por proveedor; rama `feat/bands-v4`) | H-400…H-409 | D-380…D-389 | [evidencia](../evidencia/2026-09-26-bands-v4.md) |
| orquestador-noche-27 (27→28 sep: sin acceso a DropTools por orden del dueño, venv GPU propio, `cv2.8` con los datos cargados) | H-410…H-419 | D-390…D-399 | [cronología](cronologia.md) |
| agente-bandas-3 (termina `bands-v4` en `feat/bands-v4`; usa lo que dejó libre el agente-bandas-2) | H-402…H-409 | D-380…D-389 | [evidencia](../evidencia/2026-09-26-bands-v4.md) |
| agente-investigacion-3 (inventario privado en Dropi, nombres distintos de un mismo producto, criterio de «baratija») | H-420…H-429 | D-400…D-409 | `docs/research/06…` |
| agente-refresco-cv28 (build `cv2.8` con el catálogo cargado y las reglas vigentes) | H-430…H-439 | D-410…D-419 | `docs/evidencia/2026-09-28-refresco-cv2.8.md` |
| agente-ui-filtros (filtros por número de proveedores, puntaje y margen en `/v2/ganadores`) | H-440…H-449 | D-420…D-429 | [ui-v2.md](../ui-v2.md) |
| agente-proveedores-2 (identidad de proveedor `sg-v2`: cuentas duplicadas por catálogo compartido, H-413) | H-450…H-459 | D-430…D-439 | [supplier-identity.md](../supplier-identity.md) |
| agente-higiene-3 (listing_kind: «despacho …» como flete, productos digitales; H-415) | H-460…H-464 | D-440…D-444 | [hygiene.md](../hygiene.md) |
| agente-ranking-3 (`ranking-v3`: piso de margen absoluto, sin piso de precio; D-393) | H-465…H-469 | D-445…D-449 | [winners-v2.md §12](../winners-v2.md) |
| agente-cuentas (verificación de los enlaces dudosos de `sg-v2`, D-396) | H-470…H-474 | D-450…D-454 | [supplier-identity.md §5](../supplier-identity.md) |
| agente-verif-2 (cola `verif` más estrecha: menos pares triviales, H-412) | H-475…H-479 | D-455…D-459 | [etiquetas-claude.md §2.5](../etiquetas-claude.md) |
| agente-recobrado (auditoría de copias perdidas de los ganadores con búsqueda amplia por foto y título) | H-480…H-484 | D-460…D-464 | `docs/evidencia/2026-09-28-auditoria-recobrado.md` |
| orquestador-noche-27 (continuación del rango, 28 sep) | H-485…H-494 | D-465…D-474 | [cronología](cronologia.md) |
| agente-verif-3 (sub-cola `verif:nbr` de vecinos por foto y título sin piso, D-460/D-467) | H-495…H-499 | D-475…D-479 | [etiquetas-claude.md §2.5](../etiquetas-claude.md) |
| agente-ranking-4 (desempate por demanda en el orden de `ranking-v3`, D-468) | H-500…H-504 | D-480…D-484 | [winners-v2.md §12](../winners-v2.md) |
| agente-vlm (juez visual local `qwen2.5vl:7b` medido contra las etiquetas CLAUDE; verificación de vecinos sin coste de tokens) | H-505…H-509 | D-485…D-489 | `docs/evidencia/2026-09-28-juez-visual-vlm.md` |
| agente-ux (revisión de usabilidad del explorador `/v2/ganadores` para dropshippers, capturas y arreglos de bajo riesgo) | H-510…H-514 | D-490…D-494 | [ui-v2.md](../ui-v2.md) |
| agente-categorias (categorías de Dropi limpias por producto y clúster; filtro por categoría en el explorador) | H-515…H-519 | D-495…D-499 | [ui-v2.md](../ui-v2.md) |
| agente-precio (valor sin el precio sugerido del proveedor: `ranking-v4` por costo y posición de precio) | H-520…H-524 | D-500…D-504 | [winners-v2.md §12](../winners-v2.md) |
| agente-competencia-tipo (saturación del tipo de producto: proveedores de la misma familia/concepto) | H-525…H-529 | D-505…D-509 | [winners-v2.md](../winners-v2.md) |
| agente-fusion (sobre-partición: clústeres de un mismo producto sin unir; etiqueta engañosa del 90 %) | H-530…H-534 | D-510…D-514 | [cluster-v2.md](../cluster-v2.md) |
| orquestador-noche-27 (segunda ampliación, 28 sep) | H-535…H-544 | D-515…D-524 | [cronología](cronologia.md); H-539…H-543 y D-521…D-524: sonda de Dropi con sesión ([evidencia](../evidencia/2026-09-28-sonda-dropi-sesion.md)) |
| agente-enlace (enlace del clustering: pares SAME conocidos que quedan en clústeres distintos; etiquetas como unión obligatoria; `cv2.9`) | H-545…H-549 | D-525…D-529 | [cluster-v2.md](../cluster-v2.md) |
| agente-lista (lista completa de ganadores sin límite, ordenada de menos a más saturados por niveles, paginada) | H-550…H-554 | D-530…D-534 | [ui-v2.md](../ui-v2.md) |
| agente-investigacion-4 (cómo eligen y venden productos los dropshippers de COD en Colombia/LatAm; criterios operables para el puntaje) | H-555…H-559 | D-535…D-539 | `docs/research/07-…` |
| agente-concepto (búsqueda por concepto como la haría un dropshipper: identidades que venden el concepto, D-535) | H-560…H-564 | D-540…D-544 | `docs/evidencia/2026-09-28-busqueda-concepto.md` |
| agente-foto (foto de producto válida: clasificación sin descarga con SigLIP texto-imagen sobre los embeddings guardados; fotos «PRIVADO», logos y capturas fuera de la cabeza) | H-565…H-569 | D-545…D-549 | `docs/evidencia/2026-09-28-foto-valida.md` |
| agente-reembed (embeddings visuales desactualizados tras cambios de URL de foto, H-566/D-548: medir y re-vectorizar) | H-570…H-574 | D-550…D-554 | `docs/evidencia/2026-09-28-reembed.md` |
| orquestador-noche-27 (tercera ampliación, 28 sep tarde) | H-575…H-579 | D-555…D-559 | [cronología](cronologia.md) |
| agente-marca (competencia por marca en la base local, D-524; validación contra las sondas de Dropi) | H-580…H-584 | D-560…D-564 | `docs/evidencia/2026-09-28-competencia-marca.md` |
| agente-vigencia (productos sin ver desde junio, H-544: señal en la API/UI y degradación en el orden) | H-585…H-589 | D-565…D-569 | `docs/evidencia/2026-09-28-vigencia.md` |
| agente-censo (censo del catálogo por proveedor en el scraper de DropTools, D-523) | H-590…H-594 | D-570…D-574 | `docs/evidencia/2026-09-28-censo-proveedor.md` |
| orquestador-30sep (sesión del 30 sep: reanudación, sondas de Dropi, `cv2.9`) | H-595…H-604 | D-575…D-584 | [cronología](cronologia.md) |
| agente-cola-dropi (pares de etiquetas a partir de las sondas de Dropi; lote `b10`) | H-605…H-609 | D-585…D-589 | `docs/evidencia/2026-09-30-cola-dropi.md` |
| agente-catalogo-2 (líneas de variedad de un mismo proveedor —fundas por modelo, vinilos, llaveros, libros, estampados— como catálogo; insumos y repuestos B2B) | H-610…H-614 | D-590…D-594 | `docs/evidencia/2026-09-30-catalogo-2.md` |
| agente-identidad-3 (cuentas gemelas que publican los mismos productos: `sg-v3`) | H-615…H-619 | D-595…D-599 | `docs/evidencia/2026-09-30-identidad-3.md` |
| agente-refresco-cv29 (build `cv2.9`: `bands-v5` + `cluster-v2` + `sg-v3` + etiquetas `b10`, datos de la pasada 3) | H-620…H-629 | D-600…D-609 | `docs/evidencia/2026-09-30-refresco-cv2.9.md` |
| agente-senales (5 señales de vendibilidad desde Dropi: rotación de stock, inventario privado, banda de precio, presentación del proveedor, categoría; medir antes de implementar) | H-630…H-634 | D-610…D-614 | `docs/evidencia/2026-09-30-senales-vendibilidad.md` |
| agente-muestra-votos (muestra variada de ≈ 200 productos para el «Tinder de productos» multiusuario y análisis de acuerdo) | H-635…H-639 | D-615…D-619 | `docs/evidencia/2026-09-30-muestra-votos.md` |
| agente-tendencias (Google Trends: interés, pendiente, estacionalidad y consultas en ascenso por concepto) | H-640…H-644 | D-620…D-624 | `docs/evidencia/2026-09-30-tendencias.md` |
| agente-investigacion-anuncios (cómo obtener datos de la Biblioteca de anuncios de Meta y de Mercado Libre de forma enfocada) | H-645…H-649 | D-625…D-629 | `docs/research/08-…` |
| agente-tendencias-2 (continúa la medición de Trends del 30 sep en `feat/tendencias-2`; usa el rango sin escribir del agente-tendencias) | H-640…H-644 | D-620…D-624 | `docs/evidencia/2026-09-30-tendencias.md` |
| orquestador-02oct (reanudación de cv2.9, fusiones del 2 oct) | H-653…H-659 | D-633…D-639 | `.claude/HANDOFF.md` |
| agente-hotfix-vigilante (el vigilante del vectorizador para ante cualquier paso pesado; `embed_titles` sin Ollama sale con error) | H-650…H-652 | D-630…D-632 | `docs/evidencia/2026-10-02-vigilante.md` |
| agente-censo (censo del catálogo por proveedor con el modo `census` de DropTools; cobertura medida en la BD) | H-660…H-664 | D-640…D-644 | `docs/evidencia/2026-10-05-censo.md` |
| agente-exito (orden «probabilidad de éxito» con los votos del Tinder, vendibilidad y saturación) | H-665…H-669 | D-645…D-649 | `docs/evidencia/2026-10-05-exito.md` |
| agente-insumos-2 (ferretería y repuestos de Herramientas como insumo; aviso de precio anómalo) | H-670…H-674 | D-650…D-654 | `docs/evidencia/2026-10-05-insumos-2.md` |
| orquestador-05oct | H-675…H-679 | D-655…D-659 | `.claude/HANDOFF.md` |
| agente-competencia (fase 2: tiendas Shopify que ya venden el producto, precios y precio competitivo con margen real) | H-680…H-689 | D-660…D-669 | `docs/evidencia/2026-10-05-competencia.md` |
| agente-meta-2 (fase 2: consulta asistida de la Biblioteca de anuncios de Meta y su registro) | H-690…H-694 | D-670…D-674 | `docs/evidencia/2026-10-05-meta.md` |
| agente-invima (registro sanitario INVIMA de los candidatos de Belleza, Salud y Bienestar) | H-695…H-699 | D-675…D-679 | `docs/evidencia/2026-10-05-invima.md` |
| orquestador-15oct (reanudación tras la parada del 5 oct) | H-700…H-704 | D-680…D-684 | `.claude/HANDOFF.md` |
| agente-concepto-v2 (competencia de concepto que vea los conceptos llenos de H-675/H-676) | H-705…H-714 | D-685…D-694 | `docs/evidencia/2026-10-15-concepto-v2.md` |
| agente-votos-2 (ronda 2 del Tinder: 200 productos por muestreo activo, página `LV2` con «¿por qué no?») | H-715…H-719 | D-695…D-699 | `docs/evidencia/2026-10-15-votos-ronda2.md` |
| agente-hotfix-psycopg (psycopg 3 bloqueado por el control de aplicaciones de Windows: alternativa con psycopg2 en el pipeline) | H-720…H-724 | D-700…D-704 | `docs/evidencia/2026-10-15-hotfix-psycopg.md` |
| agente-refresco-cv210 (build `cv2.10` con la pasada 4 completa, concepto-v2 «raise» y exito) | H-725…H-734 | D-705…D-714 | `docs/evidencia/2026-10-15-refresco-cv2.10.md` |
| **libres** | **H-155…H-159, H-177…H-179, H-735 en adelante** | **D-090…D-099, D-135…D-139, D-166…D-169, D-715 en adelante** | — |

Una sesión nueva pide un rango libre al orquestador (o al dueño) y lo anota en esta tabla **antes** de escribir
el primer ID. Si dos entradas comparten ID por error (ya pasó con H-003, ver H-146), no se renumera la antigua: se
añade una nota en la nueva.

## Cómo continuar

Guía para una sesión nueva, humana o agente, que retoma el proyecto.

Con Claude Code, empiece por [`.claude/README.md`](../../.claude/README.md): traspaso de la última sesión
(`.claude/HANDOFF.md`), skills con los procedimientos y comandos verificados (contexto, scraper, refresco, etiquetado,
calibración, bitácora, cierre de sesión) y briefs base de los agentes. La bitácora sigue siendo la fuente de los
porqués y de las cifras (D-270).

### 1. Orden de lectura

1. [README.md](../../README.md): qué hace el motor v2 y qué **no** está verificado.
2. [estado-actual.md](estado-actual.md): qué está fusionado, qué está en curso, qué está bloqueado; y el
   [informe de la noche](informe-noche-2026-09-25.md) si viene de la sesión del 2026-09-24/25.
3. [plan-v2.md](plan-v2.md): por qué v2 y en qué fase va cada cosa.
4. [architecture-v2.md](../architecture-v2.md) y [runbook-v2.md](../runbook-v2.md): cómo encaja y cómo se ejecuta.
5. Las decisiones **vigentes** que toquen su tarea ([decisiones.md](decisiones.md); busque el tema, no lea en orden:
   las propuestas de un agente las adopta o no el orquestador en un `D-0NN` posterior, p. ej. D-014 adopta
   D-040…D-044).
6. Los hallazgos citados por esas decisiones ([hallazgos.md](hallazgos.md)) y la evidencia que citan.
7. El documento de la fase que va a tocar y su evidencia.
8. Las últimas filas de [cronologia.md](cronologia.md). Ojo: las horas escritas por el orquestador entre
   «2026-09-24 23:00» y «2026-09-25 02:35» son **estimadas** y van ~1 h 45 min adelantadas; la fila de las 00:50
   lo corrige. Desde entonces se usa la hora real de `date`.

### 2. Política de ramas

- **`main` es intocable** (D-001): solo el dueño decide qué sube.
- **`desarrollo` es la rama de integración.** Nadie trabaja directamente en ella salvo el orquestador al fusionar.
- Cada tarea vive en su rama desde `desarrollo`: `feat/<fase>`, `fix/<tema>`, `docs/<tema>`, y en su propio
  **worktree** hermano del repositorio:
  ```bash
  git -C market-saturation-engine worktree add ../mse-wt-<nombre> -b feat/<nombre> desarrollo
  cp market-saturation-engine/.env ../mse-wt-<nombre>/.env     # .env no está en git
  ```
- Commits pequeños con prefijo (`feat(...)`, `fix(...)`, `docs(...)`, `test(...)`, `chore(...)`) y la línea
  `Co-Authored-By` que indique la sesión.
- Un agente **no fusiona** en `desarrollo`: deja su rama lista y el orquestador fusiona.

### 3. Fusionar un worktree

En el worktree, antes de dar la rama por terminada:

```bash
git merge desarrollo                                        # traer lo último de desarrollo
py manage.py migrate                                        # si llegaron migraciones nuevas
py -m pytest -q                                             # BD de pruebas propia por checkout (D-121)
```

- `cronologia.md`, `decisiones.md` y `hallazgos.md` usan **`merge=union`** (`.gitattributes`): git conserva las
  líneas de ambos lados sin conflicto. Después de fusionar, revise que no haya filas duplicadas ni una tabla
  partida: la unión también duplica líneas idénticas (H-146).
- `estado-actual.md` **no** es de unión: lo sobreescribe el orquestador; en un conflicto, gana la versión de
  `desarrollo`.
- El orquestador fusiona con `git merge --no-ff <rama>` en `desarrollo`, corre los tests y registra la fusión en
  la cronología. Luego: `git worktree remove ../mse-wt-<nombre>`.

### 4. Migraciones y migraciones de fusión

- Numere **después** de la última hoja de `desarrollo` (hoy `0022_hardening`, al fusionar `fix/hardening-1`).
- Si su rama y otra crearon migraciones en paralelo, al fusionar habrá dos hojas: el orquestador añade una
  `NNNN_merge_A_B` sin operaciones (`py manage.py makemigrations --merge`) o renumera la migración de datos (así se
  hizo con la de la revisión, que pasó de 0014 a 0016; H-141).
- `mse_dev` es compartida: aplique solo **sus** migraciones con `py manage.py migrate saturation_engine <NNNN>` y
  anótelo en la evidencia. Si `migrate` falla por secuencias, ver el
  [runbook §6](../runbook-v2.md#6-problemas-conocidos) (H-087).
- La cadena completa y por qué existe cada fusión: [architecture-v2.md §6](../architecture-v2.md#6-cadena-de-migraciones).

### 5. Reglas de evidencia

1. **Ninguna cifra sin fuente.** Todo número de un documento sale de un archivo de `docs/evidencia/` (salida de
   un comando, un script de reporte, una consulta SQL) o de un hallazgo que la cite.
2. Nombre: `docs/evidencia/AAAA-MM-DD-<tema>.md`, con fecha real, rama, BD, comandos exactos y commit. Los datos
   crudos van en `docs/evidencia/<tema>/`.
3. Las tablas las genera un script (`scripts/*_report.py`), no se copian a mano; si algo se escribió a mano, se
   dice.
4. Distinga **vigente** de **propuesta**: una decisión de un agente es propuesta hasta que el orquestador la adopte.
5. Lo que no se pudo medir se dice («no medido», «pendiente de evidencia»), nunca se estima en silencio.
6. Cronología: una fila por hito, con la hora de `date` y el enlace a la evidencia.
7. Credenciales: nunca en el repositorio, la bitácora ni los logs (D-003).

### 6. Recursos compartidos

- **BD `mse_dev`** (docker `market-saturation-engine-db-1`, puerto 5434): la usan todos los agentes a la vez.
  Solo lectura salvo las tablas de su fase; nunca `TRUNCATE` ni borrados masivos fuera de su build.
- **GPU**: un solo modelo de Ollama a la vez; agrupe su trabajo por modelo y respete el orden de prioridad de
  D-016 ([architecture-v2.md §8](../architecture-v2.md#8-modelos-locales-y-uso-de-la-gpu)).
- **Login a Dropi**: bloqueado para agentes (H-019, D-008); lo ejecuta el dueño.
