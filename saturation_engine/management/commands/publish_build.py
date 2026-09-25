"""Publish a v2 clusters build: the one the API and the UI show by default (D-125, D-170).

    py manage.py publish_build --build cv2.3
    py manage.py publish_build --build cv2.3 --notes "revisado por el dueño"
    py manage.py publish_build --list

Publishing is explicit and atomic: in one transaction the build becomes ``published`` and the
previously published one goes back to ``ready`` (at most one published build per kind: partial
unique index on ``build_registry``). Refused unless ``--force``: a ``building`` or ``failed``
build, a build without scored winners (``score_winners_v2`` first) and the ``demo`` seed. A build
written by code older than the registry (no row) is registered on the way.
"""

from __future__ import annotations

from django.core.management.base import BaseCommand, CommandError

from saturation_engine.services import build_registry


class Command(BaseCommand):
    help = "Publish a clusters_v2 build (the API/UI default) and un-publish the previous one."

    def add_arguments(self, parser):
        parser.add_argument("--build", default=None, help="build_version to publish (e.g. cv2.3)")
        parser.add_argument("--notes", default="", help="note appended to the registry row")
        parser.add_argument("--force", action="store_true",
                            help="publish even a building/failed build, one without winners or the demo seed")
        parser.add_argument("--list", action="store_true", help="list the builds and their status, publish nothing")

    def handle(self, *args, **opts):
        if opts["list"]:
            self._list()
            return
        build = (opts["build"] or "").strip()
        if not build:
            raise CommandError("--build is required (or --list)")
        try:
            out = build_registry.publish(build, force=opts["force"], notes=opts["notes"])
        except build_registry.PublishError as exc:
            raise CommandError(str(exc)) from exc
        prev = ", ".join(out["unpublished"]) or "ninguno"
        c = out["counts"]
        self.stdout.write(self.style.SUCCESS(
            f"publicado {out['published']} ({c['PRODUCT']:,} PRODUCT, {c['FAMILY']:,} FAMILY, "
            f"{c['candidates']:,} candidatos) a las {out['published_at']}; despublicado: {prev}"))

    def _list(self) -> None:
        from saturation_engine.views.v2.common import build_catalog, select_default_build

        catalog = build_catalog()
        current, why = select_default_build(catalog)
        w = self.stdout.write
        if not build_registry.registry_available():
            w("build_registry no existe (migración 0022 sin aplicar): la API usa el build más reciente")
        w(f"{'build':<14} {'estado':<12} {'clústeres':>10} {'ganadores':>9}  publicado")
        for b in catalog:
            mark = "  <- API por defecto" if b["build_version"] == current else ""
            w(f"{b['build_version']:<14} {(b['status'] or 'sin registro'):<12} {b['n_clusters']:>10,} "
              f"{'sí' if b['has_winners'] else 'no':>9}  {b['published_at'] or '-'}{mark}")
        w(f"selección por defecto: {current} ({why})")
