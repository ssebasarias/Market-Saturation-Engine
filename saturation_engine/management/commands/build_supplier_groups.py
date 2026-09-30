"""Materializa la identidad de proveedor en ``supplier_groups`` (H-212, D-214 → D-220).

    py manage.py build_supplier_groups --version sg-v1 --dry-run            # informe, no escribe
    py manage.py build_supplier_groups --version sg-v1                      # escribe / actualiza supplier_groups
    py manage.py build_supplier_groups --version sg-v1 --impact-build cv2.3 --report-out docs/evidencia/x.md
    py manage.py build_supplier_groups --version sg-v3 --dry-run --compare-version sg-v2 --impact-build cv2.8

``sg-v3`` (propuesta D-595) añade el catálogo espejo (§5c del informe) y, con ``--impact-build``, cuenta también los
entregables (``winners_v2.is_deliverable``) que bajan de k (§9).

Lee ``suppliers`` (y ``raw_data->'user'`` del último producto de las cuentas sin nombre), agrupa las cuentas con las
reglas de ``services/supplier_identity.GROUPINGS[version]`` (mismo teléfono, misma URL de tienda, o mismo nombre de
tienda + persona no genérica / ciudad) y escribe una fila por cuenta: ``group_id`` = menor ``supplier_id`` del grupo,
``reason``, ``evidence``. Idempotente y determinista: la misma entrada da los mismos ``group_id``; una segunda
corrida solo toca las filas que cambian (el informe dice cuántas). Una versión nueva reemplaza las filas de la
anterior (``supplier_id`` es la clave primaria). Solo escribe ``supplier_groups``.

Se corre antes de ``build_clusters_v2`` (runbook v2): los builds cuentan identidades con la versión que haya
(``--supplier-identity``). Los teléfonos del informe van enmascarados (4 últimos dígitos).
"""

from __future__ import annotations

import json
import time
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.utils import timezone

from saturation_engine.models import SupplierGroup
from saturation_engine.services import supplier_identity as si
from saturation_engine.services.saturation_metrics import ELIGIBLE_LISTING_KINDS

REASON_ORDER = [si.LINK_PHONE, si.LINK_URL, si.LINK_NAME_PERSON, si.LINK_NAME_CITY, si.LINK_CO_UPLOAD,
                si.LINK_NAME_CATALOG, si.LINK_CATALOG_MIRROR, si.REASON_SELF]
SG_V2_REASONS = (si.LINK_CO_UPLOAD, si.LINK_NAME_CATALOG, si.LINK_CATALOG_MIRROR)  # listed only when a version uses them
REASON_LABEL = {
    si.LINK_PHONE: "mismo teléfono",
    si.LINK_URL: "misma URL de tienda",
    si.LINK_NAME_PERSON: "mismo nombre de tienda + persona",
    si.LINK_NAME_CITY: "mismo nombre de tienda + ciudad",
    si.LINK_CO_UPLOAD: "productos subidos a la vez con la misma foto o archivo (sg-v2)",
    si.LINK_NAME_CATALOG: "nombre común (tienda o persona) + catálogo en común (sg-v2)",
    si.LINK_CATALOG_MIRROR: "catálogo espejo (mismo título y precio) + stock, co-subida o nombre (sg-v3)",
    si.REASON_SELF: "cuenta sola",
}


def _cell(x) -> str:
    if isinstance(x, bool):
        return "sí" if x else "no"
    if isinstance(x, int):
        return f"{x:,}"
    if isinstance(x, float):
        return f"{x:,.1f}"
    return str(x).replace("|", "/").replace("\n", " ")


def md_table(header: list[str], rows: list[list], left: int = 1) -> list[str]:
    """Tabla markdown: las ``left`` primeras columnas a la izquierda, el resto a la derecha."""
    out = ["| " + " | ".join(header) + " |",
           "|" + "|".join("---" if i < left else "---:" for i in range(len(header))) + "|"]
    out += ["| " + " | ".join(_cell(x) for x in r) + " |" for r in rows]
    return out + [""]


def _active_listings() -> dict[int, int]:
    with connection.cursor() as cur:
        cur.execute("SELECT supplier_id, count(*) FROM products WHERE is_active AND listing_kind = ANY(%s) "
                    "AND supplier_id IS NOT NULL GROUP BY 1", [list(ELIGIBLE_LISTING_KINDS)])
        return {int(s): int(n) for s, n in cur.fetchall()}


def _build_cluster_accounts(build: str) -> list[tuple]:
    """(cluster_id, n_suppliers guardado, es candidato, [cuentas con listados vendibles activos hoy], es entregable)
    de cada clúster PRODUCT de ``build``."""
    with connection.cursor() as cur:
        cur.execute(
            """SELECT c.cluster_id, c.n_suppliers, COALESCE(w.is_candidate, false),
                      array_agg(DISTINCT p.supplier_id) FILTER (
                          WHERE p.is_active AND p.listing_kind = ANY(%s) AND p.supplier_id IS NOT NULL),
                      COALESCE(w.is_deliverable, false)
               FROM clusters_v2 c
               JOIN cluster_membership_v2 m ON m.cluster_id = c.cluster_id AND m.level = 'PRODUCT'
               JOIN products p ON p.product_id = m.product_id
               LEFT JOIN winners_v2 w ON w.cluster_id = c.cluster_id
               WHERE c.build_version = %s AND c.level = 'PRODUCT'
               GROUP BY c.cluster_id, c.n_suppliers, w.is_candidate, w.is_deliverable""",
            [list(ELIGIBLE_LISTING_KINDS), build])
        return cur.fetchall()


K_BUCKETS = ["1", "2", "3", "4", "5", "6", "> 6"]


def _k_bucket(k: int) -> str:
    return "> 6" if k > 6 else str(k)


def k_transitions(rows: list[tuple], group_of: dict[int, int], baseline: dict[int, int]) -> dict:
    """Identidades por clúster con ``baseline`` (k antes) y con ``group_of`` (k después), con los listados de hoy
    (pura). Devuelve la matriz k antes → k después, los candidatos por fila y los clústeres que bajan de k."""
    matrix: dict[str, Counter] = defaultdict(Counter)
    per_row: dict[str, Counter] = defaultdict(Counter)
    examples: list[tuple] = []
    deliverable_examples: list[tuple] = []
    for row in rows:
        cid, _ns, cand, sups = row[:4]
        deliv = bool(row[4]) if len(row) > 4 else False
        accts = sorted({int(s) for s in (sups or []) if s is not None})
        if not accts:
            continue
        kb = len({baseline.get(s, s) for s in accts})
        kn = len({group_of.get(s, s) for s in accts})
        b, n = _k_bucket(kb), _k_bucket(kn)
        matrix[b][n] += 1
        per_row[b]["clusters"] += 1
        per_row[b]["candidates"] += bool(cand)
        per_row[b]["deliverables"] += deliv
        if kn < kb:
            per_row[b]["lower"] += 1
            per_row[b]["lower_candidates"] += bool(cand)
            per_row[b]["lower_deliverables"] += deliv
            per_row[b]["to_1"] += kn == 1
            per_row[b]["to_1_not_candidate"] += kn == 1 and not cand
            per_row[b]["to_le2"] += kn <= 2 < kb
            if len(examples) < 20 and kn == 1:
                examples.append((cid, kb, kn, bool(cand), accts))
            if deliv:
                deliverable_examples.append((cid, kb, kn, accts))
    totals = Counter()
    for c in per_row.values():
        totals.update(c)
    return {"matrix": {b: dict(matrix[b]) for b in K_BUCKETS if matrix[b]},
            "rows": {b: dict(per_row[b]) for b in K_BUCKETS if per_row[b]},
            "totals": dict(totals), "examples": examples, "deliverable_examples": deliverable_examples}


def impact_on_build(build: str, group_of: dict[int, int], baseline: dict[int, int] | None = None) -> dict:
    """Clústeres PRODUCT de ``build`` cuyas cuentas activas son menos identidades (listados activos de hoy); con
    ``baseline`` (otra agrupación, p. ej. ``sg-v1``), además la transición de k de ``baseline`` a ``group_of``."""
    rows = _build_cluster_accounts(build)
    by = defaultdict(Counter)
    examples = []
    for row in rows:
        cid, ns, cand, sups = row[:4]
        accts = sorted({int(s) for s in (sups or []) if s is not None})
        idents = {group_of.get(s, s) for s in accts}
        k = "> 6" if ns > 6 else str(ns)
        by[k]["clusters"] += 1
        by[k]["candidates"] += bool(cand)
        if len(idents) < len(accts):
            by[k]["collapse"] += 1
            by[k]["collapse_candidates"] += bool(cand)
            if len(accts) > 2 >= len(idents):
                by[k]["to_le2"] += 1
            if len(idents) == 1:
                by[k]["to_1"] += 1
            if cand and len(accts) == 2 and len(idents) == 1 and len(examples) < 15:
                examples.append((cid, accts))
    order = [str(i) for i in range(0, 7)] + ["> 6"]
    table = [[k, by[k]["clusters"], by[k]["candidates"], by[k]["collapse"], by[k]["collapse_candidates"],
              by[k]["to_le2"], by[k]["to_1"]] for k in order if by[k]["clusters"]]
    out = {"build": build, "n_clusters": len(rows), "table": table, "examples": examples,
           "totals": {key: sum(c[key] for c in by.values())
                      for key in ("clusters", "candidates", "collapse", "collapse_candidates", "to_le2", "to_1")}}
    if baseline is not None:
        out["transitions"] = k_transitions(rows, group_of, baseline)
    return out


class Command(BaseCommand):
    help = "Group supplier accounts into supplier identities (supplier_groups, sg-v1 / sg-v2 / sg-v3)."

    def add_arguments(self, parser):
        # --version is the grouping version here: it replaces Django's own --version (which prints Django's)
        parser.conflict_handler = parser._optionals.conflict_handler = "resolve"
        parser.add_argument("--version", default=si.DEFAULT_IDENTITY_VERSION, choices=sorted(si.GROUPINGS),
                            help=f"grouping rules (default {si.DEFAULT_IDENTITY_VERSION})")
        parser.add_argument("--dry-run", action="store_true", help="compute and report, write nothing")
        parser.add_argument("--top", type=int, default=20, help="largest groups listed in the report")
        parser.add_argument("--impact-build", default=None,
                            help="clusters_v2 build to measure: clusters whose accounts are fewer identities")
        parser.add_argument("--compare-version", default=None, choices=sorted(si.GROUPINGS),
                            help="also group with these rules (in memory, same accounts) and report the accounts "
                                 "joined and, with --impact-build, the k transitions from that version to --version")
        parser.add_argument("--replace-version", action="store_true",
                            help="allow replacing supplier_groups rows of another version (one version at a time: "
                                 "supplier_id is the primary key)")
        parser.add_argument("--report-out", default=None, help="write the markdown report here")
        parser.add_argument("--json-out", default=None, help="write the counts as JSON here")

    def handle(self, *args, **opts):
        version = opts["version"]
        cfg = si.GROUPINGS[version]
        compare = opts.get("compare_version")
        if not si.table_available():
            raise CommandError("la tabla supplier_groups no existe: py manage.py migrate saturation_engine 0023")
        if not opts["dry_run"] and not opts.get("replace_version"):
            other = self._other_versions(version)
            if other:
                raise CommandError(
                    f"supplier_groups tiene filas de {', '.join(other)}: escribir {version} las reemplazaría (una "
                    f"versión a la vez; los builds contados con {', '.join(other)} dejarían de encontrarla). Use "
                    "--dry-run para medir o --replace-version para reemplazarlas a propósito (D-433)")
        t0 = time.perf_counter()
        started = datetime.now()  # hora local de la máquina (la de la bitácora)
        recs, meta = si.load_supplier_records()
        catalog, t_catalog = None, None
        cat_cfg = cfg if si.needs_catalog(cfg) else (si.GROUPINGS[compare] if compare else None)
        if cat_cfg is not None and si.needs_catalog(cat_cfg):
            tc = time.perf_counter()
            catalog = si.load_catalog_evidence(cat_cfg)
            t_catalog = time.perf_counter() - tc
        mirror, t_mirror = None, None
        mir_cfg = cfg if si.needs_mirror(cfg) else (si.GROUPINGS[compare] if compare else None)
        if mir_cfg is not None and si.needs_mirror(mir_cfg):
            tm = time.perf_counter()
            mirror = si.load_mirror_evidence(mir_cfg)
            t_mirror = time.perf_counter() - tm
        g = si.group_suppliers(recs, cfg, catalog, mirror)
        base = si.group_suppliers(recs, si.GROUPINGS[compare], catalog, mirror) if compare else None
        rows = si.identity_rows(g)
        t_group = time.perf_counter() - t0
        active = _active_listings()

        written = None
        if not opts["dry_run"]:
            written = self._write(rows, version)
        report, summary = self._report(opts, version, cfg, recs, meta, g, rows, active, written, started, t_group,
                                       catalog=catalog, t_catalog=t_catalog, base=base, mirror=mirror,
                                       t_mirror=t_mirror)
        text = "\n".join(report).rstrip() + "\n"
        self.stdout.write(text)
        if opts["report_out"]:
            path = Path(opts["report_out"])
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
            self.stdout.write(f"informe -> {path}")
        if opts["json_out"]:
            path = Path(opts["json_out"])
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
            self.stdout.write(f"resumen -> {path}")
        c = g.counts
        self.stdout.write(self.style.SUCCESS(
            f"{version}: {c['suppliers']:,} cuentas -> {c['groups']:,} identidades; {c['multi_groups']:,} grupos con "
            f">= 2 cuentas ({c['accounts_in_multi']:,} cuentas, {c['redundant_accounts']:,} sobrantes)"
            + (" [dry-run: nada escrito]" if opts["dry_run"] else f"; filas {written}")))

    # ------------------------------------------------------------------ write
    @staticmethod
    def _other_versions(version: str) -> list[str]:
        """Versiones distintas de ``version`` que ya tienen filas en ``supplier_groups``."""
        with connection.cursor() as cur:
            cur.execute("SELECT DISTINCT version FROM supplier_groups WHERE version <> %s ORDER BY 1", [version])
            return [r[0] for r in cur.fetchall()]

    def _write(self, rows: list[dict], version: str) -> dict:
        now = timezone.now()
        with transaction.atomic():
            existing = {o.supplier_id: o for o in SupplierGroup.objects.all()}
            new, changed, unchanged = [], [], 0
            ids = set()
            for r in rows:
                sid = r["supplier_id"]
                ids.add(sid)
                o = existing.get(sid)
                if o is None:
                    new.append(SupplierGroup(supplier_id=sid, group_id=r["group_id"], version=version,
                                             reason=r["reason"], evidence=r["evidence"], created_at=now))
                elif (o.group_id, o.version, o.reason, o.evidence) != (r["group_id"], version, r["reason"],
                                                                       r["evidence"]):
                    o.group_id, o.version, o.reason, o.evidence, o.created_at = (
                        r["group_id"], version, r["reason"], r["evidence"], now)
                    changed.append(o)
                else:
                    unchanged += 1
            SupplierGroup.objects.bulk_create(new, batch_size=2000)
            SupplierGroup.objects.bulk_update(changed, ["group_id", "version", "reason", "evidence", "created_at"],
                                              batch_size=2000)
            # rows of accounts that are no longer in suppliers (the FK cascades a deleted supplier anyway)
            stale = [sid for sid in existing if sid not in ids]
            n_stale = SupplierGroup.objects.filter(supplier_id__in=stale).delete()[0] if stale else 0
        return {"new": len(new), "changed": len(changed), "unchanged": unchanged, "removed": n_stale}

    # ------------------------------------------------------------------ report
    def _report(self, opts, version, cfg, recs, meta, g, rows, active, written, started, t_group, catalog=None,
                t_catalog=None, base=None, mirror=None, t_mirror=None):
        out: list[str] = []
        w = out.append
        db = settings.DATABASES["default"]["NAME"]
        cmd = f"py manage.py build_supplier_groups --version {version}" + (" --dry-run" if opts["dry_run"] else "")
        if opts.get("compare_version"):
            cmd += f" --compare-version {opts['compare_version']}"
        if opts["impact_build"]:
            cmd += f" --impact-build {opts['impact_build']}"
        w(f"# Identidad de proveedor `{version}` — informe de `build_supplier_groups`")
        w("")
        w(f"- Generado: {started:%Y-%m-%d %H:%M} (hora local) · BD `{db}` · {len(recs):,} cuentas en `suppliers` al "
          f"leer · agrupación en {t_group:.1f} s"
          + (f" (evidencia de catálogo: {len(catalog):,} parejas de cuentas con una foto o un archivo en común, "
             f"{t_catalog:.1f} s)" if catalog is not None else "")
          + (f" (catálogo espejo: {len(mirror):,} parejas de cuentas con un listado casi igual, {t_mirror:.1f} s)"
             if mirror is not None else ""))
        w(f"- Comando: `{cmd}`" + (" (**dry-run**: no escribe)" if opts["dry_run"] else ""))
        w(f"- Reglas: `services/supplier_identity.GROUPINGS['{version}']` = `{json.dumps(cfg, ensure_ascii=False)}`")
        w("- Teléfonos enmascarados (4 últimos dígitos). Listados activos = `products` activos de tipo PRODUCT de la "
          "cuenta, hoy.")
        w("")

        # 1. coverage
        n = len(recs)
        pfreq = Counter(si.normalize_person(r.person_name) for r in recs)
        pfreq.pop("", None)
        cov = Counter()
        for r in recs:
            nm = si.normalize_name(r.store_name)
            pn = si.normalize_person(r.person_name)
            cov["phone"] += bool(si.normalize_phone(r.phone))
            cov["url"] += bool(si.normalize_url(r.url))
            cov["name"] += bool(nm)
            cov["name_distinctive"] += bool(nm) and si.distinctive_name(nm)
            cov["city"] += bool(r.cities)
            cov["person"] += bool(pn)
            cov["person_specific"] += bool(pn) and not si.generic_person(pn, pfreq, cfg.get("max_person_share"))
        w("## 1. Cobertura de las señales")
        w("")
        out += md_table(["señal", "cuentas con dato", "%"], [
            [lab, cov[k], f"{100 * cov[k] / max(1, n):.1f} %"] for k, lab in (
                ("phone", "teléfono válido"), ("url", "URL de tienda útil (sin excluidas)"),
                ("name", "nombre de tienda útil"), ("name_distinctive", "… distintivo (no una sola palabra genérica)"),
                ("city", "ciudad"), ("person", "persona de contacto"),
                ("person_specific", "… no genérica (no nombre de pila común ni > "
                                    f"{cfg.get('max_person_share')} cuentas)"))
        ] + [["**total de cuentas**", n, "100 %"]])

        # 2. shared keys, hubs, exclusions
        w("## 2. Claves compartidas, hubs y exclusiones")
        w("")
        krows = []
        for kind, norm, getter in (("teléfono", si.normalize_phone, lambda r: r.phone),
                                   ("URL", si.normalize_url, lambda r: r.url),
                                   ("nombre de tienda", si.normalize_name, lambda r: r.store_name)):
            c = Counter(norm(getter(r)) for r in recs)
            c.pop("", None)
            shared = {k: v for k, v in c.items() if v > 1}
            krows.append([kind, len(shared), sum(shared.values()), max(shared.values()) if shared else 0])
        out += md_table(["clave", "valores compartidos por ≥ 2 cuentas", "cuentas implicadas",
                         "máx. cuentas por valor"], krows)
        caps = {"phone": cfg.get("max_phone_share"), "url": cfg.get("max_url_share"), "name": cfg.get("max_name_share")}
        for kind, lab in (("phone", "teléfono"), ("url", "URL"), ("name", "nombre")):
            hubs = sorted(g.hubs.get(kind, {}).items(), key=lambda kv: (-kv[1], kv[0]))
            w(f"- Hubs de {lab} (> {caps[kind]} cuentas, no enlazan): "
              + ("; ".join(f"`{si.mask_key('phone' if kind == 'phone' else kind, k)}` ({v})" for k, v in hubs[:15])
                 if hubs else "ninguno"))
        raw_urls = Counter()
        for r in recs:
            u = (r.url or "").strip().lower()
            if u and u not in si.PLACEHOLDER_TEXT and not si.normalize_url(r.url):
                host = u.split("://")[-1].split("/")[0].split("?")[0].removeprefix("www.")
                raw_urls[host if host in si.URL_EXCLUDED_HOSTS else "(sin dominio / inválida)"] += 1
        w("- URLs descartadas antes de enlazar: "
          + ("; ".join(f"`{h}` {v}" for h, v in raw_urls.most_common()) if raw_urls else "ninguna")
          + " (los enlaces de registro de afiliado apuntan a la propia cuenta, no a una tienda).")
        ex = g.excluded
        w(f"- Enlaces por nombre bloqueados: {ex.get('name_links_generic_person', 0):,} con la misma persona pero de "
          f"nombre genérico y sin ciudad en común con nombre distintivo; {ex.get('name_links_generic_store_name', 0):,} "
          "con ciudad en común pero nombre de tienda de una sola palabra genérica.")
        w("- No se usan como señal: bodegas compartidas (`warehouse_product`), categoría, plan, logo.")
        w("")

        # 3. result
        members = g.members()
        multi = {gid: m for gid, m in members.items() if len(m) > 1}
        sizes = Counter(len(m) for m in multi.values())
        c = g.counts
        w("## 3. Grupos resultantes")
        w("")
        out += md_table(["cuentas", "identidades", "grupos con ≥ 2 cuentas", "cuentas en esos grupos",
                         "cuentas sobrantes", "% sobrantes", "tamaños (cuentas: grupos)"],
                        [[c["suppliers"], c["groups"], c["multi_groups"], c["accounts_in_multi"],
                          c["redundant_accounts"], f"{100 * c['redundant_accounts'] / max(1, c['suppliers']):.1f} %",
                          ", ".join(f"{k}: {v}" for k, v in sorted(sizes.items()))]], left=0)
        w("Enlaces por tipo (pares de cuentas enlazados): "
          + ", ".join(f"{k} {v:,}" for k, v in c["links_by_kind"].items()
                     if v or k in (si.LINK_PHONE, si.LINK_URL, si.LINK_NAME_PERSON, si.LINK_NAME_CITY)))
        w("")

        # 4. reasons
        reasons = Counter(r["reason"] for r in rows)
        w("## 4. Distribución por `reason` (una fila por cuenta)")
        w("")
        out += md_table(["reason", "qué significa", "cuentas", "% de las cuentas agrupadas"],
                        [[f"`{k}`", REASON_LABEL[k], reasons.get(k, 0),
                          "—" if k == si.REASON_SELF else f"{100 * reasons.get(k, 0) / max(1, c['accounts_in_multi']):.1f} %"]
                         for k in REASON_ORDER if reasons.get(k) or k not in SG_V2_REASONS], left=2)
        w("`reason` de una cuenta = su enlace más fuerte con otra del grupo (teléfono > URL > nombre + persona > "
          "nombre + ciudad). Grupos con ≥ 2 cuentas según el enlace más débil que contienen: "
          + self._groups_by_weakest(g) + ".")
        w("")

        # 5. top groups
        w(f"## 5. Los {opts['top']} grupos mayores (por cuentas y listados activos)")
        w("")
        row_of = {r["supplier_id"]: r for r in rows}
        top = sorted(multi.items(), key=lambda kv: (-len(kv[1]), -sum(active.get(s, 0) for s in kv[1]), kv[0]))
        trows = []
        for gid, m in top[:opts["top"]]:
            trows.append([
                str(gid), len(m),
                " · ".join(f"{s} «{meta[s]['store'][:26]}»" for s in m),
                "+".join(sorted({row_of[s]["reason"] for s in m}, key=REASON_ORDER.index)),
                " · ".join(sorted({si.mask_phone(meta[s]["phone"]) for s in m if meta[s]["phone"]}))[:44],
                " · ".join(sorted({meta[s]["cities"][:24] for s in m if meta[s]["cities"]}))[:44],
                sum(active.get(s, 0) for s in m),
            ])
        out += md_table(["group_id", "cuentas", "cuentas «tienda»", "reasons", "teléfonos", "ciudades",
                         "listados activos"], trows, left=1)

        # 5b. catalog evidence (sg-v2)
        cat_summary = None
        if catalog is not None:
            cat_summary = self._report_catalog(w, out, cfg, catalog, g, meta)
        mirror_summary = None
        if mirror is not None:
            mir_cfg = cfg if si.needs_mirror(cfg) else si.GROUPINGS[opts["compare_version"]]
            mirror_summary = self._report_mirror(w, out, mir_cfg, mirror, catalog or {}, recs, g, meta,
                                                 base_group_of=base.group_of if base is not None else None)

        # 6. what changed
        if written is not None:
            w("## 6. Escritura en `supplier_groups`")
            w("")
            out += md_table(["filas nuevas", "cambiadas", "sin cambios", "borradas"],
                            [[written["new"], written["changed"], written["unchanged"], written["removed"]]], left=0)
        cmp_summary = None
        if base is not None:
            cmp_summary = self._report_compare(w, out, opts["compare_version"], version, base, g, meta, active)
        impact = None
        if opts["impact_build"]:
            impact = impact_on_build(opts["impact_build"], g.group_of,
                                     baseline=base.group_of if base is not None else None)
            w(f"## 7. Efecto sobre el build `{opts['impact_build']}` (listados activos de hoy)")
            w("")
            out += md_table(["n_suppliers guardado", "clústeres", "candidatos", "con cuentas de una misma identidad",
                             "… candidatos", "pasan de > 2 cuentas a ≤ 2 identidades", "quedan en 1 identidad"],
                            impact["table"])
            w("`n_suppliers` guardado = cuentas del build (anterior a la identidad); las cuentas se recuentan con los "
              "listados activos de hoy. En la fila 2, «con cuentas de una misma identidad» = clústeres de 2 "
              "proveedores que son **uno**.")
            w("")
            if impact["examples"]:
                out += md_table(["cluster_id", "cuentas (una identidad)"],
                                [[str(cid), " · ".join(f"{s} «{meta.get(s, {}).get('store', '')[:24]}»" for s in accts)]
                                 for cid, accts in impact["examples"]])
            if "transitions" in impact:
                self._report_transitions(w, out, opts["impact_build"], opts["compare_version"], version,
                                         impact["transitions"], meta)
        summary = {"version": version, "config": cfg, "generated": datetime.now().isoformat(timespec="seconds"),
                   "counts": c, "reasons": dict(reasons), "hubs": {k: len(v) for k, v in g.hubs.items()},
                   "excluded": g.excluded, "written": written, "coverage": dict(cov), "catalog": cat_summary,
                   "mirror": mirror_summary, "compare": cmp_summary,
                   "impact": None if impact is None else {k: impact[k] for k in ("build", "n_clusters", "totals",
                                                                                   "table", "transitions")
                                                          if k in impact}}
        if summary["impact"] and "transitions" in summary["impact"]:
            summary["impact"]["transitions"] = {k: v for k, v in summary["impact"]["transitions"].items()
                                                if k != "examples"}
        return out, summary

    @staticmethod
    def _report_mirror(w, out, cfg, mirror, catalog, recs, g, meta, base_group_of=None) -> dict:
        """Sección 5c: el catálogo espejo, sus apoyos y qué enlaza (sg-v3). Lista también las parejas con mucho espejo
        y sin apoyo (no enlazan) para revisarlas a mano."""
        by_id = {int(r.supplier_id): r for r in recs}
        pfreq = Counter(si.normalize_person(r.person_name) for r in recs)
        pfreq.pop("", None)
        max_person = cfg.get("max_person_share")
        tfreq: Counter = Counter()
        for r in recs:
            tfreq.update(si.name_tokens(r, pfreq, max_person))
        k_min, f_min = int(cfg.get("mirror_min_listings") or 3), float(cfg.get("mirror_min_frac") or 0.3)
        cnt = Counter()
        pairs = []
        for (a, b), ev in sorted(mirror.items()):
            if a not in by_id or b not in by_id:
                continue
            cnt["pairs"] += 1
            cnt["n_ge_1"] += ev.n_mirror >= 1
            cnt["n_ge_k"] += ev.n_mirror >= k_min
            cnt["n_ge_k_frac"] += ev.n_mirror >= k_min and ev.frac >= f_min
            if ev.n_mirror < k_min:
                continue
            co = catalog.get((a, b))
            support, name, person = si.pair_mirror_support(by_id[a], by_id[b], ev, co, cfg, tfreq, pfreq)
            decision = si.mirror_decision(ev, support, cfg)
            cnt[f"decision_{decision}"] += 1
            if decision == "weak":
                continue
            same_before = base_group_of is not None and base_group_of.get(a, a) == base_group_of.get(b, b)
            pairs.append({"a": a, "b": b, "decision": decision, "support": support, "name": name or person,
                          "co_upload": co.n_co_upload if co else 0, "same_before": same_before, **ev.as_dict()})
        links = [p for p in pairs if p["decision"] == "link"]
        for p in links:
            for s in p["support"]:
                cnt[f"support_{s}"] += 1
            cnt["links_new"] += not p["same_before"]
        w("## 5c. Catálogo espejo (sg-v3)")
        w("")
        out += md_table(["parejas con un listado espejo", f"… con ≥ {k_min}", f"… y ≥ {100 * f_min:.0f} % del catálogo "
                         "menor", "enlaces `catalog_mirror`", "… nuevos (otra identidad antes)", "apoyo stock",
                         "apoyo co-subida", "apoyo nombre", "apoyo persona", "espejo alto sin apoyo (no enlaza)"],
                        [[cnt["n_ge_1"], cnt["n_ge_k"], cnt["n_ge_k_frac"], len(links), cnt["links_new"],
                          cnt["support_stock"], cnt["support_co_upload"], cnt["support_name"],
                          cnt["support_person"], cnt["decision_no_support"]]], left=0)
        w(f"Listado espejo = título con Jaccard de palabras ≥ {cfg.get('mirror_min_title_jaccard')} y precio a ≤ "
          f"{100 * float(cfg.get('mirror_max_price_diff')):.0f} %, sin los comunes (espejo en > "
          f"{cfg.get('mirror_max_listing_share')} cuentas). Enlaza con ≥ {k_min} espejos y ≥ {100 * f_min:.0f} % del "
          f"catálogo menor y un apoyo: ≥ {cfg.get('mirror_stock_twins')} con el mismo stock informativo (≥ "
          f"{cfg.get('mirror_stock_min')} y no múltiplo de {cfg.get('mirror_stock_round')}), ≥ "
          f"{cfg.get('mirror_co_upload')} co-subida, un nombre distintivo en común o la misma persona de contacto; "
          f"con nombre distintivo basta ≥ {100 * float(cfg.get('mirror_min_frac_name')):.0f} %. «antes» = misma "
          "identidad con la versión comparada.")
        w("")

        def lab(s):
            return f"{s} «{meta.get(s, {}).get('store', '')[:20]}» [{meta.get(s, {}).get('person', '')[:12]}]"

        def trow(p):
            return [lab(p["a"]), lab(p["b"]), p["n_mirror"], f"{100 * p['frac']:.0f} %", p["n_stock_twin"],
                    f"{p['n_stock_equal']}/{p['n_stock_known']}", p["n_same_photo"], p["co_upload"], p["name"],
                    "sí" if p["same_before"] else "no"]

        header = ["cuenta A", "cuenta B", "espejos", "% catálogo menor", "stock gemelo", "stock igual / conocido",
                  "foto igual", "co-subidas", "nombre o persona común", "antes"]
        order = lambda p: (p["same_before"], -p["frac"], -p["n_mirror"], p["a"], p["b"])  # noqa: E731
        if links:
            w(f"Enlaces `catalog_mirror` ({len(links)}; primero los nuevos):")
            w("")
            out += md_table(header, [trow(p) for p in sorted(links, key=order)[:120]], left=2)
        nosup = [p for p in pairs if p["decision"] == "no_support"]
        if nosup:
            w(f"Espejo alto sin apoyo (no enlazan; {len(nosup)}):")
            w("")
            out += md_table(header, [trow(p) for p in sorted(nosup, key=order)[:60]], left=2)
        return {"counts": dict(cnt), "pairs": pairs}

    @staticmethod
    def _report_catalog(w, out, cfg, catalog, g, meta) -> dict:
        """Sección 5b: la evidencia de catálogo y los enlaces que dio (sg-v2)."""
        k_co = int(cfg.get("link_co_upload") or 0)
        n_co = Counter()
        for ev in catalog.values():
            n_co["pairs"] += 1
            n_co["photo"] += ev.n_shared_photo >= 1
            n_co["listing"] += ev.n_same_listing >= 1
            n_co["co_1"] += ev.n_co_upload >= 1
            n_co["co_2"] += ev.n_co_upload >= 2
            n_co["co_k"] += bool(k_co) and ev.n_co_upload >= k_co
        cat_links = [x for x in g.links if x[2] in (si.LINK_CO_UPLOAD, si.LINK_NAME_CATALOG)]
        new_pairs = [x for x in cat_links]
        w("## 5b. Evidencia de catálogo (sg-v2)")
        w("")
        out += md_table(["parejas de cuentas con foto o archivo en común", "… con ≥ 1 foto exacta en común",
                         "… con ≥ 1 listado idéntico (foto + precio + título)", "… con ≥ 1 co-subida",
                         "… con ≥ 2", f"… con ≥ {k_co} (enlace `co_upload`)"],
                        [[n_co["pairs"], n_co["photo"], n_co["listing"], n_co["co_1"], n_co["co_2"], n_co["co_k"]]],
                        left=0)
        w(f"Co-subida = mismo pHash exacto (de un pHash de ≤ {cfg.get('max_photo_share')} cuentas) o mismo archivo "
          f"original de nombre no genérico, con las primeras subidas de las galerías a ≤ "
          f"{cfg.get('co_upload_window_s')} s; cada cifra cuenta productos del lado con menos. Enlaces por catálogo: "
          f"`co_upload` {sum(1 for x in cat_links if x[2] == si.LINK_CO_UPLOAD):,}, `name_catalog` "
          f"{sum(1 for x in cat_links if x[2] == si.LINK_NAME_CATALOG):,}.")
        w("")
        trows = []
        for a, b, kind, key in sorted(new_pairs, key=lambda x: (x[2], -(catalog.get((x[0], x[1])) or si.CatalogPair())
                                                               .n_co_upload, x[0], x[1]))[:80]:
            ev = catalog.get((a, b)) or si.CatalogPair()
            trows.append([f"{a} «{meta.get(a, {}).get('store', '')[:22]}»", f"{b} «{meta.get(b, {}).get('store', '')[:22]}»",
                          f"`{kind}`", key if kind == si.LINK_NAME_CATALOG else "", ev.n_shared_photo,
                          ev.n_same_listing, ev.n_co_upload,
                          "—" if ev.median_co_dts is None else f"{ev.median_co_dts:,.0f}"])
        if trows:
            out += md_table(["cuenta A", "cuenta B", "enlace", "nombre común", "fotos en común", "listados idénticos",
                             "co-subidas", "mediana Δt co-subida (s)"], trows, left=4)
        return dict(n_co)

    @staticmethod
    def _report_compare(w, out, base_version, version, base, g, meta, active) -> dict:
        """Sección 6b: qué une ``version`` que ``base_version`` no une (mismas cuentas, en memoria)."""
        same_new = defaultdict(set)
        for s, gid in g.group_of.items():
            same_new[gid].add(s)
        extra_pairs = lost_pairs = 0
        for m in same_new.values():
            ms = sorted(m)
            for i, a in enumerate(ms):
                for b in ms[i + 1:]:
                    extra_pairs += base.group_of.get(a, a) != base.group_of.get(b, b)
        same_base = defaultdict(set)
        for s, gid in base.group_of.items():
            same_base[gid].add(s)
        for m in same_base.values():
            ms = sorted(m)
            for i, a in enumerate(ms):
                for b in ms[i + 1:]:
                    lost_pairs += g.group_of.get(a, a) != g.group_of.get(b, b)
        changed = sorted(s for s in g.group_of
                         if {x for x in same_new[g.group_of[s]]} != {x for x in same_base[base.group_of.get(s, s)]})
        grown = sorted({g.group_of[s] for s in changed})
        cb, cn = base.counts, g.counts
        w(f"## 6b. Frente a `{base_version}` (mismas cuentas, en memoria)")
        w("")
        out += md_table(["versión", "identidades", "grupos con ≥ 2 cuentas", "cuentas en esos grupos",
                         "cuentas sobrantes"],
                        [[f"`{base_version}`", cb["groups"], cb["multi_groups"], cb["accounts_in_multi"],
                          cb["redundant_accounts"]],
                         [f"`{version}`", cn["groups"], cn["multi_groups"], cn["accounts_in_multi"],
                          cn["redundant_accounts"]]])
        w(f"`{version}` une {cb['groups'] - cn['groups']:,} identidades de `{base_version}` en otras: "
          f"{len(changed):,} cuentas cambian de grupo, {extra_pairs:,} parejas de cuentas pasan a ser el mismo "
          f"proveedor y {lost_pairs:,} dejan de serlo. Grupos que crecen o aparecen: {len(grown):,}.")
        w("")
        row_reason = {}
        for a, b, kind, _k in g.links:
            for s in (a, b):
                if si.LINK_PRIORITY.get(kind, 9) < si.LINK_PRIORITY.get(row_reason.get(s), 99):
                    row_reason[s] = kind
        trows = []
        for gid in sorted(grown, key=lambda x: (-len(same_new[x]), x))[:60]:
            m = sorted(same_new[gid])
            trows.append([str(gid), len(m), " · ".join(f"{s} «{meta.get(s, {}).get('store', '')[:20]}»" for s in m),
                          "+".join(sorted({row_reason.get(s, si.REASON_SELF) for s in m},
                                          key=lambda k: si.LINK_PRIORITY.get(k, 99))),
                          sum(active.get(s, 0) for s in m)])
        if trows:
            out += md_table(["group_id", "cuentas", "cuentas «tienda»", "reasons", "listados activos"], trows)
        return {"base_version": base_version, "base_counts": cb, "accounts_changed": len(changed),
                "extra_pairs": extra_pairs, "lost_pairs": lost_pairs, "groups_grown": len(grown)}

    @staticmethod
    def _report_transitions(w, out, build, base_version, version, tr, meta) -> None:
        """Sección 9: k (identidades por clúster) con ``base_version`` → con ``version`` en ``build``."""
        w(f"## 9. `{build}`: k con `{base_version}` → k con `{version}` (listados vendibles activos de hoy)")
        w("")
        header = ["k antes \\ k después", *K_BUCKETS, "clústeres", "candidatos", "entregables", "bajan de k",
                  "… candidatos", "… entregables", "llegan a k = 1", "… no candidatos hoy", "de > 2 a ≤ 2"]
        trows = []
        for b in K_BUCKETS:
            if b not in tr["rows"]:
                continue
            r = tr["rows"][b]
            trows.append([b, *[tr["matrix"].get(b, {}).get(n, 0) for n in K_BUCKETS], r.get("clusters", 0),
                          r.get("candidates", 0), r.get("deliverables", 0), r.get("lower", 0),
                          r.get("lower_candidates", 0), r.get("lower_deliverables", 0), r.get("to_1", 0),
                          r.get("to_1_not_candidate", 0), r.get("to_le2", 0)])
        t = tr["totals"]
        trows.append(["**total**", *["" for _ in K_BUCKETS], t.get("clusters", 0), t.get("candidates", 0),
                      t.get("deliverables", 0), t.get("lower", 0), t.get("lower_candidates", 0),
                      t.get("lower_deliverables", 0), t.get("to_1", 0), t.get("to_1_not_candidate", 0),
                      t.get("to_le2", 0)])
        out += md_table(header, trows)
        w("k = identidades distintas entre las cuentas con listados vendibles activos hoy del clúster (las dos "
          "agrupaciones sobre las mismas cuentas y los mismos listados). «candidatos» y «entregables» = "
          "`winners_v2.is_candidate` / `is_deliverable` guardados del build; no se vuelve a puntuar: si un clúster "
          "que llega a k = 1 pasaría la FDR **no se mide** aquí.")
        w("")
        dex = tr.get("deliverable_examples") or []
        if dex:
            w(f"Entregables que bajan de k ({len(dex)}; los 40 primeros por cluster_id):")
            w("")
            out += md_table(["cluster_id", "k antes", "k después", "cuentas"],
                            [[str(cid), kb, kn, " · ".join(f"{s} «{meta.get(s, {}).get('store', '')[:18]}»"
                                                           for s in accts)]
                             for cid, kb, kn, accts in sorted(dex)[:40]])
        if tr["examples"]:
            out += md_table(["cluster_id", "k antes", "k después", "candidato hoy", "cuentas"],
                            [[str(cid), kb, kn, cand, " · ".join(f"{s} «{meta.get(s, {}).get('store', '')[:18]}»"
                                                                 for s in accts)]
                             for cid, kb, kn, cand, accts in tr["examples"]])

    @staticmethod
    def _groups_by_weakest(g: si.Grouping) -> str:
        weakest: dict[int, int] = {}
        for a, _b, kind, _key in g.links:
            gid = g.group_of[a]
            weakest[gid] = max(weakest.get(gid, -1), si.LINK_PRIORITY.get(kind, 9))
        names = {v: k for k, v in si.LINK_PRIORITY.items()}
        cnt = Counter(names[p] for p in weakest.values())
        return ", ".join(f"{k} {cnt.get(k, 0):,}" for k in REASON_ORDER[:-1] if cnt.get(k) or k not in SG_V2_REASONS)
