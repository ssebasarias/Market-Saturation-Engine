# Registro de decisiones

Formato: **ID · Fecha · Título** → Contexto / Opciones / Decisión / Evidencia / Estado.

---

## D-001 · 2026-09-24 · Rama `desarrollo` como integración; `main` intocable
- **Contexto:** el dueño quiere `main` limpio (solo producción). Todo el trabajo nocturno debe integrarse en `desarrollo`.
- **Decisión:** se crea `desarrollo` desde `main@2dcfa1e`. Las ramas de feature derivan de `desarrollo` y se fusionan de vuelta a `desarrollo`. Nada se sube a `main`.
- **Estado:** vigente.

## D-002 · 2026-09-24 · Bitácora en español, evidencia obligatoria
- **Contexto:** el dueño pidió trazabilidad de decisiones y evidencia irrefutable.
- **Decisión:** toda decisión y hallazgo se registra aquí con ID; toda afirmación de funcionamiento enlaza a `docs/evidencia/`. Idioma: español (los papers se citan con su título original).
- **Estado:** vigente.

## D-003 · 2026-09-24 · Credenciales de Dropi: nunca en el repo ni en logs
- **Contexto:** el bot de confirmaciones de DropTools ya sabe entrar a Dropi (email + contraseña + TOTP). El clasificador de permisos del entorno bloqueó explícitamente la lectura/copia de valores de credenciales.
- **Decisión:** el scraper de este proyecto **carga las credenciales en tiempo de ejecución** desde la fuente que ya usa DropTools (variables de entorno / BD de DropTools), a través de un `CredentialsProvider`. Ningún valor se copia al repo, a la bitácora ni a los logs. Se verifica que el login funciona por evidencia indirecta (captura de pantalla post-login, conteo de productos capturados).
- **Estado:** vigente.

<!-- agente-similitud: D-040 … D-044 (PROPUESTAS; decide el orquestador). Evidencia: docs/evidencia/2026-09-24-similarity-study.md -->

## D-040 · 2026-09-24 · Clustering con average-linkage exacto sobre visual + título, con cannot-link suave — **propuesta**
- **Contexto:** las componentes conexas encadenan productos sin relación (H-046). El average-linkage las acota (H-047).
- **Opciones:**
  - (a) componentes conexas con umbral;
  - (b) kNN mutuo;
  - (c) average-linkage solo visual;
  - (d) average-linkage sobre la fusión 0.6·visual + 0.4·título, con cannot-link suave entre listados del mismo proveedor.
- **Propuesta:** opción (d).
  - Corte en 0.85 para el nivel «producto»; 0.88 si se busca un SKU estricto.
  - Se calcula exacto dentro de cada componente del grafo ≥ corte.
  - Las componentes conexas quedan solo como diagnóstico, con alarma si una componente supera 50 productos.
  - Los 6,551 productos sin embedding visual usan un camino solo-texto: coseno de título ≥ 0.95, o Jaccard ≥ 0.81.
- **Comportamiento esperado** (T12): 1,751 clústeres multi-proveedor que cubren 5,138 productos, con tamaño máximo 19 y p99 de 10.
- **Evidencia:** T12, T9b, `componentes_top10.md`.
- **Estado:** propuesta.

## D-041 · 2026-09-24 · Umbrales por pares y árbitro priorizado en la zona gris — **propuesta**
- **Contexto:** la zona gris visual es ancha (H-044), y con pocos duplicados reales entre los candidatos la precisión cae (T9b).
- **Propuesta:**
  - **Aceptar automáticamente** si se cumple cualquiera de:
    - coseno visual ≥ 0.953;
    - pHash ≤ 4;
    - coseno visual en [0.783, 0.953) y además (coseno de título ≥ 0.867 o Jaccard ≥ 0.81).
  - **Rechazar automáticamente** si el coseno visual es < 0.783 y el coseno de título es < 0.95.
  - **El resto va a un árbitro** (un VLM que ve imágenes y títulos). Primero los pares que tocan clústeres candidatos a «ganador».
  - Los umbrales se recalibran después de etiquetar `review_pairs.csv`.
- **Evidencia:** T9, T10, T11, T11b.
- **Estado:** propuesta.

## D-042 · 2026-09-24 · El embedding solo-título reemplaza al vector título+HTML para emparejar — **propuesta**
- **Contexto:** H-041 y H-049.
- **Propuesta:**
  - Usar un embedding solo del título con MiniLM, normalizado con NFKC, minúsculas y espacios. **Sin quitar códigos.**
  - Añadir el Jaccard de tokens del título como señal.
  - La descripción, si se usa, va limpia de HTML y en un embedding aparte.
- **Evidencia:** T3, T7, `proxies_casos_limite.md`.
- **Estado:** propuesta.

## D-043 · 2026-09-24 · pHash solo dentro del vectorizador, como aceptación automática — **propuesta**
- **Contexto:** H-045. El pHash es preciso pero cubre muy pocos pares.
  - Una descarga aparte cuesta 439.8 kB por imagen (T4), unos 11 GB para 26 mil productos.
- **Propuesta:** calcular el pHash cuando el vectorizador ya descargó la imagen, y usarlo solo para aceptar pares (hamming ≤ 4 fuerza la unión).
  - Aporte esperado: saca de la zona gris 13 de 104 pares con imagen casi idéntica (T11).
- **Estado:** propuesta.

## D-044 · 2026-09-24 · Contar proveedores distintos y validar con la hoja de revisión — **propuesta**
- **Contexto:** H-048 y H-042.
- **Propuesta:**
  - El número de competidores de un clúster es el número de **proveedores distintos**, no de listados.
  - Mantener el cannot-link suave entre listados del mismo proveedor.
  - Etiquetar `docs/evidencia/similarity-study/review_pairs.csv` (120 pares en 4 bandas visuales) con VLM y/o humano antes de congelar umbrales.
  - Volver a correr `scripts/similarity_study.py` como prueba de regresión.
- **Estado:** propuesta.
