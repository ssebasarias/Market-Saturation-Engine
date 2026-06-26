
from django.core.management.base import BaseCommand
from saturation_engine.models import Product
from saturation_engine.services.ai_classifier import (
    classify_term,
    compute_concept_consensus,
    should_call_llm,
    assign_concept_from_neighbors,
)
import os
import sys
import pathlib
import logging
import time
from django.db import connection, close_old_connections # Required for stability

CLASSIFIER_IDLE_SLEEP = float(os.getenv("CLASSIFIER_IDLE_SLEEP", "30"))
CLASSIFIER_BATCH_SLEEP = float(os.getenv("CLASSIFIER_BATCH_SLEEP", "2"))
CLASSIFIER_ITEM_SLEEP = float(os.getenv("CLASSIFIER_ITEM_SLEEP", "0.1"))

# Setup Logging
LOG_DIR = pathlib.Path(os.getenv("LOG_DIR", "/app/logs"))
try:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
except OSError:
    LOG_DIR = pathlib.Path(".")

logger = logging.getLogger("classifier")
logger.setLevel(logging.INFO)

formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")

if not logger.handlers:
    try:
        fh = logging.FileHandler(LOG_DIR / "classifier.log", encoding='utf-8')
        fh.setFormatter(formatter)
        logger.addHandler(fh)
    except OSError:
        pass

    ch = logging.StreamHandler(sys.stdout)
    ch.setFormatter(formatter)
    logger.addHandler(ch)

class Command(BaseCommand):
    help = 'Agent 1: Taxonomy Classifier (The Labeler). Uses Visual Consensus.'

    def handle(self, *args, **options):
        logger.info("🏷️ AGENT 1: TAXONOMY CLASSIFIER STARTED (SCHOOL MODE 🏫)")
        
        while True:
            # 0. Stability: Close old DB connections to prevent timeouts overnight
            close_old_connections()
            
            # 1. Fetch Candidates (Priority: Products with EYES 👀)
            # Queremos priorizar productos que YA tienen vector visual para aplicar el consenso.
            # Si procesamos productos sin vector, el classifier estaría "ciego" y perderíamos la oportunidad de aprender.
            
            # Query A: Sin clasificar + CON Vector (Los mejores alumnos)
            pending_products = Product.objects.filter(
                taxonomy_concept__isnull=True,
                is_active=True,
                productembedding__embedding_visual__isnull=False
            ).order_by('-created_at')[:50]
            
            # Query B: Fallback (Si no hay productos vectorizados listos, procesar lo que haya)
            if not pending_products.exists():
                pending_products = Product.objects.filter(
                    taxonomy_concept__isnull=True,
                    is_active=True
                ).order_by('-created_at')[:50]
            
            if not pending_products.exists():
                logger.info("💤 Todo limpio. Esperando nuevos productos... (30s)")
                time.sleep(CLASSIFIER_IDLE_SLEEP)
                continue
            
            logger.info(f"⚡ Procesando lote de {pending_products.count()} productos... (Prioridad Visual)")
            
            for prod in pending_products:
                try:
                    self.classify_product(prod)
                    # Rate limit suave para no saturar la API de clasificación
                    time.sleep(CLASSIFIER_ITEM_SLEEP)
                except Exception as e:
                    logger.error(f"❌ Error classifying product {prod.product_id}: {e}")
            
            # Sleep between batches
            time.sleep(CLASSIFIER_BATCH_SLEEP)

    def classify_product(self, prod):
        # 0. COMBINED CONTEXT: Title + Intro of Description
        term = prod.title or ""
        desc = prod.description or ""
        
        # Limpiamos HTML basico
        import re
        clean_desc = re.sub(r'<[^>]+>', ' ', desc)[:200]
        full_context = f"{term} | {clean_desc}".strip()[:300]
        
        # 1. FETCH SOURCE CATEGORIES (Brújula de Contexto)
        source_cats = []
        try:
            # Importar aquí para evitar circular imports si fuera el caso, aunque models ya está importado arriba
            from saturation_engine.models import ProductCategory
            # Obtener nombres de categorías vinculadas
            cats_qs = ProductCategory.objects.filter(product=prod).select_related('category')
            source_cats = [pc.category.name for pc in cats_qs]
            if source_cats:
                logger.info(f"   🗺️  Source Context: {source_cats}")
        except Exception as e:
            logger.warning(f"   ⚠️ Error fetching source categories: {e}")

        # 2. VISUAL CONSENSUS CHECK (Consultar al Agente 2 + Historial)
        visual_hints = []
        try:
            with connection.cursor() as cur:
                # Verificar si tiene vector
                cur.execute("SELECT embedding_visual FROM product_embeddings WHERE product_id = %s", (prod.product_id,))
                row = cur.fetchone()
                
                if row and row[0]:
                    vector = row[0]
                    # Buscar vecinos visuales con distancia (pgvector <=> = cosine distance; similarity = 1 - distance)
                    # Incluimos taxonomy_industry/taxonomy_level para assign_concept_from_neighbors
                    sql_neighbors = """
                        SELECT 
                            p.title,
                            p.taxonomy_concept,
                            p.taxonomy_industry,
                            p.taxonomy_level,
                            (pe.embedding_visual <=> %s) AS distance,
                            COALESCE(
                                (
                                    SELECT string_agg(c.name, ', ')
                                    FROM product_categories pc
                                    JOIN categories c ON pc.category_id = c.id
                                    WHERE pc.product_id = p.product_id
                                ), 
                                ''
                            ) as neighbor_cats
                        FROM product_embeddings pe
                        JOIN products p ON pe.product_id = p.product_id
                        WHERE pe.product_id != %s 
                        AND pe.embedding_visual IS NOT NULL
                        ORDER BY pe.embedding_visual <=> %s
                        LIMIT 20
                    """
                    cur.execute(sql_neighbors, (vector, prod.product_id, vector))
                    
                    neighbors = cur.fetchall()
                    if neighbors:
                        # Estructura rica con similarity (1 - distance) para consenso y LLM
                        rich_neighbors = []
                        for n_title, n_concept, n_industry, n_level, distance, n_cats_str in neighbors:
                            dist_val = float(distance) if distance is not None else 1.0
                            similarity = max(0.0, 1.0 - dist_val)
                            cat_list = [c.strip() for c in n_cats_str.split(',')] if n_cats_str else []
                            neighbor_data = {
                                "title": n_title,
                                "categories": cat_list,
                                "similarity": round(similarity, 4),
                            }
                            if n_concept:
                                neighbor_data["concept"] = n_concept
                            if n_industry is not None:
                                neighbor_data["taxonomy_industry"] = n_industry
                            if n_level is not None:
                                neighbor_data["taxonomy_level"] = n_level
                            rich_neighbors.append(neighbor_data)
                        visual_hints = rich_neighbors
                        logger.info(f"   👀 Rich Visual Context Found ({len(visual_hints)} neighbors)")
                    else:
                        logger.info(f"   🕶️ No visual neighbors found for context.")
        except Exception as e:
            logger.warning(f"   ⚠️ Error fetching visual context: {e}")

        # 3. Consenso primero; LLM solo si hace falta
        result = None
        if visual_hints and len(visual_hints) > 0:
            consensus_result = compute_concept_consensus(visual_hints)
            if not should_call_llm(consensus_result, visual_hints):
                result = assign_concept_from_neighbors(consensus_result)
                if result.get("concept_name"):
                    logger.info(
                        f"   [CONSENSO] product_id={prod.product_id} concept={result.get('concept_name')} confidence={consensus_result.get('confidence', 0):.2f}"
                    )
                else:
                    result = None

        if result is None:
            # LLM fallback: máximo 5 vecinos para reducir tokens
            hints_for_llm = (visual_hints or [])[:5]
            result = classify_term(full_context, visual_context=hints_for_llm, source_categories=source_cats)
            if result:
                logger.info(f"   [LLM] product_id={prod.product_id} reason=fallback (sin consenso fuerte)")

        if result:
            concept_name = result.get("concept_name")
            industry = result.get("parent_industry")
            level = result.get("classification")
            if concept_name:
                prod.taxonomy_concept = concept_name
                prod.taxonomy_industry = industry
                prod.taxonomy_level = level
                prod.save(update_fields=["taxonomy_concept", "taxonomy_industry", "taxonomy_level"])
                logger.info(f"   ✅ {term[:30]}... -> [{industry}] > [{concept_name}]")
            else:
                logger.warning(f"   ⚠️ No concept name returned for {term}")
                prod.taxonomy_concept = "UNKNOWN"
                prod.save(update_fields=["taxonomy_concept"])
