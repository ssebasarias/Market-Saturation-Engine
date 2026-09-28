"""Paso 6: lote de detalle para anotadores ciegos (anotador-pares, Opus; D-466) con el formato de pairs.json de
contact_sheet.py (A = listado consultado del clúster de la muestra, B = candidato; hasta 4 fotos de galería).

Entran: (1) todos los pares que el cribado marcó SAME / VARIANT / UNSURE; (2) todos los pares de las dos zonas de las
correcciones propuestas (GRAY_VISUAL con visual >= 0.93 y puesto visual <= 3; ACCEPT entre clústeres) aunque el
cribado los descartara; (3) un control de 40 pares descartados en el cribado con visual >= 0.85 (semilla fija).
El orden se baraja (semilla fija) y no lleva la etiqueta del cribado ni señales (D-193).
Uso: py p6_detalle.py <carpeta> <salida pairs.json> [--control N]
(los pares de otros lotes detalle*/pairs.json de la carpeta no se repiten)
"""
import json
import os
import random
import sys
from pathlib import Path

REPO = Path("C:/Users/guerr/Documents/market-saturation-engine")
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(Path(__file__).parent))
os.chdir(REPO)
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
import django  # noqa: E402

django.setup()
from saturation_engine.services import claude_labels as cl  # noqa: E402
from db import connect  # noqa: E402

WORK = Path(sys.argv[1])
OUT = Path(sys.argv[2])
CACHE = REPO / "raw_data" / "label_cache"
SEED = 2026092802
pares = json.loads((WORK / "out" / "pares.json").read_text(encoding="utf-8"))


def zone(p):
    v = p.get("vis") or 0
    rv = p.get("rank_visual_cp") or 0
    if p.get("band") == "GRAY" and p.get("reason") == "GRAY_VISUAL" and v >= 0.93 and 1 <= rv <= 3:
        return "top_visual"
    if p.get("band") == "ACCEPT":
        return "accept_fuera"
    return None


#: pares ya enviados en un lote de detalle anterior (detalle*/pairs.json de la carpeta): no se repiten
done = set()
for f in WORK.glob("detalle*/pairs.json"):
    if f.resolve() == OUT.resolve():
        continue
    done |= {x["pair_id"] for x in json.loads(f.read_text(encoding="utf-8"))["pairs"]}
N_CTRL = int(sys.argv[sys.argv.index("--control") + 1]) if "--control" in sys.argv else 40
pares = [p for p in pares if f"{min(p['pid_q'], p['pid_c'])}-{max(p['pid_q'], p['pid_c'])}" not in done]

pick, why = [], {}
for p in pares:
    k = (min(p["pid_q"], p["pid_c"]), max(p["pid_q"], p["pid_c"]))
    if p["label"] in ("SAME", "VARIANT", "UNSURE"):
        why.setdefault(k, set()).add("cribado_" + p["label"].lower())
    z = zone(p)
    if z:
        why.setdefault(k, set()).add(z)
    if k in why and k not in {x[0] for x in pick}:
        pick.append((k, p))
rng = random.Random(SEED)
ctrl = [p for p in pares if p["label"] == "DIFFERENT" and (p.get("vis") or 0) >= 0.85
        and (min(p["pid_q"], p["pid_c"]), max(p["pid_q"], p["pid_c"])) not in why]
for p in rng.sample(ctrl, min(N_CTRL, len(ctrl))):
    k = (min(p["pid_q"], p["pid_c"]), max(p["pid_q"], p["pid_c"]))
    why[k] = {"control_different"}
    pick.append((k, p))
rng.shuffle(pick)

pids = sorted({x for k, _ in pick for x in k})
conn = connect()
cur = conn.cursor()
cur.execute("""SELECT p.product_id, p.title, p.title_core, p.sale_price, p.supplier_id, s.name, p.url_image_s3
               FROM products p LEFT JOIN suppliers s ON s.supplier_id = p.supplier_id WHERE p.product_id = ANY(%s)""",
            [pids])
info = {r[0]: {"title": r[1], "title_core": r[2], "price": float(r[3]) if r[3] is not None else None,
               "supplier_id": r[4], "supplier_name": r[5], "image": r[6], "gallery": []} for r in cur.fetchall()}
cur.execute("SELECT product_id, url FROM product_images WHERE product_id = ANY(%s) ORDER BY product_id, position, id",
            [pids])
for pid, url in cur.fetchall():
    info[pid]["gallery"].append(url)
conn.rollback()
extras = cl.load_product_extras(pids)
jobs = cl.image_jobs({p: {"image": i["image"], "gallery": i["gallery"]} for p, i in info.items()}, gallery=4)
res = cl.download_images(jobs, CACHE, threads=4, progress=lambda m: print(m, flush=True))
paths = {}
for r in res:
    if r.ok:
        paths.setdefault(r.pid, []).append(str(r.path))
for p in paths:
    paths[p].sort(key=lambda s: (0 if s.endswith("main.jpg") else 1, s))


def side(pid):
    i = info[pid]
    ex = extras.get(pid, {})
    return {"pid": pid, "title": i["title"], "title_core": i["title_core"], "price": i["price"],
            "supplier_id": i["supplier_id"], "supplier_name": i["supplier_name"],
            "categories": ex.get("categories", []), "description": ex.get("description", ""),
            "image_paths": paths.get(pid, [])}


out = []
for (a, b), p in pick:
    q, c = p["pid_q"], p["pid_c"]
    out.append({"pair_id": f"{a}-{b}", "pid_a": q, "pid_b": c, "origin": "sobreparticion:detalle",
                "a": side(q), "b": side(c)})
OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(json.dumps({"pairs": out}, ensure_ascii=False, indent=1), encoding="utf-8")
(OUT.parent / "por_que.json").write_text(json.dumps({f"{a}-{b}": sorted(v) for (a, b), v in why.items()},
                                                     ensure_ascii=False, indent=0), encoding="utf-8")
from collections import Counter  # noqa: E402

print("pares", len(out), "fotos fallidas", sum(1 for r in res if not r.ok))
print(Counter(tuple(sorted(v)) for v in why.values()).most_common(12))
