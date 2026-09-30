"""Comprueba un lote de la cola ``dropi`` exportado (``b10``) contra su CSV y sus estratos (agente-cola-dropi).

* mismo orden que el CSV, ningún rastro del grupo esperado ni de ``p_same`` en ``pairs.json`` (D-193);
* fotos por lado, rutas que no existen y pares con un lado sin foto;
* por parte (rangos de índices): pares por grupo y por modo;
* parecido de título por grupo y modo (mediana y cuartiles del coseno bge de los estratos);
* ejemplos por grupo (los primeros del lote), con los títulos de los dos lados.

Solo lee archivos. Uso:

    py scripts/exp/dropi_batch_check.py \
        --pairs C:/Users/guerr/Documents/market-saturation-engine/docs/evidencia/etiquetas-claude/batches/b10/pairs.json \
        --csv docs/evidencia/cola-dropi/pares-b10.csv --strata docs/evidencia/cola-dropi/estratos-b10.csv \
        --parts 0-63,64-127,128-191,192-255,256-320,321-385 --examples 3
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import statistics as st
import sys
from collections import Counter, defaultdict

GROUPS = ("pos:falso_unico", "pos:otro", "neg:unico", "neg:tipo")


def main(argv=None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--pairs", required=True)
    ap.add_argument("--csv", required=True)
    ap.add_argument("--strata", required=True)
    ap.add_argument("--parts", required=True, help="rangos inclusivos separados por comas: 0-63,64-127…")
    ap.add_argument("--examples", type=int, default=3)
    a = ap.parse_args(argv)

    recs = json.load(open(a.pairs, encoding="utf-8"))
    strata = {r["pair_id"]: r for r in csv.DictReader(open(a.strata, encoding="utf-8"))}
    order = [f"{r['pid_a']}-{r['pid_b']}" for r in csv.DictReader(open(a.csv, encoding="utf-8"))]
    print(f"pares {len(recs)}; con estrato {sum(1 for r in recs if r['pair_id'] in strata)}; "
          f"mismo orden que el CSV: {[r['pair_id'] for r in recs] == order}")
    text = json.dumps(recs, ensure_ascii=False)
    print("rastros en pairs.json:", {k: text.count(k) for k in ("p_same", "pos:", "neg:", "grupo", "judgments")})
    no_img = [r["pair_id"] for r in recs if not r["a"]["image_paths"] or not r["b"]["image_paths"]]
    missing = [p for r in recs for s in "ab" for p in r[s]["image_paths"] if not os.path.exists(p)]
    per_side = Counter(len(r[s]["image_paths"]) for r in recs for s in "ab")
    print(f"fotos por lado {dict(sorted(per_side.items()))}; rutas que no existen {len(missing)}; "
          f"pares con un lado sin foto {len(no_img)}: {', '.join(no_img)}")
    cands = Counter(strata[r["pair_id"]]["candidato"] for r in recs if r["pair_id"] in strata)
    print(f"candidatos {len(cands)}; grupos {dict(Counter(strata[r['pair_id']]['grupo'] for r in recs))}")

    print("\n| parte | índices | pares | " + " | ".join(GROUPS) + " | cls | sem | img | sin foto en un lado |")
    print("|---:|---|---:|" + "---:|" * (len(GROUPS) + 4))
    for n, rng in enumerate(a.parts.split(","), start=1):
        lo, hi = (int(x) for x in rng.split("-"))
        sub = recs[lo: hi + 1]
        g = Counter(strata[r["pair_id"]]["grupo"] for r in sub)
        m = Counter(r["origin"].split(":", 1)[1] for r in sub)
        nf = sum(1 for r in sub if r["pair_id"] in no_img)
        print(f"| {n} | {lo}–{hi} | {len(sub)} | " + " | ".join(str(g[x]) for x in GROUPS)
              + f" | {m['cls']} | {m['sem']} | {m['img']} | {nf} |")

    sims = defaultdict(list)
    for r in strata.values():
        if r["sim_src"] == "bge":
            sims[(r["grupo"], r["modo"])].append(float(r["sim"]))
    print("\n| grupo | modo | pares con bge | mediana | p25 | p75 |\n|---|---|---:|---:|---:|---:|")
    for k in sorted(sims):
        v = sorted(sims[k])
        q = st.quantiles(v, n=4) if len(v) > 1 else [v[0]] * 3
        print(f"| {k[0]} | {k[1]} | {len(v)} | {st.median(v):.3f} | {q[0]:.3f} | {q[2]:.3f} |")

    print("\n| grupo | modo | índice | par | A | B |\n|---|---|---:|---|---|---|")
    shown = Counter()
    for i, r in enumerate(recs):
        s = strata.get(r["pair_id"])
        if not s or shown[(s["grupo"], s["modo"])] >= a.examples:
            continue
        shown[(s["grupo"], s["modo"])] += 1
        ta, tb = (" ".join(r[x]["title"].replace("|", "/").split())[:48] for x in "ab")
        print(f"| {s['grupo']} | {s['modo']} | {i} | {r['pair_id']} | {ta} | {tb} |")
    return 0


if __name__ == "__main__":
    sys.exit(main())
