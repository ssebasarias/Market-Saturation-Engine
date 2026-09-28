"""
Módulo de carga ETL (Django Command) - Versión Mejorada
Procesa archivos JSONL de raw_data con validación de calidad y gestión de archivos.
"""
import os
import json
import logging
import pathlib
import sys
import time
import gzip
import shutil
from datetime import datetime, timezone
from collections import defaultdict
import traceback

from django.core.management.base import BaseCommand
from dotenv import load_dotenv
from sqlalchemy import create_engine, text, MetaData, func
from sqlalchemy.orm import sessionmaker
from sqlalchemy.dialects.postgresql import insert

from saturation_engine.services.image_urls import PLACEHOLDER_CDN_BASE, is_placeholder_url


def _normalize_rows(rows: list[dict], optional_cols: tuple[str, ...]) -> set[str]:
    """Forces all dicts in `rows` to share the same key set so SQLAlchemy's
    multi-row INSERT compiles. Returns the set of optional cols actually
    present in at least one row (caller uses this for COALESCE on-conflict).

    Without this, a batch where one supplier has `store_phone` and another
    doesn't fails with:
        CompileError: INSERT value for column suppliers.<col> is explicitly
        rendered as a boundparameter ... a Python-side value or SQL expression
        is required
    """
    present = {c for c in optional_cols if any(c in r for r in rows)}
    for r in rows:
        for c in present:
            r.setdefault(c, None)
    return present

load_dotenv()

# ─────── Configuración de Logs ───────
LOG_DIR = pathlib.Path(os.getenv("LOG_DIR", "/app/logs"))
try:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
except OSError:
    LOG_DIR = pathlib.Path(".")

logger = logging.getLogger("loader")
logger.setLevel(logging.INFO)
formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")

try:
    fh = logging.FileHandler(LOG_DIR / "loader.log", encoding='utf-8')
    fh.setFormatter(formatter)
    logger.addHandler(fh)
except OSError:
    pass

ch = logging.StreamHandler(sys.stdout)
ch.setFormatter(formatter)
logger.addHandler(ch)

# Directorios
RAW_DIR = pathlib.Path(os.getenv("RAW_DIR", "/app/raw_data"))
PROCESSED_DIR = RAW_DIR / "processed"
PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

# Configuración
PROCESS_INTERVAL = 300  # 5 minutos
COMPRESS_PROCESSED = True  # Comprimir archivos procesados en lugar de eliminarlos

# Image CDN base. The ingestion layer emits `gallery[].urlS3` (or `.url`) as
# path relativo (ej: "colombia/products/<id>/<file>.webp") — necesita este
# prefix para ser una URL fetcheable (validada contra JSONLs históricos).
# Sale de IMAGE_CDN_BASE (.env); el dominio de relleno es solo el último recurso
# y el arranque lo avisa con un WARNING (H-216: la pasada del 2026-09-25 guardó
# ~26,600 filas de product_images con él). Los lectores resuelven el relleno al
# leer (saturation_engine/services/image_urls.py, D-184).
def loader_image_cdn_base() -> str:
    """Base para las rutas relativas del gallery: env ``IMAGE_CDN_BASE``; si falta, el relleno."""
    base = (os.getenv("IMAGE_CDN_BASE") or "").strip()
    return base.rstrip("/") + "/" if base else PLACEHOLDER_CDN_BASE


def check_image_cdn_base(base: str | None = None, log=None) -> str:
    """Registra en el arranque qué base usa el loader; WARNING claro si es el dominio de relleno."""
    log = log or logger
    base = base or IMAGE_CDN
    if is_placeholder_url(base):
        log.warning(
            f"⚠️ IMAGE_CDN_BASE sin definir o de relleno: las URLs de product_images se guardarán con {base}, "
            "que no se puede descargar (H-216). Define IMAGE_CDN_BASE en .env "
            "(p. ej. https://d39ru7awumhhs2.cloudfront.net/) y reinicia el loader."
        )
    else:
        log.info(f"🖼️ Base de imágenes (IMAGE_CDN_BASE): {base}")
    return base


IMAGE_CDN = loader_image_cdn_base()


def _full_image_url(raw, cdn_base: str | None = None) -> str | None:
    """``urlS3`` / ``url`` del scraper → URL absoluta (las relativas cuelgan de ``cdn_base``)."""
    if not raw or not isinstance(raw, str):
        return None
    raw = raw.strip()
    if not raw:
        return None
    if raw.startswith("http://") or raw.startswith("https://"):
        return raw
    return (cdn_base or IMAGE_CDN) + raw.lstrip("/")


def _resolve_image_url(record: dict, cdn_base: str | None = None) -> str | None:
    """
    Devuelve la URL completa http(s) de la imagen del producto, o None si no
    se puede construir. Reglas:
      - Toma `image_url` plano si existe.
      - Si no, toma `gallery[0].urlS3` o `gallery[0].url`.
      - Si el valor empieza con http(s), retorna tal cual.
      - Si es path relativo, antepone IMAGE_CDN (IMAGE_CDN_BASE).
      - Si está vacío o no parseable como ruta de imagen, retorna None.
    """
    img_raw = record.get("image_url")
    if not img_raw:
        gallery = record.get("gallery") or []
        if isinstance(gallery, list) and gallery and isinstance(gallery[0], dict):
            img_raw = gallery[0].get("urlS3") or gallery[0].get("url")
    return _full_image_url(img_raw, cdn_base)


def _gallery_image_rows(pid, gallery, now, cdn_base: str | None = None) -> list[dict]:
    """Filas de ``product_images`` para el gallery de un producto (rutas relativas → ``cdn_base``)."""
    rows = []
    if not isinstance(gallery, list):
        return rows
    for pos, img_obj in enumerate(gallery):
        if not isinstance(img_obj, dict):
            continue
        url_full = _full_image_url(img_obj.get("urlS3") or img_obj.get("url"), cdn_base)
        if not url_full:
            continue
        rows.append({
            "product_id": pid,
            "url": url_full,
            "position": pos,
            "is_main": bool(img_obj.get("main")) or pos == 0,
            "external_id": img_obj.get("id"),
            "created_at": now,
        })
    return rows

def _mark_changed_image_embeddings(session, rows: list[dict], now) -> int:
    """Marca ``image_embeddings.stale_since`` de las filas de la galería cuya URL va a cambiar de foto (H-566, D-551).

    El *upsert* por ``(product_id, position)`` reescribe ``url`` y el embedding de esa fila (por ``image_id``) seguía
    siendo el de la foto anterior. Misma regla que el vectorizador (``image_urls.same_image_url``: otra base del CDN u
    otra codificación no es otra foto). Va en un *savepoint*: si falla (p. ej. BD sin la migración 0029) se avisa y la
    carga sigue igual que antes.
    """
    from saturation_engine.services.embedding_freshness import mark_gallery_url_changes

    if now is None:
        now = datetime.now(timezone.utc)
    elif now.tzinfo is None:  # ingest_batch_validated usa datetime.utcnow() (ingenua, en UTC)
        now = now.replace(tzinfo=timezone.utc)
    try:
        with session.begin_nested():
            n = mark_gallery_url_changes(lambda sql, params: session.execute(text(sql), params), rows, now)
    except Exception as exc:
        logger.warning(f"      ⚠️ No pude marcar embeddings de fotos cambiadas (¿falta la migración 0029?): {exc}")
        return 0
    if n:
        logger.info(f"      ↳ {n} embeddings de imagen marcados para re-vectorizar (foto cambiada, H-566)")
    return n


class Command(BaseCommand):
    help = 'ETL Loader Daemon con Validación de Calidad y Gestión de Archivos'

    def handle(self, *args, **options):
        one_cycle = bool(options.get("one_cycle"))
        logger.info("🚀 LOADER DAEMON INICIADO (Ciclo de 5 minutos)" if not one_cycle
                    else "🚀 LOADER: un solo ciclo")
        check_image_cdn_base()
        
        session = self.get_session()
        
        while True:
            try:
                cycle_start = time.time()
                
                # Obtener archivos en orden cronológico (más viejo primero)
                files = self.get_files_chronologically()
                
                if not files:
                    logger.info("⏳ Sin archivos pendientes. Esperando próximo ciclo...")
                else:
                    logger.info(f"📂 Encontrados {len(files)} archivo(s) para procesar")
                    
                    for filepath in files:
                        try:
                            self.process_file_complete(filepath, session)
                        except Exception as e:
                            logger.error(f"❌ Error procesando {filepath.name}: {e}")
                            logger.error(traceback.format_exc())
                            # Mover a failed para no bloquear
                            self.archive_file(filepath, success=False, reason=str(e))
                            # Continuar con el siguiente archivo
                
                if one_cycle:
                    logger.info("Ciclo unico completado; saliendo.")
                    break

                # Esperar hasta completar el ciclo de 5 minutos
                elapsed = time.time() - cycle_start
                remaining = PROCESS_INTERVAL - elapsed
                
                if remaining > 0:
                    logger.info(f"⏱️ Ciclo completado en {int(elapsed)}s. Esperando {int(remaining)}s hasta próximo ciclo...")
                    time.sleep(remaining)
                else:
                    logger.warning(f"⚠️ Ciclo tardó {int(elapsed)}s (más de {PROCESS_INTERVAL}s). Iniciando siguiente ciclo inmediatamente.")

            except KeyboardInterrupt:
                logger.info("⏹️ Deteniendo loader (Ctrl+C)...")
                break
            except Exception as e:
                logger.error(f"💥 Error crítico en loop principal: {e}")
                time.sleep(30)
                try:
                    session = self.get_session()  # Reconnect
                except Exception as reconnect_error:
                    logger.error(f"❌ Error reconectando a DB: {reconnect_error}")

    def get_session(self):
        """Crea sesión de base de datos"""
        user = os.getenv("POSTGRES_USER", "mse_admin")
        pwd = os.getenv("POSTGRES_PASSWORD", "secure_password_123")
        host = os.getenv("POSTGRES_HOST", "127.0.0.1")
        port = os.getenv("POSTGRES_PORT", "5433")
        dbname = os.getenv("POSTGRES_DB", "mse_db")
        raw_db_url = f"postgresql+psycopg2://{user}:{pwd}@{host}:{port}/{dbname}"
        
        engine = create_engine(
            raw_db_url, 
            echo=False, 
            json_serializer=lambda obj: json.dumps(obj, ensure_ascii=False),
            connect_args={'client_encoding': 'utf8'}
        )
        Session = sessionmaker(bind=engine)
        return Session()

    def get_files_chronologically(self):
        """
        Obtiene archivos .jsonl en orden cronológico (más viejo primero)
        basándose en el timestamp en el nombre del archivo.
        """
        files = list(RAW_DIR.glob("*.jsonl"))

        # Filtrar archivos auxiliares: .offset (cursor) y .network.jsonl
        # (logs de network monitor del scraper, NO contienen productos).
        files = [
            f for f in files
            if not f.name.endswith('.offset')
            and not f.name.endswith('.network.jsonl')
        ]
        
        # Ordenar por timestamp en el nombre (formato: raw_products_YYYYMMDD_HHMMSS.jsonl)
        try:
            files.sort(key=lambda f: f.stem.split('_')[-2:])  # Ordena por fecha y hora
        except:
            # Fallback: ordenar por fecha de modificación
            files.sort(key=lambda f: f.stat().st_mtime)
        
        return files

    def process_file_complete(self, filepath, session):
        """
        Procesa un archivo completo con validación de calidad y gestión.

        Reglas de validación (relajadas 2026-05-18):
          - product_id obligatorio (PK)
          - Al menos UNO de (image_url, title) presente
          - supplier_id YA NO es obligatorio (productos huérfanos sí entran)
          - Descripción, dimensiones, bar_code, etc. SON OPCIONALES — si vienen
            los aprovechamos, si no, no bloquean ingesta

        Filtro de saturación (NUEVO):
          - Si LOADER_SKIP_SATURATED_CLUSTER=true (default), productos en clusters
            con > N competidores son omitidos antes del upsert (configurable
            via LOADER_CLUSTER_THRESHOLD).
          - Otros filtros (mass_supplier, recently_seen) opcionales por env.
          - En BD vacía (run #1) nada se omite porque no hay clusters todavía.
        """
        logger.info(f"📂 Procesando archivo: {filepath.name}")

        # ─── PASO 1: Leer y Validar Productos ───
        # Inicializar saturation filter (LoaderSaturationFilter usa Django ORM).
        from .loader_components import LoaderIntel, LoaderSaturationFilter
        saturation_filter = LoaderSaturationFilter(intel=LoaderIntel())

        products_raw = []
        products_valid = []
        stats = {
            "total_lines": 0,
            "valid_products": 0,
            "no_product_id": 0,
            "no_image_and_no_title": 0,  # NUEVO: discard solo si ambos faltan
            "no_image": 0,                # contador informativo (NO bloquea)
            "no_title": 0,                # contador informativo (NO bloquea)
            "no_supplier_id": 0,          # contador informativo (NO bloquea)
            "skipped_saturation": 0,
            "json_errors": 0,
        }

        try:
            with open(filepath, 'r', encoding='utf-8', errors='replace') as f:
                for line_num, line in enumerate(f, 1):
                    stats["total_lines"] += 1

                    if not line.strip():
                        continue

                    if line_num % 5000 == 0:
                        logger.info(f"   ...Leyendo línea {line_num}")

                    try:
                        record = json.loads(line)
                        products_raw.append(record)

                        # Validación 1: product_id obligatorio (PK)
                        if not record.get("id"):
                            stats["no_product_id"] += 1
                            continue

                        # Validación 2 (relajada): al menos image O title
                        record["__resolved_image_url__"] = _resolve_image_url(record)
                        has_image = bool(record["__resolved_image_url__"])
                        has_title = bool((record.get("name") or "").strip())

                        if not has_image:
                            stats["no_image"] += 1
                        if not has_title:
                            stats["no_title"] += 1

                        if not has_image and not has_title:
                            # Ambos faltan → SKIP (regla del usuario)
                            stats["no_image_and_no_title"] += 1
                            continue

                        # Validación 3 (informativa): supplier_id ya no es bloqueante
                        supplier = record.get("supplier", {}) or {}
                        if not supplier.get("id"):
                            stats["no_supplier_id"] += 1
                            # NO continue — sigue procesando

                        # Filtro de saturación (BD-aware)
                        should_skip, reason = saturation_filter.should_skip(record)
                        if should_skip:
                            stats["skipped_saturation"] += 1
                            logger.debug(f"   Saturation skip pid={record.get('id')} reason={reason}")
                            continue

                        # Producto válido para ingesta
                        products_valid.append(record)
                        stats["valid_products"] += 1

                    except json.JSONDecodeError:
                        stats["json_errors"] += 1
                        logger.warning(f"   ⚠️ Línea {line_num}: JSON inválido")
                        continue

        except Exception as e:
            logger.error(f"❌ Error leyendo archivo {filepath.name}: {e}")
            return

        logger.info(f"   📊 Estadísticas de lectura:")
        logger.info(f"      Total líneas: {stats['total_lines']}")
        logger.info(f"      Válidos para ingesta: {stats['valid_products']}")
        logger.info(f"      Skipped saturation: {stats['skipped_saturation']}")
        logger.info(f"      Sin product_id (bloqueante): {stats['no_product_id']}")
        logger.info(f"      Sin image NI title (bloqueante): {stats['no_image_and_no_title']}")
        logger.info(f"      Sin image (no bloquea): {stats['no_image']}")
        logger.info(f"      Sin title (no bloquea): {stats['no_title']}")
        logger.info(f"      Sin supplier_id (no bloquea): {stats['no_supplier_id']}")
        logger.info(f"      JSON errors: {stats['json_errors']}")
        logger.info(f"   📊 Saturation filter stats: {saturation_filter.stats()}")

        if stats["valid_products"] == 0:
            logger.warning(f"   ⚠️ No hay productos válidos en {filepath.name}. Moviendo a processed...")
            self.archive_file(filepath, success=False, reason="no_valid_products")
            return
        
        # ─── PASO 2: Preparar Metadata DB ───
        meta = MetaData()
        try:
            meta.reflect(bind=session.get_bind())
            t_products = meta.tables.get('products')
            t_suppliers = meta.tables.get('suppliers')
            t_warehouses = meta.tables.get('warehouses')
            t_stock = meta.tables.get('product_stock_log')
            t_product_images = meta.tables.get('product_images')
        except Exception as e:
            logger.error(f"❌ Error reflejando tablas DB: {e}")
            return
        
        if not all([t_products is not None, t_suppliers is not None, t_warehouses is not None, t_stock is not None]):
            logger.error("❌ Error CRÍTICO: Tablas no encontradas en DB")
            return
        
        # ─── PASO 3: Insertar en DB ───
        inserted_count = self.ingest_batch_validated(
            products_valid,
            session,
            t_products,
            t_suppliers,
            t_warehouses,
            t_stock,
            t_product_images,
        )
        
        # ─── PASO 4: Validar Inserción ───
        expected_count = stats["valid_products"]
        
        # La diferencia es aceptable si es por duplicados, PERO solo si hubo éxito
        if inserted_count > 0 and inserted_count < expected_count:
            duplicate_count = expected_count - inserted_count
            logger.info(f"   ℹ️ {duplicate_count} productos ya existían (actualizados)")
        elif inserted_count == 0 and expected_count > 0:
            logger.warning(f"   ⚠️ 0 productos procesados de {expected_count} válidos. Posible error en batch.")
            # Si falló la inserción masiva (y esperábamos insertar), marcar como error
            self.archive_file(filepath, success=False, stats=stats, reason="db_insertion_failed_zero_count")
            return
        
        logger.info(f"   ✅ Procesados {inserted_count} productos de {expected_count} válidos")
        
        # ─── PASO 5: Archivar Archivo ───
        self.archive_file(filepath, success=True, stats=stats)

    def ingest_batch_validated(self, batch, session, t_products, t_suppliers, t_warehouses, t_stock, t_product_images=None):
        """
        Inserta batch con validación de duplicados por product_id.
        
        LÓGICA DE DUPLICADOS (ESQUEMA ACTUAL):
        - Mismo product_id = ACTUALIZAR (precio, stock, supplier, etc.)
        
        NOTA: El esquema actual usa product_id como PK simple.
        Para soportar competencia real entre proveedores, se requiere migrar
        a clave compuesta (product_id, supplier_id).
        
        Retorna: Número de productos procesados (insertados o actualizados)
        """
        warehouses = {}
        suppliers = {}
        products = []
        stocks = []
        now = datetime.utcnow()
        
        # Tracking de combinaciones únicas (product_id, supplier_id)
        unique_combinations = set()
        skipped_duplicates_in_batch = 0
        
        # Bandeja para imágenes del gallery (insert separado en product_images)
        product_images_rows = []

        for d in batch:
            # 1. Warehouse
            wh_id = d.get("warehouse_id")
            if wh_id:
                warehouses[wh_id] = {
                    "warehouse_id": wh_id,
                    "first_seen_at": now,
                    "last_seen_at": now
                }

            # 2. Supplier (con campos enriquecidos)
            supp = d.get("supplier", {}) or {}
            supplier_id = supp.get("id") if isinstance(supp, dict) else None
            if supplier_id:
                # Plan logic normalized
                p_name = None
                if isinstance(supp.get("plan"), dict):
                    p_name = supp.get("plan", {}).get("name")
                else:
                    p_name = supp.get("plan_name")

                # supplier_extra es lo que aportó SupplierEnricher
                supplier_extra = supp.get("extra") or {}
                sup_row = {
                    "supplier_id": supplier_id,
                    "name": str(supp.get("name") or "")[:255],
                    "store_name": str(supp.get("store_name") or "")[:255],
                    "plan_name": str(p_name or "")[:100],
                    "is_verified": bool(supp.get("is_verified") or False),
                    "created_at": now,
                    "updated_at": now,
                }
                # Campos enriquecidos (solo si el enricher los trajo).
                if supplier_extra:
                    if supplier_extra.get("total_products") is not None:
                        sup_row["products_count"] = supplier_extra["total_products"]
                    if supplier_extra.get("user_verified") is not None:
                        sup_row["user_verified"] = supplier_extra["user_verified"]
                    if supplier_extra.get("cities"):
                        sup_row["cities"] = supplier_extra["cities"]
                    if supplier_extra.get("categories"):
                        sup_row["categories"] = supplier_extra["categories"]
                    if supplier_extra.get("store_phone"):
                        sup_row["store_phone"] = supplier_extra["store_phone"]
                    if supplier_extra.get("store_url"):
                        sup_row["store_url"] = supplier_extra["store_url"]
                    sup_row["enriched_at"] = now
                suppliers[supplier_id] = sup_row

            # 3. Product
            pid = d.get("id")
            # Relajado 2026-05-18: ya no requiere supplier_id; basta product_id +
            # al menos una de (image, title) — el path 1 ya filtró eso.
            if pid:
                # Validar combinación única DENTRO del batch (por seguridad
                # ante listings duplicados de marketplace). Si supplier_id=None
                # usamos 0 como sentinel para la unicidad.
                combination_key = (pid, supplier_id or 0)

                if combination_key in unique_combinations:
                    skipped_duplicates_in_batch += 1
                    continue

                unique_combinations.add(combination_key)

                img = d.get("__resolved_image_url__") or _resolve_image_url(d)
                title = d.get("name") or "Sin Nombre"

                product_row = {
                    "product_id": pid,
                    "supplier_id": supplier_id,  # puede ser NULL ahora
                    "sku": str(d.get("sku") or "")[:100],
                    "title": title,
                    "description": d.get("description"),
                    "sale_price": d.get("sale_price"),
                    "suggested_price": d.get("suggested_price"),
                    "product_type": str(d.get("type") or "")[:50],
                    "url_image_s3": img,  # puede ser None ahora
                    "is_active": True,
                    "last_seen_at": now,
                    "created_at": now,
                    "updated_at": now,
                    "raw_data": d.get("raw_json", {}),
                }

                # Campos enriquecidos del detail endpoint (solo si vienen).
                if d.get("weight") is not None:
                    try:
                        product_row["weight"] = float(d["weight"])
                    except (TypeError, ValueError):
                        pass
                for dim in ("length", "width", "height"):
                    if d.get(dim) is not None:
                        try:
                            product_row[dim] = float(d[dim])
                        except (TypeError, ValueError):
                            pass
                if d.get("bar_code"):
                    product_row["bar_code"] = str(d["bar_code"])[:100]
                if d.get("external_code"):
                    product_row["external_code"] = str(d["external_code"])[:255]
                if d.get("app_description"):
                    product_row["app_description"] = d["app_description"]
                if d.get("variations"):
                    product_row["variations"] = d["variations"]
                if d.get("attributes"):
                    product_row["attributes"] = d["attributes"]
                if d.get("shared_warehouses"):
                    product_row["shared_warehouses"] = d["shared_warehouses"]
                if d.get("combo_combinations"):
                    product_row["combo_combinations"] = d["combo_combinations"]
                # Marca enriched_at solo si vino algún campo del detail.
                if any(d.get(k) for k in (
                    "weight", "length", "width", "height", "bar_code",
                    "variations", "attributes", "shared_warehouses",
                )):
                    product_row["enriched_at"] = now

                products.append(product_row)

                # 3b. Product images (de gallery; rutas relativas → IMAGE_CDN_BASE)
                product_images_rows.extend(_gallery_image_rows(pid, d.get("gallery") or [], now))
                
                # 4. Stock Log
                if wh_id:
                    stocks.append({
                        "product_id": pid,
                        "warehouse_id": wh_id,
                        "stock_qty": int(d.get("stock") or 0),
                        "snapshot_at": now
                    })
        
        if skipped_duplicates_in_batch > 0:
            logger.info(f"   ℹ️ Saltados {skipped_duplicates_in_batch} duplicados dentro del batch")
        
        # ─── EJECUCIÓN MASIVA ───
        processed_count = 0
        db_start_time = time.time()
        
        try:
            logger.info(f"   ⚙️ [DB] Iniciando transacción masiva...")
            
            # Bulk Warehouses
            if warehouses:
                logger.info(f"      ↳ Insertando/Actualizando {len(warehouses)} warehouses...")
                warehouse_rows = list(warehouses.values())
                try:
                    with session.begin_nested():
                        stmt = insert(t_warehouses).values(warehouse_rows)
                        stmt = stmt.on_conflict_do_update(
                            index_elements=['warehouse_id'],
                            set_={"last_seen_at": stmt.excluded.last_seen_at}
                        )
                        session.execute(stmt)
                except Exception as wh_upsert_error:
                    # Compatibilidad con esquemas legacy sin UNIQUE/PK en warehouse_id.
                    logger.warning(
                        "      ⚠️ Upsert warehouses sin constraint único; aplicando fallback seguro. Detalle: %s",
                        wh_upsert_error,
                    )
                    warehouse_ids = [row["warehouse_id"] for row in warehouse_rows]
                    existing = session.execute(
                        text("SELECT warehouse_id FROM warehouses WHERE warehouse_id = ANY(:ids)"),
                        {"ids": warehouse_ids},
                    ).fetchall()
                    existing_ids = {row[0] for row in existing}
                    to_insert = [row for row in warehouse_rows if row["warehouse_id"] not in existing_ids]
                    if to_insert:
                        session.execute(insert(t_warehouses).values(to_insert))
                    session.execute(
                        text("UPDATE warehouses SET last_seen_at = :now WHERE warehouse_id = ANY(:ids)"),
                        {"now": now, "ids": warehouse_ids},
                    )
            
            # Bulk Suppliers (incluye campos enriquecidos cuando vienen)
            if suppliers:
                logger.info(f"      ↳ Insertando/Actualizando {len(suppliers)} suppliers...")
                supplier_rows = list(suppliers.values())
                enrich_cols = (
                    "products_count", "user_verified", "cities", "categories",
                    "store_phone", "store_url", "urls3_logo", "enriched_at",
                )
                # Normaliza claves: todos los rows tienen el mismo set para
                # que el multi-row INSERT compile. `enriched_present` es el
                # subset realmente usado en este batch (para el ON CONFLICT).
                enriched_present = _normalize_rows(supplier_rows, enrich_cols)

                supplier_set: dict = {
                    "name": insert(t_suppliers).excluded.name,
                    "store_name": insert(t_suppliers).excluded.store_name,
                    "plan_name": insert(t_suppliers).excluded.plan_name,
                    "is_verified": insert(t_suppliers).excluded.is_verified,
                    "updated_at": insert(t_suppliers).excluded.updated_at,
                }
                try:
                    with session.begin_nested():
                        stmt = insert(t_suppliers).values(supplier_rows)
                        set_ = dict(supplier_set)
                        for c in enriched_present:
                            # COALESCE evita que un re-scrape sin enrichment
                            # (que mete NULL para esa columna) pise un valor
                            # válido previamente guardado.
                            set_[c] = func.coalesce(
                                getattr(stmt.excluded, c),
                                getattr(t_suppliers.c, c),
                            )
                        stmt = stmt.on_conflict_do_update(
                            index_elements=['supplier_id'],
                            set_=set_,
                        )
                        session.execute(stmt)
                except Exception as sup_upsert_error:
                    logger.warning(
                        "      ⚠️ Upsert suppliers sin constraint único; aplicando fallback seguro. Detalle: %s",
                        sup_upsert_error,
                    )
                    supplier_ids = [row["supplier_id"] for row in supplier_rows]
                    existing = session.execute(
                        text("SELECT supplier_id FROM suppliers WHERE supplier_id = ANY(:ids)"),
                        {"ids": supplier_ids},
                    ).fetchall()
                    existing_ids = {row[0] for row in existing}
                    to_insert = [row for row in supplier_rows if row["supplier_id"] not in existing_ids]
                    if to_insert:
                        # supplier_rows ya está normalizado, así que to_insert
                        # también tiene claves uniformes.
                        session.execute(insert(t_suppliers).values(to_insert))
                    for row in supplier_rows:
                        if row["supplier_id"] in existing_ids:
                            session.execute(
                                text(
                                    """
                                    UPDATE suppliers
                                    SET name = :name,
                                        store_name = :store_name,
                                        plan_name = :plan_name,
                                        is_verified = :is_verified,
                                        updated_at = :updated_at
                                    WHERE supplier_id = :supplier_id
                                    """
                                ),
                                row,
                            )
            
            # Bulk Products - PK: product_id
            if products:
                logger.info(f"      ↳ Upserting {len(products)} productos...")
                enrich_cols_prod = (
                    "weight", "length", "width", "height",
                    "bar_code", "external_code", "app_description",
                    "variations", "attributes", "shared_warehouses",
                    "combo_combinations", "enriched_at",
                )
                # Mismo fix que suppliers: normaliza claves antes del INSERT.
                enriched_present_p = _normalize_rows(products, enrich_cols_prod)
                try:
                    with session.begin_nested():
                        stmt = insert(t_products).values(products)
                        product_set: dict = {
                            "sale_price": stmt.excluded.sale_price,
                            "suggested_price": stmt.excluded.suggested_price,
                            "updated_at": stmt.excluded.updated_at,
                            "last_seen_at": stmt.excluded.last_seen_at,
                            "description": stmt.excluded.description,
                            "url_image_s3": stmt.excluded.url_image_s3,
                            "is_active": stmt.excluded.is_active,
                            "sku": stmt.excluded.sku,
                            "title": stmt.excluded.title,
                            "product_type": stmt.excluded.product_type,
                            "raw_data": stmt.excluded.raw_data,
                            "supplier_id": stmt.excluded.supplier_id,
                        }
                        for c in enriched_present_p:
                            # COALESCE: si un re-scrape sin detail enrichment
                            # mete NULL para weight/bar_code/etc, no pisamos
                            # el valor previamente cargado.
                            product_set[c] = func.coalesce(
                                getattr(stmt.excluded, c),
                                getattr(t_products.c, c),
                            )
                        stmt = stmt.on_conflict_do_update(
                            index_elements=['product_id'],
                            set_=product_set,
                        )
                        result = session.execute(stmt)
                    # IMPORTANTE: Verificar REALMENTE cuántos se procesaron
                    # rowcount incluye tanto INSERT como UPDATE
                    processed_count = result.rowcount if result.rowcount else len(products)
                except Exception as prod_upsert_error:
                    logger.warning(
                        "      ⚠️ Upsert products sin constraint único; aplicando fallback seguro. Detalle: %s",
                        prod_upsert_error,
                    )
                    product_ids = [row["product_id"] for row in products]
                    existing = session.execute(
                        text("SELECT product_id FROM products WHERE product_id = ANY(:ids)"),
                        {"ids": product_ids},
                    ).fetchall()
                    existing_ids = {row[0] for row in existing}
                    to_insert = [row for row in products if row["product_id"] not in existing_ids]
                    if to_insert:
                        session.execute(insert(t_products).values(to_insert))
                    for row in products:
                        if row["product_id"] in existing_ids:
                            row_for_update = dict(row)
                            # Raw SQL UPDATE no adapta dict->jsonb automáticamente.
                            if isinstance(row_for_update.get("raw_data"), dict):
                                row_for_update["raw_data"] = json.dumps(row_for_update["raw_data"])
                            session.execute(
                                text(
                                    """
                                    UPDATE products
                                    SET sale_price = :sale_price,
                                        suggested_price = :suggested_price,
                                        updated_at = :updated_at,
                                        last_seen_at = :last_seen_at,
                                        description = :description,
                                        url_image_s3 = :url_image_s3,
                                        is_active = :is_active,
                                        sku = :sku,
                                        title = :title,
                                        product_type = :product_type,
                                        raw_data = :raw_data,
                                        supplier_id = :supplier_id
                                    WHERE product_id = :product_id
                                    """
                                ),
                                row_for_update,
                            )
                    processed_count = len(products)
            
            # Bulk Product Images: insertar el gallery completo
            if product_images_rows and t_product_images is not None:
                # H-566 / D-551: antes de reescribir las URLs, marca los embeddings de las filas que cambian de foto
                _mark_changed_image_embeddings(session, product_images_rows, now)
                logger.info(f"      ↳ Insertando {len(product_images_rows)} imágenes de gallery...")
                try:
                    with session.begin_nested():
                        stmt_img = insert(t_product_images).values(product_images_rows)
                        # Unique constraint: (product_id, position) → si ya existe, actualiza url+is_main
                        stmt_img = stmt_img.on_conflict_do_update(
                            index_elements=['product_id', 'position'],
                            set_={
                                "url": stmt_img.excluded.url,
                                "is_main": stmt_img.excluded.is_main,
                                "external_id": stmt_img.excluded.external_id,
                            },
                        )
                        session.execute(stmt_img)
                except Exception as img_err:
                    logger.warning(f"      ⚠️ Insertar product_images falló: {img_err}")

            # Bulk Stock Logs (Append only - histórico)
            if stocks:
                logger.info(f"      ↳ Registrando {len(stocks)} logs de stock...")
                session.execute(insert(t_stock).values(stocks))
            
            commit_start = time.time()
            session.commit()
            logger.info(f"   ✅ [DB] Transacción completada en {time.time() - db_start_time:.2f}s (Commit: {time.time() - commit_start:.2f}s)")
            
            # Reporte de procesamiento (confiando en rowcount de PostgreSQL)
            if products:
                logger.info(f"      💾 Rows procesados (INSERT/UPDATE): {processed_count}/{len(products)}")
                
                # NOTA: La verificación post-insert fue deshabilitada para mejorar rendimiento
                # PostgreSQL ya reporta correctamente el número de rows afectados en result.rowcount
                # Si necesitas debugging detallado, puedes habilitar la verificación manualmente
            
        except Exception as e:
            session.rollback()
            logger.error(f"   ❌ [DB ERROR] Error en inserción masiva: {e}")
            import traceback
            logger.error(traceback.format_exc())
            processed_count = 0
        
        return processed_count

    def archive_file(self, filepath, success=True, stats=None, reason=None):
        """
        Archiva el archivo procesado (comprime o mueve a carpeta processed).
        
        Args:
            filepath: Ruta del archivo a archivar
            success: Si el procesamiento fue exitoso
            stats: Estadísticas del procesamiento
            reason: Razón si no fue exitoso
        """
        try:
            timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
            
            if not success:
                # Caso ERROR: Mover a failed
                FAILED_DIR = RAW_DIR / "failed"
                FAILED_DIR.mkdir(parents=True, exist_ok=True)
                
                moved_name = f"{filepath.stem}_FAILED_{timestamp}.jsonl"
                moved_path = FAILED_DIR / moved_name
                shutil.move(str(filepath), str(moved_path))
                
                # Guardar razón del error
                if reason:
                    with open(moved_path.with_suffix('.error.txt'), 'w') as err_f:
                        err_f.write(str(reason))
                
                logger.error(f"   🚫 Archivo movido a FAILED: {moved_name}")
                return

            if COMPRESS_PROCESSED:
                # Comprimir archivo en processed (ÉXITO)
                compressed_name = f"{filepath.stem}_{timestamp}.jsonl.gz"
                compressed_path = PROCESSED_DIR / compressed_name
                
                with open(filepath, 'rb') as f_in:
                    with gzip.open(compressed_path, 'wb') as f_out:
                        shutil.copyfileobj(f_in, f_out)
                
                logger.info(f"   📦 Archivo comprimido: {compressed_name}")
            else:
                # Mover archivo sin comprimir (ÉXITO)
                moved_name = f"{filepath.stem}_{timestamp}.jsonl"
                moved_path = PROCESSED_DIR / moved_name
                shutil.move(str(filepath), str(moved_path))
                logger.info(f"   📁 Archivo movido: {moved_name}")
            
            # Eliminar archivo original
            if filepath.exists():
                filepath.unlink()
            
            # Eliminar archivo de offset si existe
            offset_file = filepath.with_suffix('.offset')
            if offset_file.exists():
                offset_file.unlink()
            
            logger.info(f"   ✅ Archivo archivado exitosamente")
            
        except Exception as e:
            logger.error(f"   ❌ Error archivando archivo {filepath.name}: {e}")
