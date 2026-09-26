"""
Entry point to run one pipeline stage as a worker.

Each stage (loader, vectorizer, classifier, ...) is invoked with --stage. Stages
are independent processes coordinated by the heavy-pipeline lock; any stage can
run at any time.

Ingestion is upstream of this orchestrator: a `MarketplaceDataSource` (see
`saturation_engine/ingestion/`) writes raw product records to JSONL, and the
`loader` stage below picks them up.
"""

import importlib
from django.core.management.base import BaseCommand


# Lazy imports: each stage loads its worker ONLY when invoked, so a light stage
# (e.g. loader) never imports the heavy deps (torch, transformers, langchain).
STAGE_MAP = {
    "loader": "saturation_engine.workers.loader:Command",
    "vectorizer": "saturation_engine.workers.vectorizer:Command",
    "classifier": "saturation_engine.workers.classifier:Command",
    "clusterizer": "saturation_engine.workers.clusterizer:Command",
    "winner_scorer": "saturation_engine.workers.winner_scorer:Command",
    "meta_scholar": "saturation_engine.workers.meta_scholar:Command",
    "shopify_auditor": "saturation_engine.workers.shopify_auditor:Command",
    "market_trender": "saturation_engine.workers.market_trender:Command",
    "market_scorer": "saturation_engine.workers.market_scorer:Command",
}


def _resolve_worker_class(stage: str):
    target = STAGE_MAP[stage]
    mod_path, cls_name = target.split(":")
    return getattr(importlib.import_module(mod_path), cls_name)


class Command(BaseCommand):
    help = "Ejecuta un worker de Winner Products. Requiere --stage."

    def add_arguments(self, parser):
        parser.add_argument(
            "--stage",
            type=str,
            required=True,
            choices=list(STAGE_MAP.keys()),
            help="Stage to run (loader, vectorizer, classifier, clusterizer, winner_scorer, meta_scholar, shopify_auditor, market_trender, market_scorer).",
        )
        # Flags genéricos de testing que algunos workers entienden (vectorizer,
        # winner_scorer). Se reenvían al worker vía **options; el worker que no
        # los use simplemente los ignora (todos aceptan **options).
        parser.add_argument(
            "--one-cycle",
            action="store_true",
            help="Procesa un solo ciclo y sale (testing/smoke). Soportado por vectorizer y winner_scorer.",
        )
        parser.add_argument(
            "--limit",
            type=int,
            default=None,
            help="Override del batch del worker (cuando aplica, p.ej. winner_scorer).",
        )
        # Vectorizer (H-218, H-275); el resto de workers los ignora.
        parser.add_argument(
            "--max-cycles",
            type=int,
            default=None,
            help="vectorizer: sale con código 0 tras N ciclos (para relanzarlo desde un bucle externo).",
        )
        parser.add_argument(
            "--prefer-created-before",
            default=None,
            help="vectorizer: ISO con zona; primero los pendientes creados antes de ese instante.",
        )

    def handle(self, *args, **options):
        stage = options["stage"]
        worker_cls = _resolve_worker_class(stage)
        self.stdout.write(self.style.SUCCESS(f"[OK] Ejecutando worker: {stage}"))
        worker = worker_cls()
        # Reenviamos los flags genéricos de testing. Cada worker los lee desde
        # **options (vectorizer/winner_scorer usan one_cycle; winner_scorer usa
        # limit); el resto los ignora.
        worker.handle(
            one_cycle=options.get("one_cycle", False),
            limit=options.get("limit"),
            max_cycles=options.get("max_cycles"),
            prefer_created_before=options.get("prefer_created_before"),
        )
