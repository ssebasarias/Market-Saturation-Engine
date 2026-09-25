"""extract_concepts — concept-v2 cards for products, one LLM call per title group.

Products are grouped by ``dedup_key(title)`` (same words after folding case,
accents and punctuation). The LLM sees ONE representative per group (the member
with the longest description); its answer is stored as ``source=LLM`` for the
representative and copied as ``source=PROPAGATED_TITLE`` to the other members.

Resumable and idempotent:
* ``--only-missing`` skips products that already have an LLM or title-propagated
  card (kNN-propagated cards are upgraded by the LLM); a group whose missing
  members have a sibling with a good card is completed *without* an LLM call.
* Failures are stored (``dominio_uso=no_clasificado`` + reason in ``raw_json``)
  so they never block the queue; ``--retry-failed`` re-processes them.
* ``--max-minutes`` stops cleanly between batches; ``--limit`` caps LLM groups.

Examples::

    py manage.py extract_concepts --plan
    py manage.py extract_concepts --only-missing --max-minutes 480 --model qwen3:8b
    py manage.py extract_concepts --ids-file sample.txt --model gemma3:4b --csv-out gemma.csv
"""

from __future__ import annotations

import csv
import json
import random
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from saturation_engine.models import Product, ProductConcept
from saturation_engine.services.concept_extractor import (
    CONCEPTO_SIN_IDENTIFICAR,
    DEFAULT_MODEL,
    PROMPT_VERSION,
    ConceptExtractor,
    ConceptResult,
    ExtractionError,
    product_input_from_values,
)
from saturation_engine.services.concept_taxonomy import DOMINIO_FALLBACK
from saturation_engine.services.concept_text import dedup_key, strip_html

# Chosen from the 25-product live benchmark (docs/evidencia/2026-09-24-concept-v2.md).
DEFAULT_BATCH_SIZE = 1
ROW_FIELDS = ("product_id", "title", "description", "sale_price", "raw_data", "variations")
CSV_COLUMNS = [
    "product_id", "title", "source", "representative_id", "ok", "error", "dominio_uso",
    "concepto", "tipo_objeto", "funcion_principal", "usuario_objetivo", "atributos_variante",
    "marca_modelo", "es_combo", "es_producto_vendible", "motivo_no_vendible", "model",
    "prompt_version", "eval_count", "prompt_eval_count", "total_duration_s", "load_duration_s",
    "compute_s", "batch_size", "batch_fallback",
]
GOOD_SOURCES = (ProductConcept.Source.LLM, ProductConcept.Source.PROPAGATED_TITLE)
# Transport errors say nothing about the product: they are not stored (the group is
# retried by the next --only-missing run) and too many in a row abort the run.
TRANSPORT_ERRORS = ("timeout", "unreachable", "http")


def _compute_s(result: ConceptResult) -> float:
    """GPU time of the answer (prompt eval + generation), free of queueing/model swaps."""
    stats = result.stats
    if stats.get("batch_fallback") and isinstance(stats.get("batch_share"), dict):
        share = stats["batch_share"]
        extra = float(share.get("eval_duration_s") or 0) + float(share.get("prompt_eval_duration_s") or 0)
    else:
        extra = 0.0
    return round(float(stats.get("eval_duration_s") or 0) + float(stats.get("prompt_eval_duration_s") or 0)
                 + extra, 3)


def make_extractor(model: str) -> ConceptExtractor:
    """Factory (monkeypatched in tests)."""
    return ConceptExtractor(model=model)


def read_ids_file(path: str) -> list[int]:
    ids: list[int] = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        token = line.split("#", 1)[0].strip().split(",")[0].strip()
        if token:
            ids.append(int(token))
    return ids


class Command(BaseCommand):
    help = "Extrae la ficha de concepto v2 (qué es / para qué sirve) con un LLM local, por grupo de título."

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=None, help="máximo de grupos enviados al LLM")
        parser.add_argument("--only-missing", action="store_true", help="salta productos que ya tienen ficha")
        parser.add_argument("--retry-failed", action="store_true",
                            help="con --only-missing, reprocesa fichas no_clasificado")
        parser.add_argument("--max-minutes", type=float, default=None, help="presupuesto de tiempo")
        parser.add_argument("--ids-file", type=str, default=None, help="archivo con product_id (uno por línea)")
        parser.add_argument("--model", type=str, default=None, help=f"modelo Ollama (defecto {DEFAULT_MODEL})")
        parser.add_argument("--batch-size", type=int, default=DEFAULT_BATCH_SIZE,
                            help="productos por prompt (1 = uno por llamada; máx 5)")
        parser.add_argument("--order", choices=["groups", "random"], default="groups",
                            help="groups: grupos más grandes primero; random: barajado con --seed")
        parser.add_argument("--seed", type=int, default=0)
        parser.add_argument("--csv-out", type=str, default=None,
                            help="escribe resultados a CSV y NO toca product_concepts")
        parser.add_argument("--progress-every", type=int, default=10)
        parser.add_argument("--no-warmup", action="store_true")
        parser.add_argument("--plan", action="store_true", help="solo cuenta grupos/productos pendientes")
        parser.add_argument("--unload-others", action="store_true",
                            help="descarga de Ollama los demás modelos antes de empezar (solo si la GPU es tuya)")
        parser.add_argument("--max-transport-failures", type=int, default=3,
                            help="aborta tras N fallos seguidos de conexión/timeout con Ollama")

    # ------------------------------------------------------------------ selection
    def _load_groups(self, ids: list[int] | None) -> dict[str, list[int]]:
        # ordered: the groups (and --order random --seed, which shuffles them) must not depend on the
        # physical order of the rows (H-197)
        qs = Product.objects.order_by("product_id")
        if ids is not None:
            qs = qs.filter(product_id__in=ids)
        groups: dict[str, list[int]] = defaultdict(list)
        for pid, title in qs.values_list("product_id", "title").iterator(chunk_size=5000):
            groups[dedup_key(title) or f"__sin_titulo_{pid}"].append(pid)
        for members in groups.values():
            members.sort()
        return groups

    def _existing(self, pids: list[int], csv_out: str | None) -> dict[int, tuple[str, str]]:
        """product_id -> (dominio_uso, source) of cards already stored (DB or CSV)."""
        if csv_out:
            path = Path(csv_out)
            if not path.exists():
                return {}
            with path.open(encoding="utf-8", newline="") as fh:
                return {int(r["product_id"]): (r["dominio_uso"], r["source"]) for r in csv.DictReader(fh)}
        found: dict[int, tuple[str, str]] = {}
        wanted = set(pids)
        for pid, dom, src in ProductConcept.objects.values_list("product_id", "dominio_uso", "source").iterator(
            chunk_size=5000
        ):
            if pid in wanted:
                found[pid] = (dom, src)
        return found

    # ------------------------------------------------------------------ writing
    def _write_db(self, rep: int, members: list[int], result: ConceptResult) -> None:
        fields = result.to_model_fields()
        with transaction.atomic():
            ProductConcept.objects.update_or_create(
                product_id=rep,
                defaults={**fields, "source": ProductConcept.Source.LLM, "concept_key": None},
            )
            for pid in members:
                if pid == rep:
                    continue
                raw = {"propagated_from": rep, "_meta": fields["raw_json"].get("_meta")}
                ProductConcept.objects.update_or_create(
                    product_id=pid,
                    defaults={**fields, "raw_json": raw, "source": ProductConcept.Source.PROPAGATED_TITLE,
                              "concept_key": None},
                )

    def _copy_card_db(self, source_pid: int, members: list[int]) -> None:
        card = ProductConcept.objects.get(product_id=source_pid)
        fields = {
            f: getattr(card, f)
            for f in ("dominio_uso", "tipo_objeto", "funcion_principal", "usuario_objetivo", "concepto",
                      "atributos_variante", "marca_modelo", "es_combo", "es_producto_vendible",
                      "motivo_no_vendible", "model", "prompt_version")
        }
        with transaction.atomic():
            for pid in members:
                ProductConcept.objects.update_or_create(
                    product_id=pid,
                    defaults={**fields, "raw_json": {"propagated_from": source_pid},
                              "source": ProductConcept.Source.PROPAGATED_TITLE,
                              "concept_key_id": card.concept_key_id},
                )

    def _csv_rows(self, rep: int, members: list[int], titles: dict[int, str], result: ConceptResult):
        base = result.to_model_fields()
        for pid in members:
            yield {
                "product_id": pid,
                "title": titles.get(pid, ""),
                "source": "LLM" if pid == rep else "PROPAGATED_TITLE",
                "representative_id": rep,
                "ok": result.ok,
                "error": result.error or "",
                "dominio_uso": base["dominio_uso"],
                "concepto": base["concepto"],
                "tipo_objeto": base["tipo_objeto"],
                "funcion_principal": base["funcion_principal"],
                "usuario_objetivo": base["usuario_objetivo"],
                "atributos_variante": json.dumps(base["atributos_variante"], ensure_ascii=False),
                "marca_modelo": base["marca_modelo"] or "",
                "es_combo": base["es_combo"],
                "es_producto_vendible": base["es_producto_vendible"],
                "motivo_no_vendible": base["motivo_no_vendible"] or "",
                "model": base["model"],
                "prompt_version": base["prompt_version"],
                "eval_count": result.stats.get("eval_count", ""),
                "prompt_eval_count": result.stats.get("prompt_eval_count", ""),
                "total_duration_s": result.stats.get("total_duration_s", ""),
                "load_duration_s": result.stats.get("load_duration_s", ""),
                "compute_s": _compute_s(result),
                "batch_size": result.stats.get("batch_size", ""),
                "batch_fallback": result.stats.get("batch_fallback", ""),
            }

    # ------------------------------------------------------------------ main
    def handle(self, *args, **opts):
        batch_size = int(opts["batch_size"])
        if not 1 <= batch_size <= 5:
            raise CommandError("--batch-size debe estar entre 1 y 5")
        ids = read_ids_file(opts["ids_file"]) if opts["ids_file"] else None
        csv_out = opts["csv_out"]
        only_missing = opts["only_missing"] or opts["retry_failed"]

        groups = self._load_groups(ids)
        all_pids = [pid for members in groups.values() for pid in members]
        existing = self._existing(all_pids, csv_out) if only_missing else {}

        def is_done(pid: int) -> bool:
            if pid not in existing:
                return False
            if existing[pid][1] == ProductConcept.Source.PROPAGATED_KNN:
                return False  # an LLM card always supersedes a kNN guess
            return not (opts["retry_failed"] and existing[pid][0] == DOMINIO_FALLBACK)

        def is_good(pid: int) -> bool:
            return pid in existing and existing[pid][0] != DOMINIO_FALLBACK and existing[pid][1] in GOOD_SOURCES

        llm_groups: list[tuple[str, list[int]]] = []
        resume_groups: list[tuple[int, list[int]]] = []
        skipped = 0
        for key, members in groups.items():
            todo = [pid for pid in members if not is_done(pid)]
            if not todo:
                skipped += 1
                continue
            donor = next((pid for pid in members if pid not in todo and is_good(pid)), None)
            if donor is not None and not csv_out:
                resume_groups.append((donor, todo))
            else:
                llm_groups.append((key, members if not only_missing else todo))

        if opts["order"] == "random":
            random.Random(opts["seed"]).shuffle(llm_groups)
        else:
            llm_groups.sort(key=lambda g: (-len(g[1]), g[1][0]))
        if opts["limit"] is not None:
            llm_groups = llm_groups[: max(0, opts["limit"])]

        sizes = Counter(len(m) for _, m in llm_groups)
        self.stdout.write(
            f"[plan] productos={len(all_pids)} grupos={len(groups)} ya_hechos={skipped} "
            f"completables_sin_llm={len(resume_groups)} grupos_llm={len(llm_groups)} "
            f"productos_llm={sum(len(m) for _, m in llm_groups)} tamaños={dict(sorted(sizes.items()))}"
        )
        if opts["plan"]:
            # measured on a dedicated GPU (RTX 4060 Laptop, prompt concept-v2.4, 1 product per call)
            for label, rate in (("qwen3:8b", 1650), ("gemma3:4b", 3200)):
                self.stdout.write(f"[plan] {label} ~{rate} grupos/h -> {len(llm_groups) / rate:.1f} h de GPU dedicada")
            return

        for donor, todo in resume_groups:
            self._copy_card_db(donor, todo)
        if resume_groups:
            self.stdout.write(f"[resume] {sum(len(t) for _, t in resume_groups)} productos completados sin LLM")

        model = opts["model"] or DEFAULT_MODEL
        extractor = make_extractor(model)
        if opts["unload_others"] and llm_groups:
            unloaded = extractor.unload_other_models()
            self.stdout.write(f"[gpu] modelos descargados: {unloaded or 'ninguno'}")
        if not opts["no_warmup"] and llm_groups:
            try:
                warm = extractor.warm_up()
            except ExtractionError as exc:
                raise CommandError(
                    f"El modelo {extractor.model} no respondió al precalentar ({exc.kind}). "
                    "¿Otro proceso mantiene ocupado otro modelo en la GPU? Reintenta cuando esté libre."
                ) from exc
            self.stdout.write(f"[warmup] modelo {extractor.model} listo en {warm:.1f}s")

        csv_fh = csv_writer = None
        if csv_out:
            path = Path(csv_out)
            path.parent.mkdir(parents=True, exist_ok=True)
            new_file = not path.exists() or path.stat().st_size == 0
            csv_fh = path.open("a", encoding="utf-8", newline="")
            csv_writer = csv.DictWriter(csv_fh, fieldnames=CSV_COLUMNS)
            if new_file:
                csv_writer.writeheader()

        m = Counter()
        batches = 0
        eval_tokens = 0
        self._compute_total = 0.0
        started = time.perf_counter()
        budget = opts["max_minutes"] * 60 if opts["max_minutes"] is not None else None
        stop_reason = "completo"
        consecutive_transport = 0
        try:
            for start in range(0, len(llm_groups), batch_size):
                if budget is not None and time.perf_counter() - started >= budget:
                    stop_reason = "max-minutes"
                    break
                chunk = llm_groups[start : start + batch_size]
                member_ids = [pid for _, members in chunk for pid in members]
                rows = {r["product_id"]: r for r in Product.objects.filter(product_id__in=member_ids).values(*ROW_FIELDS)}
                reps: list[int] = []
                for _, members in chunk:
                    reps.append(
                        max(members, key=lambda pid: (len(strip_html(rows[pid].get("description"))), -pid))
                    )
                inputs = [product_input_from_values(rows[rep]) for rep in reps]
                results = extractor.extract_batch(inputs) if batch_size > 1 else [extractor.extract(inputs[0])]
                for (_, members), rep, result in zip(chunk, reps, results):
                    if result.error in TRANSPORT_ERRORS:
                        m["transport_fail"] += 1
                        m[f"err:{result.error}"] += 1
                        consecutive_transport += 1
                        continue
                    consecutive_transport = 0
                    if csv_writer is not None:
                        titles = {pid: rows[pid]["title"] for pid in members}
                        for row in self._csv_rows(rep, members, titles, result):
                            csv_writer.writerow(row)
                    else:
                        self._write_db(rep, members, result)
                    m["groups"] += 1
                    m["products"] += len(members)
                    m["propagated_title"] += len(members) - 1
                    m["ok"] += int(result.ok)
                    m["failed"] += int(not result.ok)
                    m["first_attempt_json_fail"] += int(result.stats.get("first_attempt_error") in ("parse", "schema"))
                    m["retries"] += max(0, int(result.stats.get("attempts", 1)) - 1)
                    m["batch_fallback"] += int(bool(result.stats.get("batch_fallback")))
                    m["sin_identificar"] += int(result.concepto == CONCEPTO_SIN_IDENTIFICAR)
                    m["no_producto"] += int(result.ok and not result.es_producto_vendible)
                    if result.error:
                        m[f"err:{result.error}"] += 1
                    eval_tokens += float(result.stats.get("eval_count") or 0)
                    self._compute_total += _compute_s(result)
                if csv_fh is not None:
                    csv_fh.flush()
                batches += 1
                if batches % max(1, opts["progress_every"]) == 0:
                    self._progress(m, eval_tokens, started, len(llm_groups))
                if consecutive_transport >= max(1, opts["max_transport_failures"]):
                    stop_reason = "ollama-no-disponible"
                    self.stderr.write(
                        f"[abort] {consecutive_transport} fallos seguidos de transporte con Ollama; "
                        "los grupos no procesados quedan pendientes para --only-missing"
                    )
                    break
        finally:
            if csv_fh is not None:
                csv_fh.close()

        metrics = self._progress(m, eval_tokens, started, len(llm_groups), final=True)
        metrics.update({"stop": stop_reason, "model": model, "batch_size": batch_size,
                        "prompt_version": PROMPT_VERSION})
        self.stdout.write("METRICS " + json.dumps(metrics, ensure_ascii=False))

    def _progress(self, m: Counter, eval_tokens: float, started: float, total: int, final: bool = False):
        elapsed = max(time.perf_counter() - started, 1e-9)
        groups = m["groups"]
        metrics = {
            "groups_llm": groups,
            "groups_total": total,
            "products_written": m["products"],
            "propagated_title": m["propagated_title"],
            "ok": m["ok"],
            "failed": m["failed"],
            "json_fail_first_attempt_rate": round(m["first_attempt_json_fail"] / groups, 4) if groups else 0.0,
            "final_fail_rate": round(m["failed"] / groups, 4) if groups else 0.0,
            "batch_fallbacks": m["batch_fallback"],
            "transport_fail_not_stored": m["transport_fail"],
            "sin_identificar": m["sin_identificar"],
            "no_producto": m["no_producto"],
            "errors": {k[4:]: v for k, v in m.items() if k.startswith("err:")},
            "elapsed_s": round(elapsed, 1),
            "groups_per_h": round(groups / elapsed * 3600, 1),
            "products_per_h": round(m["products"] / elapsed * 3600, 1),
            "avg_s_per_group": round(elapsed / groups, 2) if groups else None,
            "avg_eval_tokens": round(eval_tokens / groups, 1) if groups else None,
            # pure GPU time (prompt eval + generation); excludes queueing behind other
            # clients and model swaps, i.e. the throughput of a dedicated GPU
            "avg_compute_s_per_group": round(self._compute_total / groups, 3) if groups else None,
            "compute_groups_per_h": round(groups / self._compute_total * 3600, 1)
            if groups and self._compute_total else None,
        }
        tag = "[final]" if final else "[progreso]"
        self.stdout.write(
            f"{tag} grupos {groups}/{total} productos={m['products']} ok={m['ok']} fallos={m['failed']} "
            f"json_fail_1er_intento={metrics['json_fail_first_attempt_rate']:.1%} "
            f"{metrics['products_per_h']:.0f} prod/h {metrics['groups_per_h']:.0f} grupos/h "
            f"({metrics['avg_s_per_group']} s/grupo, {metrics['avg_eval_tokens']} tok)"
        )
        return metrics
