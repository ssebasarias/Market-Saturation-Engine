"""Volumen de la señal «token distintivo compartido» en cv2.8 (solo lectura, < 300 MB).

1. Tokens (misma normalización que t1_marca.py) de los listados del universo del build (membresía PRODUCT de cv2.8);
   df = número de esos listados con el token.
2. Pares de listados de distinto proveedor y distinto clúster que comparten un token con 2 <= df <= K.
3. Para esos pares: fila de pair_decisions de cv2.8 (banda, motivo) y coseno visual de candidate_pairs rv2.3.
Uso: py t2_marca_poblacion.py <out.json> [--k 10]
"""
import itertools
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from db import BUILD, PAIRS, connect  # noqa: E402

# misma normalización que t1_marca.py (copiada: t1 corre su análisis al importarse)
import re  # noqa: E402
import unicodedata  # noqa: E402

STOP = set("""para con sin por los las del una uno unos unas que mas muy tipo set kit combo pack unidad unidades
color colores negro negra blanco blanca rojo roja azul verde rosado rosada gris grande pequeno pequena mediano mediana
talla tallas nuevo nueva original originales calidad premium hombre mujer dama damas caballero nino nina ninos ninas
unisex producto productos marca estilo modelo diseno disenos x100 portatil recargable electrico electrica
inalambrico inalambrica universal profesional multifuncional mini super plus ultra full promo oferta""".split())
TOKEN = re.compile(r"[a-z0-9]+")


def tokens(title):
    s = unicodedata.normalize("NFKD", title or "").encode("ascii", "ignore").decode().lower()
    return {t for t in TOKEN.findall(s) if len(t) >= 4 and not t.isdigit() and t not in STOP}


OUT = Path(sys.argv[1])
K = int(sys.argv[sys.argv.index("--k") + 1]) if "--k" in sys.argv else 10
conn = connect(timeout_s=900)
cur = conn.cursor()
cur.execute(
    """SELECT m.product_id, m.cluster_id, p.supplier_id, p.title FROM cluster_membership_v2 m
       JOIN products p USING (product_id) WHERE m.build_version = %s AND m.level = 'PRODUCT'""", [BUILD])
prod = {}
df = Counter()
for pid, cid, sup, title in cur.fetchall():
    tk = tokens(title)
    df.update(tk)
    prod[pid] = (cid, sup, tk)
by_tok = defaultdict(list)
for pid, (cid, sup, tk) in prod.items():
    for t in tk:
        if 2 <= df[t] <= K:
            by_tok[t].append(pid)
pairs = {}
for t, pids in by_tok.items():
    for a, b in itertools.combinations(sorted(pids), 2):
        ca, sa, _ = prod[a]
        cb, sb, _ = prod[b]
        if sa != sb and ca != cb:
            key = (a, b)
            if key not in pairs or df[t] < df[pairs[key]]:
                pairs[key] = t
keys = sorted(pairs)
res_rows = {}
for i in range(0, len(keys), 50000):
    chunk = keys[i:i + 50000]
    cur.execute(
        """SELECT u.a, u.b, d.band, d.reason, cp.visual_cos
           FROM unnest(%s::bigint[], %s::bigint[]) AS u(a, b)
           LEFT JOIN pair_decisions d ON d.pid_a = u.a AND d.pid_b = u.b AND d.build_version = %s
           LEFT JOIN candidate_pairs cp ON cp.pid_a = u.a AND cp.pid_b = u.b AND cp.build_version = %s""",
        [[k[0] for k in chunk], [k[1] for k in chunk], BUILD, PAIRS])
    for a, b, band, reason, vis in cur.fetchall():
        res_rows[(a, b)] = (band, reason, vis)
conn.rollback()
stat = Counter()
clusters_touched = set()
for k in keys:
    band, reason, vis = res_rows.get(k, (None, None, None))
    vb = "sin_par" if band is None else ("vis>=0.7" if vis is not None and vis >= 0.7 else "vis<0.7_o_sin")
    stat[(band or "no_recuperado", reason or "-", vb)] += 1
    if band in ("GRAY", "REJECT") and vis is not None and vis >= 0.7:
        clusters_touched.add(prod[k[0]][0])
        clusters_touched.add(prod[k[1]][0])
res = {"build": BUILD, "K": K, "tokens_df_2_K": sum(1 for t, n in df.items() if 2 <= n <= K),
       "pares_distinto_proveedor_y_clúster": len(keys),
       "por_banda": {"|".join(k): v for k, v in stat.most_common(40)},
       "gray_o_reject_vis_ge_0_7": sum(v for (b, r, vb), v in stat.items() if b in ("GRAY", "REJECT") and vb == "vis>=0.7"),
       "clusteres_tocados_gray_reject_vis_ge_0_7": len(clusters_touched)}
OUT.write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
print(json.dumps(res, indent=1, ensure_ascii=False))
