"""
split_eval_pairs — Split entity-disjoint 60/20/20 del eval set (Sprint 0).

Garantiza que ningún product_id aparezca en más de un split (train/val/test),
agrupando los pares por componentes conexas sobre el grafo de productos
(cada par es una arista). Cada componente se asigna entera a un split por
empaque greedy hacia las proporciones objetivo (mide generalización a
entidades no vistas, estilo WDC 2024).

Uso:
  python manage.py split_eval_pairs [--train 0.6 --val 0.2 --test 0.2] [--dry-run]

Determinista: ordena componentes por tamaño desc, luego por menor product_id.
"""
from __future__ import annotations

from collections import defaultdict

from django.core.management.base import BaseCommand
from django.db import transaction

from saturation_engine.models import WinnerProductsEvalPair


class _UnionFind:
    def __init__(self):
        self.parent = {}

    def find(self, x):
        self.parent.setdefault(x, x)
        root = x
        while self.parent[root] != root:
            root = self.parent[root]
        # path compression
        while self.parent[x] != root:
            self.parent[x], x = root, self.parent[x]
        return root

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[ra] = rb


class Command(BaseCommand):
    help = "Asigna split train/val/test entity-disjoint a los pares del eval set."

    def add_arguments(self, parser):
        parser.add_argument("--train", type=float, default=0.6)
        parser.add_argument("--val", type=float, default=0.2)
        parser.add_argument("--test", type=float, default=0.2)
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, *args, **opt):
        train_p, val_p, test_p = opt["train"], opt["val"], opt["test"]
        total_p = train_p + val_p + test_p
        train_p, val_p, test_p = train_p / total_p, val_p / total_p, test_p / total_p

        pairs = list(
            WinnerProductsEvalPair.objects.all().values_list(
                "id", "pid_a_id", "pid_b_id", "label", "candidate_source"
            )
        )
        if not pairs:
            self.stdout.write("No hay pares en el eval set.")
            return

        # 1) Union-find sobre productos (cada par es una arista)
        uf = _UnionFind()
        for _id, a, b, _lab, _src in pairs:
            uf.union(a, b)

        # 2) Agrupar pares por componente (raíz)
        comp_pairs = defaultdict(list)  # root -> [pair_id,...]
        comp_min_pid = {}
        for _id, a, b, _lab, _src in pairs:
            root = uf.find(a)
            comp_pairs[root].append(_id)
            comp_min_pid[root] = min(comp_min_pid.get(root, a), a, b)

        n_pairs = len(pairs)
        targets = {
            "train": train_p * n_pairs,
            "val": val_p * n_pairs,
            "test": test_p * n_pairs,
        }
        assigned = {"train": 0, "val": 0, "test": 0}
        pair_split = {}  # pair_id -> split

        # 3) Greedy: componentes grandes primero; cada uno al split más por debajo de su objetivo
        comps = sorted(
            comp_pairs.items(),
            key=lambda kv: (-len(kv[1]), comp_min_pid[kv[0]]),
        )
        for root, pids in comps:
            size = len(pids)
            # split con mayor déficit relativo (target - assigned), determinista
            deficits = sorted(
                (("train", "val", "test")),
                key=lambda s: (-(targets[s] - assigned[s]), s),
            )
            chosen = deficits[0]
            assigned[chosen] += size
            for pid in pids:
                pair_split[pid] = chosen

        # 4) Persistir
        by_split_tier_label = defaultdict(lambda: defaultdict(int))
        comp_count = len(comps)
        biggest = len(comps[0][1]) if comps else 0
        if not opt["dry_run"]:
            with transaction.atomic():
                objs = list(WinnerProductsEvalPair.objects.all())
                for o in objs:
                    o.split = pair_split[o.id]
                WinnerProductsEvalPair.objects.bulk_update(objs, ["split"], batch_size=500)

        # 5) Reporte
        for _id, a, b, lab, src in pairs:
            sp = pair_split[_id]
            by_split_tier_label[sp][(src, lab)] += 1

        self.stdout.write(
            f"[split] pares={n_pairs} componentes={comp_count} mayor_componente={biggest} pares"
        )
        self.stdout.write(
            f"[split] asignados: train={assigned['train']} val={assigned['val']} test={assigned['test']} "
            f"(objetivo {int(targets['train'])}/{int(targets['val'])}/{int(targets['test'])})"
        )
        for sp in ("train", "val", "test"):
            self.stdout.write(f"  --- {sp} ---")
            for (src, lab), n in sorted(by_split_tier_label[sp].items()):
                self.stdout.write(f"    {src:14s} {str(lab):10s} {n}")
        if opt["dry_run"]:
            self.stdout.write("[split] DRY-RUN — no se escribió nada.")
        else:
            self.stdout.write("[split] DONE — splits persistidos.")
