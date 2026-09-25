"""propagate_concepts — label products without a concept from agreeing title neighbours.

Seeds: cards with ``source`` LLM or PROPAGATED_TITLE and a canonical
``concept_key`` (run ``canonicalize_concepts`` first). Targets: products without
a card. Titles are embedded with bge-m3 (cached in
``datasets/cache/title_bge_m3.npy``); for each target the top-10 seed
neighbours vote (see ``services/concept_propagation.py``). A card is written with
``source=PROPAGATED_KNN`` only if the best neighbour is >= ``--min-sim`` and the
majority concept reaches ``--min-agreement``; otherwise the product stays
unassigned (for the LLM). Seeds never include KNN-propagated cards (no chains).

``--evaluate`` runs a leave-one-out over the seeds (excluding the seed itself
and every seed with the same normalised title) and reports coverage and
precision without writing anything.
"""

from __future__ import annotations

import unicodedata
from collections import Counter

from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone

from saturation_engine.models import Concept, Product, ProductConcept
from saturation_engine.services.concept_embeddings import (
    DEFAULT_EMBED_BATCH,
    DEFAULT_EMBED_MODEL,
    EmbeddingCache,
    OllamaEmbedder,
)
from saturation_engine.services.concept_propagation import knn_vote
from saturation_engine.services.concept_taxonomy import DOMINIO_FALLBACK
from saturation_engine.services.concept_text import dedup_key

from .extract_concepts import read_ids_file

DEFAULT_CACHE = "datasets/cache/title_bge_m3.npy"
KNN_PROMPT_VERSION = "knn-v1"
COPY_FIELDS = ("tipo_objeto", "funcion_principal", "usuario_objetivo", "es_combo",
               "es_producto_vendible", "motivo_no_vendible")


def make_embedder(model: str, batch_size: int) -> OllamaEmbedder:
    """Factory (monkeypatched in tests)."""
    return OllamaEmbedder(model=model, batch_size=batch_size)


def _title_text(title: str | None) -> str:
    """Text embedded for a title: NFKC + casefold + single spaces.

    bge-m3 is case-sensitive: "ENVIO PRIORITARIO" vs "envio prioritario" scored
    0.871 and "CEPILLO SECADOR ONE STEP" vs "Cepillo secador one step" 0.907
    (H-057), below the 0.92 bar although they are the same listing text.
    """
    text = unicodedata.normalize("NFKC", title or "").casefold()
    return " ".join(text.split()) or "(sin título)"


class Command(BaseCommand):
    help = "Propaga conceptos por vecinos de título (bge-m3) a productos sin ficha, con acuerdo exigente."

    def add_arguments(self, parser):
        parser.add_argument("--min-sim", type=float, default=0.92)
        parser.add_argument("--min-agreement", type=float, default=0.67)
        parser.add_argument("--k", type=int, default=10)
        parser.add_argument("--floor", type=float, default=0.80,
                            help="solo votan vecinos con coseno >= floor")
        parser.add_argument("--ids-file", type=str, default=None, help="restringe los productos objetivo")
        parser.add_argument("--limit", type=int, default=None, help="máximo de productos objetivo")
        parser.add_argument("--embed-model", type=str, default=DEFAULT_EMBED_MODEL)
        parser.add_argument("--embed-batch", type=int, default=DEFAULT_EMBED_BATCH)
        parser.add_argument("--cache", type=str, default=DEFAULT_CACHE)
        parser.add_argument("--dry-run", action="store_true")
        parser.add_argument("--replace-knn", action="store_true",
                            help="vuelve a votar las fichas PROPAGATED_KNN existentes (y borra las que ya no pasan)")
        parser.add_argument("--evaluate", action="store_true",
                            help="leave-one-out sobre las semillas; no escribe")
        parser.add_argument("--show", type=int, default=20, help="ejemplos a imprimir")

    def handle(self, *args, **opts):
        seeds = list(
            ProductConcept.objects.filter(
                source__in=[ProductConcept.Source.LLM, ProductConcept.Source.PROPAGATED_TITLE],
                concept_key__isnull=False,
            )
            .exclude(dominio_uso=DOMINIO_FALLBACK)
            .values_list("product_id", "concept_key_id", "product__title")
        )
        unlinked = (
            ProductConcept.objects.filter(concept_key__isnull=True).exclude(dominio_uso=DOMINIO_FALLBACK).count()
        )
        if unlinked:
            self.stdout.write(f"[aviso] {unlinked} fichas sin concept_key no votan: corre canonicalize_concepts")
        if not seeds:
            self.stdout.write("No hay semillas con concept_key; corre extract_concepts y canonicalize_concepts.")
            return

        embedder = make_embedder(opts["embed_model"], opts["embed_batch"])
        cache = EmbeddingCache(opts["cache"], model=opts["embed_model"])
        seed_titles = [_title_text(t) for _, _, t in seeds]
        seed_labels = [key for _, key, _ in seeds]
        seed_vecs = cache.get_matrix(seed_titles, embedder)

        if opts["evaluate"]:
            cache.save()
            self._evaluate(seeds, seed_vecs, seed_labels, opts)
            return

        targets_qs = Product.objects.filter(concept_card__isnull=True)
        if opts["replace_knn"]:
            targets_qs = Product.objects.filter(
                Q(concept_card__isnull=True) | Q(concept_card__source=ProductConcept.Source.PROPAGATED_KNN)
            )
        targets_qs = targets_qs.order_by("product_id")
        if opts["ids_file"]:
            targets_qs = targets_qs.filter(product_id__in=read_ids_file(opts["ids_file"]))
        targets = list(targets_qs.values_list("product_id", "title"))
        if opts["limit"] is not None:
            targets = targets[: opts["limit"]]
        if not targets:
            self.stdout.write("No hay productos sin concepto.")
            return
        target_vecs = cache.get_matrix([_title_text(t) for _, t in targets], embedder)
        cache.save()

        votes = knn_vote(
            target_vecs, seed_vecs, seed_labels, k=opts["k"], min_sim=opts["min_sim"],
            min_agreement=opts["min_agreement"], floor=opts["floor"],
        )
        reasons = Counter(v.reason for v in votes)
        assigned = [(t, v) for t, v in zip(targets, votes) if v.label is not None]

        if not opts["dry_run"]:
            if assigned:
                self._write(assigned, seeds, opts)
            if opts["replace_knn"]:
                stale = [pid for (pid, _), v in zip(targets, votes) if v.label is None]
                removed, _ = ProductConcept.objects.filter(
                    product_id__in=stale, source=ProductConcept.Source.PROPAGATED_KNN
                ).delete()
                if removed:
                    self.stdout.write(f"[replace-knn] {removed} fichas kNN que ya no pasan fueron borradas")

        self.stdout.write(
            f"[propagate] semillas={len(seeds)} objetivos={len(targets)} asignados={len(assigned)} "
            f"({len(assigned) / len(targets):.1%}) sin_asignar={len(targets) - len(assigned)} "
            f"motivos={dict(reasons)} min_sim={opts['min_sim']} min_agreement={opts['min_agreement']} "
            f"k={opts['k']} floor={opts['floor']}{' DRY-RUN' if opts['dry_run'] else ''} "
            f"embed_llamadas={embedder.calls} embed_s={embedder.seconds:.1f}"
        )
        for (pid, title), vote in list(zip(targets, votes))[: opts["show"]]:
            best = seeds[vote.best_index][2] if vote.best_index is not None else "-"
            self.stdout.write(
                f"  {pid} '{title}' -> {vote.label or '(sin asignar: ' + vote.reason + ')'} "
                f"sim={vote.best_sim:.3f} acuerdo={vote.agreement:.2f} n={vote.n_neighbors} vecino='{best}'"
            )

    def _write(self, assigned, seeds, opts) -> None:
        best_pids = {seeds[v.best_index][0] for _, v in assigned}
        cards = {c.product_id: c for c in ProductConcept.objects.filter(product_id__in=best_pids)}
        names = dict(
            Concept.objects.filter(concept_key__in={v.label for _, v in assigned}).values_list(
                "concept_key", "nombre_canonico"
            )
        )
        touched = set()
        kept = 0
        knn = ProductConcept.Source.PROPAGATED_KNN
        with transaction.atomic():
            for (pid, _title), vote in assigned:
                donor = cards[seeds[vote.best_index][0]]
                fields = {
                    **{f: getattr(donor, f) for f in COPY_FIELDS},
                    "dominio_uso": vote.label.split("|", 1)[0],
                    "concepto": names.get(vote.label, donor.concepto),
                    "atributos_variante": {},
                    "marca_modelo": None,
                    "source": ProductConcept.Source.PROPAGATED_KNN,
                    "model": opts["embed_model"],
                    "prompt_version": KNN_PROMPT_VERSION,
                    "concept_key_id": vote.label,
                    "raw_json": {
                        "best_neighbor": donor.product_id,
                        "best_sim": round(vote.best_sim, 4),
                        "agreement": round(vote.agreement, 3),
                        "n_neighbors": vote.n_neighbors,
                        "neighbors": [[seeds[j][0], round(s, 4), seeds[j][1]] for j, s in vote.neighbors],
                        "params": {k: opts[k] for k in ("min_sim", "min_agreement", "k", "floor")},
                    },
                }
                # Only a product without a card, or with a kNN card (--replace-knn), is written. The
                # targets were chosen before minutes of embedding: a card that extract_concepts stored
                # meanwhile (LLM / title) must survive, not be replaced by a kNN copy (review 2, H-184).
                # Conditional UPDATE + INSERT ... ON CONFLICT DO NOTHING: no check-then-write window.
                if ProductConcept.objects.filter(product_id=pid, source=knn).update(**fields, updated_at=timezone.now()):
                    touched.add(vote.label)
                    continue
                if ProductConcept.objects.filter(product_id=pid).exists():
                    kept += 1
                    continue
                ProductConcept.objects.bulk_create([ProductConcept(product_id=pid, **fields)], ignore_conflicts=True)
                touched.add(vote.label)
            counts = dict(
                ProductConcept.objects.filter(concept_key__in=touched)
                .values_list("concept_key")
                .annotate(n=Count("product_id"))
            )
            for key, n in counts.items():
                Concept.objects.filter(concept_key=key).update(n_products=n)
        if kept:
            self.stdout.write(f"[propagate] {kept} objetivos recibieron una ficha LLM/título durante la corrida: se conservan")

    def _evaluate(self, seeds, seed_vecs, seed_labels, opts) -> None:
        keys = [dedup_key(t) for _, _, t in seeds]
        by_key: dict[str, set[int]] = {}
        for i, key in enumerate(keys):
            by_key.setdefault(key, set()).add(i)
        exclude = [by_key[key] for key in keys]  # includes the seed itself
        votes = knn_vote(
            seed_vecs, seed_vecs, seed_labels, k=opts["k"], min_sim=opts["min_sim"],
            min_agreement=opts["min_agreement"], floor=opts["floor"], exclude=exclude,
        )
        assigned = [(i, v) for i, v in enumerate(votes) if v.label is not None]
        correct = sum(1 for i, v in assigned if v.label == seed_labels[i])
        dom_ok = sum(1 for i, v in assigned if v.label.split("|")[0] == seed_labels[i].split("|")[0])
        n = len(votes)
        self.stdout.write(
            f"[evaluate] semillas={n} cobertura={len(assigned)}/{n} ({len(assigned) / n:.1%}) "
            f"precisión_concepto={correct}/{len(assigned) or 1} ({correct / (len(assigned) or 1):.1%}) "
            f"precisión_dominio={dom_ok}/{len(assigned) or 1} ({dom_ok / (len(assigned) or 1):.1%}) "
            f"motivos={dict(Counter(v.reason for v in votes))}"
        )
        for i, v in assigned[: opts["show"]]:
            mark = "OK " if v.label == seed_labels[i] else "ERR"
            self.stdout.write(
                f"  {mark} '{seeds[i][2]}' real={seed_labels[i]} propuesto={v.label} sim={v.best_sim:.3f}"
            )
