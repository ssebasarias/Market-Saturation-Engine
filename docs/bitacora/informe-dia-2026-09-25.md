# Informe del día y la noche del 25 al 26 de septiembre de 2026 (para el dueño)

> Borrador vivo: se actualiza en cada hito y se entrega cuando el dueño lo pida. Última actualización: 2026-09-25 22:30.
> Todo lo que se afirma tiene evidencia en `docs/evidencia/` o en la bitácora (`docs/bitacora/`). Lenguaje llano; los detalles técnicos están enlazados.

## 1. En una página

- **Entramos de verdad a Dropi.** El scraper de DropTools hace login con contraseña y 2FA; además abrí una sesión real en el navegador del MCP y te envié las capturas (08:20).
- **El catálogo de Dropi es ~10 veces más grande de lo que teníamos.** Anoche trabajábamos con 26,000 productos; hoy el scraper en modo profundo (un solo login, paginación de la API interna, ritmo humano, cero bloqueos 429) capturó **más de 180,000 productos únicos** en el día; el catálogo real ronda los **243,000** y unas **7,200 cuentas de proveedor**.
- **Consecuencia inmediata:** el 27 % de los "ganadores" de anoche dejaron de serlo al aparecer más proveedores del mismo producto. La lista de anoche (`cv2.3`) no era fiable porque cubría el 11 % del catálogo. La lista de hoy (`cv2.5`, publicada a las 21:43) cubre el 45 %; la de la mañana cubrirá más.
- **Entrené el sistema con mi criterio de dropshipper:** 900 pares de productos etiquetados (mismo producto / variante / distinto) mirando todas las fotos, con 10 anotadores en paralelo y revisión por muestreo mía (20 de 20 coincidencias). Con esas etiquetas medimos y corregimos: las reglas automáticas fusionaban mal 1 de cada 3 pares difíciles; ahora aciertan 96 % y el modelo de puntuación (`ps2`) 97 %.
- **Descubrimos dos cosas que inflaban o deformaban el conteo de proveedores:** proveedores con varias cuentas (mismo teléfono o tienda; 245 cuentas eran 113 proveedores) y catálogos espejo (tiendas que clonan fotos y precios). Ya contamos identidades, no cuentas.
- **La lista ya no premia baratijas:** con una compuerta de valor (precio, margen, stock, foto, título) y un orden explicable, el top pasó de "pin de uñas, control remoto, removedor" a productos de 58,000 a 500,000 COP con margen real. Falta marcar réplicas de marca y artículos para adultos (los verás señalados).
- **Investigación:** 35 fuentes científicas y técnicas revisadas con citas (`docs/research/05`), con 8 pasos que faltan entre el clasificador y el clusterizador y experimentos en marcha esta noche.

## 2. Qué hay para que pruebes (cuando lo pidas)
- Lista para el tester: `docs/evidencia/tester/<build>/ganadores.md` (top-100 entregables con foto, precios, margen, proveedores/cuentas, enlace a Dropi y columnas para tu veredicto) y `hoja-de-etiquetado.md` (instrucciones de 10 líneas).
- Interfaz: «Ganadores v2» con el filtro «entregables» y el orden «Ranking v2 (valor)»; «Revisión de pares» para que tú o el tester etiqueten (mide el acuerdo humano–Claude).

## 3. Cómo se hizo (resumen de pasos nuevos respecto a tu lógica inicial)
1. Scraping profundo por API con un solo login (repo DropTools, rama `feat/scraper-catalog-deep`).
2. Etiquetas de Claude como verdad-terreno y calibración de reglas, modelo de puntuación y bandas (`bands-v2vt`, `ps2`, próximamente `ps3`).
3. Identidad de proveedor (`sg-v1`): teléfono, tienda o nombre+ciudad unen cuentas.
4. Compuerta de valor y ranking v2 para la lista entregable.
5. Corte por fecha para builds reproducibles mientras el catálogo sigue creciendo.
6. Corrección del dominio de imágenes del loader (afectaba a todas las descargas de hoy).
7. Carpeta `.claude/` con skills, agentes y handoff para que cualquier sesión retome el trabajo.

## 4. Lo que aprendimos de Dropi (hechos medidos)
- Límite de 50 peticiones por ventana; con 12 por minuto no hubo ningún bloqueo en todo el día. Errores 400 transitorios en offsets profundos (reintentables).
- El orden "aleatorio" del catálogo se comporta como muestreo con reemplazo: una pasada completa ve ~63 % de los productos; dos, ~86 %. Por eso corre una segunda pasada esta noche y el conteo de proveedores se corrige con la cobertura medida (π).
- El índice no trae ventas ni fecha; sí trae stock por bodega y un campo de inventario privado que podría ser señal de demanda (por confirmar contigo).
- La búsqueda por texto de Dropi no sirve como censo (0–4 resultados por frase).

## 5. Números del día (con fuente)
| Qué | Anoche | Hoy 22:30 | Fuente |
|---|---|---|---|
| Productos en la base | 25,958 | ≈ 150,000 y subiendo | `estado-actual.md`, logs del loader |
| Cobertura del catálogo | ≈ 11 % | ≈ 45 % en `cv2.5`; ≈ 63 % al cerrar la pasada | H-214, H-280 |
| Etiquetas de pares | 0 | 900 (CLAUDE) | `2026-09-25-etiquetas-claude.md` |
| Precisión de fusiones automáticas (pares difíciles) | 67 % | 96 % (`bands-v2vt`) | `2026-09-25-calibracion-etiquetas.md` |
| Candidatos / entregables | 16,961 / — | 51,298 / 24,791 (`cv2.5`) | `2026-09-25-refresco-cv2.5.md` |
| Cuentas → identidades de proveedor | — | 5,680 → 5,551 | `2026-09-25-supplier-identity.md` |
| Tests del proyecto | 827 | 1,020+ | cronología |

## 6. Pendientes que necesitan tu decisión
- Ejecutar el `UPDATE` de `product_images` (D-184) cuando estés en el PC.
- Reglas de permiso si quieres orden estable o ritmo más rápido en el scraper (denegadas al agente por el clasificador).
- Confirmar qué significa el «inventario privado» en Dropi.
- Liberar espacio en C: (quedan ~15 GB; la base ya ocupa 15 GB) o mover la base a otro disco.
- Etiquetar 50–100 pares en «Revisión de pares» para medir el acuerdo contigo o con el tester.

## 7. Cronología de la noche (se completa)
- 21:43 `cv2.5` publicado. 21:52 plan de la noche (D-186). 22:03 lote b03 (900 etiquetas). 22:25 `.claude/` fusionado. …

_(Continúa: resultados de la noche, build de la mañana, lista final para el tester.)_
