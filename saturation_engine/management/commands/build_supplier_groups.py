"""Materializa la identidad de proveedor en ``supplier_groups`` (H-212, D-214 → D-220).

    py manage.py build_supplier_groups --version sg-v1 --dry-run            # informe, no escribe
    py manage.py build_supplier_groups --version sg-v1                      # escribe / actualiza supplier_groups
    py manage.py build_supplier_groups --version sg-v1 --impact-build cv2.3 --report-out docs/evidencia/x.md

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

REASON_ORDER = [si.LINK_PHONE, si.LINK_URL, si.LINK_NAME_PERSON, si.LINK_NAME_CITY, si.REASON_SELF]
REASON_LABEL = {
    si.LINK_PHONE: "mismo teléfono",
    si.LINK_URL: "misma URL de tienda",
    si.LINK_NAME_PERSON: "mismo nombre de tienda + persona",
    si.LINK_NAME_CITY: "mismo nombre de tienda + ciudad",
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


def impact_on_build(build: str, group_of: dict[int, int]) -> dict:
    """Clústeres PRODUCT de ``build`` cuyas cuentas activas son menos identidades (listados activos de hoy)."""
    with connection.cursor() as cur:
        cur.execute(
            """SELECT c.cluster_id, c.n_suppliers, COALESCE(w.is_candidate, false),
                      array_agg(DISTINCT p.supplier_id) FILTER (
                          WHERE p.is_active AND p.listing_kind = ANY(%s) AND p.supplier_id IS NOT NULL)
               FROM clusters_v2 c
               JOIN cluster_membership_v2 m ON m.cluster_id = c.cluster_id AND m.level = 'PRODUCT'
               JOIN products p ON p.product_id = m.product_id
               LEFT JOIN winners_v2 w ON w.cluster_id = c.cluster_id
               WHERE c.build_version = %s AND c.level = 'PRODUCT'
               GROUP BY c.cluster_id, c.n_suppliers, w.is_candidate""",
            [list(ELIGIBLE_LISTING_KINDS), build])
        rows = cur.fetchall()
    by = defaultdict(Counter)
    examples = []
    for cid, ns, cand, sups in rows:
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
    return {"build": build, "n_clusters": len(rows), "table": table, "examples": examples,
            "totals": {key: sum(c[key] for c in by.values())
                       for key in ("clusters", "candidates", "collapse", "collapse_candidates", "to_le2", "to_1")}}


class Command(BaseCommand):
    help = "Group supplier accounts into supplier identities (supplier_groups, sg-v1)."

    def add_arguments(self, parser):
        # --version is the grouping version here: it replaces Django's own --version (which prints Django's)
        parser.conflict_handler = parser._optionals.conflict_handler = "resolve"
        parser.add_argument("--version", default=si.DEFAULT_IDENTITY_VERSION, choices=sorted(si.GROUPINGS),
                            help=f"grouping rules (default {si.DEFAULT_IDENTITY_VERSION})")
        parser.add_argument("--dry-run", action="store_true", help="compute and report, write nothing")
        parser.add_argument("--top", type=int, default=20, help="largest groups listed in the report")
        parser.add_argument("--impact-build", default=None,
                            help="clusters_v2 build to measure: clusters whose accounts are fewer identities")
        parser.add_argument("--report-out", default=None, help="write the markdown report here")
        parser.add_argument("--json-out", default=None, help="write the counts as JSON here")

    def handle(self, *args, **opts):
        version = opts["version"]
        cfg = si.GROUPINGS[version]
        if not si.table_available():
            raise CommandError("la tabla supplier_groups no existe: py manage.py migrate saturation_engine 0023")
        t0 = time.perf_counter()
        started = datetime.now()  # hora local de la máquina (la de la bitácora)
        recs, meta = si.load_supplier_records()
        g = si.group_suppliers(recs, cfg)
        rows = si.identity_rows(g)
        t_group = time.perf_counter() - t0
        active = _active_listings()

        written = None
        if not opts["dry_run"]:
            written = self._write(rows, version)
        report, summary = self._report(opts, version, cfg, recs, meta, g, rows, active, written, started, t_group)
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
    def _report(self, opts, version, cfg, recs, meta, g, rows, active, written, started, t_group):
        out: list[str] = []
        w = out.append
        db = settings.DATABASES["default"]["NAME"]
        cmd = f"py manage.py build_supplier_groups --version {version}" + (" --dry-run" if opts["dry_run"] else "")
        if opts["impact_build"]:
            cmd += f" --impact-build {opts['impact_build']}"
        w(f"# Identidad de proveedor `{version}` — informe de `build_supplier_groups`")
        w("")
        w(f"- Generado: {started:%Y-%m-%d %H:%M} (hora local) · BD `{db}` · {len(recs):,} cuentas en `suppliers` al "
          f"leer · agrupación en {t_group:.1f} s")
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
          + ", ".join(f"{k} {v:,}" for k, v in c["links_by_kind"].items() if v or k != si.LINK_NAME))
        w("")

        # 4. reasons
        reasons = Counter(r["reason"] for r in rows)
        w("## 4. Distribución por `reason` (una fila por cuenta)")
        w("")
        out += md_table(["reason", "qué significa", "cuentas", "% de las cuentas agrupadas"],
                        [[f"`{k}`", REASON_LABEL[k], reasons.get(k, 0),
                          "—" if k == si.REASON_SELF else f"{100 * reasons.get(k, 0) / max(1, c['accounts_in_multi']):.1f} %"]
                         for k in REASON_ORDER], left=2)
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

        # 6. what changed
        if written is not None:
            w("## 6. Escritura en `supplier_groups`")
            w("")
            out += md_table(["filas nuevas", "cambiadas", "sin cambios", "borradas"],
                            [[written["new"], written["changed"], written["unchanged"], written["removed"]]], left=0)
        impact = None
        if opts["impact_build"]:
            impact = impact_on_build(opts["impact_build"], g.group_of)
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
        summary = {"version": version, "config": cfg, "generated": datetime.now().isoformat(timespec="seconds"),
                   "counts": c, "reasons": dict(reasons), "hubs": {k: len(v) for k, v in g.hubs.items()},
                   "excluded": g.excluded, "written": written, "coverage": dict(cov),
                   "impact": None if impact is None else {k: impact[k] for k in ("build", "n_clusters", "totals",
                                                                                   "table")}}
        return out, summary

    @staticmethod
    def _groups_by_weakest(g: si.Grouping) -> str:
        weakest: dict[int, int] = {}
        for a, _b, kind, _key in g.links:
            gid = g.group_of[a]
            weakest[gid] = max(weakest.get(gid, -1), si.LINK_PRIORITY.get(kind, 9))
        names = {v: k for k, v in si.LINK_PRIORITY.items()}
        cnt = Counter(names[p] for p in weakest.values())
        return ", ".join(f"{k} {cnt.get(k, 0):,}" for k in REASON_ORDER[:-1])
