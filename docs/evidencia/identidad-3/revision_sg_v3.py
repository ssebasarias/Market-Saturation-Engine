"""Material de la revisión a mano de ``sg-v3`` (agente-identidad-3, 2026-09-30). Solo lee la BD.

    OPENBLAS_NUM_THREADS=1 py docs/evidencia/identidad-3/revision_sg_v3.py      # desde la raíz del repo

Lee ``build-sg-v3-dryrun.json`` (``build_supplier_groups --version sg-v3 --dry-run --compare-version sg-v2
--impact-build cv2.8 --json-out``) y escribe en esta carpeta:

* ``muestra.json`` — las 40 parejas revisadas: los 30 enlaces ``catalog_mirror`` nuevos (todos) + 10 al azar (semilla
  20260930) de las 30 parejas con espejo alto y sin apoyo (no enlazan);
* ``dossiers.md`` — por pareja, la evidencia del espejo y la que la regla **no** usa: SKU iguales, archivos originales
  iguales, fotos bajadas de Dropi (nombre con la hora de otra subida), horas de subida, títulos iguales a otro precio,
  stocks, ejemplos;
* ``sg-v3-grupos.csv`` — la asignación ``sg-v3`` de las cuentas en grupos de ≥ 2 (lo que escribiría el comando);
* ``familias.md`` — las cuentas gemelas de las sondas de Dropi del 28 y el 30 de septiembre con su grupo en ``sg-v2`` y
  ``sg-v3``;
* ``impacto-por-union.md`` — los entregables de ``cv2.8`` que bajan de k, por unión de identidades, con la etiqueta de
  la revisión (``validacion-parejas.csv``, escrita a mano).
"""

from __future__ import annotations

import csv
import glob
import json
import os
import random
import re
import statistics
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
import django  # noqa: E402

django.setup()
from django.db import connection  # noqa: E402

from saturation_engine.services import supplier_identity as si  # noqa: E402

BOG = timezone(timedelta(hours=-5))
SONDAS = sorted(glob.glob(str(ROOT / "docs/evidencia/sonda-dropi-30/lote*.json"))
                + glob.glob(str(ROOT / "docs/evidencia/sonda-dropi-28/lote*.json")))


def q(sql, params=None):
    with connection.cursor() as c:
        c.execute(sql, params)
        return c.fetchall()


def muestra(dry: dict) -> list[dict]:
    pairs = dry["mirror"]["pairs"]
    links = sorted((p for p in pairs if p["decision"] == "link" and not p["same_before"]), key=lambda p: (p["a"], p["b"]))
    nosup = sorted((p for p in pairs if p["decision"] == "no_support" and not p["same_before"]),
                   key=lambda p: (p["a"], p["b"]))
    neg = sorted(random.Random(20260930).sample(nosup, min(10, len(nosup))), key=lambda p: (p["a"], p["b"]))
    return [dict(p, conjunto="enlace_nuevo") for p in links] + [dict(p, conjunto="sin_apoyo") for p in neg]


def _day(ts):
    return datetime.fromtimestamp(ts, BOG).strftime("%Y-%m-%d") if ts else "?"


def dossier(p: dict) -> list[str]:
    a, b = p["a"], p["b"]
    acc = {s: q(r"SELECT store_name, name, right(regexp_replace(coalesce(store_phone, ''), '\D', '', 'g'), 4), "
                r"cities::text FROM suppliers WHERE supplier_id = %s", [s])[0] for s in (a, b)}
    rows = q(r"""SELECT p.product_id, p.supplier_id, p.title, p.sale_price::float, p.sku,
                        left(coalesce(p.description_clean, p.description, ''), 400),
                        (SELECT sum((w->>'stock')::numeric) FROM jsonb_array_elements(
                            CASE WHEN jsonb_typeof(p.raw_data->'warehouse_product') = 'array'
                                 THEN p.raw_data->'warehouse_product' ELSE '[]'::jsonb END) w)::float,
                        (SELECT array_agg(regexp_replace(e->>'urlS3', '^.*/', '')) FROM jsonb_array_elements(
                            CASE WHEN jsonb_typeof(p.raw_data->'gallery') = 'array'
                                 THEN p.raw_data->'gallery' ELSE '[]'::jsonb END) e),
                        (SELECT array_agg(DISTINCT ih.phash_int) FROM image_hashes ih
                          WHERE ih.product_id = p.product_id AND ih.phash_int IS NOT NULL), p.category_primary
                 FROM products p WHERE p.supplier_id IN (%s, %s) AND p.is_active AND p.listing_kind = 'PRODUCT'""",
             [a, b])
    P = {r[0]: r for r in rows}
    L = [si.ListingRecord(r[0], r[1], r[2], r[3], r[6], tuple(r[8] or ())) for r in rows]
    mir = []
    for i, j in si.mirror_candidate_pairs(L, 0.8, 0.03):
        x, y = (L[i], L[j]) if L[i].supplier_id == a else (L[j], L[i])
        mir.append((x.product_id, y.product_id))
    ndiv = sum(1 for i, j in si.mirror_candidate_pairs(L, 0.8, 10.0)
               if abs(L[i].price - L[j].price) / max(L[i].price, L[j].price) > 0.03)

    def gal(pid):
        out = []
        for fn in (P[pid][7] or []):
            m = re.match(r"^(\d{10})(.+)$", fn or "")
            out.append((int(m.group(1)), m.group(2).lower()) if m else (None, (fn or "").lower()))
        return out

    sku_eq = [(P[x][4], P[y][4]) for x, y in mir
              if (P[x][4] or "").strip() and (P[x][4] or "").strip().lower() == (P[y][4] or "").strip().lower()]
    file_eq, dts, copied = 0, [], Counter()
    for x, y in mir:
        gx, gy = gal(x), gal(y)
        nx = {n for _, n in gx if n and not si.generic_upload_name(n)}
        ny = {n for _, n in gy if n and not si.generic_upload_name(n)}
        file_eq += bool(nx & ny)
        tx, ty = [t for t, _ in gx if t], [t for t, _ in gy if t]
        if tx and ty:
            dts.append((min(ty) - min(tx)) / 86400)
        for s, g in ((a, gx), (b, gy)):
            copied[s] += any(re.match(r"^\d{10}", n or "") for _, n in g)

    def tsr(s):
        ts = [t for r in rows if r[1] == s for t, _ in gal(r[0]) if t]
        return (_day(min(ts)), _day(max(ts))) if ts else ("?", "?")

    out = [f"\n## {p['conjunto']} {a} / {b} — apoyo {p['support']} — espejos {p['n_mirror']} "
           f"({100 * p['frac']:.0f} %), stock gemelo {p['n_stock_twin']}, igual {p['n_stock_equal']}/"
           f"{p['n_stock_known']}, foto igual {p['n_same_photo']}, co-subidas {p['co_upload']}"]
    for s in (a, b):
        r = acc[s]
        mine = [x for x in rows if x[1] == s]
        cats = Counter(x[9] for x in mine).most_common(2)
        ids = (min(x[0] for x in mine), max(x[0] for x in mine)) if mine else ("?", "?")
        out.append(f"- {s}: tienda «{r[0]}» persona «{r[1]}» tel ···{r[2]} ciudades {(r[3] or '')[:80]} | activos "
                   f"{len(mine)} | product_id {ids} | subidas {tsr(s)} | categorías {cats}")
    out.append(f"- SKU iguales en espejos: {len(sku_eq)} {sku_eq[:4]} | archivo original igual: {file_eq} | "
               f"listados con fotos bajadas de Dropi (nombre con otra hora) A/B: {copied[a]}/{copied[b]}")
    out.append(f"- Δ subida B−A de los espejos (días): mediana {statistics.median(dts):.1f} (n={len(dts)}), rango "
               f"{min(dts):.0f}…{max(dts):.0f}" if dts else "- Δ subida: sin horas en el nombre de archivo")
    out.append(f"- mismo título a otro precio (> 3 %): {ndiv} | stocks A/B de espejos: "
               f"{[(P[x][6], P[y][6]) for x, y in mir][:10]}")
    for x, y in mir[:6]:
        out.append(f"  - «{P[x][2]}» {P[x][3]:.0f} st {P[x][6]} | «{P[y][2]}» {P[y][3]:.0f} st {P[y][6]} | "
                   f"sku {P[x][4]!r}/{P[y][4]!r}")
    return out


def main() -> None:
    dry = json.loads((HERE / "build-sg-v3-dryrun.json").read_text(encoding="utf-8"))
    sample = muestra(dry)
    (HERE / "muestra.json").write_text(json.dumps(sample, ensure_ascii=False, indent=1), encoding="utf-8")
    lines = ["# Dossiers de la revisión de `sg-v3` (generados por `revision_sg_v3.py`)", "",
             "Teléfonos: 4 últimos dígitos. «fotos bajadas de Dropi» = el nombre original del archivo empieza con "
             "10 dígitos (la hora de otra subida de Dropi): la foto se descargó de un listado de Dropi."]
    for p in sample:
        lines += dossier(p)
    (HERE / "dossiers.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # groups of both versions over the same accounts (the same inputs as the dry-run)
    recs, meta = si.load_supplier_records()
    cat = si.load_catalog_evidence(si.GROUPINGS["sg-v2"])
    mir = si.load_mirror_evidence(si.GROUPINGS["sg-v3"])
    g2 = si.group_suppliers(recs, si.GROUPINGS["sg-v2"], cat).group_of
    g3g = si.group_suppliers(recs, si.GROUPINGS["sg-v3"], cat, mir)
    g3 = g3g.group_of
    mem = g3g.members()
    with (HERE / "sg-v3-grupos.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["supplier_id", "group_id_sg_v3", "group_id_sg_v2", "reason_sg_v3", "key", "with", "tienda"])
        for r in si.identity_rows(g3g):
            if len(mem[r["group_id"]]) > 1:
                ev = r["evidence"]
                w.writerow([r["supplier_id"], r["group_id"], g2.get(r["supplier_id"]), r["reason"],
                            si.mask_key(r["reason"], ev.get("key")), ev.get("with", ""),
                            meta[r["supplier_id"]]["store"][:40]])

    # twin families seen in the Dropi probes
    probe = {}
    for fn in SONDAS:
        for qq in json.loads(Path(fn).read_text(encoding="utf-8")):
            if isinstance(qq, dict):
                for r in qq.get("rows") or []:
                    probe[r[0]] = r
    cebo = sorted({r[1] for r in probe.values() if "cebo cucarachas" in (r[5] or "").lower()})
    fam = {"MejorOnline / Luis": [37945, 796149], "Botania / VitalEcoms Prov": [844431, 651177],
           "Agrogar Distribuciones": [170628, 214636], "Stockeado Andrey Business": [54262, 64834],
           "DISTRIDROP": [56278, 645402, 756981, 991864], "Todonovedad / Todo Novedad Centro": [197931, 250051],
           "ALUCASA": [184231, 220482], "Unmerco": [22984, 556521], "CREACIONES JQ": [49589, 418089],
           "FAJAS GERENA": sorted({r[1] for r in probe.values() if "gerena" in (r[2] or "").lower()}),
           "Cebo cucarachas (red de cuentas)": cebo}
    fl = ["# Cuentas gemelas de las sondas de Dropi: grupo en `sg-v2` y en `sg-v3`", "",
          "Generado por `revision_sg_v3.py` con las cuentas de hoy. `group_id` = menor `supplier_id` del grupo; "
          "«—» = la cuenta no está en `suppliers` (la BD no la tiene).", "",
          "| familia | cuenta | tienda | grupo sg-v2 | grupo sg-v3 | identidades sg-v2 → sg-v3 |", "|---|---:|---|---:|---:|---|"]
    for k, ids in fam.items():
        known = [s for s in ids if s in g3]
        n2, n3 = len({g2[s] for s in known}), len({g3[s] for s in known})
        for i, s in enumerate(ids):
            fl.append(f"| {k if i == 0 else ''} | {s} | {meta.get(s, {}).get('store', '')[:26]} | "
                      f"{g2.get(s, '—')} | {g3.get(s, '—')} | {f'{n2} → {n3}' if i == 0 else ''} |")
    (HERE / "familias.md").write_text("\n".join(fl) + "\n", encoding="utf-8")

    # deliverables of cv2.8 that drop k, by merged sg-v2 identities, with the review label
    labels = {}
    with (HERE / "validacion-parejas.csv").open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            labels[frozenset((int(r["supplier_a"]), int(r["supplier_b"])))] = r["etiqueta"]
    dex = dry["impact"]["transitions"].get("deliverable_examples") or []
    info = {r[0]: r[1:] for r in q("""SELECT c.cluster_id, c.canonical_title, w.rank_v2 FROM clusters_v2 c
                                      LEFT JOIN winners_v2 w USING (cluster_id) WHERE c.cluster_id = ANY(%s)""",
                                   [[x[0] for x in dex]])}
    by = defaultdict(list)
    for cid, kb, kn, accts in dex:
        by[tuple(sorted({g2.get(s, s) for s in accts}))].append(cid)
    il = ["# `cv2.8`: entregables que bajan de k con `sg-v3`, por unión de identidades de `sg-v2`", "",
          "Generado por `revision_sg_v3.py`. Etiqueta = la de la pareja revisada que une esas identidades "
          "(`validacion-parejas.csv`). Ejemplos: `canonical_title` (rank_v2 de `cv2.8`).", "",
          "| identidades sg-v2 unidas | entregables k 2 → 1 | etiqueta de la revisión | ejemplos |", "|---|---:|---|---|"]
    for key, cids in sorted(by.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        lab = sorted({labels.get(frozenset((x, y)), "") for x in key for y in key if x < y} - {""})
        ex = "; ".join(f"{cid} «{info.get(cid, ('?', None))[0]}» ({info.get(cid, ('?', None))[1]})" for cid in cids[:3])
        il.append(f"| {' + '.join(f'{s} «{meta.get(s, {}).get("store", "")[:18]}»' for s in key)} | {len(cids)} | "
                  f"{', '.join(lab) or '—'} | {ex} |")
    (HERE / "impacto-por-union.md").write_text("\n".join(il) + "\n", encoding="utf-8")
    print("ok:", len(sample), "parejas;", len(dex), "entregables")


if __name__ == "__main__":
    main()
