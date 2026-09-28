"""Paso 7: une juicios + candidatos, clasifica la causa de cada copia perdida y calcula tasas por estrato.

Salidas (en OUT): pares-juzgados.csv (formato import_claude_labels), pares-juzgados-detalle.csv, cribado.csv,
resultados.json. Solo lectura en la BD.
"""
import csv
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from db import connect  # noqa: E402

WORK = Path(sys.argv[1])
OUT = Path(sys.argv[2])
OUT.mkdir(parents=True, exist_ok=True)
PAIRS_TS = "2026-09-26 08:29:43+00"  # created_at de candidate_pairs rv2.2
N_DELIV = 22710
STRATA = {"top20": 20, "21-2000": 1980, "2001-22710": 20710}

recs = json.loads((WORK / "muestra.json").read_text(encoding="utf-8"))
cands = json.loads((WORK / "candidatos.json").read_text(encoding="utf-8"))
flags = {f["rank"]: f for f in json.loads((WORK / "notas_cribado.json").read_text(encoding="utf-8"))}
det = json.loads((WORK / "pairs_detalle.json").read_text(encoding="utf-8"))["pairs"]
jud = {}
for line in (WORK / "juicios.txt").read_text(encoding="utf-8").splitlines():
    i, lab, conf, reason = line.split("|", 3)
    jud[int(i)] = (lab, conf, reason)
assert len(jud) == len(det)
by = {(x["rank_v2"], x["pid_c"]): x for x in cands}

conn = connect()
cur = conn.cursor()
pids = sorted({p["pid_a"] for p in det} | {p["pid_b"] for p in det})
cur.execute("""SELECT e.product_id, e.processed_at, e.processed_at <= %s::timestamptz FROM product_embeddings e
               WHERE e.product_id = ANY(%s)""", [PAIRS_TS, pids])
emb = {r[0]: {"at": r[1].isoformat() if r[1] else None, "before_pairs": r[2]} for r in cur.fetchall()}
cur.execute("""SELECT t.product_id, t.computed_at, t.computed_at <= %s::timestamptz FROM product_title_embeddings t
               WHERE t.product_id = ANY(%s)""", [PAIRS_TS, pids])
temb = {r[0]: {"at": r[1].isoformat() if r[1] else None, "before_pairs": r[2]} for r in cur.fetchall()}
# rango del ganador en el kNN visual del candidato (otros proveedores), solo para copias con visual en los dos lados
conn.rollback()


def cause(x, w_pid, c_pid):
    c = x["c"]
    cp, d = x["candidate_pair"], x["decision"]
    if not c.get("before_cut"):
        return "post_corte", "el candidato se cargó después del corte T del build"
    if x["c_membership"] is None:
        return "fuera_del_build", f"listing_kind={c.get('listing_kind')}"
    if cp is None:
        s = x["sims"]
        parts = []
        if not emb.get(w_pid) or not emb.get(c_pid):
            parts.append("sin embedding visual en algún lado")
        elif emb.get(c_pid) and not emb[c_pid]["before_pairs"]:
            parts.append("embedding visual del candidato posterior a rv2.2")
        if s["vis"] is not None:
            parts.append(f"visual {s['vis']:.3f}" + (" < 0.78" if s["vis"] < 0.78 else " >= 0.78"))
        if s["bge"] is not None:
            parts.append(f"bge {s['bge']:.3f}" + (" < 0.65" if s["bge"] < 0.65 else " >= 0.65"))
        else:
            parts.append("sin bge")
        if s["minilm"] is not None:
            parts.append(f"minilm {s['minilm']:.3f}" + (" < 0.70" if s["minilm"] < 0.70 else " >= 0.70"))
        return "no_recuperado", "; ".join(parts)
    if d is None:
        return "par_sin_decision", ""
    return f"banda_{d['band']}", f"{d.get('reason')} p_same={d.get('p_same')} inicial={d.get('band_initial')}"


rows = []
for i, p in enumerate(det):
    lab, conf, reason = jud[i]
    x = by[(p["rank_v2"], p["pid_b"])]
    k, why = cause(x, p["pid_a"], p["pid_b"])
    lanes = ",".join(f"{ln}{v['rank']}" for ln, v in x["lanes"].items())
    rows.append({"idx": i, "rank_v2": p["rank_v2"], "stratum": x["stratum"], "cluster_id": x["cluster_id"],
                 "pid_w": p["pid_a"], "pid_c": p["pid_b"], "sup_w": x["w"].get("supplier_id"),
                 "ident_w": x["ident_w"], "sup_c": x["c"].get("supplier_id"), "ident_c": x["c"].get("identity"),
                 "label": lab, "confidence": conf, "reason": reason, "lanes": lanes,
                 "vis": x["sims"]["vis"], "bge": x["sims"]["bge"], "minilm": x["sims"]["minilm"],
                 "before_cut": x["c"].get("before_cut"), "c_cluster": (x["c_membership"] or {}).get("cluster_id"),
                 "c_cluster_k": (x["c_membership"] or {}).get("n_suppliers"),
                 "c_cluster_n": (x["c_membership"] or {}).get("n_listings"),
                 "c_rank_v2": (x["c_membership"] or {}).get("rank_v2"),
                 "in_candidate_pairs": x["candidate_pair"] is not None,
                 "cp_lanes": ",".join((x["candidate_pair"] or {}).get("lanes") or []),
                 "band": (x["decision"] or {}).get("band"), "band_reason": (x["decision"] or {}).get("reason"),
                 "p_same": (x["decision"] or {}).get("p_same"), "labels_prev": len(x["labels"]),
                 "price_w": x["w"].get("sale_price"), "price_c": x["c"].get("sale_price"),
                 "cause": k, "cause_detail": why})

# CSV para import_claude_labels (pid_a < pid_b, igual que pair_id)
with open(OUT / "pares-juzgados.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["pair_id", "pid_a", "pid_b", "label", "confidence", "reason", "origin"])
    seen = set()
    for r in rows:
        a, b = sorted((r["pid_w"], r["pid_c"]))
        if (a, b) in seen or r["labels_prev"]:
            continue
        seen.add((a, b))
        w.writerow([f"{a}-{b}", a, b, r["label"], r["confidence"], r["reason"].replace(",", ";"),
                    "recobrado:" + r["lanes"].split(",")[0].rstrip("0123456789")])
with open(OUT / "pares-juzgados-detalle.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader()
    for r in rows:
        w.writerow({k: (f"{v:.4f}" if isinstance(v, float) else v) for k, v in r.items()})

# cribado: todos los candidatos con su decisión de cribado
flagged = {(f["rank"], p) for f in flags.values() for p in f["flag_pids"] + f.get("flag_pids_manual", [])}
with open(OUT / "cribado.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["rank_v2", "estrato", "cluster_id", "pid_ganador", "pid_candidato", "carriles", "cos_visual",
                "cos_bge", "cos_minilm", "antes_del_corte", "en_candidate_pairs", "banda_cv2.7", "etiquetas_previas",
                "cribado"])
    for x in sorted(cands, key=lambda x: (x["rank_v2"], -(x["sims"]["vis"] or 0))):
        s = x["sims"]
        w.writerow([x["rank_v2"], x["stratum"], x["cluster_id"], x["pid_w"], x["pid_c"],
                    ",".join(f"{k}{v['rank']}" for k, v in x["lanes"].items()),
                    "" if s["vis"] is None else f"{s['vis']:.4f}", "" if s["bge"] is None else f"{s['bge']:.4f}",
                    "" if s["minilm"] is None else f"{s['minilm']:.4f}", x["c"].get("before_cut"),
                    x["candidate_pair"] is not None, (x["decision"] or {}).get("band") or "",
                    ";".join(l["source"] + ":" + l["label"] for l in x["labels"]),
                    "detalle" if (x["rank_v2"], x["pid_c"]) in flagged else "descartado"])


def wilson(k, n, z=1.96):
    if n == 0:
        return (None, None, None)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (p, max(0.0, c - h), min(1.0, c + h))


POS = {"SAME", "VARIANT"}
per = defaultdict(lambda: {"pos_all": set(), "pos_pre": set(), "unsure": set()})
for r in rows:
    if r["labels_prev"]:
        continue
    if r["label"] in POS:
        per[r["rank_v2"]]["pos_all"].add(r["ident_c"])
        if r["before_cut"]:
            per[r["rank_v2"]]["pos_pre"].add(r["ident_c"])
    elif r["label"] == "UNSURE":
        per[r["rank_v2"]]["unsure"].add(r["ident_c"])

res = {"strata": {}, "winners": []}
for rec in recs:
    pw = per[rec["rank_v2"]]
    res["winners"].append({"rank_v2": rec["rank_v2"], "stratum": rec["stratum"], "cluster_id": rec["cluster_id"],
                           "title": rec["canonical_title"], "extra_ident_all": len(pw["pos_all"]),
                           "extra_ident_pre": len(pw["pos_pre"]), "unsure_ident": len(pw["unsure"] - pw["pos_all"])})
for st in STRATA:
    ws = [w for w in res["winners"] if w["stratum"] == st]
    n = len(ws)
    k_all = sum(1 for w in ws if w["extra_ident_all"])
    k_pre = sum(1 for w in ws if w["extra_ident_pre"])
    k_uns = sum(1 for w in ws if w["extra_ident_all"] == 0 and w["unsure_ident"])
    res["strata"][st] = {"n": n, "k_all": k_all, "wilson_all": wilson(k_all, n), "k_pre": k_pre,
                         "wilson_pre": wilson(k_pre, n), "k_unsure_only": k_uns,
                         "wilson_upper_if_unsure_pos": wilson(k_all + k_uns, n),
                         "k_ge2_extra_all": sum(1 for w in ws if w["extra_ident_all"] >= 2),
                         "wilson_ge2_extra_all": wilson(sum(1 for w in ws if w["extra_ident_all"] >= 2), n),
                         "k_ge2_extra_pre": sum(1 for w in ws if w["extra_ident_pre"] >= 2),
                         "wilson_ge2_extra_pre": wilson(sum(1 for w in ws if w["extra_ident_pre"] >= 2), n),
                         "extra_ident_mean_all": sum(w["extra_ident_all"] for w in ws) / n,
                         "extra_ident_mean_among_hit": (sum(w["extra_ident_all"] for w in ws) / k_all) if k_all else None}
# estimación ponderada para todos los entregables (estratificada)
for key in ("k_all", "k_pre"):
    p = sum(STRATA[s] / N_DELIV * res["strata"][s][key] / res["strata"][s]["n"] for s in STRATA)
    var = sum((STRATA[s] / N_DELIV) ** 2 * (res["strata"][s][key] / 20) * (1 - res["strata"][s][key] / 20) / 20
              for s in STRATA)
    res[f"weighted_{key}"] = {"p": p, "se": math.sqrt(var), "ci95": (max(0, p - 1.96 * math.sqrt(var)),
                                                                     min(1, p + 1.96 * math.sqrt(var)))}
pos_rows = [r for r in rows if r["label"] in POS and not r["labels_prev"]]
res["causes_pairs"] = Counter(r["cause"] for r in pos_rows)
res["causes_pairs_pre"] = Counter(r["cause"] for r in pos_rows if r["before_cut"])
res["labels"] = Counter(r["label"] for r in rows)
res["labels_by_conf"] = Counter(r["label"] + ":" + r["confidence"] for r in rows)
res["n_candidates"] = len(cands)
res["n_candidates_prev_labels"] = sum(1 for x in cands if x["labels"])
res["n_flagged"] = len(flagged)
(OUT / "resultados.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=list), encoding="utf-8")
print(json.dumps({k: v for k, v in res.items() if k != "winners"}, ensure_ascii=False, indent=1, default=list))
for r in pos_rows:
    print(r["rank_v2"], r["pid_w"], r["pid_c"], r["label"], r["confidence"], r["ident_c"], r["before_cut"],
          r["cause"], "|", r["cause_detail"], "| lanes", r["lanes"], "| cp", r["cp_lanes"])
