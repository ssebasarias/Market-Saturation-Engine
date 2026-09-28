"""Paso 4: descarga las fotos (principal + 2 de galería) de ganadores y candidatos y arma las hojas de cribado.

Una hoja por ganador: fila 1 = fotos del ganador (W0..W2 de cada listado); debajo, la foto principal de cada
candidato con su índice. El texto (títulos, precios, similitudes) sale en cribado.txt.
"""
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
from PIL import Image, ImageDraw  # noqa: E402

WORK = Path(sys.argv[1])
CACHE = WORK / "img"
cands = json.loads((WORK / "candidatos.json").read_text(encoding="utf-8"))
recs = json.loads((WORK / "muestra.json").read_text(encoding="utf-8"))
pids = sorted({x["pid_c"] for x in cands} | {m["product_id"] for r in recs for m in r["members"]})

conn = connect()
cur = conn.cursor()
cur.execute("SELECT product_id, url_image_s3 FROM products WHERE product_id = ANY(%s)", [pids])
briefs = {pid: {"image": url, "gallery": []} for pid, url in cur.fetchall()}
cur.execute("SELECT product_id, url FROM product_images WHERE product_id = ANY(%s) ORDER BY product_id, position, id",
            [pids])
for pid, url in cur.fetchall():
    briefs[pid]["gallery"].append(url)
conn.rollback()

if "--no-download" not in sys.argv:
    jobs = cl.image_jobs(briefs, gallery=2)
    res = cl.download_images(jobs, CACHE, threads=4, progress=lambda m: print(m, flush=True))
    print("fallidas", sum(1 for r in res if not r.ok))

CELL = 260


def paste(im, dr, path, x0, y0, label):
    if path.exists():
        try:
            t = Image.open(path).convert("RGB")
            t.thumbnail((CELL - 6, CELL - 6))
            im.paste(t, (x0 + (CELL - t.width) // 2, y0 + (CELL - t.height) // 2))
        except Exception:
            dr.text((x0 + 10, y0 + 20), "ERR", fill=(255, 0, 0))
    else:
        dr.text((x0 + 10, y0 + 20), "SIN FOTO", fill=(255, 0, 0))
    dr.rectangle([x0, y0, x0 + CELL - 1, y0 + CELL - 1], outline=(0, 0, 0))
    dr.rectangle([x0, y0, x0 + 58, y0 + 16], fill=(255, 255, 0))
    dr.text((x0 + 3, y0 + 3), label, fill=(0, 0, 0))


SOLO = "--solo-manual" in sys.argv
sheets = WORK / ("cribado_manual" if SOLO else "cribado")
sheets.mkdir(exist_ok=True)
lines = []
by_cluster = {}
for x in cands:
    by_cluster.setdefault(x["cluster_id"], []).append(x)
for r in recs:
    cl_c = by_cluster.get(r["cluster_id"], [])
    if SOLO:
        cl_c = [x for x in cl_c if set(x["lanes"]) == {"manual"}]
        if not cl_c:
            continue
    cols = 5
    wrow = [(m["product_id"], n) for m in r["members"][:2] for n in ("main", "g1", "g2")]
    nrows_w = (len(wrow) + cols - 1) // cols
    nrows_c = (len(cl_c) + cols - 1) // cols
    im = Image.new("RGB", (CELL * cols, CELL * (nrows_w + nrows_c) + 30), (200, 200, 200))
    dr = ImageDraw.Draw(im)
    for i, (pid, n) in enumerate(wrow):
        paste(im, dr, CACHE / str(pid) / f"{n}.jpg", (i % cols) * CELL, (i // cols) * CELL, f"W{pid % 1000}{n[0]}")
    y_off = nrows_w * CELL + 30
    dr.text((10, nrows_w * CELL + 8), f"rank {r['rank_v2']} cluster {r['cluster_id']}  ^ ganador  v candidatos",
            fill=(0, 0, 0))
    for i, x in enumerate(cl_c):
        paste(im, dr, CACHE / str(x["pid_c"]) / "main.jpg", (i % cols) * CELL, y_off + (i // cols) * CELL, f"{'M' if SOLO else 'C'}{i}")
    path = sheets / f"r{r['rank_v2']:05d}.jpg"
    im.save(path, quality=85)
    lines.append(f"\n### rank {r['rank_v2']} ({r['stratum']}) cluster {r['cluster_id']} hoja {path.name}")
    for m in r["members"]:
        lines.append(f"  W {m['product_id']} sup {m['supplier_id']} | {m['title']} | {m['sale_price']}")
    for i, x in enumerate(cl_c):
        c = x["c"]
        lanes = ",".join(f"{k}{v['rank']}" for k, v in x["lanes"].items())
        s = x["sims"]
        f = lambda v: "-" if v is None else f"{v:.2f}"  # noqa: E731
        lines.append(f"  {'M' if SOLO else 'C'}{i} {x['pid_c']} sup {c.get('supplier_id')} | {c.get('title')} | {c.get('sale_price')} | "
                     f"vis {f(s['vis'])} bge {f(s['bge'])} | {lanes} | {c.get('listing_kind')}"
                     f"{'' if c.get('before_cut') else ' POST-CORTE'}")
(WORK / ("cribado_manual.txt" if SOLO else "cribado.txt")).write_text("\n".join(lines), encoding="utf-8")
print("hojas", len(recs))
