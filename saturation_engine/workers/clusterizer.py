"""
Módulo de Clustering AVANZADO HÍBRIDO (Django Command).
V3: Implementa lógica híbrida (Imagen + Texto) más robusta y "Human-in-the-Loop ready".
REPARADO: Estructura corregida tras auditoría.
"""

import os
import time
import logging
import psycopg2
import re
import pathlib
import sys
import json
from typing import Optional
from difflib import SequenceMatcher
from django.core.management.base import BaseCommand
from dotenv import load_dotenv

from django.db.models import F
from django.db.models.functions import Now
load_dotenv()

# ─────── Configuración de Logs ───────
LOG_DIR = pathlib.Path(os.getenv("LOG_DIR", "/app/logs"))
try:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
except OSError:
    LOG_DIR = pathlib.Path(".")

logger = logging.getLogger("clusterizer")
logger.setLevel(logging.INFO)
formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")

try:
    fh = logging.FileHandler(LOG_DIR / "clusterizer.log", encoding='utf-8')
    fh.setFormatter(formatter)
    logger.addHandler(fh)
except OSError:
    pass

ch = logging.StreamHandler(sys.stdout)
ch.setFormatter(formatter)
logger.addHandler(ch)

# ─────── CONFIGURACIÓN DINÁMICA ───────
# ─────── CONFIGURACIÓN DINÁMICA (CEREBRO POR CONCEPTO) ───────
def load_config(cur, concept_name="DEFAULT"):
    """
    Carga los pesos específicos para un concepto (Personalidad Dinámica).
    Si no existe personalidad para 'Perfume', usa la 'DEFAULT'.
    """
    config = {
        "weight_visual": 0.6,
        "weight_text": 0.4,
        "threshold_visual_rescue": 0.92, # Hardcoded defaults baselines
        "threshold_text_rescue": 0.95,
        "threshold_hybrid": 0.68
    }
    try:
        # Intentar cargar config específica para el concepto
        cur.execute("""
            SELECT weight_visual, weight_text, threshold_hybrid
            FROM concept_weights 
            WHERE concept = %s
        """, (concept_name,))
        row = cur.fetchone()
        
        # Si no hay, cargar DEFAULT
        if not row:
            cur.execute("""
                SELECT weight_visual, weight_text, threshold_hybrid
                FROM concept_weights 
                WHERE concept = 'DEFAULT'
            """)
            row = cur.fetchone()
            
        if row:
            config["weight_visual"] = float(row[0])
            config["weight_text"] = float(row[1])
            config["threshold_hybrid"] = float(row[2])
            
            # Ajuste dinámico de umbrales de rescate basado en pesos
            # Si el texto es muy importante (w_text > 0.7), relajamos el visual rescue?
            # Por seguridad, mantenemos los rescues visuales muy altos (0.92) siempre.
            
    except Exception as e:
        logger.error(f"⚠️ Error cargando config dinámica para {concept_name}: {e}. Usando defaults.")
    
    return config

# ─────── HELPERS ───────

def get_db_connection():
    try:
        host = os.getenv("POSTGRES_HOST", "localhost")
        port = os.getenv("POSTGRES_PORT", "5432")
        
        # Corrección automática para ambiente Docker vs Local
        if host == 'db': 
            try:
                import socket
                socket.gethostbyname('db')
            except:
                host = 'localhost'
                if port == '5433': pass 
                else: port = '5432'
        
        dbname = str(os.getenv("POSTGRES_DB", "mse_db"))
        user = str(os.getenv("POSTGRES_USER", "mse_admin"))
        password = str(os.getenv("POSTGRES_PASSWORD", "secure_password_123"))
        
        return psycopg2.connect(
            dbname=dbname,
            user=user,
            password=password,
            host=host,
            port=port,
            client_encoding='UTF8'
        )
    except Exception as e:
        logger.error(f"Error conectando a DB: {e}")
        return None

def normalize_sku(sku):
    if not sku: return ""
    return re.sub(r'[^a-zA-Z0-9]', '', str(sku)).upper()

from saturation_engine.models import ClusterDecisionLog
from saturation_engine.services.image_urls import resolve_image_url

def log_decision(pid_a, pid_b, visual_score, text_score, final_score, decision, method, title_a, title_b, active_weights, image_a=None, image_b=None):
    """Guarda la decisión en la Base de Datos (Persistente)"""
    try:
        ClusterDecisionLog.objects.create(
            product_id=pid_a,
            candidate_id=pid_b,
            title_a=title_a,
            title_b=title_b,
            image_a=resolve_image_url(image_a),  # H-216: base del CDN correcta
            image_b=resolve_image_url(image_b),
            visual_score=visual_score,
            text_score=text_score,
            final_score=final_score,
            decision=decision,
            match_method=method,
            active_weights=active_weights
        )
    except Exception as e:
        logger.error(f"Error saving audit log to DB: {e}")

# ─────── FUNCIONES CORE DE CLUSTERING ───────

from saturation_engine.models import UniqueProductCluster, ProductClusterMembership, Product

def create_cluster(cur, pid, saturation_score, avg_price):
    # Use ORM to avoid missing default columns in raw SQL
    # Note: 'cur' is ignored here, we use Django DB connection implicitly
    new_cluster = UniqueProductCluster.objects.create(
        representative_product_id=pid,
        total_competitors=1,
        saturation_score=saturation_score,
        average_price=avg_price
        # All other fields (analysis_level, etc.) use their defaults from models.py
    )
    
    ProductClusterMembership.objects.update_or_create(
        product_id=pid,
        defaults={
            'cluster': new_cluster,
            'match_confidence': 1.0,
            'match_method': 'REPRESENTATIVE'
        }
    )
    return new_cluster.cluster_id

def add_to_cluster(cur, cluster_id, pid, method, confidence):
    # Use ORM
    ProductClusterMembership.objects.update_or_create(
        product_id=pid,
        defaults={
            'cluster_id': cluster_id,
            'match_confidence': confidence,
            'match_method': method
        }
    )
    
    # Update counter
    UniqueProductCluster.objects.filter(cluster_id=cluster_id).update(
        total_competitors=F('total_competitors') + 1,
        updated_at=Now()
    )

def update_cluster_metrics(cur):
    """Recalcula precio promedio y saturación para clusters modificados recientemente"""
    # Simplificado: Recalcular todo o los ultimos 100
    # En producción esto debería ser más selectivo
    pass 

def run_hybrid_clustering(conn):
    cur = conn.cursor()
    
    # 1. Configuración cargada bajo demanda por producto
    # CONFIG = load_config(cur) # <-- REMOVED GLOBAL LOAD
    
    # 2. Obtener productos SIN cluster pero CON vector y CON concepto (Agent 1 Ready)
    # limitamos a 50 por ciclo para no bloquear
    sql_targets = """
        SELECT p.product_id, p.title, p.sale_price, pe.embedding_visual, p.url_image_s3, p.taxonomy_concept
        FROM products p
        JOIN product_embeddings pe ON p.product_id = pe.product_id
        LEFT JOIN product_cluster_membership pcm ON p.product_id = pcm.product_id
        WHERE pcm.cluster_id IS NULL 
        AND pe.embedding_visual IS NOT NULL
        AND p.taxonomy_concept IS NOT NULL
        LIMIT 50
    """
    cur.execute(sql_targets)
    targets = cur.fetchall()
    
    if not targets:
        logger.info("✨ No hay productos clasificados pendientes. Esperando al Taxonomist...")
        cur.close()
        return

    logger.info(f"⚡ Procesando {len(targets)} productos con Lógica Híbrida (Bucket Strategy)...")
    
    count_joined = 0
    count_new = 0

    for row in targets:
        pid, title, price, vector, img_a, concept = row
        
        # 1.5 Cargar Personalidad Dinámica para este concepto
        CONFIG = load_config(cur, concept_name=concept)
        
        # 3. Buscar Candidatos (Vector Search RESTRINGIDO al Bucket)
        # Solo buscamos items que sean del mismo concepto taxonómico
        sql_candidates = """
            SELECT 
                p.product_id, p.title, p.url_image_s3,
                pcm.cluster_id,
                (pe.embedding_visual <=> %s) as distance
            FROM product_embeddings pe
            JOIN products p ON pe.product_id = p.product_id
            JOIN product_cluster_membership pcm ON p.product_id = pcm.product_id
            WHERE pe.product_id != %s
            AND p.taxonomy_concept = %s  -- <-- OPTIMIZACIÓN CRÍTICA (Nivel 2)
            ORDER BY distance ASC
            LIMIT 5
        """
        cur.execute(sql_candidates, (vector, pid, concept))
        raw_candidates = cur.fetchall()
        
        best_score = 0.0
        best_match = None
        match_reason = "NONE"
        
        for cand in raw_candidates:
            c_pid, c_title, c_image, c_cluster_id, dist = cand
            
            # 4. Calcular Scores
            visual_score = max(0, 1.0 - float(dist))
            text_score = SequenceMatcher(None, str(title).lower(), str(c_title).lower()).ratio()
            
            final_score = (CONFIG['weight_visual'] * visual_score) + (CONFIG['weight_text'] * text_score)
            
            # Lógica de "Rescate"
            method = "REJECTED"
            is_match = False
            
            if final_score >= CONFIG['threshold_hybrid']:
                method = "HYBRID_MATCH"
                is_match = True
            elif visual_score >= 0.92: # Muy parecidos visualmente
                method = "VISUAL_Rescue"
                is_match = True
                final_score = max(final_score, visual_score) # Boost score
            elif text_score >= CONFIG['threshold_text_rescue'] and visual_score > 0.6:
                method = "TEXT_Rescue"
                is_match = True
                final_score = max(final_score, text_score)
            
            # Loguear decisión (incluso los rejected para debug)
            # Solo guardamos el mejor log o muestreamos para no llenar la DB?
            # Por ahora guardamos todo "intento serio"
            if is_match or final_score > 0.5:
                 log_decision(pid, c_pid, visual_score, text_score, final_score, 
                              "MATCH" if is_match else "REJECT", 
                              method, title, c_title, CONFIG, img_a, c_image)

            if is_match and final_score > best_score:
                best_score = final_score
                best_match = {
                    "cluster_id": c_cluster_id,
                    "title": c_title,
                    "image": c_image
                }
                match_reason = method
                
                # REGLA DE AUDITORÍA INTELIGENTE:
                # Si es un match, pero no es abrumadoramente obvio (ej: >0.95), márcarlo como "Duda" para auditoría humana.
                # Auto-Pilot: Score > 0.85
                # Human-Review: 0.65 < Score < 0.85 (Zona Gris)
                if final_score < 0.85:
                    match_reason = "NEEDS_AUDIT"

        # 5. Acción Final
        if best_match:
            add_to_cluster(cur, best_match['cluster_id'], pid, match_reason, best_score)
            count_joined += 1
        else:
            # Crear nuevo cluster con 1 solo miembro
            create_cluster(cur, pid, "LOW_DATA", price)
            count_new += 1
            
    logger.info(f"   📊 Resultado Ciclo: {count_joined} unidos, {count_new} nuevos clusters.")
    cur.close()

# ═══════════════════════════════════════════════════════════════════════════
# PATH NUEVO (Fase 5b) — Decider + Blocking + Connected Components
# ───────────────────────────────────────────────────────────────────────────
# TODO lo de arriba (load_config, run_hybrid_clustering, create_cluster,
# add_to_cluster, log_decision, ...) es el path LEGACY y queda INTACTO. El path
# nuevo SOLO se activa con el feature flag CLUSTERIZER_USE_DECIDER=true. Default
# OFF: el Decider activo es prototipo (fuga por titulo, ver 01-decisiones.md);
# el objetivo es dejar el codigo correcto, no activarlo en produccion.
# ═══════════════════════════════════════════════════════════════════════════


def _flag_use_decider(default: bool = False) -> bool:
    raw = os.getenv("CLUSTERIZER_USE_DECIDER")
    if raw is None:
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on")


# Umbrales del Decider (configurables por ENV, defaults del plan 0.85 / 0.30).
def _match_threshold() -> float:
    return float(os.getenv("CLUSTERIZER_MATCH_THRESHOLD", "0.85"))


def _no_match_threshold() -> float:
    return float(os.getenv("CLUSTERIZER_NO_MATCH_THRESHOLD", "0.30"))


class HybridClusterizer:
    """
    Orquestador del clusterizer con dos rutas seleccionables por feature flag.

      use_decider=False (default)  -> _run_legacy_cycle()  (formula lineal vieja)
      use_decider=True             -> _run_decider_cycle() (blocking->Decider->CC)

    El path nuevo carga, solo si use_decider, el BlockingEngine, el
    DeciderPredictor activo, el OllamaArbiter y el ClusterBuilder. En modo
    legacy NO importa ninguna de esas deps (lazy), de modo que el rollback es
    100% seguro y barato.
    """

    def __init__(self, use_decider: Optional[bool] = None):
        self.use_decider = _flag_use_decider() if use_decider is None else use_decider
        self.match_threshold = _match_threshold()
        self.no_match_threshold = _no_match_threshold()

        # Componentes del path nuevo (solo si el flag esta ON).
        self.blocking = None
        self.predictor = None
        self.arbiter = None
        self.builder = None

        if self.use_decider:
            self._init_decider_components()

    def _init_decider_components(self):
        from saturation_engine.workers.clusterizer_components import (
            BlockingEngine,
            OllamaArbiter,
            ClusterBuilder,
        )
        from saturation_engine.services.decider_predictor import DeciderPredictor

        self.blocking = BlockingEngine()
        self.predictor = DeciderPredictor.load_active()
        self.arbiter = OllamaArbiter()  # resolucion de endpoint perezosa
        self.builder = ClusterBuilder()
        logger.info(
            "🧠 HybridClusterizer en modo DECIDER. Modelo v%s, umbrales MATCH>=%.2f / NO_MATCH<=%.2f",
            getattr(self.predictor, "version_id", "?"),
            self.match_threshold,
            self.no_match_threshold,
        )

    # ------------------------------------------------------------------
    def run_cycle(self):
        """Un ciclo de clustering. Despacha segun el flag."""
        if self.use_decider:
            return self._run_decider_cycle()
        return self._run_legacy_cycle()

    # ------------------------------------------------------------------
    # RUTA LEGACY — delega en la funcion vieja, sin tocar su logica.
    # ------------------------------------------------------------------
    def _run_legacy_cycle(self):
        conn = get_db_connection()
        if not conn:
            logger.error("⚠️ DB Unreachable (legacy).")
            return
        try:
            run_hybrid_clustering(conn)
            conn.commit()
        finally:
            conn.close()

    # ------------------------------------------------------------------
    # RUTA NUEVA — blocking -> features -> Decider -> zona gris -> CC.
    # ------------------------------------------------------------------
    def _fetch_targets(self, limit: int):
        """
        Productos pendientes de clusterizar: con embedding visual O de texto y
        SIN membership. A diferencia del legacy, NO exige taxonomy_concept
        (hoy 0 filas) — el blocking ya cubre el bucketing por otras vias.
        """
        from saturation_engine.models import Product

        member_ids = ProductClusterMembership.objects.values_list("product_id", flat=True)
        qs = (
            Product.objects
            .filter(productembedding__isnull=False)
            .exclude(product_id__in=member_ids)
            .order_by("product_id")[:limit]
        )
        # productembedding es el related por defecto del OneToOne ProductEmbedding.
        # Si el related_name difiere, caemos a un filtro por existencia de fila.
        try:
            return list(qs)
        except Exception:
            from saturation_engine.models import ProductEmbedding
            emb_ids = list(
                ProductEmbedding.objects
                .exclude(embedding_visual=None)
                .values_list("product_id", flat=True)[: limit * 4]
            )
            return list(
                Product.objects
                .filter(product_id__in=emb_ids)
                .exclude(product_id__in=member_ids)
                .order_by("product_id")[:limit]
            )

    def _preload(self, product_ids):
        """
        Pre-carga en bulk (patron documentado en feature_builder) para evitar
        N+1: dict pid->visual_centroid, pid->[img_vecs], pid->text_vec,
        pid->set(category_ids), y los objetos Product.
        """
        from collections import defaultdict
        from saturation_engine.models import Product, ProductEmbedding
        from saturation_engine.models.product import (
            ImageEmbedding,
            ProductTextEmbedding,
            ProductCategory,
        )

        ids = list(product_ids)
        products = {p.product_id: p for p in Product.objects.filter(product_id__in=ids)}

        # pgvector devuelve numpy.ndarray; feature_builder espera List[float]
        # (su _cosine hace `if not v1`, que revienta sobre arrays). Convertimos
        # en el limite del caller, como manda el contrato de compute_features.
        visual = {}
        for e in ProductEmbedding.objects.filter(product_id__in=ids).exclude(embedding_visual=None):
            visual[e.product_id] = _to_list(e.embedding_visual)

        img_vecs = defaultdict(list)
        for ie in ImageEmbedding.objects.filter(product_id__in=ids).exclude(embedding_visual=None):
            img_vecs[ie.product_id].append(_to_list(ie.embedding_visual))

        text = {}
        for t in ProductTextEmbedding.objects.filter(product_id__in=ids):
            text[t.product_id] = _to_list(t.embedding_text)

        cats = defaultdict(set)
        for pc in ProductCategory.objects.filter(product_id__in=ids):
            cats[pc.product_id].add(pc.category_id)

        return products, visual, img_vecs, text, cats

    def _run_decider_cycle(self, limit: int = 50):
        from saturation_engine.services.feature_builder import compute_features
        from saturation_engine.models import AIFeedback

        targets = self._fetch_targets(limit)
        if not targets:
            logger.info("✨ [decider] No hay productos pendientes de clusterizar.")
            return

        logger.info("⚡ [decider] Procesando %d targets (blocking -> Decider -> CC)...", len(targets))

        # 1. Reunir todos los pids del batch (targets + sus candidatos) para
        #    pre-cargar embeddings una sola vez.
        target_pids = [t.product_id for t in targets]
        candidate_map = {}  # target_pid -> set(candidate_pid)
        all_pids = set(target_pids)
        for t in targets:
            cands = self.blocking.get_candidates(t)
            candidate_map[t.product_id] = cands
            all_pids |= cands

        products, visual, img_vecs, text, cats = self._preload(all_pids)

        # 2. Por cada par (target, candidato): features -> proba -> decision.
        match_pairs = []            # [(pid_a, pid_b)] que son MATCH
        match_method_pairs = {}     # (pid_a, pid_b) -> match_method ganador
        gray_needs_audit = set()    # targets cuyo unico veredicto fue NEEDS_AUDIT
        seen_pairs = set()

        stats = {"match": 0, "no_match": 0, "gray": 0,
                 "llm_match": 0, "llm_no_match": 0, "needs_audit": 0}

        for t in targets:
            tpid = t.product_id
            pa = products.get(tpid, t)
            for cpid in candidate_map[tpid]:
                pair_key = (min(tpid, cpid), max(tpid, cpid))
                if pair_key in seen_pairs:
                    continue
                seen_pairs.add(pair_key)
                pb = products.get(cpid)
                if pb is None:
                    continue

                feats = compute_features(
                    pa, pb,
                    visual_centroid_a=visual.get(tpid),
                    visual_centroid_b=visual.get(cpid),
                    img_embeddings_a=img_vecs.get(tpid, []),
                    img_embeddings_b=img_vecs.get(cpid, []),
                    text_embedding_a=text.get(tpid),
                    text_embedding_b=text.get(cpid),
                    category_ids_a=cats.get(tpid, set()),
                    category_ids_b=cats.get(cpid, set()),
                )
                proba = self.predictor.predict_proba(feats)

                decision, method = self._resolve_decision(proba, pa, pb, feats, stats)

                # Persistir el log de decision con features_json (las 22).
                self._log_decision_new(pa, pb, feats, proba, decision, method)

                if decision == "MATCH":
                    match_pairs.append(pair_key)
                    match_method_pairs[pair_key] = method
                elif method == "NEEDS_AUDIT":
                    gray_needs_audit.add(tpid)

        # 3. Connected components sobre los pares MATCH.
        components = self.builder.build_clusters(match_pairs)
        logger.info(
            "   🔗 [decider] %d pares MATCH -> %d componentes (motor=%s).",
            len(match_pairs), len(components), self.builder.last_engine,
        )

        # 4. Persistir clusters multi-miembro + singletons.
        clustered_pids = set()
        for comp in components:
            self._persist_component(comp, products, match_method_pairs)
            clustered_pids |= comp

        # Targets sin ningun MATCH -> cluster de 1 miembro (orphan).
        singletons = 0
        for t in targets:
            if t.product_id in clustered_pids:
                continue
            method = "NEEDS_AUDIT" if t.product_id in gray_needs_audit else "REPRESENTATIVE"
            self._persist_singleton(t, method)
            singletons += 1

        logger.info(
            "   📊 [decider] Ciclo: %d clusters multi, %d singletons | "
            "MATCH=%d NO_MATCH=%d GRAY=%d (llm_match=%d llm_no=%d audit=%d)",
            len(components), singletons,
            stats["match"], stats["no_match"], stats["gray"],
            stats["llm_match"], stats["llm_no_match"], stats["needs_audit"],
        )

    # ------------------------------------------------------------------
    def _resolve_decision(self, proba, pa, pb, feats, stats):
        """
        Traduce la proba del Decider a (decision, match_method):
          proba >= match_threshold        -> ('MATCH', 'DECIDER_MATCH')
          proba <= no_match_threshold      -> ('NO_MATCH', 'DECIDER_NO_MATCH')
          en (no_match, match) zona gris   -> Ollama:
              match True  -> ('MATCH', 'LLM_VERIFIED')
              match False -> ('NO_MATCH', 'LLM_NO_MATCH')
              Ollama N/D  -> ('NO_MATCH', 'NEEDS_AUDIT')  (no agrupa; queda para auditar)
        Persiste AIFeedback(source='llm_ollama', feedback=None) en la zona gris.
        """
        if proba >= self.match_threshold:
            stats["match"] += 1
            return "MATCH", "DECIDER_MATCH"
        if proba <= self.no_match_threshold:
            stats["no_match"] += 1
            return "NO_MATCH", "DECIDER_NO_MATCH"

        # Zona gris -> arbitro Ollama.
        stats["gray"] += 1
        out = self.arbiter.decide(pa, pb)
        self._save_ai_feedback(pa, pb, feats, proba, out)

        if not out.get("available"):
            stats["needs_audit"] += 1
            return "NO_MATCH", "NEEDS_AUDIT"
        if out.get("match") is True:
            stats["llm_match"] += 1
            return "MATCH", "LLM_VERIFIED"
        if out.get("match") is False:
            stats["llm_no_match"] += 1
            return "NO_MATCH", "LLM_NO_MATCH"
        # match=None pese a available -> tratar como auditable.
        stats["needs_audit"] += 1
        return "NO_MATCH", "NEEDS_AUDIT"

    # ------------------------------------------------------------------
    def _log_decision_new(self, pa, pb, feats, proba, decision, method):
        """Escribe en cluster_decision_logs con features_json (las 22 features)."""
        try:
            ClusterDecisionLog.objects.create(
                product_id=pa.product_id,
                candidate_id=pb.product_id,
                title_a=pa.title,
                title_b=pb.title,
                image_a=getattr(pa, "url_image_s3", None),
                image_b=getattr(pb, "url_image_s3", None),
                visual_score=float(feats.get("visual_centroid_cosine", 0.0)),
                text_score=float(feats.get("text_embedding_cosine", 0.0)),
                final_score=float(proba),
                decision="MATCH" if decision == "MATCH" else "REJECT",
                match_method=method,
                active_weights={
                    "decider_version": getattr(self.predictor, "version_id", None),
                    "match_threshold": self.match_threshold,
                    "no_match_threshold": self.no_match_threshold,
                },
                features_json=_jsonable_features(feats),
            )
        except Exception as e:
            logger.error("Error guardando ClusterDecisionLog (decider): %s", e)

    def _save_ai_feedback(self, pa, pb, feats, proba, out):
        """
        Persiste la opinion de Ollama en AIFeedback. feedback=None (sin
        confirmacion humana todavia); source/notas en `notes` y `active_weights`.
        El AIFeedback.feedback es CharField NOT NULL en BD -> guardamos '' (vacio)
        para representar "sin etiqueta humana".
        """
        from saturation_engine.models import AIFeedback

        decision_lbl = "MATCH" if out.get("match") is True else (
            "REJECT" if out.get("match") is False else "HYPOTHETICAL"
        )
        try:
            AIFeedback.objects.create(
                product_id=pa.product_id,
                candidate_id=pb.product_id,
                decision=decision_lbl,
                feedback="",  # NOT NULL -> '' = sin etiqueta humana (feedback=None semantico)
                visual_score=float(feats.get("visual_centroid_cosine", 0.0)),
                text_score=float(feats.get("text_embedding_cosine", 0.0)),
                final_score=float(proba),
                match_method="LLM_VERIFIED" if out.get("match") else "LLM_NO_MATCH",
                active_weights={
                    "source": "llm_ollama",
                    "llm_confidence": out.get("confidence", 0.0),
                    "llm_available": out.get("available", False),
                    "decider_proba": float(proba),
                },
                notes=(out.get("reasoning") or "")[:500],
            )
        except Exception as e:
            logger.error("Error guardando AIFeedback (ollama): %s", e)

    # ------------------------------------------------------------------
    def _persist_component(self, members, products, match_method_pairs):
        """
        Crea un cluster para una componente conexa (>=2 miembros) y agrega cada
        producto con su match_method. El representante es el pid mas bajo
        (deterministico). El match_method de cada miembro toma el del par que lo
        conecto; el representante queda REPRESENTATIVE.
        """
        member_ids = sorted(members)
        rep_pid = member_ids[0]

        prices = [
            float(products[pid].suggested_price)
            for pid in member_ids
            if pid in products and products[pid].suggested_price is not None
        ]
        avg_price = sum(prices) / len(prices) if prices else None

        cluster = UniqueProductCluster.objects.create(
            representative_product_id=rep_pid,
            total_competitors=len(member_ids),
            saturation_score="LOW_DATA",
            average_price=avg_price,
        )

        # Mapa pid -> match_method (a partir de los pares MATCH que lo tocan).
        method_for = {}
        for (a, b), m in match_method_pairs.items():
            if a in members and b in members:
                method_for.setdefault(a, m)
                method_for.setdefault(b, m)

        for pid in member_ids:
            method = "REPRESENTATIVE" if pid == rep_pid else method_for.get(pid, "DECIDER_MATCH")
            ProductClusterMembership.objects.update_or_create(
                product_id=pid,
                defaults={
                    "cluster": cluster,
                    "match_confidence": 1.0 if pid == rep_pid else 0.90,
                    "match_method": method,
                },
            )

    def _persist_singleton(self, product, method):
        """Cluster de 1 miembro (orphan) para un target sin matches."""
        cluster = UniqueProductCluster.objects.create(
            representative_product_id=product.product_id,
            total_competitors=1,
            saturation_score="LOW_DATA",
            average_price=product.suggested_price,
        )
        ProductClusterMembership.objects.update_or_create(
            product_id=product.product_id,
            defaults={
                "cluster": cluster,
                "match_confidence": 1.0,
                "match_method": method,
            },
        )


def _to_list(vec):
    """Convierte un vector (numpy.ndarray de pgvector, lista, None) a List[float].

    feature_builder.compute_features espera List[float] (su _cosine hace
    `if not v1`, ambiguo sobre ndarray). Esta conversion vive en el caller
    para no tocar el feature_builder ya construido.
    """
    if vec is None:
        return None
    if hasattr(vec, "tolist"):  # numpy.ndarray
        return [float(x) for x in vec.tolist()]
    return [float(x) for x in vec]


def _jsonable_features(feats: dict) -> dict:
    """
    Convierte el dict de features a algo JSON-serializable: los NaN (señal de
    faltante) se guardan como None para no romper el JSONField.
    """
    import math

    out = {}
    for k, v in feats.items():
        if isinstance(v, float) and math.isnan(v):
            out[k] = None
        else:
            out[k] = v
    return out


# ─────── COMMAND ───────

class Command(BaseCommand):
    help = 'Product Clusterizer Daemon V3 (legacy) / Decider (flag CLUSTERIZER_USE_DECIDER)'

    def handle(self, *args, **options):
        use_decider = _flag_use_decider()
        mode = "DECIDER" if use_decider else "LEGACY"
        self.stdout.write(f"🚀 INICIANDO CLUSTERIZER [{mode}] (flag CLUSTERIZER_USE_DECIDER)...")

        try:
            clusterizer = HybridClusterizer(use_decider=use_decider)
        except Exception as e:
            self.stderr.write(f"❌ No se pudo inicializar HybridClusterizer ({mode}): {e}")
            import traceback
            traceback.print_exc()
            return

        while True:
            try:
                clusterizer.run_cycle()
                time.sleep(10)
            except Exception as e:
                self.stderr.write(f"❌ Error CRITICO: {e}")
                import traceback
                traceback.print_exc()
                time.sleep(10)
