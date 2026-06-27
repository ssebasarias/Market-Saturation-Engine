"""
run_eval.py — Management command que corre el Eval Runner del clusterizer.

Corre el pipeline (blocking -> Decider -> connected components) sobre el split
anotado de un eval set y reporta metricas HONESTAS a nivel cluster (b_cubed,
ceafe, pairwise, precision@recall=0.95, coverage, gray_zone_rate).

NO escribe clusters a produccion. Con --no-persist tampoco escribe el reporte.

Uso:
    python manage.py run_eval --split test
    python manage.py run_eval --split val --decider-version 3
    python manage.py run_eval --split test --no-persist

Flags:
    --decider-version  ID de DeciderModelVersion a evaluar. Default: version activa.
    --split            Split a evaluar (train|val|test). Default: test.
    --no-persist       No escribir WinnerProductsEvalReport (solo reportar).
"""
from __future__ import annotations

from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = (
        "Corre el Eval Runner del clusterizer sobre un split anotado y reporta "
        "metricas a nivel cluster (b_cubed, ceafe, pairwise, P@R95, coverage)."
    )

    def add_arguments(self, parser):
        parser.add_argument("--decider-version", type=int, default=None)
        parser.add_argument("--split", type=str, default="test")
        parser.add_argument("--no-persist", action="store_true")

    # ------------------------------------------------------------------
    def handle(self, *args, **opt):
        from saturation_engine.services.eval_runner import run_eval

        decider_version = opt["decider_version"]
        split = opt["split"]
        persist = not opt["no_persist"]

        self.stdout.write(
            f"[run_eval] split={split} decider_version="
            f"{decider_version if decider_version is not None else 'activa'} "
            f"persist={persist}"
        )

        result = run_eval(decider_version, split, persist=persist)

        # --- Error gracioso (no hay Decider utilizable). ---
        if "error" in result:
            self.stdout.write(self.style.ERROR(f"\n  No se pudo evaluar: {result['error']}"))
            self.stdout.write(
                f"  (split={result.get('split')} "
                f"pares anotados={result.get('n_pairs')})"
            )
            return

        # --- Split vacio. ---
        if result.get("notes") == "empty split":
            self.stdout.write(self.style.WARNING(
                f"\n  Split '{split}' sin pares anotados (empty split). "
                f"Metricas en 0."
            ))
            if persist:
                self.stdout.write("  Reporte 'empty split' persistido.")
            return

        self._print_result(result, persist)

    # ------------------------------------------------------------------
    def _print_result(self, r: dict, persisted: bool):
        w = self.stdout.write
        w(self.style.MIGRATE_HEADING("\n=== EVAL RUNNER — RESULTADO ==="))
        w(f"  split                : {r['split']}")
        w(f"  decider_version      : {r.get('decider_version_id')}")
        w(f"  productos del split  : {r['n_products']}")
        w(f"  pares anotados       : {r['n_pairs']}")
        w(f"  pares pairwise eval  : {r['n_pairs_evaluated_pairwise']}")
        w(f"  pares candidatos blk : {r['n_candidate_pairs_blocking']}")

        th = r.get("thresholds", {})
        w(f"  umbrales             : MATCH>={th.get('match')}  NO_MATCH<={th.get('no_match')}")

        w(self.style.MIGRATE_HEADING("\n  --- Metricas a nivel cluster ---"))
        self._print_prf("B-cubed ", r["b_cubed"])
        self._print_prf("CEAFE   ", r["ceafe"])
        self._print_prf("Pairwise", r["pairwise"])

        p95 = r.get("precision_at_recall_95")
        w(f"  precision@recall>=0.95 : "
          f"{('%.4f' % p95) if p95 is not None else 'N/A'}")
        w(f"  coverage (pids en cluster size>=2) : {r['coverage']:.4f}")
        w(f"  gray_zone_rate (probas en zona gris): {r['gray_zone_rate']:.4f}")

        c = r.get("counts", {})
        if c:
            w(self.style.MIGRATE_HEADING("\n  --- Conteos ---"))
            w(f"  clusters gold (total / multi) : {c.get('gold_clusters')} / {c.get('gold_multi_member_clusters')}")
            w(f"  clusters pred (total / multi) : {c.get('pred_clusters')} / {c.get('pred_multi_member_clusters')}")
            w(f"  pares MATCH gold / pred       : {c.get('gold_match_pairs')} / {c.get('pred_match_pairs')}")
            w(f"  labels: MATCH={c.get('n_match_labeled')} "
              f"NO_MATCH={c.get('n_no_match_labeled')} "
              f"AMBIGUOUS={c.get('n_ambiguous_labeled')}")

        # Criterio de exito del agente (referencia, no bloquea).
        b_cubed_f1 = r.get("b_cubed_f1") or 0.0
        if b_cubed_f1 >= 0.75:
            w(self.style.SUCCESS(f"\n  B-cubed F1 = {b_cubed_f1:.4f} (>= 0.75 objetivo)"))
        else:
            w(self.style.WARNING(f"\n  B-cubed F1 = {b_cubed_f1:.4f} (< 0.75 objetivo)"))

        if persisted:
            w(self.style.SUCCESS("\n  WinnerProductsEvalReport persistido."))
        else:
            w(self.style.WARNING("\n  --no-persist: no se escribio WinnerProductsEvalReport."))

    def _print_prf(self, name: str, prf: dict):
        self.stdout.write(
            f"  {name}  P={prf['precision']:.4f}  R={prf['recall']:.4f}  F1={prf['f1']:.4f}"
        )
