"""Entregables de la cabeza de un build con un token distintivo (df 2..K en el catálogo activo) compartido con un
listado activo PRODUCT de otra identidad sg-v2 en otro clúster del mismo build (el patrón Ceelike, H-536).
Solo lectura. Uso: py t3_marca_cabeza.py <out.json> [--build cv2.7] [--top 300] [--k 10]
"""
import json
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from db import SG, connect  # noqa: E402

OUT = Path(sys.argv[1])
B = sys.argv[sys.argv.index("--build") + 1] if "--build" in sys.argv else "cv2.7"
TOP = int(sys.argv[sys.argv.index("--top") + 1]) if "--top" in sys.argv else 300
K = int(sys.argv[sys.argv.index("--k") + 1]) if "--k" in sys.argv else 10
STOP = set("""para con sin por los las del una uno unos unas que mas muy tipo set kit combo pack unidad unidades
color colores negro negra blanco blanca rojo roja azul verde rosado rosada gris grande pequeno pequena mediano mediana
talla tallas nuevo nueva original originales calidad premium hombre mujer dama damas caballero nino nina ninos ninas
unisex producto productos marca estilo modelo diseno disenos x100 portatil recargable electrico electrica
inalambrico inalambrica universal profesional multifuncional mini super plus ultra full promo oferta""".split())
TOKEN = re.compile(r"[a-z0-9]+")


def tokens(title):
    s = unicodedata.normalize("NFKD", title or "").encode("ascii", "ignore").decode().lower()
    return {t for t in TOKEN.findall(s) if len(t) >= 4 and not t.isdigit() and t not in STOP}


conn = connect(timeout_s=600)
cur = conn.cursor()
cur.execute(
    """SELECT p.product_id, p.title, COALESCE(g.group_id, p.supplier_id), m.cluster_id
       FROM products p LEFT JOIN supplier_groups g ON g.supplier_id = p.supplier_id AND g.version = %s
       LEFT JOIN cluster_membership_v2 m ON m.product_id = p.product_id AND m.build_version = %s AND m.level = 'PRODUCT'
       WHERE p.is_active AND p.listing_kind = 'PRODUCT'""", [SG, B])
info, df, by_tok = {}, Counter(), defaultdict(list)
for pid, title, ident, cid in cur.fetchall():
    tk = tokens(title)
    info[pid] = (title, ident, cid)
    df.update(tk)
for pid, (title, ident, cid) in info.items():
    for t in tokens(title):
        if 2 <= df[t] <= K:
            by_tok[t].append(pid)
cur.execute(
    """SELECT w.rank_v2, w.cluster_id, m.product_id FROM winners_v2 w
       JOIN cluster_membership_v2 m ON m.cluster_id = w.cluster_id AND m.level = 'PRODUCT'
       WHERE w.build_version = %s AND w.is_deliverable AND w.rank_v2 <= %s ORDER BY w.rank_v2""", [B, TOP])
rows = cur.fetchall()
conn.rollback()
members = defaultdict(list)
rank_of = {}
for rank, cid, pid in rows:
    members[cid].append(pid)
    rank_of[cid] = rank
hits = []
for cid, pids in members.items():
    idents = {info[p][1] for p in pids if p in info}
    found = {}
    for p in pids:
        if p not in info:
            continue
        for t in tokens(info[p][0]):
            if not (2 <= df[t] <= K):
                continue
            for q in by_tok[t]:
                qt, qi, qc = info[q]
                if q in pids or qi in idents or qc == cid:
                    continue
                if q not in found or df[t] < df[found[q][0]]:
                    found[q] = (t, qt, qc, p)
    if found:
        hits.append({"rank_v2": rank_of[cid], "cluster_id": cid, "titulo": info[pids[0]][0] if pids[0] in info else "",
                     "otros": [{"pid": q, "token": v[0], "df": df[v[0]], "titulo": v[1], "cluster": v[2],
                                "desde": v[3]} for q, v in sorted(found.items(), key=lambda kv: df[kv[1][0]])][:6],
                     "n_otros": len(found)})
hits.sort(key=lambda h: h["rank_v2"])
# coseno visual (centroide SigLIP) de cada par (listado del entregable, otro): el token solo no dice el tipo de producto
pairs = sorted({(min(o["desde"], o["pid"]), max(o["desde"], o["pid"])) for h in hits for o in h["otros"]})
conn = connect(timeout_s=600)
cur = conn.cursor()
cur.execute(
    """SELECT u.a, u.b, 1 - (ea.embedding_visual <=> eb.embedding_visual)
       FROM unnest(%s::bigint[], %s::bigint[]) AS u(a, b)
       JOIN product_embeddings ea ON ea.product_id = u.a JOIN product_embeddings eb ON eb.product_id = u.b""",
    [[a for a, _ in pairs], [b for _, b in pairs]])
vis = {(a, b): float(v) for a, b, v in cur.fetchall()}
conn.rollback()
for h in hits:
    for o in h["otros"]:
        o["vis"] = vis.get((min(o["desde"], o["pid"]), max(o["desde"], o["pid"])))
    h["otros_vis_ge_0_7"] = [o for o in h["otros"] if o["vis"] is not None and o["vis"] >= 0.7]
res = {"build": B, "top": TOP, "K": K, "entregables_mirados": len(members), "con_token_compartido": len(hits),
       "con_token_compartido_y_visual_ge_0_7": sum(1 for h in hits if h["otros_vis_ge_0_7"]), "casos": hits}
OUT.write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
print(res["entregables_mirados"], "entregables;", res["con_token_compartido"], "con token raro compartido")
print(res["con_token_compartido_y_visual_ge_0_7"], "con token raro compartido y visual >= 0.7")
for h in hits:
    for o in h["otros_vis_ge_0_7"][:2]:
        print(h["rank_v2"], h["cluster_id"], (h["titulo"] or "")[:38], "|", o["token"], o["df"], round(o["vis"], 3),
              "|", o["pid"], o["titulo"][:38], "| cl", o["cluster"])
