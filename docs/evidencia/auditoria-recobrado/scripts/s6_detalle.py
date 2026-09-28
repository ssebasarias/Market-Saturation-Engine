"""Paso 6: pares marcados en el cribado -> pairs.json con el formato de contact_sheet.py (A = listado del ganador,
B = candidato), con hasta 4 fotos de galería por lado."""
import json
import os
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
IN = sys.argv[2] if len(sys.argv) > 2 else "notas_cribado.json"
OUT = sys.argv[3] if len(sys.argv) > 3 else "pairs_detalle.json"
CACHE = WORK / "img"
flags = json.loads((WORK / IN).read_text(encoding="utf-8"))
cands = json.loads((WORK / "candidatos.json").read_text(encoding="utf-8"))
by = {(x["rank_v2"], x["pid_c"]): x for x in cands}

todo = []
for f in flags:
    for pid in f.get("flag_pids", []) + f.get("flag_pids_manual", []):
        x = by.get((f["rank"], pid))
        if x is None:  # candidato añadido a mano después
            x = {"rank_v2": f["rank"], "pid_c": pid, "pid_w": f["pid_w"]}
        todo.append((f["rank"], x["pid_w"], pid))
pids = sorted({p for t in todo for p in t[1:]})
conn = connect()
cur = conn.cursor()
cur.execute("""SELECT p.product_id, p.title, p.sale_price, p.supplier_id, s.name, p.url_image_s3
               FROM products p LEFT JOIN suppliers s ON s.supplier_id = p.supplier_id WHERE p.product_id = ANY(%s)""", [pids])
info = {r[0]: {"title": r[1], "price": float(r[2]) if r[2] is not None else None, "supplier_id": r[3],
               "supplier_name": r[4], "image": r[5], "gallery": []} for r in cur.fetchall()}
cur.execute("SELECT product_id, url FROM product_images WHERE product_id = ANY(%s) ORDER BY product_id, position, id",
            [pids])
for pid, url in cur.fetchall():
    info[pid]["gallery"].append(url)
conn.rollback()
extras = cl.load_product_extras(pids)
jobs = cl.image_jobs({p: {"image": i["image"], "gallery": i["gallery"]} for p, i in info.items()}, gallery=4)
res = cl.download_images(jobs, CACHE, threads=4)
paths = {}
for r in res:
    if r.ok:
        paths.setdefault(r.pid, []).append(str(r.path))
for p in paths:
    paths[p].sort(key=lambda s: (0 if s.endswith("main.jpg") else 1, s))


def side(pid):
    i = info[pid]
    return {"title": i["title"], "price": i["price"], "supplier_id": i["supplier_id"],
            "supplier_name": i["supplier_name"], "categories": extras.get(pid, {}).get("categories"),
            "description": extras.get(pid, {}).get("description"), "image_paths": paths.get(pid, [])}


pairs = []
for rank, pw, pc in todo:
    a, b = min(pw, pc), max(pw, pc)
    pairs.append({"pair_id": f"{a}-{b}", "pid_a": pw, "pid_b": pc, "rank_v2": rank, "a": side(pw), "b": side(pc)})
(WORK / OUT).write_text(json.dumps({"pairs": pairs}, ensure_ascii=False, indent=1), encoding="utf-8")
print("pares", len(pairs), "fallidas", sum(1 for r in res if not r.ok))
