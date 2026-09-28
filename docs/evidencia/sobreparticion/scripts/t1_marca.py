"""Señal «marca o token distintivo compartido» (encargo del orquestador, caso Ceelike H-536; pariente de D-402).

Para cada par etiquetado: tokens normalizados de los dos títulos crudos (minúsculas, sin tildes, alfanuméricos, >= 4
caracteres, no solo dígitos, fuera de una lista corta de palabras vacías); frecuencia de documento (df) = número de
listados activos cuyo título contiene el token; ``df_min`` = la menor df entre los tokens compartidos (None si no
comparten ninguno). Precisión de «comparten un token con df <= K» por K, con y sin apoyo visual, en dos conjuntos
independientes: (A) las 2,658 etiquetas CLAUDE ya importadas (pair_labels) y (B) las 383 del detalle ciego de la
sobre-partición (no importadas). Solo lectura; < 150 MB.
Uso: py t1_marca.py <carpeta de trabajo> <out.json>
"""
import csv
import json
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from db import connect  # noqa: E402

WORK = Path(sys.argv[1])
OUT = Path(sys.argv[2])
STOP = set("""para con sin por los las del una uno unos unas que mas muy tipo set kit combo pack unidad unidades
color colores negro negra blanco blanca rojo roja azul verde rosado rosada gris grande pequeno pequena mediano mediana
talla tallas nuevo nueva original originales calidad premium hombre mujer dama damas caballero nino nina ninos ninas
unisex producto productos marca estilo modelo diseno disenos x100 portatil recargable electrico electrica
inalambrico inalambrica universal profesional multifuncional mini super plus ultra full promo oferta""".split())
TOKEN = re.compile(r"[a-z0-9]+")


def norm(s):
    return unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()


def tokens(title):
    return {t for t in TOKEN.findall(norm(title)) if len(t) >= 4 and not t.isdigit() and t not in STOP}


conn = connect(timeout_s=600)
cur = conn.cursor()
cur.execute("SELECT product_id, title FROM products WHERE is_active")
titles = {}
df = Counter()
for pid, t in cur.fetchall():
    tk = tokens(t)
    titles[pid] = tk
    df.update(tk)

# (A) etiquetas CLAUDE existentes, con coseno visual y bge de rv2.3 cuando el par está en candidate_pairs
etq = json.loads((WORK / "etiquetas.json").read_text(encoding="utf-8"))
A = [{"a": r["pid_a"], "b": r["pid_b"], "label": r["label"], "vis": r.get("visual_cos"), "bge": r.get("title_cos_bge"),
      "origin": r.get("origin")} for r in etq]
# títulos de productos inactivos etiquetados (no están en el diccionario)
missing = sorted({x for r in A for x in (r["a"], r["b"]) if x not in titles})
if missing:
    cur.execute("SELECT product_id, title FROM products WHERE product_id = ANY(%s)", [missing])
    for pid, t in cur.fetchall():
        titles[pid] = tokens(t)
conn.rollback()
# (B) detalle ciego de la sobre-partición
pares = {f"{min(p['pid_q'], p['pid_c'])}-{max(p['pid_q'], p['pid_c'])}": p
         for p in json.loads((WORK / "out" / "pares.json").read_text(encoding="utf-8"))}
B = []
for f in sorted(WORK.glob("detalle*/labels-part*.csv")):
    with open(f, encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            p = pares.get(r["pair_id"], {})
            a, b = (int(x) for x in r["pair_id"].split("-"))
            B.append({"a": a, "b": b, "label": r["label"], "vis": p.get("vis"), "bge": p.get("bge"), "origin": "sobre"})


def feat(r):
    ta, tb = titles.get(r["a"], set()), titles.get(r["b"], set())
    shared = ta & tb
    if not shared:
        return None, []
    m = min(df[t] for t in shared)
    return m, sorted(shared, key=lambda t: df[t])[:3]


def table(rows, name):
    out = {}
    for K in (3, 5, 10, 20, 50, 100):
        for vmin in (None, 0.6, 0.7, 0.8):
            c = Counter()
            ex = defaultdict(list)
            for r in rows:
                m, sh = feat(r)
                if m is None or m > K:
                    continue
                if vmin is not None and (r["vis"] is None or r["vis"] < vmin):
                    continue
                lab = "P" if r["label"] in ("SAME", "VARIANT") else ("U" if r["label"] == "UNSURE" else "N")
                c[lab] += 1
                if lab == "N" and len(ex["N"]) < 6:
                    ex["N"].append(f"{r['a']}-{r['b']}:{','.join(sh)}")
            n = c["P"] + c["N"]
            out[f"df<={K}|vis>={vmin}"] = {"P": c["P"], "N": c["N"], "U": c["U"],
                                             "precision": round(c["P"] / n, 3) if n else None, "ej_N": ex["N"]}
    # recobrado: de los positivos del conjunto, cuántos comparten un token raro
    pos = [r for r in rows if r["label"] in ("SAME", "VARIANT")]
    rec = {K: sum(1 for r in pos if (feat(r)[0] or 10**9) <= K) for K in (5, 10, 20, 50)}
    return {"n": len(rows), "positivos": len(pos), "recobrado_positivos_por_K": rec, "tabla": out}


ce = [r for r in B if r["a"] in (1935096, 2030744, 2036460, 2092953, 2074881, 2099543)]
res = {"df_ceelike": df.get("ceelike"), "df_nanohydroxyapatite": df.get("nanohydroxyapatite"),
       "A_etiquetas_claude": table(A, "A"), "B_sobreparticion": table(B, "B")}
OUT.write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
for k in ("A_etiquetas_claude", "B_sobreparticion"):
    t = res[k]
    print(k, "n", t["n"], "positivos", t["positivos"], "recobrado", t["recobrado_positivos_por_K"])
    for key, v in t["tabla"].items():
        if v["P"] + v["N"]:
            print("  ", key, v["P"], v["N"], v["U"], v["precision"], v["ej_N"][:3])
print("df ceelike", res["df_ceelike"])
