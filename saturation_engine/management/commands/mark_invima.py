"""Señal INVIMA ``invima-v0`` de los clústeres de un build (agente-invima; H-695…H-699, D-675…D-679, propuestas).

    py manage.py mark_invima --build cv2.9 --dry-run --json-out r.json   # calcula y resume; no escribe en la BD
    py manage.py mark_invima --build cv2.9                               # escribe invima_* (idempotente)
    py manage.py mark_invima --build cv2.9 --clear                       # borra invima_*
    py manage.py mark_invima --build cv2.9 --offline                     # solo caché: no consulta datos.gov.co

Procesa los clústeres de Belleza, Salud y Bienestar del build (grupos de ``exito.CAT_GROUPS``) y cualquier otro clúster
con una declaración explícita («INVIMA», «registro sanitario», un número NSOC/RSA/SD…). Lee ``products`` (título,
descripción, ``raw_data.sku``) y consulta con suavidad los conjuntos abiertos de datos.gov.co (≥ 1 s entre peticiones,
caché en ``raw_data/invima_cache``). Escribe solo ``invima_*`` de ``winners_v2``. Sin GPU, sin Ollama, sin credenciales.
Todo clúster medido queda con ``invima_version``; ``invima_declared`` y ``invima_verified`` NULL = medido, sin señal.
"""

from __future__ import annotations

import json
import time
from collections import defaultdict
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import connection

from saturation_engine.services.winners_v2 import exito as ex
from saturation_engine.services.winners_v2 import invima as iv

#: Prefiltro SQL de textos con alguna declaración (la descripción completa solo se trae si coincide).
DECL_PG = (r"invima|registro\s+sanitario|reg\.?\s*san\y|notificaci[oó]n\s+sanitaria|\ynsoc?\y"
           r"|\yrs[a-z]{1,2}\s?[0-9]{2}[a-z][0-9]{5}|\ysd\s?[0-9]{4}\s?-\s?[0-9]{6,7}|\yrsa\s?-\s?[0-9]{6}")

MEMBERS_SQL = """
SELECT w.cluster_id, p.product_id, p.title,
       CASE WHEN coalesce(p.description_clean, p.description) ~* %(pat)s
            THEN left(coalesce(p.description_clean, p.description), 6000) END AS descr,
       p.raw_data->>'sku' AS sku, p.raw_data->>'name' AS rname
FROM winners_v2 w
JOIN cluster_membership_v2 m ON m.cluster_id = w.cluster_id AND m.build_version = w.build_version
JOIN products p ON p.product_id = m.product_id AND p.is_active
WHERE w.build_version = %(build)s AND w.cluster_id = ANY(%(ids)s)
"""
CLUSTERS_SQL = """
SELECT w.cluster_id, c.category_primary FROM winners_v2 w JOIN clusters_v2 c ON c.cluster_id = w.cluster_id
WHERE w.build_version = %s
"""
DECL_CLUSTERS_SQL = """
SELECT DISTINCT m.cluster_id FROM cluster_membership_v2 m JOIN winners_v2 w
  ON w.cluster_id = m.cluster_id AND w.build_version = m.build_version
JOIN products p ON p.product_id = m.product_id AND p.is_active
WHERE m.build_version = %(build)s AND (p.title ~* %(pat)s OR coalesce(p.description_clean, p.description) ~* %(pat)s
      OR p.raw_data->>'sku' ~* %(pat)s)
"""
UPDATE_SQL = """
UPDATE winners_v2 w
SET invima_declared = v.declared, invima_verified = v.verified, invima_number = v.number, invima_holder = v.holder,
    invima_expires = v.expires, invima_version = %s, invima_detail = v.detail::jsonb
FROM UNNEST(%s::bigint[], %s::text[], %s::text[], %s::text[], %s::text[], %s::date[], %s::text[])
     AS v(cluster_id, declared, verified, number, holder, expires, detail)
WHERE w.cluster_id = v.cluster_id AND w.build_version = %s
"""
CLEAR = dict(invima_declared=None, invima_verified=None, invima_number=None, invima_holder=None,
             invima_expires=None, invima_version=None, invima_detail=None)


def target_clusters(build: str) -> tuple[list[int], dict[int, str]]:
    """Clústeres de Belleza, Salud y Bienestar del build (y los que declaran INVIMA) y su grupo de categoría."""
    with connection.cursor() as cur:
        cur.execute(CLUSTERS_SQL, [build])
        group = {cid: ex.category_group(cat) for cid, cat in cur.fetchall()}
        ids = {cid for cid, g in group.items() if g in iv.INVIMA_CATS}
        cur.execute(DECL_CLUSTERS_SQL, {"build": build, "pat": DECL_PG})
        ids |= {r[0] for r in cur.fetchall()}
    return sorted(ids), group


def load_products(build: str, ids: list[int], batch: int = 3000) -> dict[int, list[dict]]:
    out: dict[int, list[dict]] = defaultdict(list)
    with connection.cursor() as cur:
        for i in range(0, len(ids), batch):
            cur.execute(MEMBERS_SQL, {"build": build, "ids": ids[i:i + batch], "pat": DECL_PG})
            for cid, pid, title, descr, sku, rname in cur.fetchall():
                out[cid].append({"product_id": pid, "title": title, "texts": [t for t in (descr, sku, rname) if t]})
    return out


def persist(build: str, rows: list[iv.InvimaRow], *, version: str = iv.INVIMA_VERSION, batch_size: int = 5000) -> int:
    from django.db import transaction

    written = 0
    with connection.cursor() as cur:
        for i in range(0, len(rows), batch_size):
            b = rows[i:i + batch_size]
            detail = [json.dumps({**r.detail, "por_que": iv.explain(r), "nivel": r.level}, ensure_ascii=False)
                      for r in b]
            with transaction.atomic():
                cur.execute(UPDATE_SQL, [version, [r.cluster_id for r in b], [r.declared for r in b],
                                         [r.verified for r in b], [r.number for r in b], [r.holder for r in b],
                                         [r.expires for r in b], detail, build])
                written += cur.rowcount
    return written


class Command(BaseCommand):
    help = "Señal INVIMA invima-v0: columnas invima_* de winners_v2 de un build (no cambia el orden por defecto)."

    def add_arguments(self, parser):
        parser.add_argument("--build", required=True)
        parser.add_argument("--dry-run", action="store_true", help="calcula y resume; no escribe en winners_v2")
        parser.add_argument("--clear", action="store_true", help="borra las columnas invima_* del build")
        parser.add_argument("--offline", action="store_true", help="solo caché: no consulta datos.gov.co")
        parser.add_argument("--no-brands", action="store_true", help="sin coincidencia por marca (suplementos y fito)")
        parser.add_argument("--json-out", default=None)

    def handle(self, *args, **opts):
        from saturation_engine.models import WinnerV2

        build = opts["build"]
        if not WinnerV2.objects.filter(build_version=build).exists():
            raise CommandError(f"build {build!r}: no hay filas en winners_v2")
        if opts["clear"]:
            n = 0 if opts["dry_run"] else WinnerV2.objects.filter(build_version=build).exclude(
                invima_version=None).update(**CLEAR)
            self.stdout.write(self.style.SUCCESS(f"build {build}: invima_* borrada en {n:,} filas"))
            return
        t0 = time.monotonic()
        ids, group = target_clusters(build)
        prods = load_products(build, ids)
        self.stdout.write(f"  {len(ids):,} clústeres a medir; {sum(len(v) for v in prods.values()):,} listados activos")
        codes = sorted({c for plist in prods.values() for p in plist
                        for c in iv.extract_declared([p["title"], *p["texts"]]).codes})
        lookup_path = iv.cache_dir() / f"lookup_{iv.DS_RS_NSO}.json"
        if opts["offline"]:
            cache = json.loads(lookup_path.read_text(encoding="utf-8")) if lookup_path.exists() else {}
            reg = {c: cache.get(c) for c in codes}
        else:
            reg = iv.lookup_codes(codes)
        brands = None
        if not opts["no_brands"] and not (opts["offline"] and not (iv.cache_dir() / "marcas_vigentes.json").exists()):
            brands = iv.BrandIndex.build(iv.fetch_brand_registry())
        rows = [iv.classify(cid, prods.get(cid, []), reg, brands) for cid in ids]
        summary = {"build": build, "version": iv.INVIMA_VERSION, "mode": "dry-run" if opts["dry_run"] else "write",
                   "clusters": len(rows), "codes_queried": len(codes),
                   "declared": {k: sum(1 for r in rows if r.declared == k) for k in ("codigo", "mencion")},
                   "verified": {k: sum(1 for r in rows if r.verified == k)
                                for k in ("vigente", "vencido", "marca", "no_encontrado")},
                   "level": {k: sum(1 for r in rows if r.level == k) for k in iv.LEVELS}}
        if opts["dry_run"]:
            summary["written"] = 0
        else:
            # idempotente: se limpia el build y se reescriben los medidos (los que quedan sin señal llevan solo la versión)
            WinnerV2.objects.filter(build_version=build).exclude(invima_version=None).update(**CLEAR)
            summary["written"] = persist(build, rows)
        summary["timing_s"] = round(time.monotonic() - t0, 1)
        self.stdout.write(json.dumps(summary, ensure_ascii=False, indent=2))
        if opts["json_out"]:
            out = Path(opts["json_out"])
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(json.dumps({**summary, "rows": [
                {"cluster_id": r.cluster_id, "group": group.get(r.cluster_id), "declared": r.declared,
                 "verified": r.verified, "level": r.level, "number": r.number, "holder": r.holder,
                 "expires": r.expires, "detail": r.detail} for r in rows if r.level]}, ensure_ascii=False,
                indent=1, default=str), encoding="utf-8")
        self.stdout.write(self.style.SUCCESS(f"build {build}: {iv.INVIMA_VERSION} — {len(rows):,} clústeres "
                                             f"({summary['timing_s']} s); {summary['written']:,} escritas"))
