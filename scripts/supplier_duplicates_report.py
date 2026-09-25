"""Cuentas duplicadas de proveedor (H-212): cuántas cuentas comparten teléfono, URL o nombre, y cuántos
candidatos a ganador con 2 proveedores tienen en realidad uno solo (agente-calibracion, D-214).

    py scripts/supplier_duplicates_report.py --build cv2.3 --out docs/evidencia/calibracion/proveedores-duplicados.md

Solo lee ``mse_dev`` (``suppliers``, ``products.raw_data->'user'``, ``clusters_v2``, ``cluster_membership_v2``,
``winners_v2``, ``pair_labels``). Criterios en ``services/supplier_identity.GROUPING_V1`` (propuesta):

* **estricto** (``sg-v1``): mismo teléfono normalizado, misma URL de tienda, o mismo nombre de tienda normalizado
  **y** además ciudad o nombre de persona en común; claves compartidas por más de 4 cuentas = «hubs» (no
  enlazan; se listan);
* **amplio**: el estricto + mismo nombre normalizado sin más apoyo.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from saturation_engine.console import utf8_stdio  # noqa: E402

utf8_stdio()
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

from django.conf import settings  # noqa: E402
from django.db import connection  # noqa: E402

from saturation_engine.services import label_calibration as lcal  # noqa: E402
from saturation_engine.services import supplier_identity as si  # noqa: E402

OUT: list[str] = []


def w(line: str = "") -> None:
    OUT.append(line)


def lines(ls: list[str]) -> None:
    OUT.extend(ls)
    OUT.append("")


def q(sql: str, params=None):
    with connection.cursor() as cur:
        cur.execute(sql, params or [])
        return cur.fetchall()


def load_records() -> tuple[list[si.SupplierRecord], dict]:
    rows = q("""SELECT s.supplier_id, s.store_name, s.name, s.store_phone, s.store_url, s.cities, s.products_count,
                       s.user_verified, s.is_verified,
                       (SELECT count(*) FROM products p WHERE p.supplier_id = s.supplier_id AND p.is_active
                          AND p.listing_kind = 'PRODUCT')
                FROM suppliers s ORDER BY s.supplier_id""")
    # raw_data->'user' of the latest product: fills store_name / name when the suppliers row lacks them
    raw = {int(r[0]): (r[1], r[2]) for r in q(
        """SELECT DISTINCT ON (supplier_id) supplier_id, raw_data->'user'->>'store_name', raw_data->'user'->>'name'
           FROM products WHERE supplier_id IS NOT NULL ORDER BY supplier_id, updated_at DESC""")}
    recs, meta = [], {}
    for sid, sname, pname, phone, url, cities, pcount, uver, iver, n_active in rows:
        rsn, rpn = raw.get(int(sid), (None, None))
        if isinstance(cities, str):
            try:
                cities = json.loads(cities)
            except ValueError:
                cities = [cities]
        cities = tuple(c for c in (cities if isinstance(cities, list) else []) if isinstance(c, str))
        recs.append(si.SupplierRecord(int(sid), sname or rsn, pname or rpn, phone, url, cities))
        meta[int(sid)] = {"store": sname or rsn or "", "person": pname or rpn or "", "phone": phone or "",
                          "url": url or "", "cities": ", ".join(cities), "products_count": pcount,
                          "active": int(n_active), "user_verified": uver, "is_verified": iver}
    return recs, meta


def mask_phone(phone: str) -> str:
    """Solo los 4 últimos dígitos: los teléfonos de las cuentas no se versionan (datos de contacto, H-213)."""
    d = si.normalize_phone(phone) or "".join(ch for ch in (phone or "") if ch.isdigit())
    return f"···{d[-4:]}" if d else ""


def group_table(g: si.Grouping, meta: dict, top: int) -> list[list]:
    mem = sorted(((gid, m) for gid, m in g.members().items() if len(m) > 1),
                 key=lambda x: (-len(x[1]), -sum(meta[s]["active"] for s in x[1]), x[0]))
    kinds = defaultdict(set)
    for a, b, kind, _key in g.links:
        kinds[g.group_of[a]].add(kind)
    rows = []
    for gid, m in mem[:top]:
        rows.append([gid, len(m), " · ".join(f"{s} «{meta[s]['store'][:28]}»" for s in m),
                     " · ".join(sorted({mask_phone(meta[s]['phone']) for s in m if meta[s]['phone']}))[:40],
                     " · ".join(sorted({meta[s]['cities'] for s in m if meta[s]['cities']}))[:40],
                     "+".join(sorted(kinds[gid])), sum(meta[s]["active"] for s in m)])
    return rows


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--build", default="cv2.3")
    ap.add_argument("--top", type=int, default=25)
    ap.add_argument("--out", default=None)
    ap.add_argument("--groups-csv", default=None, help="write supplier_id,group_strict,group_broad here")
    args = ap.parse_args()

    recs, meta = load_records()
    hard = si.group_suppliers(recs, dict(si.GROUPING_V1, link_name=False))
    strict = si.group_suppliers(recs, si.GROUPING_V1)
    broad = si.group_suppliers(recs, dict(si.GROUPING_V1, link_name="any"))
    tiers = (("teléfono/URL", hard), ("estricto (sg-v1)", strict), ("amplio", broad))
    n = len(recs)
    has = Counter()
    for r in recs:
        has["phone"] += bool(si.normalize_phone(r.phone))
        has["url"] += bool(si.normalize_url(r.url))
        has["name"] += bool(si.normalize_name(r.store_name))
        has["city"] += bool(r.cities)
        has["person"] += bool((r.person_name or "").strip())

    db = settings.DATABASES["default"]["NAME"]
    w("# Cuentas duplicadas de proveedor (H-212)")
    w()
    w(f"- Generado: {datetime.now():%Y-%m-%d %H:%M} · BD `{db}` · build `{args.build}`")
    w(f"- Comando: `py scripts/supplier_duplicates_report.py --build {args.build}"
      + (f" --out {Path(args.out).as_posix()}" if args.out else "") + "`")
    w("- Normalización y criterios: `saturation_engine/services/supplier_identity.py` (`GROUPING_V1`, propuesta D-214). "
      "Nombre: minúsculas, sin tildes ni puntuación, sin palabras de razón social («distribuidora», «sas», «store», "
      "«importadora», «tienda»…). Teléfono: dígitos sin 57, 7–10 dígitos, sin repeticiones ni secuencias. URL: host "
      "(+ ruta en redes sociales).")
    w("- Los teléfonos se muestran solo con sus 4 últimos dígitos.")
    w("- Tres niveles: **teléfono/URL** (solo identificadores duros); **estricto** (`sg-v1`, la propuesta) = teléfono, "
      "URL, o mismo nombre + (ciudad o nombre de persona en común); **amplio** = estricto + mismo nombre sin más apoyo. "
      "Una clave compartida por más de 4 cuentas es un «hub» y no enlaza.")
    w()
    w("## 1. Cobertura de `suppliers`")
    w()
    lines(lcal.md_table(["campo", "cuentas con dato", "%"],
                        [[k, v, f"{100 * v / n:.1f} %"] for k, v in (("teléfono válido", has["phone"]),
                                                                     ("URL de tienda útil", has["url"]),
                                                                     ("nombre de tienda útil", has["name"]),
                                                                     ("ciudad", has["city"]),
                                                                     ("nombre de persona", has["person"]))]
                        + [["**total de cuentas**", n, "100 %"]]))

    w("## 2. Claves compartidas")
    w()
    rows = []
    for kind, norm, getter in (("teléfono", si.normalize_phone, lambda r: r.phone),
                               ("URL", si.normalize_url, lambda r: r.url),
                               ("nombre", si.normalize_name, lambda r: r.store_name)):
        c = Counter(norm(getter(r)) for r in recs)
        c.pop("", None)
        shared = {k: v for k, v in c.items() if v > 1}
        rows.append([kind, len(shared), sum(shared.values()), sum(1 for v in shared.values() if v > 4),
                     max(shared.values()) if shared else 0])
    lines(lcal.md_table(["clave", "valores compartidos por ≥ 2 cuentas", "cuentas implicadas",
                         "hubs (> 4 cuentas)", "máx. cuentas por valor"], rows))
    for kind in ("phone", "url", "name"):
        hubs = sorted(strict.hubs.get(kind, {}).items(), key=lambda kv: -kv[1])
        if hubs:
            w(f"Hubs de {dict(phone='teléfono', url='URL', name='nombre')[kind]} (no enlazan): "
              + "; ".join(f"`{mask_phone(k) if kind == 'phone' else k}` ({v})" for k, v in hubs[:15]))
            w()

    w("## 3. Grupos resultantes")
    w()
    rows = []
    for name, g in tiers:
        c = g.counts
        sizes = Counter(len(m) for m in g.members().values() if len(m) > 1)
        rows.append([name, c["suppliers"], c["groups"], c["multi_groups"], c["accounts_in_multi"],
                     c["redundant_accounts"], f"{100 * c['redundant_accounts'] / c['suppliers']:.1f} %",
                     ", ".join(f"{k}: {v}" for k, v in sorted(sizes.items())),
                     ", ".join(f"{k} {v}" for k, v in c["links_by_kind"].items())])
    lines(lcal.md_table(["criterio", "cuentas", "identidades", "grupos con ≥ 2 cuentas", "cuentas en esos grupos",
                         "cuentas sobrantes", "% sobrantes", "tamaños (cuentas: grupos)", "enlaces por tipo"], rows))
    w(f"### 3.1 Mayores grupos (estricto; top {args.top} por cuentas y listados activos)")
    w()
    lines(lcal.md_table(["supplier_group_id", "cuentas", "cuentas «tienda»", "teléfonos", "ciudades", "enlace",
                         "listados activos"], group_table(strict, meta, args.top)))
    extra = sorted(((gid, m) for gid, m in broad.members().items()
                    if len(m) > 1 and len({strict.group_of[s] for s in m}) > 1), key=lambda x: -len(x[1]))
    w(f"### 3.2 Lo que solo junta el criterio amplio (mismo nombre sin ciudad ni persona en común): {len(extra)} grupos")
    w()
    lines(lcal.md_table(["grupo amplio", "cuentas", "cuentas «tienda» [ciudad]"],
                        [[gid, len(m), " · ".join(f"{s} «{meta[s]['store'][:24]}» [{meta[s]['cities'][:20]}]" for s in m)]
                         for gid, m in extra[:15]]))

    # ------------------------------------------------------------------ clusters of the build
    w(f"## 4. Clústeres de `{args.build}` con varias cuentas del mismo grupo")
    w()
    rows = q("""SELECT c.cluster_id, c.n_suppliers, COALESCE(w.is_candidate, false), w.rank,
                       array_agg(DISTINCT p.supplier_id) FILTER (WHERE p.is_active AND p.listing_kind = 'PRODUCT')
                FROM clusters_v2 c
                JOIN cluster_membership_v2 m ON m.cluster_id = c.cluster_id AND m.level = 'PRODUCT'
                JOIN products p ON p.product_id = m.product_id
                LEFT JOIN winners_v2 w ON w.cluster_id = c.cluster_id
                WHERE c.build_version = %s AND c.level = 'PRODUCT' AND c.n_suppliers >= 2
                GROUP BY c.cluster_id, c.n_suppliers, w.is_candidate, w.rank""", [args.build])
    stats = {name: Counter() for name in ("teléfono/URL", "estricto", "amplio")}
    examples = []
    for cid, ns, cand, rank, sups in rows:
        sups = [int(s) for s in (sups or []) if s is not None]
        for name, g in (("teléfono/URL", hard), ("estricto", strict), ("amplio", broad)):
            k = len({g.group_of.get(s, s) for s in sups})
            key = ("cand" if cand else "all")
            stats[name][(ns, "n")] += 1
            if cand:
                stats[name][(ns, "cand")] += 1
            if k < len(sups):
                stats[name][(ns, "collapse")] += 1
                if cand:
                    stats[name][(ns, "cand_collapse")] += 1
                if k <= 2 < ns:
                    stats[name][(ns, "becomes_le2")] += 1
                if k == 1:
                    stats[name][(ns, "becomes_1")] += 1
                if name == "estricto" and cand and ns == 2 and len(examples) < 20:
                    examples.append([cid, rank, " · ".join(f"{s} «{meta.get(s, {}).get('store', '')[:26]}»" for s in sups)])
            _ = key
    table_rows = []
    for ns in sorted({k[0] for k in stats["estricto"]}):
        if ns > 6:
            continue
        r = [ns, stats["estricto"][(ns, "n")], stats["estricto"][(ns, "cand")]]
        for name in ("teléfono/URL", "estricto", "amplio"):
            s = stats[name]
            r += [s[(ns, "collapse")], s[(ns, "cand_collapse")], s[(ns, "becomes_le2")]]
        table_rows.append(r)
    big = {name: {k: sum(v for (ns, kk), v in stats[name].items() if ns > 6 and kk == k)
                  for k in ("n", "cand", "collapse", "cand_collapse", "becomes_1", "becomes_le2")} for name in stats}
    table_rows.append(["> 6", big["estricto"]["n"], big["estricto"]["cand"],
                       *[big[nm][k] for nm in ("teléfono/URL", "estricto", "amplio")
                         for k in ("collapse", "cand_collapse", "becomes_le2")]])
    lines(lcal.md_table(["n_suppliers", "clústeres", "candidatos",
                         "teléfono/URL: con cuentas del mismo grupo", "… candidatos", "… pasan de > 2 a ≤ 2",
                         "estricto: con cuentas del mismo grupo", "… candidatos", "… pasan de > 2 a ≤ 2",
                         "amplio: con cuentas del mismo grupo", "… candidatos", "… pasan de > 2 a ≤ 2"], table_rows))
    w("`n_suppliers` = el guardado en el build; las cuentas se leen hoy de los listados activos del clúster. En la fila "
      "`n_suppliers` = 2, «con cuentas del mismo grupo» = clústeres de 2 proveedores que en realidad son **uno**; "
      "«… candidatos» = de ellos, candidatos a ganador del build.")
    w()
    if examples:
        w("Ejemplos (estricto, candidatos con 2 proveedores que son una sola identidad):")
        w()
        lines(lcal.md_table(["cluster_id", "rank", "cuentas"], examples))

    # ------------------------------------------------------------------ labelled pairs
    w("## 5. Pares etiquetados cuyos dos lados son la misma identidad")
    w()
    lab = lcal.load_label_frame()
    lab = lcal.attach_products(lab)
    rows = []
    for origin, g in [("(todas)", lab)] + list(lab.groupby("origin")):
        same_s = [strict.group_of.get(int(a), a) == strict.group_of.get(int(b), b)
                  for a, b in zip(g["supplier_id_a"].fillna(-1), g["supplier_id_b"].fillna(-2))]
        same_b = [broad.group_of.get(int(a), a) == broad.group_of.get(int(b), b)
                  for a, b in zip(g["supplier_id_a"].fillna(-1), g["supplier_id_b"].fillna(-2))]
        pos = (g["y"] == 1).to_numpy()
        same_h = [hard.group_of.get(int(a), a) == hard.group_of.get(int(b), b)
                  for a, b in zip(g["supplier_id_a"].fillna(-1), g["supplier_id_b"].fillna(-2))]
        rows.append([origin, len(g), int(sum(same_s)), int(sum(s for s, p in zip(same_s, pos) if p)), int(pos.sum()),
                     int(sum(same_b)), int(sum(same_h))])
    lines(lcal.md_table(["cola", "pares", "misma identidad (estricto)", "… de ellos positivos", "positivos",
                         "misma identidad (amplio)", "misma identidad (teléfono/URL)"], rows))
    known = [(348116, 302619), (205052, 281694), (5076, 167740), (245830, 245925), (355798, 350805)]
    w("Casos de H-212: " + "; ".join(
        f"{a}/{b} {'sí' if strict.group_of.get(a) == strict.group_of.get(b) else 'no'}" for a, b in known)
      + " (estricto).")
    w()

    text = "\n".join(OUT).rstrip() + "\n"
    if args.out:
        out = Path(args.out)
        out = out if out.is_absolute() else ROOT / out
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
        print(f"informe -> {out}; {strict.counts}")
    else:
        print(text)
    if args.groups_csv:
        gc = Path(args.groups_csv)
        gc = gc if gc.is_absolute() else ROOT / gc
        with gc.open("w", encoding="utf-8") as fh:
            fh.write("supplier_id,group_strict,group_broad\n")
            for s in sorted(strict.group_of):
                if strict.group_of[s] != s or broad.group_of[s] != s or len(strict.members().get(s, [])) > 1:
                    fh.write(f"{s},{strict.group_of[s]},{broad.group_of[s]}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
