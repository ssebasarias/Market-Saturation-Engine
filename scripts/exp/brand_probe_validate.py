"""Validación de ``marca-v1`` frente a las sondas del buscador de Dropi con sesión (agente-marca, D-524).

Verdad de campo: las búsquedas «Clásica» (``mode == 'cls'``) de ``docs/evidencia/sonda-dropi-28/lote{1,2,4,5,7}*.json``,
contando identidades de proveedor ``sg-v2`` (la del candidato incluida), y los veredictos a mano del orquestador
(evidencia 2026-09-28-sonda-dropi-sesion §2 y cronología 14:36): 19 falsos únicos de los lotes 1–6, los 6 «saturados
por nombre» de la cabeza de ``cv2.8`` (lote 7) y los 28 únicos confirmados. Además, los casos fijos del dueño (28 sep):
los que nunca pueden subir de nivel y los que sí deben subir.

Cada candidato se mide como en producción: su clúster PRODUCT de ``--build`` (títulos, miembros y representante) o, si
no está en el build, el listado solo. Solo lectura. Escribe una tabla Markdown y un JSON.

Uso: py scripts/exp/brand_probe_validate.py --build cv2.8 --out docs/evidencia/competencia-marca/validacion-sondas
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

#: H-540 (19, lotes 1–6) + cronología 14:36 (6 «saturados por nombre» de la cabeza de cv2.8, lote 7; Ultrapods repetido).
FALSE_UNIQUE = {
    1306883: "Proyector astronauta", 1478125: "Mini shaver", 1453186: "Tapete antideslizante",
    2135468: "Bolso manos libres", 1867478: "Truly", 2050496: "Medias térmicas", 1919232: "Vacumterapia",
    2125196: "Ultrapods", 313938: "Mata cucarachas", 1862306: "Mini joyero", 2146601: "Rainbow Light",
    2130096: "Chao Canas", 2074881: "Ceelike", 448688: "Barra magnética cuchillos (IA)", 1642464: "Love Bombed",
    2098020: "Brasier reafirmante (IA)", 2196198: "Henna para cejas", 2240702: "Extractor de golpes",
    2053992: "Shampoo en barra",
    1790358: "Glicinato de magnesio (l7)", 2188255: "Remolacha (l7)", 2205377: "Colon clean (l7)",
    1987829: "G-Shock (l7)", 604375: "Azúcar glow (l7)",
}
#: Marcas o nombres propios entre los falsos únicos (la medida por marca solo aspira a estos).
BRANDED = {1867478, 2146601, 2074881, 1642464, 2125196, 1987829, 1478125, 2130096, 2205377, 604375}
#: H-541: únicos confirmados por nombre y foto.
CONFIRMED_UNIQUE = {
    256322: "Mammoth", 2181660: "Colla Smile", 2137858: "umex Bálsamo", 2222301: "Serum NAD+ Peptide",
    1891878: "Faja Vitality", 2023726: "DermaMag", 2098795: "Alpha Bites", 2151741: "Glizen",
    973647: "Gorra Travel Hair", 1084719: "KE-MA", 2103724: "Colvid", 2217542: "Gummies Soursop",
    1085004: "Magnesio + ashwagandha", 1744080: "Base Serum 10",
    1944096: "Filtro acuario", 932016: "Lector código de barras", 1929226: "Extensión multicarga",
    2054923: "Tirador de mano", 1562046: "Esqueleto humano", 1671237: "Arepera 6 puestos",
    1723556: "Pato dispensador palillos", 2208962: "Tiras colorantes x10", 1342992: "Rompecabezas metal",
    2004308: "Masilla de hierro", 618148: "Espejo joyero LED", 1871450: "Vaso snack dúo", 2039946: "Spray de algas",
    1920577: "Cortador de cerámica",
}
#: Casos fijos del dueño (orquestador, 28 sep): ninguno puede subir de nivel por marca o concepto.
OWNER_PROTECT = {
    1941117: "Bolsa agua térmica cólicos peluche", 1992320: "Bolsa térmica cólicos peluche",
    2146201: "Bolsa térmica cólicos peluche Stitch", 2147882: "Peluche Stitch bolsa agua caliente cólicos",
    1891878: "Faja piernas hinchadas Vitality", 2023726: "DermaMag spray de magnesio", 1871450: "Vaso snack dúo",
    1944096: "Filtro silencioso acuario",
}
#: … y estos sí deben subir.
OWNER_RAISE = {1867478: "Truly", 2146601: "Rainbow Light", 2125196: "Ultrapods", 1987829: "G-Shock"}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", default="cv2.8")
    ap.add_argument("--glob", default="docs/evidencia/sonda-dropi-28/lote[12457]*.json")
    ap.add_argument("--out", required=True, help="prefijo de salida (.md y .json)")
    ap.add_argument("--tau", type=float, default=None)
    a = ap.parse_args()

    import django

    django.setup()
    from saturation_engine.services import supplier_identity as si
    from saturation_engine.services.winners_v2 import brand_search as bs

    queries = []
    for f in sorted(glob.glob(str(ROOT / a.glob))):
        queries += [q for q in json.load(open(f, encoding="utf-8")) if q.get("mode") == "cls" and not q.get("err")]
    by_pid: dict[int, list] = {}
    for q in queries:
        by_pid.setdefault(int(q["pid"]), []).append(q)
    pids = sorted(set(by_pid) | set(OWNER_PROTECT) | set(OWNER_RAISE) | set(CONFIRMED_UNIQUE) | set(FALSE_UNIQUE))

    group = si.load_group_map("sg-v2")
    ident = lambda s: group.get(int(s), int(s)) if s is not None else None  # noqa: E731
    rows = bs._rows("SELECT product_id, supplier_id, title FROM products WHERE product_id = ANY(%s)", [pids])
    prod = {int(p): (s, t) for p, s, t in rows}
    mem = bs._rows("""SELECT m.product_id, m.cluster_id, c.canonical_title, rp.title, c.representative_product_id,
                             w.n_suppliers, w.gate_passed, w.sat_view_m, w.concept_suppliers, w.concept_level,
                             w.concept_queries, w.concept_breakdown, w.brand_phrase, w.brand_suppliers
                      FROM cluster_membership_v2 m JOIN clusters_v2 c ON c.cluster_id = m.cluster_id
                      LEFT JOIN products rp ON rp.product_id = c.representative_product_id
                      LEFT JOIN winners_v2 w ON w.cluster_id = c.cluster_id AND w.build_version = m.build_version
                      WHERE m.build_version = %s AND m.level = 'PRODUCT' AND m.product_id = ANY(%s)""", [a.build, pids])
    info = {int(r[0]): r[1:] for r in mem}
    cids = sorted({int(r[1]) for r in mem})
    members: dict[int, list[int]] = {}
    for p, c in bs._rows("SELECT product_id, cluster_id FROM cluster_membership_v2 WHERE build_version = %s AND "
                         "level = 'PRODUCT' AND cluster_id = ANY(%s)", [a.build, cids]):
        members.setdefault(int(c), []).append(int(p))

    targets = {}
    for pid in pids:
        if pid in info:
            cid, ct, rt, rep = info[pid][0], info[pid][1], info[pid][2], info[pid][3]
            targets[pid] = ([t for t in (rt, ct) if t], members.get(int(cid), [pid]), rep)
        elif pid in prod:
            targets[pid] = ([prod[pid][1]], [pid], pid)
    cfg = dict(bs.BRAND_V1)
    if a.tau is not None:
        cfg["tau"] = a.tau
    res, run_info = bs.measure_targets(targets, cfg, identity_version="sg-v2", progress=print)

    def level(i):
        if i is None:
            return "—"
        gate, vm = i[5], i[6]
        return ("descartable" if not gate else "muy_baja" if vm == 1 else "baja" if vm == 2
                else "media" if vm in (3, 4) else "alta")

    out = []
    for pid in pids:
        own = ident(prod.get(pid, (None,))[0])
        qs = by_pid.get(pid, [])
        truth = None
        qtxt = ""
        if qs:
            q = qs[0]
            ids = {ident(r[1]) for r in q["rows"] if r[1] is not None} | ({own} if own is not None else set())
            truth, qtxt = len(ids), q["q"]
        i = info.get(pid)
        r = res.get(pid) or {"phrase": None, "suppliers": None, "breakdown": {}}
        bd = r["breakdown"] or {}
        cbd = (i[10] if i else None) or {}
        cbd = json.loads(cbd) if isinstance(cbd, str) else cbd
        lv = level(i)
        floor = bs.level_floor(r["suppliers"], cfg)
        rank = {"muy_baja": 0, "baja": 1, "media": 2, "alta": 3, "descartable": 4}
        raised = bool(i and lv in rank and floor and lv != "descartable" and rank[floor] > rank[lv])
        out.append({
            "pid": pid, "title": (prod.get(pid, (None, "?"))[1] or "")[:60], "query": qtxt, "dropi_ident": truth,
            "in_build": i is not None, "n_suppliers": i[4] if i else None, "level": lv,
            "brand_phrase": r["phrase"], "brand_suppliers": r["suppliers"],
            "brand_lexical": bd.get("lexical_suppliers"), "brand_coherent": bd.get("coherent_suppliers"),
            "use_needed": bd.get("use_needed"), "use_blocked": bd.get("use_blocked"),
            "raised": raised, "level_with_brand": floor if raised else lv,
            "concept_suppliers": i[7] if i else None, "concept_level": i[8] if i else None,
            "concept_queries": (json.loads(i[9]) if isinstance(i[9], str) else i[9]) if i else None, "concept_use_mismatch": cbd.get("use_mismatch"),
            "false_unique": FALSE_UNIQUE.get(pid), "branded": pid in BRANDED,
            "confirmed_unique": CONFIRMED_UNIQUE.get(pid), "owner_protect": OWNER_PROTECT.get(pid),
            "owner_raise": OWNER_RAISE.get(pid),
        })

    def ge3(x):
        return x is not None and x >= 3

    fu = [o for o in out if o["false_unique"]]
    fub = [o for o in fu if o["branded"]]
    cu = [o for o in out if o["confirmed_unique"]]
    summ = {
        "build": a.build, "tau": cfg["tau"], "run": run_info,
        "a_false_unique_brand_ge3": f"{sum(ge3(o['brand_suppliers']) for o in fu)}/{len(fu)}",
        "a_false_unique_branded_brand_ge3": f"{sum(ge3(o['brand_suppliers']) for o in fub)}/{len(fub)}",
        "a_false_unique_concept_ge3": f"{sum(ge3(o['concept_suppliers']) for o in fu)}/{len(fu)}",
        "b_confirmed_brand_le2": f"{sum(not ge3(o['brand_suppliers']) for o in cu)}/{len(cu)}",
        "b_confirmed_concept_le2": f"{sum(not ge3(o['concept_suppliers']) for o in cu)}/{len(cu)}",
        "owner_protect_not_raised": f"{sum(not o['raised'] for o in out if o['owner_protect'])}/"
                                    f"{sum(1 for o in out if o['owner_protect'])}",
        "owner_raise_ge3": f"{sum(ge3(o['brand_suppliers']) for o in out if o['owner_raise'])}/"
                           f"{sum(1 for o in out if o['owner_raise'])}",
        "owner_raise_raised": f"{sum(o['raised'] for o in out if o['owner_raise'])}/"
                              f"{sum(1 for o in out if o['owner_raise'])}",
    }
    # agreement with Dropi on the name queries: the brand count vs the Dropi identities, when the phrase is the query
    named = [o for o in out if o["brand_phrase"] and o["dropi_ident"] is not None
             and o["brand_phrase"].replace("-", "").replace(" ", "") == (o["query"] or "").replace("-", "").replace(" ", "")]
    summ["same_phrase_as_dropi_query"] = len(named)
    summ["same_phrase_within_30pct"] = sum(1 for o in named if abs(o["brand_suppliers"] - o["dropi_ident"])
                                           <= 0.3 * max(o["dropi_ident"], 1))

    Path(a.out + ".json").write_text(json.dumps({"summary": summ, "cases": out}, ensure_ascii=False, indent=1,
                                                default=str), encoding="utf-8")

    def cell(x):
        return "—" if x is None or x == "" else str(x)

    def table(rows, title):
        lines = [f"### {title}", "", "| product | título | Dropi «Clásica» (identidades) | k build | nivel | frase marca-v1 | "
                 "marca (léxico → coherente → con uso) | nivel con marca | concepto (nivel; uso distinto) |",
                 "|---:|---|---|---:|---|---|---|---|---|"]
        for o in rows:
            q = f"«{o['query']}» {o['dropi_ident']}" if o["query"] else "—"
            b = (f"{cell(o['brand_lexical'])} → {cell(o['brand_coherent'])} → **{cell(o['brand_suppliers'])}**"
                 if o["brand_phrase"] else "sin nombre")
            if o["use_needed"]:
                b += f" (uso: {', '.join(o['use_needed'])})"
            lvw = o["level_with_brand"] + (" ↑" if o["raised"] else "")
            c = (f"{cell(o['concept_suppliers'])} ({cell(o['concept_level'])}"
                 + ("; **uso distinto**" if o["concept_use_mismatch"] else "") + ")") if o["concept_suppliers"] else "—"
            lines.append(f"| {o['pid']} | {o['title'].replace('|', '/')} | {q} | {cell(o['n_suppliers'])} | {o['level']} | "
                         f"{cell(o['brand_phrase'])} | {b} | {lvw} | {c} |")
        return lines + [""]

    md = [f"# Validación de marca-v1 frente a las sondas de Dropi (`{a.build}`, τ = {cfg['tau']})", "",
          "Generado por `scripts/exp/brand_probe_validate.py`; no editado a mano.", "",
          "## Resumen", "", "```", json.dumps(summ, ensure_ascii=False, indent=1, default=str), "```", ""]
    md += table([o for o in out if o["owner_raise"]], "Casos del dueño que deben subir (Truly, Rainbow Light, Ultrapods, "
                                                      "G-Shock)")
    md += table([o for o in out if o["owner_protect"]], "Casos del dueño que nunca pueden subir")
    md += table(fu, f"Falsos únicos ({len(fu)}; con marca o nombre propio: {len(fub)})")
    md += table(cu, f"Únicos confirmados ({len(cu)})")
    rest = [o for o in out if not (o["false_unique"] or o["confirmed_unique"] or o["owner_protect"] or o["owner_raise"])]
    md += table(rest, f"Resto de consultas «Clásica» sin veredicto ({len(rest)})")
    Path(a.out + ".md").write_text("\n".join(md), encoding="utf-8")
    print(json.dumps(summ, ensure_ascii=False, indent=1, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
