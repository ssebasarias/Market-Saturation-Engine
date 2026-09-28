"""Validación de la identidad de proveedor ``sg-v2`` frente a ``sg-v1`` (H-450…H-459, D-430…D-433). Solo lectura.

    py scripts/analysis/supplier_identity_v2_eval.py \
        --labels docs/evidencia/supplier-identity-v2/validacion-parejas.csv \
        --build cv2.7 --out docs/evidencia/supplier-identity-v2/evaluacion.md

Agrupa las cuentas de ``suppliers`` con ``sg-v1``, ``sg-v2`` y variantes de ``sg-v2`` (umbral de co-subidas,
ventana, sin uno de los dos enlaces nuevos) **en memoria** (no escribe ``supplier_groups``) y mide, sobre el conjunto
etiquetado a mano (``validacion-parejas.csv``; columnas ``conjunto``, ``etiqueta`` SAME/DIFF/UNSURE, ``evidencia``):

* recobrado en las parejas positivas (``b08``: las del lote de etiquetas; ``pos_indep``: halladas con evidencia que
  no usan las reglas —mención del nombre o el teléfono de la otra cuenta, ciudades— o con el nombre, que ``sg-v2``
  sí usa y se informa aparte);
* uniones falsas en las 60 parejas al azar que comparten una foto con otro precio o título (``neg_azar``);
* precisión de los enlaces nuevos (los que ``sg-v2`` añade a ``sg-v1``): SAME / UNSURE / DIFF de la revisión;
* con ``--build``, cuántos clústeres bajan de k (identidades con listados vendibles de hoy) y con qué etiqueta tiene
  la unión que los baja.

Los pares de productos se leen una vez (``supplier_identity.load_product_pairs``, ≈ 26,000 filas); las variantes
solo cambian la agregación (``catalog_evidence``) y las reglas.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from saturation_engine.console import utf8_stdio  # noqa: E402

utf8_stdio()
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

from django.conf import settings  # noqa: E402

from saturation_engine.management.commands.build_supplier_groups import (  # noqa: E402
    _build_cluster_accounts, k_transitions, md_table)
from saturation_engine.services import supplier_identity as si  # noqa: E402

NEW_KINDS = (si.LINK_CO_UPLOAD, si.LINK_NAME_CATALOG)


def pair(a, b) -> tuple[int, int]:
    a, b = int(a), int(b)
    return (a, b) if a < b else (b, a)


def load_labels(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    for r in rows:
        r["pair"] = pair(r["supplier_a"], r["supplier_b"])
    return rows


def variants() -> dict[str, tuple[dict, int]]:
    """{nombre: (reglas, ventana de co-subida en s)}; la primera es ``sg-v2``."""
    v2 = si.GROUPINGS["sg-v2"]
    return {
        "sg-v2": (v2, 600),
        "sg-v2 K=2": ({**v2, "link_co_upload": 2}, 600),
        "sg-v2 K=4": ({**v2, "link_co_upload": 4}, 600),
        "sg-v2 K=5": ({**v2, "link_co_upload": 5}, 600),
        "sg-v2 ventana 5 min": (v2, 300),
        "sg-v2 ventana 30 min": (v2, 1800),
        "solo co_upload": ({**v2, "link_name_catalog": False}, 600),
        "solo name_catalog": ({**v2, "link_co_upload": 0}, 600),
        "sin el ajuste de la migración (sg-v2 del 27)": ({**v2, "migration_max_id_gap": None}, 600),
    }


def evaluate(labels: list[dict], v1: si.Grouping, g: si.Grouping) -> dict:
    """Métricas de una agrupación ``g`` frente a ``sg-v1`` sobre las parejas etiquetadas (pura)."""
    same = lambda gr, p: gr.group_of.get(p[0], p[0]) == gr.group_of.get(p[1], p[1])  # noqa: E731
    lab = {r["pair"]: r for r in labels}
    out: dict = {}
    for name, sel in (
        ("b08", [r for r in labels if r["conjunto"] == "b08"]),
        ("b08 sin la débil", [r for r in labels if r["conjunto"] == "b08" and r["pair"] != (75, 269883)]),
        ("pos_indep mención/ciudades", [r for r in labels if r["conjunto"] == "pos_indep"
                                        and r["evidencia"] in ("mencion", "ciudades")]),
        ("pos_indep nombre", [r for r in labels if r["conjunto"] == "pos_indep" and r["evidencia"] == "nombre"]),
        ("neg_azar", [r for r in labels if r["conjunto"] == "neg_azar"]),
        ("dificil", [r for r in labels if r["conjunto"] == "dificil"]),
    ):
        out[name] = {"n": len(sel), "v1": sum(same(v1, r["pair"]) for r in sel),
                     "v": sum(same(g, r["pair"]) for r in sel)}
    # direct new links: joined by a catalog link and not already one identity in sg-v1
    new = sorted({pair(a, b) for a, b, k, _key in g.links
                  if k in NEW_KINDS and v1.group_of.get(a, a) != v1.group_of.get(b, b)})
    cnt = Counter()
    unlabeled = []
    for p in new:
        r = lab.get(p)
        if r is None:
            unlabeled.append(p)
            cnt["sin etiqueta"] += 1
        else:
            cnt[r["etiqueta"]] += 1
    out["new_links"] = {"n": len(new), **cnt}
    out["unlabeled"] = unlabeled
    out["new_links_list"] = new
    c = g.counts
    out["identities"] = c["groups"]
    out["accounts_in_multi"] = c["accounts_in_multi"]
    return out


def group_labels(labels: list[dict], v1: si.Grouping, g: si.Grouping) -> dict[int, str]:
    """Etiqueta de cada grupo de ``g`` que une identidades de ``sg-v1``: la peor de sus enlaces nuevos directos
    (DIFF > UNSURE > sin etiqueta > SAME)."""
    lab = {r["pair"]: r["etiqueta"] for r in labels}
    rank = {"SAME": 0, "sin etiqueta": 1, "UNSURE": 2, "DIFF": 3}
    worst: dict[int, str] = {}
    for a, b, k, _key in g.links:
        if k not in NEW_KINDS or v1.group_of.get(a, a) == v1.group_of.get(b, b):
            continue
        gid = g.group_of[a]
        e = lab.get(pair(a, b), "sin etiqueta")
        if gid not in worst or rank[e] > rank[worst[gid]]:
            worst[gid] = e
    return worst


def attribute_clusters(rows: list[tuple], v1: si.Grouping, g: si.Grouping, glabel: dict[int, str]) -> dict:
    """Clústeres cuyo k baja de ``sg-v1`` a ``g``, por la peor etiqueta de las uniones que lo bajan."""
    by = defaultdict(Counter)
    for _cid, _ns, cand, sups in rows:
        accts = {int(s) for s in (sups or []) if s is not None}
        if not accts:
            continue
        kb = len({v1.group_of.get(s, s) for s in accts})
        new_ids = defaultdict(set)
        for s in accts:
            new_ids[g.group_of.get(s, s)].add(v1.group_of.get(s, s))
        kn = len(new_ids)
        if kn >= kb:
            continue
        merged = [gid for gid, olds in new_ids.items() if len(olds) > 1]
        rank = {"SAME": 0, "sin etiqueta": 1, "UNSURE": 2, "DIFF": 3}
        worst = max((glabel.get(gid, "sin etiqueta") for gid in merged), key=lambda e: rank[e])
        tr = f"{kb if kb <= 6 else '> 6'}→{kn if kn <= 6 else '> 6'}"
        by[worst][tr] += 1
        by[worst]["total"] += 1
        by[worst]["to_1"] += kn == 1
    return {k: dict(v) for k, v in by.items()}


def co_upload_profile(pairs, window_s: int = 600, min_sim: float = 0.7,
                      migration_max_id_gap: int | None = None) -> dict[tuple[int, int], dict]:
    """Perfil de las co-subidas por pareja de cuentas (pura): productos co-subidos del lado con menos (``n_co``), de
    ellos con el mismo precio y título (``n_clone``), y medianas de la diferencia de hora (s) y de ID de producto."""
    import statistics

    acc: dict = defaultdict(lambda: defaultdict(list))
    for p in pairs:
        a, b, pa, pb = p.supplier_a, p.supplier_b, p.product_a, p.product_b
        if a == b:
            continue
        if a > b:
            a, b, pa, pb = b, a, pb, pa
        if not (p.same_photo or (p.file_name and not si.generic_upload_name(p.file_name))):
            continue
        if p.ts_a is None or p.ts_b is None or abs(p.ts_a - p.ts_b) > window_s:
            continue
        if (migration_max_id_gap is not None and abs(pa - pb) > migration_max_id_gap
                and (si.migration_time(p.product_a, p.ts_a) or si.migration_time(p.product_b, p.ts_b))):
            continue  # D-434: a migration hour is not an upload hour
        d = acc[(a, b)]
        d["co"].append((pa, pb))
        d["dts"].append(abs(p.ts_a - p.ts_b))
        d["did"].append(abs(pa - pb))
        if p.price_a is not None and p.price_a == p.price_b and si.title_similarity(p.title_a, p.title_b) >= min_sim:
            d["clone"].append((pa, pb))

    def n_min(items):
        return min(len({x for x, _ in items}), len({y for _, y in items})) if items else 0

    return {k: {"n_co": n_min(d["co"]), "n_clone": n_min(d["clone"]), "med_dts": statistics.median(d["dts"]),
                "med_did": statistics.median(d["did"])} for k, d in acc.items()}


def strict_catalog(pr: dict) -> bool:
    """Criterio estricto con el que la revisión marcó SAME por catálogo solo (sin otra evidencia): ≥ 10 co-subidas
    con mediana ≤ 120 s o ≥ 80 % idénticas, o co-subidas en el mismo instante (mediana ≤ 10 s e IDs a ≤ 10)."""
    ratio = pr["n_clone"] / max(1, pr["n_co"])
    return ((pr["n_co"] >= 10 and (pr["med_dts"] <= 120 or ratio >= 0.8))
            or (pr["med_dts"] <= 10 and pr["med_did"] <= 10))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--labels", default="docs/evidencia/supplier-identity-v2/validacion-parejas.csv")
    ap.add_argument("--build", default=None, help="build de clusters_v2 para atribuir los cambios de k")
    ap.add_argument("--out", default=None)
    ap.add_argument("--json-out", default=None)
    args = ap.parse_args(argv)

    t0 = time.perf_counter()
    started = datetime.now()
    labels = load_labels(Path(args.labels))
    recs, meta = si.load_supplier_records()
    pairs = si.load_product_pairs(int(si.GROUPINGS["sg-v2"]["max_photo_share"]), 3600)
    t_load = time.perf_counter() - t0
    v1 = si.group_suppliers(recs, si.GROUPINGS["sg-v1"])
    results: dict[str, dict] = {}
    groupings: dict[str, si.Grouping] = {}
    cat_cache: dict[tuple, dict] = {}
    for name, (cfg, window) in variants().items():
        key = (window, cfg.get("migration_max_id_gap"))
        if key not in cat_cache:
            cat_cache[key] = si.catalog_evidence(pairs, window, float(cfg["min_title_similarity"]),
                                                 migration_max_id_gap=cfg.get("migration_max_id_gap"))
        g = si.group_suppliers(recs, cfg, cat_cache[key])
        groupings[name] = g
        results[name] = evaluate(labels, v1, g)
    v2 = groupings["sg-v2"]
    res = results["sg-v2"]

    out: list[str] = []
    w = out.append
    db = settings.DATABASES["default"]["NAME"]
    w("# Validación de `sg-v2` frente a `sg-v1`")
    w("")
    w(f"- Generado: {started:%Y-%m-%d %H:%M} (hora local) · BD `{db}` (solo lectura) · {len(recs):,} cuentas · "
      f"{len(pairs):,} pares de productos con foto o archivo en común (lectura {t_load:.1f} s)")
    w(f"- Comando: `py scripts/analysis/supplier_identity_v2_eval.py --labels {args.labels}"
      + (f" --build {args.build}" if args.build else "") + (f" --out {args.out}" if args.out else "") + "`")
    w(f"- Etiquetas: `{args.labels}` ({len(labels)} filas, escritas a mano tras revisar títulos, precios, fechas, "
      "nombres, ciudades y textos; criterios en la evidencia).")
    w("")
    w("## 1. Recobrado y uniones falsas (sg-v1 / sg-v2)")
    w("")
    trows = []
    for name, lab in (("b08", "positivas del lote b08 (14 parejas; el trío del reloj cuenta 3)"),
                      ("b08 sin la débil", "b08 sin Discomercial / TIENDAS TOP (el lote la marca débil)"),
                      ("pos_indep mención/ciudades", "positivas por mención del nombre o el teléfono de la otra "
                                                     "cuenta, o por las ciudades (evidencia que ninguna regla usa)"),
                      ("pos_indep nombre", "positivas por el nombre (sg-v2 usa el nombre: no es independiente)"),
                      ("neg_azar", "negativas: 60 parejas al azar que comparten una foto con otro precio o título"),
                      ("dificil", "difíciles: muchos listados idénticos sin co-subidas (sin decidir, UNSURE)")):
        m = res[name]
        trows.append([lab, m["n"], m["v1"], m["v"]])
    out += md_table(["conjunto", "parejas", "unidas por sg-v1", "unidas por sg-v2"], trows)
    nl = res["new_links"]
    w("## 2. Precisión de los enlaces nuevos de sg-v2 (los que sg-v1 no tenía)")
    w("")
    out += md_table(["enlaces nuevos directos", "SAME", "UNSURE", "DIFF", "sin etiqueta",
                     "precisión estricta (SAME / todos)", "precisión decidida (SAME / (SAME + DIFF))"],
                    [[nl["n"], nl.get("SAME", 0), nl.get("UNSURE", 0), nl.get("DIFF", 0), nl.get("sin etiqueta", 0),
                      f"{nl.get('SAME', 0) / max(1, nl['n']):.2f}",
                      f"{nl.get('SAME', 0) / max(1, nl.get('SAME', 0) + nl.get('DIFF', 0)):.2f}"]], left=0)
    if res["unlabeled"]:
        w("Sin etiqueta: " + ", ".join(f"{a}/{b}" for a, b in res["unlabeled"]))
        w("")
    by_kind = Counter()
    lab_of = {r["pair"]: r["etiqueta"] for r in labels}
    for a, b, k, _key in v2.links:
        if k in NEW_KINDS and v1.group_of.get(a, a) != v1.group_of.get(b, b):
            by_kind[(k, lab_of.get(pair(a, b), "sin etiqueta"))] += 1
    out += md_table(["enlace", "SAME", "UNSURE", "DIFF", "sin etiqueta"],
                    [[f"`{k}`", by_kind[(k, "SAME")], by_kind[(k, "UNSURE")], by_kind[(k, "DIFF")],
                      by_kind[(k, "sin etiqueta")]] for k in NEW_KINDS])
    w("Un par con los dos enlaces cuenta en las dos filas.")
    w("")

    w("## 3. Variantes")
    w("")
    vrows = []
    for name, r in results.items():
        nl = r["new_links"]
        vrows.append([name, r["identities"], nl["n"], nl.get("SAME", 0), nl.get("UNSURE", 0), nl.get("DIFF", 0),
                      nl.get("sin etiqueta", 0), f"{r['b08']['v']}/{r['b08']['n']}",
                      f"{r['pos_indep mención/ciudades']['v']}/{r['pos_indep mención/ciudades']['n']}",
                      f"{r['neg_azar']['v']}/{r['neg_azar']['n']}"])
    out += md_table(["variante", "identidades", "enlaces nuevos", "SAME", "UNSURE", "DIFF", "sin etiqueta",
                     "b08 unidas", "pos. mención unidas", "neg. al azar unidas"], vrows)
    w(f"`sg-v1`: {v1.counts['groups']:,} identidades. K = mínimo de co-subidas; la ventana es la diferencia máxima "
      "entre las primeras subidas de las dos galerías.")
    w("")

    # calibration of the review criterion against pairs that sg-v1 already joins (same phone / URL / name)
    prof = co_upload_profile(pairs, 600, float(si.GROUPINGS["sg-v2"]["min_title_similarity"]),
                             si.GROUPINGS["sg-v2"].get("migration_max_id_gap"))
    lab_rows = {r["pair"]: r for r in labels}
    groups: dict[str, list[dict]] = defaultdict(list)
    for p, pr in prof.items():
        if pr["n_co"] < int(si.GROUPINGS["sg-v2"]["link_co_upload"]):
            continue
        if v1.group_of.get(p[0], p[0]) == v1.group_of.get(p[1], p[1]):
            groups["ya unidas por sg-v1 (teléfono, URL o nombre)"].append(pr)
            continue
        r = lab_rows.get(p)
        if r is None:
            groups["nuevas sin etiqueta"].append(pr)
        elif r["etiqueta"] == "SAME" and r["evidencia"] != "catalogo":
            groups["nuevas SAME con otra evidencia (b08, mención, nombre)"].append(pr)
        else:
            groups[f"nuevas {r['etiqueta']} por catálogo"].append(pr)
    import statistics as _st
    crow = []
    for name in ("ya unidas por sg-v1 (teléfono, URL o nombre)", "nuevas SAME con otra evidencia (b08, mención, nombre)",
                 "nuevas SAME por catálogo", "nuevas UNSURE por catálogo", "nuevas DIFF por catálogo",
                 "nuevas sin etiqueta"):
        grp = groups.get(name, [])
        if not grp:
            continue
        crow.append([name, len(grp), sum(strict_catalog(x) for x in grp),
                     f"{_st.median(x['med_dts'] for x in grp):,.0f}",
                     f"{_st.median(x['n_clone'] / max(1, x['n_co']) for x in grp):.2f}",
                     f"{_st.median(x['n_co'] for x in grp):,.0f}"])
    w(f"## 3b. Perfil de las co-subidas (parejas con ≥ {si.GROUPINGS['sg-v2']['link_co_upload']})")
    w("")
    out += md_table(["parejas", "n", "pasan el criterio estricto de la revisión", "mediana de la mediana Δt (s)",
                     "mediana de % idénticas", "mediana de co-subidas"], crow)
    w("Criterio estricto (el que la revisión usó para marcar SAME solo por catálogo): ≥ 10 co-subidas con mediana "
      "≤ 120 s o ≥ 80 % con el mismo precio y título, o co-subidas en el mismo instante (mediana ≤ 10 s e IDs a ≤ 10). "
      "Las parejas que `sg-v1` ya une por teléfono, URL o nombre son el mismo negocio por otra vía: si la mayoría no "
      "pasa el criterio, el criterio es conservador y las nuevas UNSURE se parecen a negocios confirmados.")
    w("")

    # D-434: sg-v2 with the migration rule vs the sg-v2 of 2026-09-27 (same accounts and product pairs)
    old_name = "sin el ajuste de la migración (sg-v2 del 27)"
    if old_name in groupings:
        old = groupings[old_name]
        new_links = {pair(a, b) for a, b, k, _key in v2.links if k in NEW_KINDS}
        old_links = {pair(a, b) for a, b, k, _key in old.links if k in NEW_KINDS}
        lost, gained = sorted(old_links - new_links), sorted(new_links - old_links)
        members_old: dict[int, set] = defaultdict(set)
        for s_, gid in old.group_of.items():
            members_old[gid].add(s_)
        dissolved, split = [], []
        for gid, m in members_old.items():
            if len(m) < 2:
                continue
            parts: dict[int, set] = defaultdict(set)
            for s_ in m:
                parts[v2.group_of.get(s_, s_)].add(s_)
            if len(parts) > 1:
                multi = [p for p in parts.values() if len(p) > 1]
                (split if multi else dissolved).append((gid, sorted(m), [sorted(p) for p in parts.values()]))
        w("## 5. `sg-v2` con el ajuste de la migración (D-434) frente al `sg-v2` del 27")
        w("")
        out += md_table(["", "identidades", "enlaces por catálogo", "enlaces nuevos frente a sg-v1"],
                        [["`sg-v2` del 27 (sin ajuste)", old.counts["groups"], len(old_links),
                          results[old_name]["new_links"]["n"]],
                         ["`sg-v2` (con ajuste)", v2.counts["groups"], len(new_links), res["new_links"]["n"]]])
        out += md_table(["enlace que cae", "etiqueta (revisión del autor)", "¿siguen en el mismo grupo?"],
                        [[f"{a} / {b}", lab_of.get((a, b), "sin etiqueta"),
                          "sí" if v2.group_of.get(a, a) == v2.group_of.get(b, b) else "no"] for a, b in lost])
        w(f"Enlaces que aparecen: {len(gained)}. Grupos de `sg-v2` del 27 que se deshacen (quedan cuentas sueltas): "
          + ("; ".join(f"{m}" for _g, m, _p in dissolved) or "ninguno")
          + ". Grupos que se parten en dos o más grupos: "
          + ("; ".join(f"{m} → {p}" for _g, m, p in split) or "ninguno") + ".")
        w("")
        if args.build:
            rows_k = _build_cluster_accounts(args.build)
            t_old = k_transitions(rows_k, old.group_of, v1.group_of)["totals"]
            t_new = k_transitions(rows_k, v2.group_of, v1.group_of)["totals"]
            rises = sum(1 for _c, _n, _cand, sups in rows_k if sups
                        and len({v2.group_of.get(x, x) for x in sups}) > len({old.group_of.get(x, x) for x in sups}))
            out += md_table([f"`{args.build}` frente a `sg-v1`", "clústeres que bajan de k", "llegan a k = 1",
                             "de k > 2 a ≤ 2"],
                            [["`sg-v2` del 27 (sin ajuste)", t_old.get("lower", 0), t_old.get("to_1", 0),
                              t_old.get("to_le2", 0)],
                             ["`sg-v2` (con ajuste)", t_new.get("lower", 0), t_new.get("to_1", 0),
                              t_new.get("to_le2", 0)]])
            w(f"Clústeres cuyo k sube en 1 frente al `sg-v2` del 27 (uniones de la migración que se deshacen): {rises}.")
            w("")

    attrib = None
    if args.build:
        rows = _build_cluster_accounts(args.build)
        glabel = group_labels(labels, v1, v2)
        attrib = attribute_clusters(rows, v1, v2, glabel)
        w(f"## 4. `{args.build}`: clústeres que bajan de k, por la etiqueta de la unión que los baja")
        w("")
        trs = sorted({t for v in attrib.values() for t in v if "→" in t})
        order = ["SAME", "sin etiqueta", "UNSURE", "DIFF"]
        out += md_table(["peor etiqueta de la unión", "clústeres que bajan de k", "llegan a k = 1", *trs],
                        [[e, attrib[e].get("total", 0), attrib[e].get("to_1", 0), *[attrib[e].get(t, 0) for t in trs]]
                         for e in order if e in attrib])
        w("Grupo de `sg-v2` que une identidades de `sg-v1` = su peor enlace nuevo directo (DIFF > UNSURE > sin "
          "etiqueta > SAME). Un clúster cuenta con la peor de las uniones que lo bajan.")
        w("")
    text = "\n".join(out).rstrip() + "\n"
    print(text)
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
    if args.json_out:
        slim = {k: {kk: vv for kk, vv in v.items() if kk not in ("new_links_list",)} for k, v in results.items()}
        Path(args.json_out).write_text(json.dumps({"results": slim, "attribution": attrib,
                                                   "sg_v1_identities": v1.counts["groups"]},
                                                  ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print(f"-- {time.perf_counter() - t0:.1f} s", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
