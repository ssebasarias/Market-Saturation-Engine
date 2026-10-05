"""Orden «éxito» ``exito-v1``: dueño como base, dropshipper como confirmación, factor del concepto (agente-exito).

Etiquetas (votos del «Tinder» sobre ``muestra-200.json``):

- dueño (``codigos-2026-09-30.txt``, rol ``dueno``): sí = 1, no = 0; su duda fuera (1 producto);
- dropshipper (``codigos-2026-10-05-dropshipper.txt``): sí = 1, duda = 0.5, no = 0;
- comprador: fuera (H-666).

Etiqueta graduada ``g = 0.75·dueño + 0.25·dropshipper``: sí de ambos (1) > sí solo del dueño (0.75–0.875) > no del
dueño con sí o duda del dropshipper (0.125–0.25) > no de ambos (0). El dueño sigue mandando: ningún «sí» del
dropshipper sube un «no» del dueño por encima de un «sí» del dueño.

Variantes (reglas de ``services/winners_v2/exito``, ajustadas dentro de cada pliegue):

- ``v0.1``: reglas sobre el voto del dueño (lo que hoy está en ``cv2.9``; el factor INVIMA casi no toca la muestra);
- ``v1-g``: reglas sobre la etiqueta graduada;
- ``v0.1+C`` / ``v1-g+C``: × factor a priori de ``concept_level`` (H-675: alto ×0.7, saturado ×0.5);
- ``v1-g+Ccal``: el factor del concepto estimado con la etiqueta graduada (razón de odds suavizada por nivel).

Métricas por repetición (5 pliegues × ``--reps``): AUC frente al dueño, frente al dropshipper (sí contra no; duda
fuera), frente a «sí de ambos» y C de concordancia con la etiqueta graduada. Permutación: se barajan los pares
(dueño, dropshipper) entre productos y T = el máximo entre variantes del C graduado medio.

Cabeza simulada: puntúa los entregables de ``cv2.9`` (1–4 proveedores, compuerta aprobada, sin catálogo ni insumos)
con ``v0.1`` y con la variante elegida, ordena como la API (mezcla √k por categoría y los mismos desempates) y cuenta
los niveles de concepto entre los 20 y los 48 primeros.

    OPENBLAS_NUM_THREADS=1 py scripts/analysis/exito_v1.py --out-dir docs/evidencia/exito-v1 \
        --params-out saturation_engine/services/exito_params/exito-v1.json
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time
import warnings
from collections import Counter, defaultdict
from pathlib import Path

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")

import numpy as np  # noqa: E402

warnings.filterwarnings("ignore", category=FutureWarning)
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts" / "analysis"))
from saturation_engine.console import utf8_stdio  # noqa: E402
from saturation_engine.services.winners_v2 import exito as ex  # noqa: E402
from exito_modelo import SAMPLE_SQL  # noqa: E402
from votos_analisis import _connect, load_id_map, parse_codes  # noqa: E402

utf8_stdio()

VR = ROOT / "docs" / "evidencia" / "muestra-votos" / "votos-reales"
MUESTRA = ROOT / "docs" / "evidencia" / "muestra-votos" / "muestra-200.json"
PAGINA_IDS = ROOT / "docs" / "evidencia" / "muestra-votos" / "pagina-ids.json"
PARAMS_V01 = ROOT / "saturation_engine" / "services" / "exito_params" / "exito-v0.1.json"
W_OWNER = 0.75
SMOOTH_M = 10.0
CONCEPT_PRIOR = {"low": 1.0, "mid": 1.0, "high": 0.7, "saturated": 0.5, "unknown": 1.0}
VALUE = {"S": 1.0, "D": 0.5, "N": 0.0}
#: Rejilla del factor del concepto (alto, saturado): de suave al a priori de H-675 (0.7, 0.5).
CONCEPT_GRID = {"C90/80": (0.9, 0.8), "C85/70": (0.85, 0.7), "C80/60": (0.8, 0.6), "C70/50": (0.7, 0.5)}
VARIANTS = ("v0.1", "v1-g", *(f"v1-g+{k}" for k in CONCEPT_GRID), "v0.1+C70/50", "v1-g+Ccal")

SAMPLE_SQL_V1 = SAMPLE_SQL.replace(
    "w.concept_level,", "w.concept_level, COALESCE((w.concept_breakdown->>'use_mismatch')::boolean, false) AS "
    "concept_use_mismatch, w.invima_declared, w.invima_verified,")

HEAD_SQL = """
SELECT w.cluster_id, c.category_primary, c.canonical_title, COALESCE(w.value_sale_price, c.price_median::float8) AS cost,
       w.sellability_score, w.sellability_stock, w.sellability_private, w.sellability_price, w.sellability_category,
       w.type_kind, w.concept_level, COALESCE((w.concept_breakdown->>'use_mismatch')::boolean, false)
       AS concept_use_mismatch, w.gate_passed, w.sat_view_m, w.brand_suppliers, w.vigencia, w.invima_declared,
       w.invima_verified, w.value_score, w.n_suppliers, w.id
FROM winners_v2 w JOIN clusters_v2 c ON c.cluster_id = w.cluster_id
WHERE w.build_version = %s AND w.gate_passed AND w.n_suppliers BETWEEN 1 AND 4
  AND (w.type_kind IS NULL OR w.type_kind NOT IN ('catalog', 'insumo'))
"""


# ── datos ────────────────────────────────────────────────────────────────────────────────────────────────────────
def load_votes() -> tuple[dict, dict[str, dict[int, str]]]:
    prods = {p["product_id"]: p for p in json.loads(MUESTRA.read_text(encoding="utf-8"))["productos"]}
    idmap = load_id_map(PAGINA_IDS)
    by_role: dict[str, dict[int, str]] = defaultdict(dict)
    for f in sorted(VR.glob("codigos-*.txt")):
        for r in parse_codes(f.read_text(encoding="utf-8")):
            pid = idmap.get(r["producto_id"])
            if pid in prods:
                by_role[r["rol"]][pid] = r["voto"]
    return prods, dict(by_role)


def load_rows(sql: str, params) -> list[dict]:
    conn = _connect()
    with conn.cursor() as cur:
        cur.execute(sql, params)
        cols = [d.name for d in cur.description]
        out = [dict(zip(cols, r)) for r in cur.fetchall()]
    conn.close()
    return out


# ── reglas con etiqueta continua ─────────────────────────────────────────────────────────────────────────────────
def rules_fit(rows, g, *, concept: str | None = None, base_params: dict | None = None) -> dict:
    """Como ``exito_modelo.rules_fit`` pero con una etiqueta en [0, 1] (sumas, no conteos). ``concept``: None, "prior"
    (``CONCEPT_PRIOR``) o "cal" (razón de odds suavizada por nivel, estimada con ``g``)."""
    g = np.asarray(g, dtype=float)
    glob = float(np.clip(g.mean(), 0.02, 0.98))

    def rate(s, n):
        return (s + SMOOTH_M * glob) / (n + SMOOTH_M)

    def odds(p):
        return p / (1 - p)

    def agg(keyf):
        d = defaultdict(lambda: [0.0, 0])
        for r, t in zip(rows, g):
            k = keyf(r)
            d[k][0] += float(t)
            d[k][1] += 1
        return d

    cat = agg(lambda r: ex.category_group(r.get("category_primary")))
    s = np.array([(r.get("sellability_score") or 0.0) for r in rows])
    edges = [float(np.quantile(s, 1 / 3)), float(np.quantile(s, 2 / 3))]
    band = agg(lambda r: ex.sell_band(r.get("sellability_score"), edges))
    kind = agg(lambda r: r.get("type_kind") or "none")
    p = {"kind": "rules", "global_rate": glob, "cat_rate": {c: rate(*cat[c]) for c in ex.CATEGORIES},
         "sell_edges": edges, "sell_factor": [odds(rate(*band[b])) / odds(glob) for b in range(3)],
         "kind_factor": {k: odds(rate(*kind[k])) / odds(glob) for k in ex.KINDS}, "smooth_m": SMOOTH_M,
         "counts": {"cat": {c: [round(cat[c][0], 3), cat[c][1]] for c in ex.CATEGORIES}}}
    if base_params:
        for k in ("invima_factor", "invima_cats"):
            if k in base_params:
                p[k] = base_params[k]
    if concept == "prior":
        p["concept_factor"] = dict(CONCEPT_PRIOR)
    elif concept in CONCEPT_GRID:
        hi, sat = CONCEPT_GRID[concept]
        p["concept_factor"] = {**CONCEPT_PRIOR, "high": hi, "saturated": sat}
    elif concept == "cal":
        conc = agg(lambda r: "mid" if r.get("concept_use_mismatch") else (r.get("concept_level") or "unknown"))
        p["concept_factor"] = {k: odds(rate(*conc[k])) / odds(glob) for k in CONCEPT_PRIOR}
    return p


def predict(params, rows) -> np.ndarray:
    return np.array([ex.score_rules(r, params)[0] for r in rows])


def fit_variant(name, rows, y_owner, g, base):
    lab = y_owner if name.startswith("v0.1") else g
    tail = name.split("+", 1)[1] if "+" in name else None
    concept = "cal" if tail == "Ccal" else tail
    return rules_fit(rows, lab, concept=concept, base_params=base)


def cindex(score, g) -> float:
    """Concordancia de ``score`` con la etiqueta graduada en los pares con ``g`` distinto (empates del puntaje = 0.5)."""
    score, g = np.asarray(score), np.asarray(g)
    num = den = 0.0
    for i in range(len(g)):
        d = g[i] - g
        m = d > 0
        if not m.any():
            continue
        ds = score[i] - score[m]
        num += (ds > 0).sum() + 0.5 * (ds == 0).sum()
        den += m.sum()
    return float(num / den)


def metrics(pred, y_owner, y_drop, g):
    from sklearn.metrics import roc_auc_score

    both = ((y_owner == 1) & (y_drop == 1.0)).astype(int)
    md = y_drop != 0.5
    return {"auc_dueno": roc_auc_score(y_owner, pred), "auc_dropshipper": roc_auc_score(y_drop[md], pred[md]),
            "auc_ambos": roc_auc_score(both, pred), "c_graduada": cindex(pred, g)}


def cv(rows, y_owner, y_drop, g, base, reps, seed0=0, variants=VARIANTS):
    from sklearn.model_selection import StratifiedKFold

    strat = (y_owner + ((y_owner == 1) & (y_drop == 1.0))).astype(int)   # estratos: no / sí del dueño / sí de ambos
    out = {v: defaultdict(list) for v in variants}
    for r in range(reps):
        preds = {v: np.zeros(len(g)) for v in variants}
        skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=seed0 + r)
        for tr, te in skf.split(np.zeros(len(g)), strat):
            trows, terows = [rows[i] for i in tr], [rows[i] for i in te]
            for v in variants:
                preds[v][te] = predict(fit_variant(v, trows, y_owner[tr], g[tr], base), terows)
        for v in variants:
            for k, val in metrics(preds[v], y_owner, y_drop, g).items():
                out[v][k].append(val)
    return {v: {k: {"media": float(np.mean(a)), "sd": float(np.std(a, ddof=1)) if len(a) > 1 else 0.0,
                    "p5": float(np.quantile(a, 0.05)), "p95": float(np.quantile(a, 0.95))} for k, a in d.items()}
            for v, d in out.items()}


# ── cabeza simulada (el orden de la API) ─────────────────────────────────────────────────────────────────────────
CONC_RANK = {"low": 0, "mid": 1, "high": 2, "saturated": 3}


def head(rows, params, n=48) -> list[dict]:
    scored = []
    for r in rows:
        p, parts = ex.score_rules(r, params)
        lvl = ex.saturation_level(r["gate_passed"], r["sat_view_m"], r["brand_suppliers"])
        xc = 1 if r.get("concept_use_mismatch") else CONC_RANK.get(r.get("concept_level"), 1)
        key = (-round(100 * p, 2), 1 if r.get("vigencia") == "sin_ver_censo" else 0, ex.LEVELS.index(lvl), xc,
               -(r.get("sellability_score") or -1e9), -(r.get("value_score") or -1e9), r["n_suppliers"], r["id"])
        scored.append((key, round(100 * p, 2), parts, r))
    scored.sort(key=lambda t: t[0])
    rank_in_cat: Counter = Counter()
    mixed = []
    for key, sc, parts, r in scored:
        rank_in_cat[parts["cat"]] += 1
        mixed.append((-(sc / math.sqrt(rank_in_cat[parts["cat"]])), key, sc, parts, r))
    mixed.sort(key=lambda t: (t[0], t[1]))
    return [{"cluster_id": r["cluster_id"], "titulo": r["canonical_title"], "categoria": r["category_primary"],
             "concepto": "mid*" if r.get("concept_use_mismatch") else (r.get("concept_level") or "—"),
             "exito": sc, "por_que": ex.explain(r, sc / 100, parts, params)} for _, _, sc, parts, r in mixed[:n]]


def head_counts(h, n):
    c = Counter(x["concepto"] for x in h[:n])
    return {k: c.get(k, 0) for k in ("low", "mid", "mid*", "high", "saturated", "—")}


# ── principal ────────────────────────────────────────────────────────────────────────────────────────────────────
def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", default="cv2.9")
    ap.add_argument("--reps", type=int, default=20)
    ap.add_argument("--perms", type=int, default=200)
    ap.add_argument("--perm-reps", type=int, default=2)
    ap.add_argument("--out-dir", default=str(ROOT / "docs" / "evidencia" / "exito-v1"))
    ap.add_argument("--params-out", default=None)
    ap.add_argument("--choose", default=None, help="variante a exportar (por defecto la regla de decisión)")
    args = ap.parse_args(argv)
    t0 = time.monotonic()
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    base = json.loads(PARAMS_V01.read_text(encoding="utf-8"))

    prods, votes = load_votes()
    owner, drop = votes.get("dueno", {}), votes.get("dropshipper", {})
    pids = sorted(p for p in prods if owner.get(p) in ("S", "N") and p in drop)
    rmap = {int(r["product_id"]): r for r in load_rows(SAMPLE_SQL_V1, (args.build, pids))}
    pids = [p for p in pids if p in rmap]
    rows = [rmap[p] for p in pids]
    y_owner = np.array([1 if owner[p] == "S" else 0 for p in pids])
    y_drop = np.array([VALUE[drop[p]] for p in pids])
    g = W_OWNER * y_owner + (1 - W_OWNER) * y_drop
    tab = Counter((owner[p], drop[p]) for p in pids)
    print(f"{len(pids)} productos; dueño sí {int(y_owner.sum())}; dropshipper S/D/N "
          f"{Counter(drop[p] for p in pids)}; cruces {dict(tab)}")

    res = cv(rows, y_owner, y_drop, g, base, args.reps)
    for v, d in res.items():
        print(f"  {v:10s} " + "  ".join(f"{k} {m['media']:.3f} (p5 {m['p5']:.3f})" for k, m in d.items()))

    # permutación: pares (dueño, dropshipper) barajados juntos; T = máx. del C graduado medio
    rng = np.random.default_rng(20261005)

    def t_stat(yo, yd, gg, seed):
        r = cv(rows, yo, yd, gg, base, args.perm_reps, seed0=seed)
        return max(r[v]["c_graduada"]["media"] for v in r), max(r[v]["auc_dueno"]["media"] for v in r)

    t_obs = t_stat(y_owner, y_drop, g, 900)
    null = []
    for i in range(args.perms):
        idx = rng.permutation(len(g))
        null.append(t_stat(y_owner[idx], y_drop[idx], g[idx], 900))
        if (i + 1) % 25 == 0:
            print(f"  permutación {i + 1}/{args.perms} ({time.monotonic() - t0:.0f} s)")
    null = np.array(null)
    p_c = float((1 + (null[:, 0] >= t_obs[0]).sum()) / (1 + len(null)))
    p_o = float((1 + (null[:, 1] >= t_obs[1]).sum()) / (1 + len(null)))

    # cabeza simulada en el build
    build_rows = load_rows(HEAD_SQL, (args.build,))
    fitted = {v: fit_variant(v, rows, y_owner, g, base) for v in VARIANTS}
    heads = {v: head(build_rows, fitted[v]) for v in VARIANTS}
    heads["v0.1 (cv2.9 hoy)"] = head(build_rows, base)
    counts = {v: {"top20": head_counts(h, 20), "top48": head_counts(h, 48)} for v, h in heads.items()}

    # decisión: no peor que v0.1 en el dueño (≥ media − 0.01), mejor o igual en C graduado y dropshipper, y cabeza
    # con menos conceptos llenos (high + saturated) entre los 48 primeros
    ref = res["v0.1"]

    def full(v):
        c = counts[v]["top48"]
        return c["high"] + c["saturated"]

    # Regla fijada antes de mirar los resultados completos: entre las variantes con la etiqueta graduada y un factor de
    # la rejilla que empatan con v0.1 (AUC del dueño ≥ v0.1 − 0.01, C graduada ≥ v0.1 − 0.01, p5 ≥ 0.65) y dejan una
    # cabeza más limpia (menos high + saturated entre los 48 primeros), la del factor más fuerte. Sin ninguna: v0.1 sigue.
    ok = [v for v in VARIANTS if v.startswith("v1-g+C") and v != "v1-g+Ccal"
          and res[v]["auc_dueno"]["media"] >= ref["auc_dueno"]["media"] - 0.01
          and res[v]["c_graduada"]["media"] >= ref["c_graduada"]["media"] - 0.01
          and res[v]["auc_dueno"]["p5"] >= 0.65 and full(v) < full("v0.1 (cv2.9 hoy)")]
    chosen = args.choose or (min(ok, key=lambda v: CONCEPT_GRID[v.split("+")[1]][1]) if ok and p_c < 0.05 else None)
    if chosen and args.params_out:
        prm = fitted[chosen]
        prm.update({"version": ex.EXITO_VERSION_V1, "set": chosen,
                    "rate_text": "sí del dueño, confirmado por el dropshipper, al", "build_entrenamiento": args.build,
                    "n": len(pids), "etiqueta": f"{W_OWNER}·dueño + {1 - W_OWNER:.2f}·dropshipper (sí 1, duda 0.5, "
                    "no 0); comprador fuera", "concept_nota": "factor de la rejilla (H-675 proponía alto ×0.7, "
                    "saturado ×0.5): el más fuerte que empata con v0.1 en los votos; no estimado con votos",
                    "invima_nota": base.get("invima_nota"), "validacion": res[chosen],
                    "permutacion": {"p_c_graduada": p_c, "p_auc_dueno": p_o, "perms": args.perms},
                    "generado": time.strftime("%Y-%m-%d %H:%M")})
        Path(args.params_out).write_text(json.dumps(prm, ensure_ascii=False, indent=2, default=float),
                                         encoding="utf-8")

    metr = {"n": len(pids), "cruces": {f"{a}{b}": n for (a, b), n in tab.items()}, "cv": res,
            "permutacion": {"T_obs_c": t_obs[0], "T_obs_auc_dueno": t_obs[1], "p_c_graduada": p_c,
                            "p_auc_dueno": p_o, "nula_c_p95": float(np.quantile(null[:, 0], 0.95)),
                            "nula_auc_p95": float(np.quantile(null[:, 1], 0.95))},
            "cabezas": counts, "pasan": ok, "elegida": chosen,
            "factores": {v: {k: fitted[v].get(k) for k in ("concept_factor", "sell_factor", "kind_factor")}
                         for v in VARIANTS}, "timing_s": round(time.monotonic() - t0, 1)}
    (out / "metricas.json").write_text(json.dumps(metr, ensure_ascii=False, indent=2, default=float),
                                       encoding="utf-8")
    (out / "cabezas.json").write_text(json.dumps(heads, ensure_ascii=False, indent=1, default=str), encoding="utf-8")

    L = ["# Orden «éxito» `exito-v1`: dueño + confirmación del dropshipper + concepto", "",
         f"- `scripts/analysis/exito_v1.py`, {time.strftime('%Y-%m-%d %H:%M')} (hora local); rasgos de `{args.build}`.",
         f"- {len(pids)} productos con voto sí/no del dueño y voto del dropshipper. Cruces (dueño, dropshipper): "
         + ", ".join(f"{a}{b} {n}" for (a, b), n in sorted(tab.items())) + ".",
         f"- Etiqueta graduada g = {W_OWNER}·dueño + {1 - W_OWNER:.2f}·dropshipper (sí 1, duda 0.5, no 0).", "",
         f"## 1. Validación cruzada (5 pliegues × {args.reps} repeticiones; estratos dueño × sí del dropshipper)", "",
         "| variante | AUC dueño (p5) | AUC dropshipper (p5) | AUC sí de ambos (p5) | C graduada (p5) |",
         "|---|---|---|---|---|"]
    for v, d in res.items():
        L.append(f"| {v} | " + " | ".join(f"{d[k]['media']:.3f} ({d[k]['p5']:.3f})" for k in
                                         ("auc_dueno", "auc_dropshipper", "auc_ambos", "c_graduada")) + " |")
    L += ["", "## 2. Permutación", "",
          f"{args.perms} barajados de los pares (dueño, dropshipper); T = máximo entre variantes de la media "
          f"({args.perm_reps} repeticiones). C graduada: T {t_obs[0]:.3f}, nula p95 "
          f"{np.quantile(null[:, 0], 0.95):.3f}, **p = {p_c:.4f}**. AUC del dueño: T {t_obs[1]:.3f}, nula p95 "
          f"{np.quantile(null[:, 1], 0.95):.3f}, **p = {p_o:.4f}**.", "",
          "## 3. Cabeza simulada en `" + args.build + "` (orden de la API: mezcla √k y desempates)", "",
          "Niveles de concepto entre los 20 / 48 primeros (`mid*` = uso distinto, cuenta como medio):", "",
          "| variante | low | mid | mid* | high | saturated | sin determinar | lleno (high+sat) top 20 | top 48 |",
          "|---|---|---|---|---|---|---|---|---|"]
    for v, c in counts.items():
        a, b = c["top20"], c["top48"]
        L.append(f"| {v} | " + " | ".join(f"{a[k]}/{b[k]}" for k in ("low", "mid", "mid*", "high", "saturated", "—"))
                 + f" | {a['high'] + a['saturated']} | {b['high'] + b['saturated']} |")
    L += ["", "## 4. Factores", ""]
    for v in VARIANTS:
        f = fitted[v]
        L.append(f"- `{v}`: vendibilidad {[round(x, 2) for x in f['sell_factor']]}; tipo "
                 f"{ {k: round(x, 2) for k, x in f['kind_factor'].items()} }; concepto "
                 f"{ {k: round(x, 2) for k, x in (f.get('concept_factor') or {}).items()} or '—'}")
    L += ["", "## 5. Decisión", "",
          "Regla: entre `v1-g` + un factor de la rejilla, las que tienen AUC del dueño ≥ la de v0.1 − 0.01 (p5 ≥ 0.65), "
          "C graduada ≥ la de v0.1 − 0.01, permutación de la C graduada p < 0.05 y menos conceptos llenos (high + "
          "saturated) entre los 48 primeros que `cv2.9` hoy; se elige la del factor más fuerte. "
          f"Pasan: {ok or 'ninguna'}. Elegida: **{chosen or 'ninguna (se queda exito-v0.1)'}**.", "",
          f"## 6. Los 20 primeros con `{chosen or 'v0.1 (cv2.9 hoy)'}` (simulados)", "",
          "| # | título | categoría | concepto | éxito | por qué |", "|---|---|---|---|---|---|"]
    for i, x in enumerate(heads[chosen or "v0.1 (cv2.9 hoy)"][:20], 1):
        L.append(f"| {i} | {(x['titulo'] or '')[:55].replace('|', '/')} | {x['categoria']} | {x['concepto']} | "
                 f"{x['exito']:.0f} | {x['por_que'].replace('|', '/')} |")
    L.append(f"\nTiempo: {time.monotonic() - t0:.0f} s.")
    (out / "informe.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"elegida: {chosen}; pasan {ok}; p_c {p_c:.4f}; {time.monotonic() - t0:.0f} s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
