"""Fill `clusters_v2.category_primary` for one build: the mode of its members' category (D-472 (b)).

    py manage.py compute_category_rollup --build cv2.7 --dry-run       # informe, no escribe
    py manage.py compute_category_rollup --build cv2.7                # escribe

Para cada clúster PRODUCT del build, la categoría del clúster es la **moda** de
``products.category_primary`` entre sus listados vendibles (``listing_kind`` en
``ELIGIBLE_LISTING_KINDS``, activos; misma definición de "vendible" que ``n_suppliers`` /
``saturation_metrics``). Empate -> la primera categoría en orden alfabético (determinista).
Un clúster sin ningún miembro con categoría propia queda ``None`` («sin categoría»).

Requiere que ``products.category_primary`` ya esté lleno para el universo del build
(``compute_product_categories``); no lo calcula aquí. Solo escribe ``clusters_v2.category_primary``
del ``build_version`` pedido — no toca otras columnas ni otros builds.

Corre después de que el build esté listo (no durante `build_clusters_v2`, que sigue escribiendo
`clusters_v2`): para un build en construcción, espere a la fila "`build_version` -> ready" de la
cronología antes de correr esto (D-472 (b), nota de la evidencia).
"""

from __future__ import annotations

import time
from collections import Counter, defaultdict

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from saturation_engine.models import ClusterMembershipV2, ClusterV2
from saturation_engine.services.saturation_metrics import ELIGIBLE_LISTING_KINDS


class Command(BaseCommand):
    help = "Roll up products.category_primary to clusters_v2.category_primary for one build (D-472 (b))."

    def add_arguments(self, parser):
        parser.add_argument("--build", required=True, help="build_version, e.g. cv2.7")
        parser.add_argument("--batch", type=int, default=2000, help="rows per bulk_update (default 2000)")
        parser.add_argument("--dry-run", action="store_true", help="compute and report; do not write")

    def handle(self, *args, **opts):
        build = opts["build"]
        batch = max(1, int(opts["batch"]))
        dry_run = bool(opts["dry_run"])

        if not ClusterV2.objects.filter(build_version=build, level=ClusterV2.LEVEL_PRODUCT).exists():
            raise CommandError(f"no hay clústeres PRODUCT para build_version={build!r}")

        t0 = time.monotonic()
        rows = (
            ClusterMembershipV2.objects.filter(
                level=ClusterV2.LEVEL_PRODUCT,
                build_version=build,
                product__is_active=True,
                product__listing_kind__in=ELIGIBLE_LISTING_KINDS,
            )
            .exclude(product__category_primary=None)
            .values_list("cluster_id", "product__category_primary")
        )
        votes: dict[int, Counter] = defaultdict(Counter)
        n_memberships = 0
        for cluster_id, cat in rows.iterator():
            votes[cluster_id][cat] += 1
            n_memberships += 1

        cluster_ids = list(
            ClusterV2.objects.filter(build_version=build, level=ClusterV2.LEVEL_PRODUCT).values_list(
                "cluster_id", flat=True
            )
        )
        total = len(cluster_ids)
        mode: dict[int, str | None] = {}
        for cid in cluster_ids:
            counter = votes.get(cid)
            mode[cid] = sorted(counter.items(), key=lambda kv: (-kv[1], kv[0]))[0][0] if counter else None

        covered = sum(1 for v in mode.values() if v)
        top = Counter(v for v in mode.values() if v).most_common(15)
        self.stdout.write(
            f"[compute_category_rollup] build={build} clusters={total} memberships_con_categoria={n_memberships} "
            f"({time.monotonic() - t0:.1f}s) | cobertura={covered}/{total} "
            f"({100.0 * covered / total:.1f}% si total>0)"
        )
        self.stdout.write("[compute_category_rollup] top 15: " + ", ".join(f"{c!r}={n}" for c, n in top))

        if dry_run:
            self.stdout.write(self.style.WARNING("[compute_category_rollup] --dry-run: no se escribió nada"))
            return

        t1 = time.monotonic()
        written = 0
        for start in range(0, total, batch):
            chunk = cluster_ids[start : start + batch]
            objs = list(ClusterV2.objects.filter(cluster_id__in=chunk).only("cluster_id", "category_primary"))
            for c in objs:
                c.category_primary = mode.get(c.cluster_id)
            with transaction.atomic():
                ClusterV2.objects.bulk_update(objs, ["category_primary"], batch_size=batch)
            written += len(objs)

        self.stdout.write(
            self.style.SUCCESS(
                f"[compute_category_rollup] done: {written} clusters written in {time.monotonic() - t1:.1f}s "
                f"(build={build})"
            )
        )
