"""canonicalize_concepts — merge synonymous concept strings into ``Concept`` rows.

Every distinct (dominio_uso, concepto) in ``product_concepts`` is embedded with
bge-m3 (``/api/embed``, batches of 64, cached on disk) and clustered with
agglomerative average linkage at cosine >= ``--threshold`` inside each domain.
Each cluster becomes one ``Concept`` (key ``{dominio}|{slug}`` of its most
frequent string) and every product card is linked through ``concept_key``.

Idempotent: re-running with the same cards produces the same keys and links.
Stable (H-196, D-173): a group keeps the key of the existing concept whose aliases
cover >= 50 % of its cards, even if its most frequent string changed; ``--fresh-keys``
recomputes every key from the most frequent string (old behaviour).
Concepts that lost all their products keep ``n_products=0`` (``--prune``
deletes them).
"""

from __future__ import annotations

from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import Count

from saturation_engine.models import Concept, ProductConcept
from saturation_engine.services.concept_canonical import ConceptString, ExistingConcept, cluster_concepts
from saturation_engine.services.concept_embeddings import (
    DEFAULT_EMBED_BATCH,
    DEFAULT_EMBED_MODEL,
    EmbeddingCache,
    OllamaEmbedder,
)
from saturation_engine.services.concept_extractor import CONCEPTO_SIN_IDENTIFICAR
from saturation_engine.services.concept_taxonomy import DOMINIO_FALLBACK

DEFAULT_CACHE = "datasets/cache/concept_bge_m3.npy"


def make_embedder(model: str, batch_size: int) -> OllamaEmbedder:
    """Factory (monkeypatched in tests)."""
    return OllamaEmbedder(model=model, batch_size=batch_size)


class Command(BaseCommand):
    help = "Canoniza los conceptos (bge-m3 + aglomerativo por dominio) y enlaza product_concepts.concept_key."

    def add_arguments(self, parser):
        parser.add_argument("--threshold", type=float, default=0.90, help="coseno mínimo para fusionar")
        parser.add_argument("--embed-model", type=str, default=DEFAULT_EMBED_MODEL)
        parser.add_argument("--embed-batch", type=int, default=DEFAULT_EMBED_BATCH)
        parser.add_argument("--cache", type=str, default=DEFAULT_CACHE)
        parser.add_argument("--top", type=int, default=40)
        parser.add_argument("--prune", action="store_true", help="borra conceptos sin productos")
        parser.add_argument("--fresh-keys", action="store_true",
                            help="no conserva las claves existentes: clave = slug de la cadena más frecuente")

    def handle(self, *args, **opts):
        rows = (
            ProductConcept.objects.exclude(dominio_uso=DOMINIO_FALLBACK)
            .exclude(concepto__in=["", CONCEPTO_SIN_IDENTIFICAR])
            .values("dominio_uso", "concepto")
            .annotate(n=Count("product_id"))
            .order_by("dominio_uso", "concepto")
        )
        entries = [ConceptString(r["dominio_uso"], r["concepto"], r["n"]) for r in rows]
        if not entries:
            self.stdout.write("No hay fichas de concepto para canonizar.")
            return

        embedder = make_embedder(opts["embed_model"], opts["embed_batch"])
        cache = EmbeddingCache(opts["cache"], model=opts["embed_model"])
        vectors = cache.get_matrix([e.concepto for e in entries], embedder)
        cache.save()
        existing = [] if opts["fresh_keys"] else [
            ExistingConcept(r["concept_key"], r["dominio_uso"], r["nombre_canonico"], list(r["aliases"] or []))
            for r in Concept.objects.order_by("concept_key").values("concept_key", "dominio_uso", "nombre_canonico",
                                                                    "aliases")
        ]
        concepts = cluster_concepts(entries, vectors, threshold=opts["threshold"], existing=existing)
        n_kept = sum(1 for c in concepts if c.kept_existing_key)

        keys = {c.concept_key for c in concepts}
        created = relinked = 0
        with transaction.atomic():
            for c in concepts:
                _, was_created = Concept.objects.update_or_create(
                    concept_key=c.concept_key,
                    defaults={
                        "dominio_uso": c.dominio_uso,
                        "nombre_canonico": c.nombre_canonico[:255],
                        "n_products": c.n_products,
                        "aliases": c.aliases,
                        "embedding": c.embedding.tolist() if c.embedding is not None else None,
                    },
                )
                created += int(was_created)
            for c in concepts:
                for member in c.members:
                    relinked += (
                        ProductConcept.objects.filter(dominio_uso=member.dominio_uso, concepto=member.concepto)
                        .exclude(concept_key_id=c.concept_key)
                        .update(concept_key_id=c.concept_key)
                    )
            ProductConcept.objects.filter(dominio_uso=DOMINIO_FALLBACK).exclude(concept_key=None).update(
                concept_key=None
            )
            ProductConcept.objects.filter(concepto=CONCEPTO_SIN_IDENTIFICAR).exclude(concept_key=None).update(
                concept_key=None
            )
            orphans = Concept.objects.exclude(concept_key__in=keys)
            n_orphans = orphans.count()
            if opts["prune"]:
                orphans.delete()
            else:
                orphans.update(n_products=0)

        n_strings = len(entries)
        merged = sum(1 for c in concepts if len(c.members) > 1)
        linked = ProductConcept.objects.exclude(concept_key=None).count()
        unidentified = ProductConcept.objects.filter(concepto=CONCEPTO_SIN_IDENTIFICAR).count()
        total = ProductConcept.objects.count()
        self.stdout.write(
            f"[canonicalize] cadenas={n_strings} conceptos={len(concepts)} "
            f"(fusionados={merged}, reducción={1 - len(concepts) / n_strings:.1%}) nuevos={created} "
            f"claves_conservadas={n_kept} "
            f"fichas_reenlazadas={relinked} fichas_con_concepto={linked}/{total} "
            f"sin_identificar={unidentified} huérfanos={n_orphans}"
            f"{' (borrados)' if opts['prune'] else ''} embed_llamadas={embedder.calls} "
            f"embed_s={embedder.seconds:.1f}"
        )
        self.stdout.write(f"Top {opts['top']} conceptos:")
        for c in concepts[: opts["top"]]:
            alias = "" if len(c.members) == 1 else f"  <- {', '.join(a for a in c.aliases if a != c.nombre_canonico)}"
            self.stdout.write(f"  {c.n_products:6d}  {c.concept_key}{alias}")
