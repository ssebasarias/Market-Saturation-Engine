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

## D-030 · 2026-09-24 · Higiene como columnas derivadas y versionadas (`hygiene_version = 'h1'`)
- **Contexto:** la auditoría (causas #5, #7, #10) muestra que título, descripción, peso y dimensiones se usan crudos como señal. Corregirlos en sitio destruiría el dato original y haría irreproducible cualquier ajuste de reglas.
- **Opciones:** (a) limpiar las columnas crudas en el loader; (b) tabla aparte; (c) columnas derivadas en `products`.
- **Decisión:** (c). Migración `0003_hygiene_fields` añade `title_clean`, `title_core` (índice), `description_clean`, `title_signals`, `listing_kind` (índice), `listing_kind_reason`, `weight_kg_norm`, `volume_cm3_norm`, `hygiene_version`. Las columnas crudas no se tocan; `normalize_products` es idempotente y `updated_at` no se modifica. Cualquier cambio de reglas obliga a subir `HYGIENE_VERSION`.
- **Evidencia:** `docs/evidencia/2026-09-24-higiene.md` §1–§2; `docs/hygiene.md`.
- **Estado:** vigente.

## D-031 · 2026-09-24 · Placeholders físicos → NULL
- **Contexto:** H-030: peso 1.00 en el 43.5 % de los listings; dimensiones 0³ / 1³ / 10³ en el 35.3 %; el mismo número en los cuatro campos en el 14.8 %. `_ratio_min_max` del Decider convertía «ambos placeholder» en similitud 1.0.
- **Decisión:** peso ≤ 0 o = 1.00 → NULL; alguna dimensión ≤ 0 o faltante → volumen NULL; cubo 1×1×1 o 10×10×10 → NULL; peso = largo = ancho = alto → ambos NULL. Otros cubos uniformes (15³, 20³…) **no** se anulan (sospechosos pero sin evidencia suficiente; 2,577 listings). NULL significa «sin evidencia», nunca «igual a otro NULL».
- **Evidencia:** reporte §5; `tests/test_physical_normalizer.py`.
- **Estado:** vigente.

## D-032 · 2026-09-24 · Unidad del peso: > 50 = gramos; límites de plausibilidad
- **Contexto:** H-031: Dropi no declara unidad; por encima de 50 los valores son gramos redondos (1000, 100, 500, 200, 3000) y los títulos lo confirman («Shilajit 250», «Motobomba 25000»).
- **Decisión:** peso > 50 → ÷ 1000 (kg). Peso en (1, 50] se deja en kg (banda ambigua, 1,879 listings; error residual aceptado). Tras convertir, > 100 kg → NULL; algún lado > 300 cm → volumen NULL. 1000 g no se trata como placeholder. Constantes `GRAMS_THRESHOLD`, `MAX_WEIGHT_KG`, `MAX_DIM_CM` en `physical_normalizer.py`.
- **Evidencia:** reporte §5.1 (tabla de valores más frecuentes con su interpretación).
- **Estado:** vigente; revisar la banda (1, 50] con verdad de campo si el peso vuelve a usarse como señal.

## D-033 · 2026-09-24 · `title_core` como clave de identidad de producto
- **Contexto:** los títulos traen prefijos privados («DI », «VX »), códigos internos («DY-BW840», «Ref: BC2454BA»), emojis, variantes (talla, color, cantidad) y variaciones de acentos que impiden comparar productos entre proveedores.
- **Decisión:** `title_clean` = NFKC + minúsculas − prefijos curados (`SUPPLIER_PREFIXES`, solo antes de una palabra en Title case) − códigos tipo SKU − emojis/puntuación, conservando modelos (`F9`, `W26`, `T500`) y especificaciones (`1400w`, `1080p`). `title_core` = `title_clean` − cantidad − talla/medida − color, sin acentos. Colores ambiguos (rosa, vino, crema, café…) solo cuentan tras «color»/«tono». Si el núcleo queda solo en palabras de paquete («combo») se usa el título limpio. Es clave de **bloqueo/candidatos**, no veredicto.
- **Evidencia:** 104 tests en `tests/test_text_normalizer.py`; reporte §7 y §10; limitaciones medidas en `docs/hygiene.md` §1.5.
- **Estado:** vigente.

## D-034 · 2026-09-24 · Tipos de listing con reglas conservadoras
- **Contexto:** H-005 / H-033: «ENVIO PRIORITARIO», garantías, «prueba 2», nombres de tienda a 1 COP se contaban como productos y competidores.
- **Decisión:** `classify_listing` → `PRODUCT` (defecto), `SHIPPING_FEE`, `SERVICE_OR_ADJUSTMENT`, `TEST_OR_PLACEHOLDER`, con `reason`. La palabra clave debe **encabezar** el título; los títulos genéricos o de tienda solo se marcan con precio ≤ 100 COP (`LOW_PRICE_COP`); la descripción solo confirma títulos cortos ambiguos («PRIORITARIO»). Los títulos que son solo una referencia o un número a precio real siguen siendo PRODUCT.
- **Evidencia:** 68 tests (incluye contraejemplos como «Envío gratis incluido – Audífonos F9»); los 54 listings marcados revisados uno a uno (`docs/evidencia/2026-09-24-higiene.md` §3).
- **Estado:** vigente.

## D-035 · 2026-09-24 · Competencia = proveedores distintos activos; cortes de tier en un solo dict
- **Contexto:** causa raíz #7: `total_competitors` contaba listings (clúster #232: 52 «competidores», casi todos del proveedor 13296).
- **Decisión:** `distinct_active_suppliers` / `distinct_active_suppliers_by_cluster` cuentan `DISTINCT supplier_id` de listings `is_active` con `listing_kind = 'PRODUCT'`. `competition_tier`: NONE 0 · UNIQUE 1 · LOW 2 · MEDIUM 3–5 · HIGH 6–10 · SATURATED > 10, cortes en `COMPETITION_TIER_CUTPOINTS` para calibrarlos después. El vocabulario difiere del campo existente `unique_product_clusters.competition_tier` (LOW/MID/HIGH/SATURATED); alinear al integrar el winner scoring.
- **Evidencia:** `tests/test_saturation_metrics.py`; reporte §7 (distribución de tiers por `title_core`).
- **Estado:** vigente (cortes provisionales, sin calibrar contra demanda).

## D-036 · 2026-09-24 · `listing_kind` conserva DEFAULT en PostgreSQL (`db_default`)
- **Contexto:** Django elimina el DEFAULT de la BD tras `AddField`; el loader (insert de SQLAlchemy) y `scripts/import_droptools_dataset.sh` (copy de psql) insertan sin conocer la columna y romperían por NOT NULL.
- **Decisión:** `CharField(default='PRODUCT', db_default='PRODUCT')`. Las filas nuevas quedan `PRODUCT` con `hygiene_version = NULL` hasta que `normalize_products --only-missing` las procese.
- **Evidencia:** `tests/test_hygiene_fields.py::test_raw_sql_insert_without_listing_kind_gets_db_default`.
- **Estado:** vigente.

## D-037 · 2026-09-24 · `config/settings.py` carga `.env` con python-dotenv
- **Contexto:** `manage.py` y los scripts requerían exportar `POSTGRES_*` a mano; si no, apuntaban a `mse_db:5432`.
- **Decisión:** `load_dotenv(BASE_DIR / '.env', override=False)` si python-dotenv está instalado (ya está en `requirements.txt`). Las variables reales del entorno (docker compose, CI) siempre ganan.
- **Estado:** vigente. Coincide con el cambio de `desarrollo` en `082280e` (hecho en paralelo); esta rama dejó `config/settings.py` idéntico al de `desarrollo` para que ese archivo fusione sin conflicto.

## D-038 · 2026-09-24 · Tests con pytest + pytest-django; los de BD se saltan si no hay BD
- **Decisión:** `pytest.ini` (`DJANGO_SETTINGS_MODULE = config.settings`, `testpaths = tests`). Los normalizadores son funciones puras testeadas sin BD. Los tests `@pytest.mark.django_db` usan `test_mse_dev` (creada por pytest-django en el mismo servidor) y `tests/conftest.py` los marca como *skip* si PostgreSQL no responde.
- **Evidencia:** `docs/evidencia/2026-09-24-higiene.md` §4 (229 passed).
- **Estado:** vigente.

## D-039 · 2026-09-24 · La duplicación por `title_core` exacto es una cota inferior, no el clustering
- **Contexto:** hace falta una primera cifra de duplicación entre proveedores antes de rehacer el clusterizador.
- **Decisión:** el reporte mide grupos de `title_core` idéntico con ≥ 2 proveedores distintos (universo: activos, PRODUCT). Se presenta como **estimación conservadora**: no ve duplicados con títulos distintos y puede fusionar modelos distintos con título genérico. No sustituye la identidad por imagen + embeddings.
- **Evidencia:** reporte §7 (H-035).
- **Estado:** vigente.
