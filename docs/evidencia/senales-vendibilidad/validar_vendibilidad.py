"""Validación rápida de ``vend-v1`` sobre ``cv2.8`` frente a los veredictos de la verificación en Dropi (agente-senales,
2026-09-30). Solo lectura de ``mse_dev``.

Grupos (los pid y los veredictos son del orquestador, en ``scripts/exp/dropi_probe_page.py``; H-540, H-541, H-595):
- ``unico_cuidado`` (12) y ``unico_gadget`` (10): los 22 únicos confirmados.
- ``saturado`` (19): falsos únicos; el mismo producto lo venden 4–42 identidades en Dropi → producto que **se vende**
  en dropshipping (por eso lo copian). Deberían puntuar alto en vendibilidad aunque no sean ganadores.
- ``modelo_unico`` (6), ``corregido_b10`` (5), ``rescatado`` (3): informativos.
- Cabezas por categoría de ``docs/evidencia/sonda-dropi-30/plan-cabeza.json`` (72), con una etiqueta **a mano** del
  agente-senales leyendo solo el título (antes de ver la puntuación): ``consumo`` (belleza, bienestar, salud, gadget
  para el consumidor final) o ``variedades_b2b`` (repuestos, baldes, cables, fundas por modelo, insumos, decoración).

Uso (desde el worktree o el checkout principal):
  PYTHONPATH=scripts/exp py docs/evidencia/senales-vendibilidad/validar_vendibilidad.py --build cv2.8 > 15-validacion.md
"""
from __future__ import annotations

import argparse
import bisect
import json
import statistics
import sys

import psycopg

import dropi_probe_page as pg
from dropi_probe_compare import env

# Etiqueta a mano por título (agente-senales, 16:45, antes de mirar la puntuación). c = consumo, v = variedades/B2B.
CABEZA_ETIQUETA = {
    2026715: "c", 1963490: "c", 2143614: "c", 1948977: "c", 2145907: "c", 2154722: "v", 2182308: "c", 2143250: "c",
    1839443: "c", 2036035: "c", 987008: "c", 987012: "c",
    2208510: "c", 2170771: "c", 2206040: "c", 2205376: "c", 1415000: "c", 2162740: "c", 2208567: "c", 2246641: "c",
    2177665: "c", 2205277: "c", 1977891: "v", 2191011: "c",
    2116789: "c", 1894557: "c", 2184090: "c", 2217964: "c", 2255457: "c", 2193700: "c", 2256307: "c", 2007782: "c",
    651925: "v", 2144668: "c", 1550388: "c", 2253093: "c",
    2107804: "v", 393473: "v", 1896645: "v", 1819616: "v", 2149613: "v", 907816: "v", 1933462: "v", 2015081: "v",
    892995: "v", 1735400: "v", 2140630: "v", 1003764: "v",
    95092: "v", 722210: "v", 333897: "v", 565973: "v", 991531: "v", 2280682: "v", 767460: "v", 20957: "v",
    283751: "v", 2270058: "v", 1917733: "v", 2135481: "v",
    1953676: "v", 723600: "v", 2155137: "v", 929192: "v", 1964197: "v", 2190248: "v", 369240: "v", 1947466: "v",
    2213907: "v", 2212361: "v", 1924472: "v", 2215091: "v",
}

SQL = """
SELECT m.product_id, w.cluster_id, w.is_deliverable, w.rank_v2, w.n_suppliers, c.category_primary, w.type_kind,
       w.sellability_score, w.sellability_stock, w.sellability_private, w.sellability_price, w.sellability_category,
       w.sellability_breakdown, left(c.canonical_title, 50)
FROM cluster_membership_v2 m
JOIN winners_v2 w ON w.cluster_id = m.cluster_id AND w.build_version = m.build_version
JOIN clusters_v2 c ON c.cluster_id = w.cluster_id
WHERE m.build_version = %s AND m.level = 'PRODUCT' AND m.product_id = ANY(%s)
"""


def fmt(v, nd=2):
    return "—" if v is None else f"{v:.{nd}f}"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", default="cv2.8")
    ap.add_argument("--plan", default="docs/evidencia/sonda-dropi-30/plan-cabeza.json")
    a = ap.parse_args()

    groups = {
        "unico_cuidado": [p for p, _ in pg.CUIDADO], "unico_gadget": [p for p, _ in pg.GADGETS],
        "saturado": [p for p, _n, _t in pg.SATURADOS], "modelo_unico": [p for p, _ in pg.MODELO_UNICO],
        "corregido_b10": [p for p, _ in pg.CORREGIDOS], "rescatado": [p for p, _ in pg.RESCATADOS],
    }
    plan = json.load(open(a.plan, encoding="utf-8"))
    for r in plan:
        groups.setdefault("cabeza_" + ("consumo" if CABEZA_ETIQUETA[r["pid"]] == "c" else "variedades_b2b"),
                          []).append(r["pid"])
    cat_of = {r["pid"]: r["categoria"] for r in plan}
    all_pids = sorted({p for ps in groups.values() for p in ps})
    e = env()
    conn = psycopg.connect(host=e.get("POSTGRES_HOST", "localhost"), port=e.get("POSTGRES_PORT", "5434"),
                           dbname=e.get("POSTGRES_DB", "mse_dev"), user=e.get("POSTGRES_USER"),
                           password=e.get("POSTGRES_PASSWORD"), options="-c default_transaction_read_only=on")
    with conn.cursor() as cur:
        cur.execute(SQL, (a.build, all_pids))
        rows = {r[0]: r for r in cur.fetchall()}

    print(f"# Validación de vend-v1 en {a.build}\n")
    print("## Resumen por grupo\n")
    print("| grupo | pid | en el build | puntuación p50 | media | min–max | stock > 0 | inv. privado > 0 | "
          "precio en banda | categoría p50 |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    summary = {}
    for g, pids in groups.items():
        rs = [rows[p] for p in pids if p in rows and rows[p][7] is not None]
        sc = [r[7] for r in rs]
        summary[g] = sc
        if not sc:
            print(f"| {g} | {len(pids)} | 0 | — | — | — | — | — | — | — |")
            continue
        print(f"| {g} | {len(pids)} | {len(rs)} | {statistics.median(sc):.1f} | {statistics.mean(sc):.1f} | "
              f"{min(sc):.1f}–{max(sc):.1f} | {sum(1 for r in rs if (r[8] or 0) > 0)} | "
              f"{sum(1 for r in rs if (r[9] or 0) > 0)} | {sum(1 for r in rs if r[10] == 1.0)} | "
              f"{statistics.median(r[11] for r in rs):.2f} |")

    def auc(pos, neg):
        if not pos or not neg:
            return None
        wins = sum((1.0 if x > y else 0.5 if x == y else 0.0) for x in pos for y in neg)
        return wins / (len(pos) * len(neg))

    print("\n## Comparaciones (AUC = P(puntuación del primero > la del segundo))\n")
    pairs = [("cabeza_consumo", "cabeza_variedades_b2b"), ("saturado", "cabeza_variedades_b2b"),
             ("unico_cuidado", "cabeza_variedades_b2b"), ("unico_gadget", "cabeza_variedades_b2b"),
             ("saturado", "unico_cuidado"), ("saturado", "unico_gadget")]
    print("| primero | segundo | n | AUC |")
    print("|---|---|---|---|")
    for x, y in pairs:
        v = auc(summary.get(x, []), summary.get(y, []))
        print(f"| {x} | {y} | {len(summary.get(x, []))}×{len(summary.get(y, []))} | {fmt(v)} |")

    with conn.cursor() as cur:
        cur.execute("SELECT sellability_score FROM winners_v2 WHERE build_version = %s AND is_deliverable "
                    "AND sellability_score IS NOT NULL", (a.build,))
        deliv = sorted(r[0] for r in cur.fetchall())

    def auc_vs_all(xs):
        if not xs or not deliv:
            return None
        tot = 0.0
        for x in xs:
            lo, hi = bisect.bisect_left(deliv, x), bisect.bisect_right(deliv, x)
            tot += (lo + 0.5 * (hi - lo)) / len(deliv)
        return tot / len(xs)

    print(f"\n## Cada grupo frente a todos los entregables de {a.build} (n = {len(deliv):,}; p50 "
          f"{statistics.median(deliv):.1f})\n")
    print("| grupo | n | AUC frente a los entregables |")
    print("|---|---|---|")
    for g, sc in summary.items():
        print(f"| {g} | {len(sc)} | {fmt(auc_vs_all(sc))} |")

    print("\n## Qué componente separa las cabezas de consumo de las de variedades/B2B (AUC por componente)\n")
    print("| componente | AUC consumo > variedades/B2B |")
    print("|---|---|")
    for name, idx in (("stock", 8), ("privado", 9), ("precio", 10), ("categoría", 11), ("puntuación", 7)):
        cons = [rows[p][idx] or 0.0 for p in groups["cabeza_consumo"] if p in rows]
        var = [rows[p][idx] or 0.0 for p in groups["cabeza_variedades_b2b"] if p in rows]
        print(f"| {name} | {fmt(auc(cons, var))} |")

    print("\n## Cabezas por categoría (plan-cabeza.json)\n")
    print("| categoría | consumo p50 (n) | variedades/B2B p50 (n) |")
    print("|---|---|---|")
    for cat in dict.fromkeys(r["categoria"] for r in plan):
        c = [rows[p][7] for p in cat_of if cat_of[p] == cat and p in rows and CABEZA_ETIQUETA[p] == "c"]
        v = [rows[p][7] for p in cat_of if cat_of[p] == cat and p in rows and CABEZA_ETIQUETA[p] == "v"]
        print(f"| {cat} | {fmt(statistics.median(c), 1) if c else '—'} ({len(c)}) | "
              f"{fmt(statistics.median(v), 1) if v else '—'} ({len(v)}) |")

    print("\n## Detalle\n")
    print("| grupo | pid | cluster | título | cat. | tipo | entreg. | k | punt. | stock | privado | precio | categ. | "
          "u. bajadas | usuarios inv. | costo |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for g, pids in groups.items():
        for p in pids:
            r = rows.get(p)
            if r is None:
                print(f"| {g} | {p} | — | (no está en el build) |  |  |  |  |  |  |  |  |  |  |  |  |")
                continue
            bd = r[12] or {}
            st = bd.get("stock") or {}
            print(f"| {g} | {p} | {r[1]} | {(r[13] or '').replace('|', '/')} | {r[5] or ''} | {r[6] or ''} | "
                  f"{'sí' if r[2] else 'no'} | {r[4]} | {fmt(r[7], 1)} | {fmt(r[8])} | {fmt(r[9])} | {fmt(r[10])} | "
                  f"{fmt(r[11])} | {st.get('units_down', '—') if st.get('measured') else 'sin medir'} | "
                  f"{(bd.get('private') or {}).get('users', 0)} | {(bd.get('price') or {}).get('cost')} |")
    return 0


if __name__ == "__main__":
    sys.exit(main())
