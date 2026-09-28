"""Paso 3: muestra revisada a mano de las fusiones nuevas de cada variante (¿mismo artículo?), para anotadores ciegos
(anotador-pares, protocolo D-466 / D-193: sin señales, sin variante, orden barajado).

Para cada variante V y su referencia R (lo que ya une ``bands-v5``; para C2, lo que ya une C1): los clústeres de V que
juntan >= 2 clústeres de R son «fusiones nuevas». Se eligen fusiones al azar (semilla fija, uniforme por fusión, no
por par: una fusión grande no domina) y en cada una un par al azar de listados de dos partes distintas y de
**identidades distintas** (sg-v2). En A1 (uniones obligatorias) se evita el propio par etiquetado o juzgado: se mide si
el *resto* de los dos clústeres es el mismo artículo (la unión por etiqueta no cuenta como acierto propio). Se
excluyen los pares que ya tienen etiqueta. Más los pares de Ceelike (H-536) entre clústeres distintos.

Uso: py h1_muestra.py <W> <salida pairs.json> [--sin-fotos] [--plan V:R:N,...] [--not-in V] [--skip por_que.json]
     [--no-ceelike] [--intra N]
Los ``pairs.json`` no se versionan (descripciones de proveedores, a veces con teléfonos): se guardan en la carpeta de
trabajo; ``por_que.json`` y ``muestra-meta.json`` van junto a las etiquetas en ``enlace-clustering/revision*/``.
"""
import json
import random
import sys
from collections import Counter
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from sim import Data  # noqa: E402

from saturation_engine.services.clustering_v2.config import BANDS_CONFIGS, CLUSTER_V1  # noqa: E402

W, OUT = Path(sys.argv[1]), Path(sys.argv[2])
SEED = 2026092811
V5 = BANDS_CONFIGS["bands-v5"]
ML = {"mode": "post", "reasons": ["HUMAN_SAME", "HUMAN_VARIANT", "JUDGE_SAME"]}
OBS_R = {"denominator": "observed", "observed_bands": ["REJECT"]}
C1B = {**V5, "attach_accepted": {**V5["attach_accepted"], "max_source_size": 5}}
C2B = {**V5, "attach_accepted": {**V5["attach_accepted"], "max_source_size": 200}}
CFG = {
    "v5": ({**CLUSTER_V1}, V5),
    "A1": ({**CLUSTER_V1, "must_link": ML}, V5),
    "C1": ({**CLUSTER_V1}, C1B),
    "C2": ({**CLUSTER_V1}, C2B),
    "B3": ({**CLUSTER_V1, "linkage": {**OBS_R, "min_coverage": 0.5}}, V5),
    "B4": ({**CLUSTER_V1, "linkage": {**OBS_R, "min_coverage": 0.75}}, V5),
    "A3": ({**CLUSTER_V1, "must_link": {**ML, "exclude_from_linkage": True}}, V5),
}
PLAN = [("A1", "v5", 40), ("C1", "v5", 40), ("C2", "C1", 25), ("B3", "v5", 30), ("B4", "v5", 30)]
# segundo lote: --plan A3:v5:30 --not-in A1 --skip <por_que.json del primero> [--no-ceelike]
if "--plan" in sys.argv:
    PLAN = [(x.split(":")[0], x.split(":")[1], int(x.split(":")[2]))
            for x in sys.argv[sys.argv.index("--plan") + 1].split(",")]
NOT_IN = sys.argv[sys.argv.index("--not-in") + 1] if "--not-in" in sys.argv else None
SKIP = set()
if "--skip" in sys.argv:
    SKIP = {tuple(int(x) for x in k.split("-"))
            for k in json.loads(Path(sys.argv[sys.argv.index("--skip") + 1]).read_text(encoding="utf-8"))}
NEED = {v for v, r, _ in PLAN} | {r for v, r, _ in PLAN} | ({NOT_IN} if NOT_IN else set()) | {"v5"}
CFG["cv2.8"] = ({**CLUSTER_V1}, BANDS_CONFIGS["bands-v4pg"])
CFG = {k: v for k, v in CFG.items() if k in NEED}
CEELIKE = [1935096, 2030744, 2036460, 2092953, 2074881, 2099543]

D = Data(W)
labels = {name: D.run(c, b)[0] for name, (c, b) in CFG.items()}
np.savez(W / "particiones.npz", **labels)
lab_json = json.loads((W / "etiquetas.json").read_text(encoding="utf-8"))
labelled = {(min(x["pid_a"], x["pid_b"]), max(x["pid_a"], x["pid_b"])) for x in lab_json}
mlm = np.isin(D.d["reason_s"], ML["reasons"])
must = {(min(a, b), max(a, b)) for a, b in zip(D.d["na"][mlm].tolist(), D.d["nb"][mlm].tolist())}
rng = random.Random(SEED)


def events(v, r):
    """{cluster de V: {cluster de R: [nodos]}} para los clústeres de V que juntan >= 2 de R."""
    lv, lr = labels[v], labels[r]
    pairs = np.unique(np.c_[lv, lr], axis=0)
    multi = {int(c) for c, k in Counter(pairs[:, 0].tolist()).items() if k > 1}
    idx = np.flatnonzero(np.isin(lv, list(multi)))
    out: dict = {}
    for node in idx.tolist():
        out.setdefault(int(lv[node]), {}).setdefault(int(lr[node]), []).append(node)
    return out


picked: dict = {}  # (pid_a, pid_b) -> set of origins
stats = {}
for v, r, n_want in PLAN:
    ev = events(v, r)
    if NOT_IN:  # solo las fusiones que la otra variante no hace (sus dos partes no quedan juntas en NOT_IN)
        lo = labels[NOT_IN]
        ev = {c: parts for c, parts in ev.items()
              if len({int(lo[nodes[0]]) for nodes in parts.values()}) > 1}
    keys = sorted(ev)
    rng.shuffle(keys)
    got = 0
    for c in keys:
        if got >= n_want:
            break
        parts = list(ev[c].values())
        ok = None
        for _ in range(30):
            p1, p2 = rng.sample(range(len(parts)), 2)
            a, b = rng.choice(parts[p1]), rng.choice(parts[p2])
            if D.ident[a] == D.ident[b]:
                continue
            key = (min(int(D.pids[a]), int(D.pids[b])), max(int(D.pids[a]), int(D.pids[b])))
            if NOT_IN and labels[NOT_IN][a] == labels[NOT_IN][b]:
                continue
            if key in labelled or key in SKIP or (v in ("A1", "A3") and (min(a, b), max(a, b)) in must):
                continue
            ok = key
            break
        if ok is None:
            continue
        picked.setdefault(ok, set()).add(f"{v}>{r}")
        got += 1
    stats[f"{v}>{r}"] = {"merge_events": len(ev), "sampled": got}
    print(f"[{v} frente a {r}] {len(ev):,} fusiones nuevas; muestra {got}", flush=True)
# --intra N: línea base de pureza — N clústeres de la re-simulación de cv2.8 con >= 2 identidades (uniformes por
# clúster) y en cada uno un par al azar de listados de identidades distintas (lo que el enlace de siempre ya junta)
if "--intra" in sys.argv:
    n_want = int(sys.argv[sys.argv.index("--intra") + 1])
    base_lab = D.run({**CLUSTER_V1}, BANDS_CONFIGS["bands-v4pg"])[0]
    key = np.unique(base_lab * np.int64(10**9) + D.ident)
    nid = np.bincount((key // np.int64(10**9)).astype(np.int64), minlength=int(base_lab.max()) + 1)
    order = np.argsort(base_lab, kind="stable")
    bounds = np.searchsorted(base_lab[order], np.arange(len(nid) + 1))
    cands = [int(c) for c in np.flatnonzero(nid >= 2)]
    rng.shuffle(cands)
    got = 0
    for c in cands:
        if got >= n_want:
            break
        mem = order[bounds[c]:bounds[c + 1]].tolist()
        for _ in range(30):
            a, b = rng.sample(mem, 2)
            if D.ident[a] == D.ident[b]:
                continue
            k2 = (min(int(D.pids[a]), int(D.pids[b])), max(int(D.pids[a]), int(D.pids[b])))
            if k2 in labelled or k2 in SKIP or k2 in picked:
                continue
            picked.setdefault(k2, set()).add("intra_cv2.8")
            got += 1
            break
    stats["intra_cv2.8"] = {"clusters_ge2_identities": len(cands), "sampled": got}
    print(f"[intra cv2.8] {len(cands):,} clústeres con >= 2 identidades; muestra {got}", flush=True)
# Ceelike: pares entre clústeres distintos de v5 (la partición de cv2.9 sin enlace nuevo)
cn = D.node(CEELIKE)
for i in range(len(CEELIKE) if "--no-ceelike" not in sys.argv else 0):
    for j in range(i + 1, len(CEELIKE)):
        if labels["v5"][cn[i]] != labels["v5"][cn[j]] and D.ident[cn[i]] != D.ident[cn[j]]:
            key = (min(CEELIKE[i], CEELIKE[j]), max(CEELIKE[i], CEELIKE[j]))
            picked.setdefault(key, set()).add("ceelike")
stats["ceelike"] = sum(1 for v in picked.values() if "ceelike" in v)
items = sorted(picked.items())
rng.shuffle(items)
(OUT.parent).mkdir(parents=True, exist_ok=True)
(OUT.parent / "por_que.json").write_text(json.dumps({f"{a}-{b}": sorted(v) for (a, b), v in items}, indent=0),
                                        encoding="utf-8")
(OUT.parent / "muestra-meta.json").write_text(json.dumps({"seed": SEED, "plan": PLAN, "stats": stats}, indent=1),
                                              encoding="utf-8")
print(json.dumps(stats), "pares", len(items), flush=True)
if "--sin-fotos" in sys.argv:
    sys.exit(0)

# --- fotos y textos (como sobreparticion/scripts/p6_detalle.py) ------------------------------------------------------
import os  # noqa: E402

from db import REPO, connect  # noqa: E402
from saturation_engine.services import claude_labels as cl  # noqa: E402

CACHE = REPO / "raw_data" / "label_cache"
pids = sorted({x for k, _ in items for x in k})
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
paths: dict = {}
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


out = [{"pair_id": f"{a}-{b}", "pid_a": a, "pid_b": b, "origin": "enlace:revision", "a": side(a), "b": side(b)}
       for (a, b), _ in items]
OUT.write_text(json.dumps({"pairs": out}, ensure_ascii=False, indent=1), encoding="utf-8")
print("pares", len(out), "fotos fallidas", sum(1 for r in res if not r.ok), "listados sin foto",
      sum(1 for p in pids if not paths.get(p)))
