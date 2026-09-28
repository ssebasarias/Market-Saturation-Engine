"""Paso 4: fotos (principal + 2 de galería de los listados consultados; principal y 1 de galería de cada candidato) y
hojas de cribado, una por clúster de la muestra: fila(s) de arriba = el clúster (Q), debajo = candidatos (C<i>, foto
principal y, a su derecha, su primera foto de galería). El texto (títulos, precios, carriles, decisión del build y
etiquetas previas) va en cribado.txt. Caché de fotos: raw_data/label_cache (la de los lotes de etiquetas).
Uso: py p4_fotos.py <carpeta> [--no-download]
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
CACHE = REPO / "raw_data" / "label_cache"
data = json.loads((WORK / "muestra.json").read_text(encoding="utf-8"))
cands = json.loads((WORK / "candidatos.json").read_text(encoding="utf-8"))
only = None
if "--only" in sys.argv:
    only = {int(x) for x in sys.argv[sys.argv.index("--only") + 1].split(",")}
recs = [r for r in data["clusters"] if only is None or r["cluster_id"] in only]
qpids = {p for r in recs for p in r["query_members"][:2]} | {p for r in recs for p in r["query_members"][:1]}
cpids = {x["pid_c"] for x in cands if only is None or x["cluster_id"] in only}
pids = sorted(qpids | cpids)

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
    jobs = [j for j in cl.image_jobs({p: b for p, b in briefs.items() if p in qpids}, gallery=2)]
    jobs += [j for j in cl.image_jobs({p: b for p, b in briefs.items() if p in cpids and p not in qpids}, gallery=1)]
    res = cl.download_images(jobs, CACHE, threads=4, progress=lambda m: print(m, flush=True))
    print("fallidas", sum(1 for r in res if not r.ok))

CELL = 240


def paste(im, dr, path, x0, y0, label, color=(255, 255, 0)):
    if path.exists():
        try:
            t = Image.open(path).convert("RGB")
            t.thumbnail((CELL - 6, CELL - 6))
            im.paste(t, (x0 + (CELL - t.width) // 2, y0 + (CELL - t.height) // 2))
        except Exception:
            dr.text((x0 + 10, y0 + 20), "ERR", fill=(255, 0, 0))
    else:
        dr.text((x0 + 10, y0 + 40), "SIN FOTO", fill=(255, 0, 0))
    dr.rectangle([x0, y0, x0 + CELL - 1, y0 + CELL - 1], outline=(0, 0, 0))
    dr.rectangle([x0, y0, x0 + 46, y0 + 16], fill=color)
    dr.text((x0 + 3, y0 + 3), label, fill=(0, 0, 0))


def f2(v):
    return "-" if v is None else f"{v:.2f}"


sheets = WORK / "cribado"
sheets.mkdir(exist_ok=True)
lines = []
by_cluster = {}
for x in cands:
    by_cluster.setdefault(x["cluster_id"], []).append(x)
for r in recs:
    cc = sorted(by_cluster.get(r["cluster_id"], []), key=lambda x: (x["best_rank"], x["pid_c"]))
    cols = 6
    qrow = [(pid, n) for pid in r["query_members"][:2] for n in ("main", "g1", "g2")]
    nrows_q = (len(qrow) + cols - 1) // cols
    ncells_c = 2 * len(cc)
    nrows_c = (ncells_c + cols - 1) // cols
    im = Image.new("RGB", (CELL * cols, CELL * (nrows_q + nrows_c) + 28), (200, 200, 200))
    dr = ImageDraw.Draw(im)
    for i, (pid, n) in enumerate(qrow):
        paste(im, dr, CACHE / str(pid) / f"{n}.jpg", (i % cols) * CELL, (i // cols) * CELL, f"Q{i // 3}{n[0]}",
              (120, 200, 255))
    y_off = nrows_q * CELL + 28
    dr.text((10, nrows_q * CELL + 8), f"{r['stratum']} cluster {r['cluster_id']}  ^ clúster  v candidatos (principal, galería)",
            fill=(0, 0, 0))
    for i, x in enumerate(cc):
        for j, n in enumerate(("main", "g1")):
            k = 2 * i + j
            paste(im, dr, CACHE / str(x["pid_c"]) / f"{n}.jpg", (k % cols) * CELL, y_off + (k // cols) * CELL,
                  f"C{i}{'' if j == 0 else 'g'}")
    path = sheets / f"{r['stratum']}_{r['cluster_id']}.jpg"
    im.save(path, quality=82)
    lines.append(f"\n### {r['stratum']} cluster {r['cluster_id']} ({r['n_listings']} listados, {r['n_suppliers']} "
                 f"identidades) «{r['canonical_title']}» hoja {path.name}")
    mem = {m["product_id"]: m for m in r["members"]}
    for i, pid in enumerate(r["query_members"]):
        m = mem[pid]
        lines.append(f"  Q{i} {pid} ident {m['identity']} | {m['title']} | {m['sale_price']}")
    for i, x in enumerate(cc):
        c = x["c"]
        lanes = ",".join(f"{k}{v['rank']}" for k, v in x["lanes"].items())
        s = x["sims"]
        d = x["decision"] or {}
        labs = ";".join(f"{l['label']}:{l['labeled_by']}" for l in x["labels"])
        lines.append(
            f"  C{i} {x['pid_c']} q={x['pid_q']} ident {c.get('identity')}{'*' if x['ident_c_in_cluster'] else ''} | "
            f"{c.get('title')} | {c.get('sale_price')} | vis {f2(s.get('vis'))} bge {f2(s.get('bge'))} "
            f"mini {f2(s.get('minilm'))} | {lanes} | {d.get('band', 'sin-par')}/{d.get('reason', '')} "
            f"p={f2(d.get('p_same'))} | cl {x['cluster_c']} n={(x['cluster_c_info'] or {}).get('n_listings')}"
            f"{' | ETIQ ' + labs if labs else ''}")
(WORK / "cribado.txt").write_text("\n".join(lines), encoding="utf-8")
print("hojas", len(recs))
