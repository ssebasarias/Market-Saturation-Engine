#!/usr/bin/env python
"""
Benchmark del juez de pares (`saturation_engine/services/pair_judge.py`) sobre
pares reales de la BD de desarrollo (`mse_dev`). No etiqueta nada a mano: mide
rendimiento, fallos de JSON, distribución de veredictos por banda de similitud
visual, acuerdo entre modelos (kappa de Cohen) y acuerdo con "etiquetas libres".

Subcomandos (todos escriben en docs/evidencia/judge-benchmark/):

    py scripts/judge_benchmark.py sample   [--seed 42 --n-seeds 400 --per-band 25 --per-free 20]
    py scripts/judge_benchmark.py run      --configs text:gemma3:4b,text:qwen3:8b,vision:qwen2.5vl:7b
                                           [--listwise text:qwen3:8b --listwise-n 20]
    py scripts/judge_benchmark.py report

Muestra (determinista con --seed):
  * 400 productos al azar con embedding visual; top-10 vecinos visuales exactos
    (numpy, coseno sobre SigLIP 1152-d) → pares entre proveedores distintos,
    estratificados en bandas [0.80,0.85) [0.85,0.90) [0.90,0.95) [0.95,1.0].
  * Etiquetas libres (sin anotación humana):
      - titulo_identico_cross: título normalizado idéntico, proveedores distintos
        (título ≥3 palabras, ≥15 caracteres, grupo ≤6 publicaciones) → se espera mismo producto;
      - mismo_prov_casi_identico: mismo proveedor, títulos casi idénticos
        (SequenceMatcher ≥ 0.85, no idénticos) → se espera mismo producto/variante
        (plan-v2 §Principios 3; etiqueta DÉBIL: incluye "T500" vs "T800");
      - mismo_prov_titulo_distinto: mismo proveedor, coseno visual ≥ 0.80 y
        títulos distintos (Jaccard ≤ 0.2, ratio < 0.5) → se espera producto distinto.

El juez se llama con la caché de BD activada (`pair_judgments`), así que el
benchmark es reanudable: las filas ya escritas en results.csv se saltan y los
veredictos ya cacheados conservan su latencia original.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import os
import random
import re
import statistics
import subprocess
import sys
import threading
import time
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime
from difflib import SequenceMatcher
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
os.environ.setdefault(
    "JUDGE_IMAGE_CACHE_DIR",
    str(Path(os.environ.get("LOCALAPPDATA", Path.home())) / "mse-judge-image-cache"),
)

import django  # noqa: E402

django.setup()

import numpy as np  # noqa: E402
import psycopg  # noqa: E402
from django.conf import settings  # noqa: E402
from pgvector.psycopg import register_vector  # noqa: E402

from saturation_engine.services import ollama_llm  # noqa: E402
from saturation_engine.services import pair_judge as pj  # noqa: E402

OUT_DIR = ROOT / "docs" / "evidencia" / "judge-benchmark"
PAIRS_CSV = OUT_DIR / "pairs.csv"
RESULTS_CSV = OUT_DIR / "results.csv"
LISTWISE_CSV = OUT_DIR / "listwise.csv"
LISTWISE_CANDS = OUT_DIR / "listwise_candidates.json"
RUNS_JSON = OUT_DIR / "runs.json"
REPORT_MD = ROOT / "docs" / "evidencia" / "2026-09-24-judge-benchmark.md"
MARKER = "<!-- FIN DEL REPORTE AUTOMÁTICO: lo que sigue se escribe a mano y se conserva al regenerar -->"

BANDS = [(0.80, 0.85, "v080-085"), (0.85, 0.90, "v085-090"), (0.90, 0.95, "v090-095"), (0.95, 1.0001, "v095-100")]
FREE_GROUPS = {
    "titulo_identico_cross": True,
    "mismo_prov_casi_identico": True,
    "mismo_prov_titulo_distinto": False,
}
GROUP_ORDER = [b[2] for b in BANDS] + list(FREE_GROUPS)
RELATIONS = list(pj.RELATIONS)

PAIR_FIELDS = [
    "pair_id", "group", "pid_a", "pid_b", "seed_pid", "supplier_a", "supplier_b", "title_a", "title_b",
    "price_a", "price_b", "image_a", "image_b", "visual_cos", "text_cos", "title_ratio", "price_ratio",
    "expected_same",
]
RESULT_FIELDS = [
    "pair_id", "group", "pid_a", "pid_b", "config", "mode", "model", "prompt_version", "status",
    "relation", "relation_raw", "same_product", "same_product_raw", "confidence", "guard", "json_ok",
    "error", "latency_s", "compute_s", "load_s", "output_tokens", "prompt_tokens", "cached", "comparison",
    "reasoning", "ts",
]
LISTWISE_FIELDS = [
    "config", "target_pid", "cand_pid", "position", "n_cands", "pair_id", "relation", "relation_raw",
    "same_product", "confidence", "json_ok", "error", "latency_s", "compute_s", "load_s", "output_tokens",
    "prompt_tokens", "cached", "ts",
]


# --------------------------------------------------------------------------- #
# Utilidades
# --------------------------------------------------------------------------- #
def log(msg: str) -> None:
    print(f"[{datetime.now():%H:%M:%S}] {msg}", flush=True)


def connect():
    db = settings.DATABASES["default"]
    conn = psycopg.connect(
        host=db["HOST"], port=db["PORT"], dbname=db["NAME"], user=db["USER"], password=db["PASSWORD"]
    )
    register_vector(conn)
    return conn


def norm_title(t: str | None) -> str:
    s = unicodedata.normalize("NFKD", t or "")
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def jaccard(a: str, b: str) -> float:
    ta, tb = set(norm_title(a).split()), set(norm_title(b).split())
    return len(ta & tb) / len(ta | tb) if ta and tb else 0.0


def title_ratio(a: str, b: str) -> float:
    return SequenceMatcher(None, norm_title(a), norm_title(b)).ratio()


def fnum(x) -> float | None:
    try:
        v = float(x)
        return v if v == v else None
    except (TypeError, ValueError):
        return None


def pct(n: int, d: int) -> str:
    return "n/d" if not d else f"{100.0 * n / d:.1f} %"


def fmt(x, nd=2) -> str:
    return "n/d" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{x:.{nd}f}"


def percentile(vals: list[float], q: float) -> float | None:
    if not vals:
        return None
    return float(np.percentile(np.array(vals, dtype=float), q))


def cohen_kappa(x: list, y: list) -> float | None:
    n = len(x)
    if n == 0:
        return None
    labels = sorted(set(x) | set(y), key=str)
    po = sum(1 for a, b in zip(x, y) if a == b) / n
    pe = sum((x.count(lab) / n) * (y.count(lab) / n) for lab in labels)
    if pe >= 1.0:
        return 1.0 if po == 1.0 else None
    return (po - pe) / (1 - pe)


def read_csv(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def append_csv(path: Path, fields: list[str], row: dict) -> None:
    new = not path.exists()
    with path.open("a", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        if new:
            w.writeheader()
        w.writerow({k: row.get(k, "") for k in fields})


def load_runs() -> list[dict]:
    return json.loads(RUNS_JSON.read_text(encoding="utf-8")) if RUNS_JSON.exists() else []


def save_run(entry: dict) -> None:
    runs = load_runs()
    runs.append(entry)
    RUNS_JSON.write_text(json.dumps(runs, ensure_ascii=False, indent=2), encoding="utf-8")


class PowerSampler(threading.Thread):
    """Muestrea `nvidia-smi power.draw` cada `interval` s mientras corre una configuración."""

    def __init__(self, interval: float = 2.0):
        super().__init__(daemon=True)
        self.interval = interval
        self.samples: list[float] = []
        self._stop = threading.Event()

    def run(self):
        while not self._stop.is_set():
            try:
                out = subprocess.run(
                    ["nvidia-smi", "--query-gpu=power.draw", "--format=csv,noheader,nounits"],
                    capture_output=True, text=True, timeout=5,
                )
                self.samples.append(float(out.stdout.strip().splitlines()[0]))
            except Exception:  # noqa: BLE001 - sin GPU / sin nvidia-smi: no hay muestra
                pass
            self._stop.wait(self.interval)

    def stop(self) -> float | None:
        self._stop.set()
        self.join(timeout=10)
        return statistics.fmean(self.samples) if self.samples else None


# --------------------------------------------------------------------------- #
# sample
# --------------------------------------------------------------------------- #
def cmd_sample(args) -> None:
    t0 = time.time()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(args.seed)
    prng = random.Random(args.seed)
    conn = connect()

    log("Cargando embeddings visuales…")
    rows = conn.execute(
        """select e.product_id, e.embedding_visual, p.supplier_id, p.title
           from product_embeddings e join products p using (product_id)
           where e.embedding_visual is not null and coalesce(p.title, '') <> ''
           order by e.product_id"""
    ).fetchall()
    ids = np.array([r[0] for r in rows], dtype=np.int64)
    X = np.stack([np.asarray(r[1], dtype=np.float32) for r in rows])
    X /= np.linalg.norm(X, axis=1, keepdims=True) + 1e-12
    sup = np.array([r[2] if r[2] is not None else -1 for r in rows], dtype=np.int64)
    titles = [r[3] for r in rows]
    index = {int(pid): i for i, pid in enumerate(ids)}
    n = len(ids)
    log(f"{n} productos con embedding visual")

    def knn(seed_idx: np.ndarray, k: int) -> tuple[np.ndarray, np.ndarray]:
        S = X[seed_idx] @ X.T
        S[np.arange(len(seed_idx)), seed_idx] = -np.inf
        top = np.argpartition(-S, k, axis=1)[:, :k]
        sims = np.take_along_axis(S, top, axis=1)
        order = np.argsort(-sims, axis=1)
        return np.take_along_axis(top, order, axis=1), np.take_along_axis(sims, order, axis=1)

    seeds = rng.choice(n, size=args.n_seeds, replace=False)
    top, sims = knn(seeds, 20)

    cross: dict[tuple[int, int], tuple[float, int]] = {}
    listwise_lists: dict[int, list[list]] = {}
    hard_neg: dict[tuple[int, int], float] = {}

    def scan_hard_negatives(seed_rows, top_rows, sim_rows):
        for si, nbrs, ss in zip(seed_rows, top_rows, sim_rows):
            for j, s in zip(nbrs, ss):
                if s < 0.80 or sup[si] < 0 or sup[si] != sup[j]:
                    continue
                if jaccard(titles[si], titles[j]) <= 0.2 and title_ratio(titles[si], titles[j]) < 0.5:
                    a, b = sorted((int(ids[si]), int(ids[j])))
                    hard_neg[(a, b)] = float(s)

    for si, nbrs, ss in zip(seeds, top, sims):
        cross_list = []
        for rank, (j, s) in enumerate(zip(nbrs, ss)):
            is_cross = sup[si] >= 0 and sup[j] >= 0 and sup[si] != sup[j]
            if is_cross:
                cross_list.append([int(ids[j]), round(float(s), 4)])
            if rank < 10 and is_cross and s >= 0.80:
                a, b = sorted((int(ids[si]), int(ids[j])))
                if (a, b) not in cross:
                    cross[(a, b)] = (float(s), int(ids[si]))
        listwise_lists[int(ids[si])] = cross_list
    scan_hard_negatives(seeds, top, sims)
    extra_rounds = 0
    while len(hard_neg) < args.per_free and extra_rounds < 8:  # ampliar semillas solo para este grupo
        extra_rounds += 1
        more = rng.choice(n, size=args.n_seeds, replace=False)
        t2, s2 = knn(more, 20)
        scan_hard_negatives(more, t2, s2)
    log(f"candidatos entre proveedores (top-10, cos≥0.80): {len(cross)}; negativos duros mismo proveedor: "
        f"{len(hard_neg)} (rondas extra de semillas: {extra_rounds})")

    pairs: list[dict] = []
    used: set[tuple[int, int]] = set()
    band_available = {}
    for lo, hi, name in BANDS:
        pool = sorted(k for k, (s, _) in cross.items() if lo <= s < hi)
        band_available[name] = len(pool)
        pick = prng.sample(pool, min(args.per_band, len(pool)))
        for k in sorted(pick, key=lambda k: cross[k][0]):
            pairs.append({"group": name, "pid_a": k[0], "pid_b": k[1], "seed_pid": cross[k][1],
                          "expected_same": ""})
            used.add(k)

    log("Cargando títulos de todos los productos para las etiquetas libres…")
    allp = conn.execute(
        """select product_id, supplier_id, title from products
           where coalesce(title, '') <> '' and url_image_s3 is not null and supplier_id is not null
           order by product_id"""
    ).fetchall()

    # (1) título idéntico entre proveedores
    by_title: dict[str, list[tuple[int, int]]] = defaultdict(list)
    for pid, sid, t in allp:
        nt = norm_title(t)
        if len(nt) >= 15 and len(nt.split()) >= 3:
            by_title[nt].append((pid, sid))
    groups = [g for g in by_title.values() if 2 <= len(g) <= 6 and len({s for _, s in g}) >= 2]
    groups.sort(key=lambda g: g[0][0])
    ident_pool = []
    for g in groups:
        cands = [(a, b) for i, a in enumerate(g) for b in g[i + 1 :] if a[1] != b[1]]
        a, b = prng.choice(cands)
        k = tuple(sorted((a[0], b[0])))
        if k not in used:
            ident_pool.append(k)
    free_available = {"titulo_identico_cross": len(ident_pool)}
    for k in prng.sample(ident_pool, min(args.per_free, len(ident_pool))):
        pairs.append({"group": "titulo_identico_cross", "pid_a": k[0], "pid_b": k[1], "seed_pid": "",
                      "expected_same": "1"})
        used.add(k)

    # (2) mismo proveedor, título casi idéntico
    by_sup: dict[int, list[tuple[int, str]]] = defaultdict(list)
    for pid, sid, t in allp:
        by_sup[sid].append((pid, t))
    near_by_sup: dict[int, list[tuple[int, int]]] = {}
    for sid in sorted(by_sup):
        items = by_sup[sid]
        if not (2 <= len(items) <= 300):
            continue
        found = []
        normed = [(pid, nt, set(nt.split())) for pid, t in items for nt in [norm_title(t)]]
        for i in range(len(normed)):
            for j in range(i + 1, len(normed)):
                a, b = normed[i], normed[j]
                if not a[1] or not b[1] or a[1] == b[1]:
                    continue
                if abs(len(a[1]) - len(b[1])) > 0.3 * max(len(a[1]), len(b[1])):
                    continue
                if len(a[2] & b[2]) / len(a[2] | b[2]) < 0.5:
                    continue
                if SequenceMatcher(None, a[1], b[1]).ratio() >= 0.85:
                    found.append(tuple(sorted((a[0], b[0]))))
        if found:
            near_by_sup[sid] = found
    sup_keys = sorted(near_by_sup)
    prng.shuffle(sup_keys)
    free_available["mismo_prov_casi_identico"] = sum(len(v) for v in near_by_sup.values())
    taken = 0
    for sid in sup_keys:  # como máximo un par por proveedor, para diversificar
        if taken >= args.per_free:
            break
        k = prng.choice(near_by_sup[sid])
        if k in used:
            continue
        pairs.append({"group": "mismo_prov_casi_identico", "pid_a": k[0], "pid_b": k[1], "seed_pid": "",
                      "expected_same": "1"})
        used.add(k)
        taken += 1

    # (3) mismo proveedor, visualmente parecidos, título distinto
    hn_pool = sorted(k for k in hard_neg if k not in used)
    free_available["mismo_prov_titulo_distinto"] = len(hn_pool)
    for k in prng.sample(hn_pool, min(args.per_free, len(hn_pool))):
        pairs.append({"group": "mismo_prov_titulo_distinto", "pid_a": k[0], "pid_b": k[1], "seed_pid": "",
                      "expected_same": "0"})
        used.add(k)

    # Enriquecer con metadatos, coseno visual y de texto
    pids = sorted({p["pid_a"] for p in pairs} | {p["pid_b"] for p in pairs})
    meta = {
        r[0]: r for r in conn.execute(
            "select product_id, supplier_id, title, sale_price, url_image_s3 from products where product_id = any(%s)",
            (pids,),
        ).fetchall()
    }
    temb = {
        r[0]: np.asarray(r[1], dtype=np.float32) for r in conn.execute(
            "select product_id, embedding_text from product_text_embeddings where product_id = any(%s)", (pids,)
        ).fetchall()
    }
    counters: Counter = Counter()
    for p in pairs:
        a, b = meta[p["pid_a"]], meta[p["pid_b"]]
        counters[p["group"]] += 1
        prefix = {"titulo_identico_cross": "tic", "mismo_prov_casi_identico": "mpc",
                  "mismo_prov_titulo_distinto": "mpd"}.get(p["group"], p["group"])
        p["pair_id"] = f"{prefix}-{counters[p['group']]:03d}"
        p.update(supplier_a=a[1], supplier_b=b[1], title_a=a[2], title_b=b[2],
                 price_a=fnum(a[3]), price_b=fnum(b[3]),
                 image_a=pj.resolve_image_url(a[4]), image_b=pj.resolve_image_url(b[4]))
        ia, ib = index.get(p["pid_a"]), index.get(p["pid_b"])
        p["visual_cos"] = round(float(X[ia] @ X[ib]), 4) if ia is not None and ib is not None else ""
        ta, tb = temb.get(p["pid_a"]), temb.get(p["pid_b"])
        if ta is not None and tb is not None:
            p["text_cos"] = round(float(ta @ tb / (np.linalg.norm(ta) * np.linalg.norm(tb) + 1e-12)), 4)
        else:
            p["text_cos"] = ""
        p["title_ratio"] = round(title_ratio(a[2], b[2]), 3)
        pa, pb = p["price_a"], p["price_b"]
        p["price_ratio"] = round(max(pa, pb) / min(pa, pb), 3) if pa and pb and min(pa, pb) > 0 else ""

    with PAIRS_CSV.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=PAIR_FIELDS)
        w.writeheader()
        for p in pairs:
            w.writerow({k: p.get(k, "") for k in PAIR_FIELDS})
    seeds_needed = {int(p["seed_pid"]) for p in pairs if p["seed_pid"] != ""}
    LISTWISE_CANDS.write_text(
        json.dumps({str(s): listwise_lists[s] for s in sorted(seeds_needed)}, indent=1), encoding="utf-8"
    )
    elapsed = time.time() - t0
    save_run({
        "kind": "sample", "argv": sys.argv, "started": datetime.fromtimestamp(t0).isoformat(timespec="seconds"),
        "elapsed_s": round(elapsed, 1), "n_products_visual": n, "n_seeds": args.n_seeds, "seed": args.seed,
        "cross_candidates": len(cross), "band_available": band_available, "free_available": free_available,
        "extra_seed_rounds_hard_negatives": extra_rounds, "pairs": dict(Counter(p["group"] for p in pairs)),
    })
    log(f"{len(pairs)} pares → {PAIRS_CSV} ({elapsed:.1f} s). Por grupo: {dict(Counter(p['group'] for p in pairs))}")


# --------------------------------------------------------------------------- #
# run
# --------------------------------------------------------------------------- #
def config_version(c: str) -> str | None:
    """`text:qwen3:8b@pj-v2` → "pj-v2" (None = versión por defecto)."""
    return c.partition("@")[2] or None


def parse_config(c: str) -> tuple[str, str]:
    mode, _, model = c.partition("@")[0].partition(":")
    if mode not in ("text", "vision") or not model:
        raise SystemExit(f"Config inválida {c!r}: usa text:<modelo> o vision:<modelo>")
    return mode, model


def prefetch_images(pairs: list[dict]) -> dict[str, str]:
    """Descarga (y cachea en disco) todas las imágenes; devuelve {url: error} de las que fallan."""
    urls = sorted({p["image_a"] for p in pairs if p["image_a"]} | {p["image_b"] for p in pairs if p["image_b"]})
    failed = {}
    t0 = time.time()
    for u in urls:
        try:
            pj.load_image(u)
        except pj.ImageUnavailable as exc:
            failed[u] = str(exc)[:200]
    log(f"Imágenes: {len(urls) - len(failed)}/{len(urls)} listas ({time.time() - t0:.1f} s); fallidas: {len(failed)}")
    return failed


def verdict_row(p: dict, config: str, v: pj.Verdict) -> dict:
    status = "ok" if v.json_ok else ("img_fail" if (v.error or "").startswith("imagen") else "json_fail")
    same_raw = "" if v.relation_raw is None else int(v.relation_raw in pj.SAME_RELATIONS)
    return {
        "pair_id": p["pair_id"], "group": p["group"], "pid_a": p["pid_a"], "pid_b": p["pid_b"],
        "config": config, "mode": v.mode, "model": v.model, "prompt_version": v.prompt_version,
        "status": status, "relation": v.relation, "relation_raw": v.relation_raw or "",
        "same_product": int(v.same_product), "same_product_raw": same_raw, "confidence": round(v.confidence, 3),
        "guard": v.guard or "", "json_ok": int(v.json_ok), "error": (v.error or "")[:200],
        "latency_s": round(v.latency_s, 3),
        "compute_s": "" if v.compute_s is None else round(v.compute_s, 3),
        "load_s": "" if v.load_s is None else round(v.load_s, 3),
        "output_tokens": v.output_tokens or "", "prompt_tokens": v.prompt_tokens or "", "cached": int(v.cached),
        "comparison": json.dumps(
            {**v.comparison, **({"_conflicto": v.conflict, "_senales": v.signals} if pj.is_v2(v.prompt_version) else {})},
            ensure_ascii=False, default=str),
        "reasoning": (v.reasoning or "").replace("\n", " ")[:400], "ts": datetime.now().isoformat(timespec="seconds"),
    }


def run_config(config: str, pairs: list[dict], views: dict, done: set) -> None:
    mode, model = parse_config(config)
    todo = [p for p in pairs if (p["pair_id"], config) not in done]
    if not todo:
        log(f"{config}: nada pendiente")
        return
    log(f"== {config}: {len(todo)} pares pendientes")
    sampler = PowerSampler()
    sampler.start()
    t0 = time.time()
    lat, n_new, consecutive_err = [], 0, 0
    for i, p in enumerate(todo, 1):
        a, b = views.get(int(p["pid_a"])), views.get(int(p["pid_b"]))
        try:
            v = pj.judge_pair(a, b, mode=mode, model=model, use_cache=True, prompt_version=config_version(config))
            consecutive_err = 0
        except ollama_llm.OllamaModelNotFound:
            sampler.stop()
            raise
        except ollama_llm.OllamaError as exc:
            consecutive_err += 1
            log(f"   {p['pair_id']}: error Ollama {exc}")
            append_csv(RESULTS_CSV, RESULT_FIELDS, {
                "pair_id": p["pair_id"], "group": p["group"], "pid_a": p["pid_a"], "pid_b": p["pid_b"],
                "config": config, "mode": mode, "model": model, "status": "error", "error": str(exc)[:200],
                "ts": datetime.now().isoformat(timespec="seconds"),
            })
            if consecutive_err >= 5:
                sampler.stop()
                raise SystemExit("5 errores seguidos de Ollama: abortando")
            continue
        append_csv(RESULTS_CSV, RESULT_FIELDS, verdict_row(p, config, v))
        if not v.cached and v.json_ok:
            lat.append(v.latency_s)
            n_new += 1
        if i % 10 == 0 or i == len(todo):
            el = time.time() - t0
            eta = el / i * (len(todo) - i)
            log(f"   {config}: {i}/{len(todo)}  media {statistics.fmean(lat) if lat else 0:.1f} s/par  "
                f"ETA {eta / 60:.1f} min  último={v.relation}")
    power = sampler.stop()
    elapsed = time.time() - t0
    save_run({
        "kind": "run", "config": config, "argv": sys.argv, "started": datetime.fromtimestamp(t0).isoformat(timespec="seconds"),
        "elapsed_s": round(elapsed, 1), "n_pairs": len(todo), "n_new_calls": n_new,
        "mean_power_w": round(power, 1) if power else None, "power_samples": len(sampler.samples),
    })
    log(f"== {config}: listo en {elapsed / 60:.1f} min; potencia media GPU {fmt(power, 1)} W")


def run_listwise(config: str, pairs: list[dict], views: dict, n_targets: int, done: set) -> None:
    mode, model = parse_config(config)
    if mode != "text":
        raise SystemExit("El modo lista solo se evalúa en texto")
    if not LISTWISE_CANDS.exists():
        raise SystemExit("Falta listwise_candidates.json: corre `sample` primero")
    lists = json.loads(LISTWISE_CANDS.read_text(encoding="utf-8"))
    band_pairs = [p for p in pairs if p["seed_pid"] not in ("", None)]
    by_band = defaultdict(list)
    for p in band_pairs:
        by_band[p["group"]].append(p)
    chosen, seen_targets = [], set()
    per = max(1, n_targets // max(1, len(by_band)))
    for band in [b[2] for b in BANDS]:
        k = 0
        for p in by_band.get(band, []):
            if k >= per:
                break
            if p["seed_pid"] in seen_targets:
                continue
            chosen.append(p)
            seen_targets.add(p["seed_pid"])
            k += 1
    pair_by_key = {(int(p["pid_a"]), int(p["pid_b"])): p["pair_id"] for p in pairs}
    all_cands = {int(c) for p in chosen for c, _ in lists.get(str(p["seed_pid"]), [])[:8]}
    missing = [pid for pid in all_cands if pid not in views]
    views.update(pj.listing_views(missing))
    log(f"== listwise {config}: {len(chosen)} objetivos × ≤8 candidatas")
    sampler = PowerSampler()
    sampler.start()
    t0 = time.time()
    for i, p in enumerate(chosen, 1):
        target = int(p["seed_pid"])
        if (str(target), config) in done:
            continue
        partner = int(p["pid_b"]) if int(p["pid_a"]) == target else int(p["pid_a"])
        cands = [int(c) for c, _ in lists[str(target)][:8]]
        if partner not in cands:
            cands = cands[:7] + [partner]
        try:
            verdicts = pj.judge_listwise(views[target], [views[c] for c in cands], model=model, use_cache=True)
        except ollama_llm.OllamaError as exc:
            log(f"   objetivo {target}: error {exc}")
            continue
        for pos, (c, v) in enumerate(zip(cands, verdicts), 1):
            key = tuple(sorted((target, c)))
            append_csv(LISTWISE_CSV, LISTWISE_FIELDS, {
                "config": config, "target_pid": target, "cand_pid": c, "position": pos, "n_cands": len(cands),
                "pair_id": pair_by_key.get(key, ""), "relation": v.relation, "relation_raw": v.relation_raw or "",
                "same_product": int(v.same_product), "confidence": round(v.confidence, 3), "json_ok": int(v.json_ok),
                "error": (v.error or "")[:200], "latency_s": round(v.latency_s, 3),
                "compute_s": "" if v.compute_s is None else round(v.compute_s, 3),
                "load_s": "" if v.load_s is None else round(v.load_s, 3),
                "output_tokens": v.output_tokens or "", "prompt_tokens": v.prompt_tokens or "",
                "cached": int(v.cached), "ts": datetime.now().isoformat(timespec="seconds"),
            })
        log(f"   listwise {config}: {i}/{len(chosen)} (objetivo {target}, {len(cands)} candidatas, "
            f"{sum(v.latency_s for v in verdicts):.1f} s)")
    power = sampler.stop()
    save_run({
        "kind": "listwise", "config": config, "argv": sys.argv,
        "started": datetime.fromtimestamp(t0).isoformat(timespec="seconds"),
        "elapsed_s": round(time.time() - t0, 1), "n_targets": len(chosen),
        "mean_power_w": round(power, 1) if power else None,
    })


def cmd_run(args) -> None:
    pairs = read_csv(PAIRS_CSV)
    if not pairs:
        raise SystemExit("No hay pairs.csv: corre `sample` primero")
    if args.groups:
        wanted = {g.strip() for g in args.groups.split(",") if g.strip()}
        pairs = [p for p in pairs if p["group"] in wanted]
    if args.per_group:
        subset = []
        for g in GROUP_ORDER:
            ps = [p for p in pairs if p["group"] == g]  # dentro de banda: orden por coseno ascendente
            if len(ps) > args.per_group:
                idx = sorted({int(round(i)) for i in np.linspace(0, len(ps) - 1, args.per_group)})
                ps = [ps[i] for i in idx]
            subset.extend(ps)
        pairs = subset
        log(f"Submuestra: {len(pairs)} pares ({args.per_group} por grupo, espaciados por coseno)")
    configs = [c.strip() for c in args.configs.split(",") if c.strip()]
    listwise = [c.strip() for c in (args.listwise or "").split(",") if c.strip()]
    for c in configs + listwise:
        ollama_llm.ensure_model(parse_config(c)[1])  # falla fuerte si falta un modelo
    if any(parse_config(c)[0] == "vision" for c in configs):
        prefetch_images(pairs)
    pids = sorted({int(p["pid_a"]) for p in pairs} | {int(p["pid_b"]) for p in pairs})
    views = pj.listing_views(pids)
    done = {(r["pair_id"], r["config"]) for r in read_csv(RESULTS_CSV) if r.get("status") != "error"}
    done_lw = {(r["target_pid"], r["config"]) for r in read_csv(LISTWISE_CSV)}
    for c in configs:
        run_config(c, pairs, views, done)
    for c in listwise:
        run_listwise(c, pairs, views, args.listwise_n, done_lw)
    if not args.no_report:
        cmd_report(args)


# --------------------------------------------------------------------------- #
# report
# --------------------------------------------------------------------------- #
def _latest(rows: list[dict]) -> dict[tuple[str, str], dict]:
    out = {}
    for r in rows:
        out[(r["pair_id"], r["config"])] = r  # la última fila gana (reanudaciones)
    return out


def cmd_report(args) -> None:
    pairs = read_csv(PAIRS_CSV)
    res = _latest(read_csv(RESULTS_CSV))
    runs = load_runs()
    lw = read_csv(LISTWISE_CSV)
    pair_by_id = {p["pair_id"]: p for p in pairs}
    configs = []
    for r in res.values():
        if r["config"] not in configs:
            configs.append(r["config"])
    L: list[str] = []
    w = L.append

    w("# Benchmark del juez de pares LLM/VLM — 2026-09-24")
    w("")
    w("> Generado por `scripts/judge_benchmark.py report` a partir de `docs/evidencia/judge-benchmark/`"
      " (`pairs.csv`, `results.csv`, `listwise.csv`, `runs.json`). **Todas las cifras de este bloque salen"
      " del script; nada se etiquetó a mano.** Agente: `agente-juez`, rama `feat/pair-judge`.")
    w("")

    # ---- 1. Comandos, entorno y tiempos
    w("## 1. Comandos, entorno y tiempo total")
    w("")
    sample_run = next((r for r in runs if r["kind"] == "sample"), None)
    cmds = []
    for r in runs:
        c = "py scripts/judge_benchmark.py " + " ".join(r["argv"][1:])
        if c not in cmds:
            cmds.append(c)
    w("```")
    for c in cmds:
        w(c)
    w("py scripts/judge_benchmark.py report")
    w("```")
    w("")
    try:
        ver = ollama_llm.requests.get(ollama_llm.resolve_base_url() + "/api/version", timeout=3).json().get("version")
    except Exception:  # noqa: BLE001
        ver = "n/d"
    total = sum(r.get("elapsed_s", 0) for r in runs)
    w(f"- Ollama {ver}; GPU RTX 4060 Laptop 8 GB; prompt `{pj.PROMPT_VERSION}` (pares) y `{pj.LISTWISE_PROMPT_VERSION}` (lista);"
      f" regla de coherencia {'activa' if pj.GUARD_ENABLED else 'inactiva'}; temperatura 0; `think=false`.")
    w(f"- Tiempo total medido (muestreo + todas las corridas): **{total / 60:.1f} min** "
      f"({len(runs)} tramos en `runs.json`).")
    w("")
    w("| Tramo | Inicio | Duración (min) | Pares/objetivos | Llamadas nuevas | Potencia GPU media (W) |")
    w("|---|---|---|---|---|---|")
    for r in runs:
        if r["kind"] == "sample":
            label, count, power = "muestreo", sum(r.get("pairs", {}).values()), ""
        else:
            label = f"{r['kind']} `{r.get('config')}`"
            count = r.get("n_pairs", r.get("n_targets", ""))
            power = fmt(r.get("mean_power_w"), 1)
        w(f"| {label} | {r['started']} | {r.get('elapsed_s', 0) / 60:.1f} | {count} | {r.get('n_new_calls', '')} | {power} |")
    w("")

    # ---- 2. Muestra
    w("## 2. Muestra de pares")
    w("")
    if sample_run:
        w(f"- Semilla {sample_run['seed']}; {sample_run['n_seeds']} productos al azar entre "
          f"{sample_run['n_products_visual']} con embedding visual; top-10 vecinos exactos (coseno SigLIP). "
          f"Pares entre proveedores con coseno ≥ 0.80 disponibles: {sample_run['cross_candidates']} "
          f"(por banda: {', '.join(f'{k}: {v}' for k, v in sample_run['band_available'].items())}).")
        w(f"- Etiquetas libres disponibles: {', '.join(f'{k}: {v}' for k, v in sample_run['free_available'].items())}"
          f" (rondas extra de 400 semillas para negativos duros: {sample_run['extra_seed_rounds_hard_negatives']}).")
    w("")
    w("| Grupo | Pares | Coseno visual medio (mín–máx) | Coseno texto medio | Ratio de título medio | Ratio de precio > 3 | Se espera |")
    w("|---|---|---|---|---|---|---|")
    for g in GROUP_ORDER:
        ps = [p for p in pairs if p["group"] == g]
        if not ps:
            continue
        vc = [float(p["visual_cos"]) for p in ps if p["visual_cos"]]
        tc = [float(p["text_cos"]) for p in ps if p["text_cos"]]
        tr = [float(p["title_ratio"]) for p in ps if p["title_ratio"]]
        pr = [float(p["price_ratio"]) for p in ps if p["price_ratio"]]
        exp = {"1": "mismo producto", "0": "distinto"}.get(ps[0]["expected_same"], "—")
        vtxt = f"{statistics.fmean(vc):.3f} ({min(vc):.3f}–{max(vc):.3f})" if vc else "n/d"
        w(f"| {g} | {len(ps)} | {vtxt} | {fmt(statistics.fmean(tc) if tc else None, 3)} | "
          f"{fmt(statistics.fmean(tr) if tr else None, 2)} | {sum(1 for x in pr if x > 3)} | {exp} |")
    w(f"| **total** | {len(pairs)} | | | | | |")
    w("")

    # ---- 3. Rendimiento
    w("## 3. Rendimiento por configuración")
    w("")
    w("Latencias solo de llamadas nuevas con JSON válido (no cacheadas). *Pared* = reloj de pared de la llamada"
      " HTTP (incluye cola y recargas si otro proceso usa Ollama); *cómputo* = `prompt_eval + eval` que reporta"
      " Ollama (sin carga ni cola). *Recargas* = llamadas con `load_duration` > 1 s. `img_fail` = no se pudo"
      " descargar una imagen (no se llama al modelo). Costo por 1.000 pares = cómputo medio × 1.000 (secuencial,"
      " una GPU); energía = potencia media de la GPU (nvidia-smi) × ese tiempo (solo la tarjeta).")
    w("")
    w("| Config | Pares | JSON inválido | img_fail | error | Pared media (s) | Pared p90 | Cómputo medio (s) | Cómputo p50 | Cómputo p90 | Recargas | Tokens salida | Tokens entrada | Regla aplicada | GPU h / 1.000 pares | kWh / 1.000 pares |")
    w("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    perf = {}
    power_by_cfg = {}
    for r in runs:
        if r["kind"] == "run" and r.get("mean_power_w"):
            power_by_cfg[r["config"]] = r["mean_power_w"]
    for c in configs:
        rows = [r for (pid, cc), r in res.items() if cc == c]
        called = [r for r in rows if r["status"] in ("ok", "json_fail")]
        jf = sum(1 for r in rows if r["status"] == "json_fail")
        imf = sum(1 for r in rows if r["status"] == "img_fail")
        err = sum(1 for r in rows if r["status"] == "error")
        lat = [float(r["latency_s"]) for r in rows if r["status"] == "ok" and r["cached"] == "0"]
        comp = [float(r["compute_s"]) for r in rows
                if r["status"] == "ok" and r["cached"] == "0" and r.get("compute_s")]
        reloads = sum(1 for r in rows if r.get("load_s") and float(r["load_s"]) > 1.0)
        tok = [int(r["output_tokens"]) for r in rows if r["status"] == "ok" and r["output_tokens"]]
        ptok = [int(r["prompt_tokens"]) for r in rows if r["status"] == "ok" and r["prompt_tokens"]]
        guard = sum(1 for r in rows if r["guard"])
        ok = sum(1 for r in rows if r["status"] == "ok")
        wall_mean = statistics.fmean(lat) if lat else None
        mean = statistics.fmean(comp) if comp else wall_mean
        pw = power_by_cfg.get(c)
        hours = mean * 1000 / 3600 if mean else None
        kwh = pw * mean * 1000 / 3.6e6 if (pw and mean) else None
        perf[c] = {"mean": mean, "p90": percentile(comp, 90), "hours": hours, "kwh": kwh, "json_fail": jf, "n": len(rows)}
        w(f"| `{c}` | {len(rows)} | {jf} ({pct(jf, len(called))}) | {imf} | {err} | {fmt(wall_mean)} | "
          f"{fmt(percentile(lat, 90))} | {fmt(statistics.fmean(comp) if comp else None)} | {fmt(percentile(comp, 50))} | "
          f"{fmt(percentile(comp, 90))} | {reloads} | {fmt(statistics.fmean(tok) if tok else None, 0)} | "
          f"{fmt(statistics.fmean(ptok) if ptok else None, 0)} | {guard} ({pct(guard, ok)}) | {fmt(hours)} | {fmt(kwh, 3)} |")
    w("")

    # ---- 4. Distribución por banda
    w("## 4. Veredictos por banda y grupo")
    w("")
    w("% «mismo producto» (SAME o VARIANT) sobre veredictos válidos; entre paréntesis, el mismo porcentaje sin la"
      " regla de coherencia (decisión cruda del modelo).")
    w("")
    w("| Grupo | " + " | ".join(f"`{c}`" for c in configs) + " |")
    w("|---|" + "---|" * len(configs))
    for g in GROUP_ORDER:
        cells = []
        for c in configs:
            rows = [r for (pid, cc), r in res.items() if cc == c and r["group"] == g and r["status"] == "ok"]
            s = sum(int(r["same_product"]) for r in rows)
            sr = sum(int(r["same_product_raw"] or 0) for r in rows)
            cells.append(f"{pct(s, len(rows))} ({pct(sr, len(rows))}) n={len(rows)}")
        if any("n=0" not in x for x in cells):
            w(f"| {g} | " + " | ".join(cells) + " |")
    w("")
    for c in configs:
        w(f"**`{c}`** — conteo por relación final (SAME / VARIANT / DIFFERENT_MODEL / DIFFERENT / UNSURE; fallos aparte)")
        w("")
        w("| Grupo | SAME | VARIANT | DIFFERENT_MODEL | DIFFERENT | UNSURE | fallos |")
        w("|---|---|---|---|---|---|---|")
        for g in GROUP_ORDER:
            rows = [r for (pid, cc), r in res.items() if cc == c and r["group"] == g]
            if not rows:
                continue
            cnt = Counter(r["relation"] for r in rows if r["status"] == "ok")
            fails = sum(1 for r in rows if r["status"] != "ok")
            w(f"| {g} | " + " | ".join(str(cnt.get(rel, 0)) for rel in RELATIONS) + f" | {fails} |")
        w("")

    # ---- 5. Acuerdo entre modelos
    w("## 5. Acuerdo entre configuraciones (kappa de Cohen)")
    w("")
    w("Binario «mismo producto» sobre los pares con veredicto válido en ambas configuraciones. Celda: κ final"
      " / κ sin regla / % de acuerdo final / n.")
    w("")
    w("| | " + " | ".join(f"`{c}`" for c in configs) + " |")
    w("|---|" + "---|" * len(configs))
    kappas = {}
    for c1 in configs:
        cells = []
        for c2 in configs:
            if c1 == c2:
                cells.append("—")
                continue
            common = [pid for pid in pair_by_id if res.get((pid, c1), {}).get("status") == "ok"
                      and res.get((pid, c2), {}).get("status") == "ok"]
            x = [res[(pid, c1)]["same_product"] for pid in common]
            y = [res[(pid, c2)]["same_product"] for pid in common]
            xr = [res[(pid, c1)]["same_product_raw"] for pid in common]
            yr = [res[(pid, c2)]["same_product_raw"] for pid in common]
            k, kr = cohen_kappa(x, y), cohen_kappa(xr, yr)
            agree = sum(1 for a, b in zip(x, y) if a == b)
            kappas[(c1, c2)] = k
            cells.append(f"{fmt(k)} / {fmt(kr)} / {pct(agree, len(common))} / {len(common)}")
        w(f"| `{c1}` | " + " | ".join(cells) + " |")
    w("")
    base_configs = [c for c in configs if "@" not in c]
    if len(base_configs) >= 2:
        w("Acuerdo de TODAS las configuraciones (binario, pares con veredicto válido en todas):")
        w("")
        w("| Grupo | Pares | Todas de acuerdo | Mayoría «mismo» |")
        w("|---|---|---|---|")
        for g in GROUP_ORDER + ["total"]:
            ids = [p["pair_id"] for p in pairs if (g == "total" or p["group"] == g)]
            ids = [pid for pid in ids if all(res.get((pid, c), {}).get("status") == "ok" for c in base_configs)]
            if not ids:
                continue
            allag = sum(1 for pid in ids if len({res[(pid, c)]["same_product"] for c in base_configs}) == 1)
            maj = sum(1 for pid in ids if sum(int(res[(pid, c)]["same_product"]) for c in base_configs) * 2 > len(base_configs))
            w(f"| {g} | {len(ids)} | {allag} ({pct(allag, len(ids))}) | {maj} ({pct(maj, len(ids))}) |")
        w("")

    # ---- 6. Etiquetas libres
    w("## 6. Acuerdo con las etiquetas libres")
    w("")
    w("% de veredictos válidos que coinciden con lo esperado (final / sin regla). `titulo_identico_cross` y"
      " `mismo_prov_casi_identico` esperan «mismo producto»; `mismo_prov_titulo_distinto` espera «distinto».")
    w("")
    w("| Grupo (esperado) | " + " | ".join(f"`{c}`" for c in configs) + " |")
    w("|---|" + "---|" * len(configs))
    for g, exp_same in FREE_GROUPS.items():
        cells = []
        for c in configs:
            rows = [r for (pid, cc), r in res.items() if cc == c and r["group"] == g and r["status"] == "ok"]
            hit = sum(1 for r in rows if int(r["same_product"]) == int(exp_same))
            hit_raw = sum(1 for r in rows if int(r["same_product_raw"] or 0) == int(exp_same))
            unsure = sum(1 for r in rows if r["relation"] == "UNSURE")
            cells.append(f"{pct(hit, len(rows))} / {pct(hit_raw, len(rows))} (UNSURE {unsure}, n={len(rows)})")
        w(f"| {g} ({'mismo' if exp_same else 'distinto'}) | " + " | ".join(cells) + " |")
    w("")

    # ---- 7. Regla de coherencia
    w("## 7. Regla de coherencia: cuándo cambió la decisión")
    w("")
    w("| Config | Aplicada | Motivos más frecuentes |")
    w("|---|---|---|")
    for c in configs:
        rows = [r for (pid, cc), r in res.items() if cc == c and r["guard"]]
        motives = Counter(r["guard"] for r in rows).most_common(3)
        w(f"| `{c}` | {len(rows)} | " + "; ".join(f"{m} ({k})" for m, k in motives) + " |")
    w("")
    w("Distribución de la lista de comprobación (`comparacion`) por configuración, % de veredictos válidos"
      " (si / no / desconocido). Una columna casi siempre en «no» indica que el modelo no usa el campo con"
      " sentido y la regla que depende de él no es fiable para ese modelo.")
    w("")
    ck_keys = ["mismo_tipo", "misma_funcion", "mismo_modelo", "misma_capacidad", "combo_vs_suelto", "solo_variantes"]
    w("| Config | " + " | ".join(ck_keys) + " |")
    w("|---|" + "---|" * len(ck_keys))
    for c in configs:
        rows = [r for (pid, cc), r in res.items() if cc == c and r["status"] == "ok"]
        comps = [json.loads(r["comparison"] or "{}") for r in rows]
        cells = []
        for k in ck_keys:
            vals = Counter(str(cp.get(k, "")).lower() for cp in comps)
            cells.append(" / ".join(pct(vals.get(v, 0), len(comps)) for v in ("si", "no", "desconocido")))
        w(f"| `{c}` | " + " | ".join(cells) + " |")
    w("")
    insuf = re.compile(r"(no hay (suficiente|informaci)|informaci[oó]n insuficiente|no se puede (determinar|confirmar)"
                       r"|no es posible (determinar|confirmar)|falta informaci)", re.IGNORECASE)
    w("«UNSURE encubierto»: veredictos cuyo razonamiento admite falta de información (regex: «no hay suficiente»,"
      " «información insuficiente», «no se puede determinar/confirmar»…) pero cuya relación NO es UNSURE.")
    w("")
    w("| Config | Veredictos válidos | Razonamiento «sin información» | …con DIFFERENT_MODEL/DIFFERENT | …con SAME/VARIANT | UNSURE emitidos |")
    w("|---|---|---|---|---|---|")
    for c in configs:
        rows = [r for (pid, cc), r in res.items() if cc == c and r["status"] == "ok"]
        hits = [r for r in rows if insuf.search(r["reasoning"] or "")]
        w(f"| `{c}` | {len(rows)} | {len(hits)} | "
          f"{sum(1 for r in hits if r['relation'] in ('DIFFERENT_MODEL', 'DIFFERENT'))} | "
          f"{sum(1 for r in hits if r['relation'] in ('SAME', 'VARIANT'))} | "
          f"{sum(1 for r in rows if r['relation'] == 'UNSURE')} |")
    w("")
    w("Políticas alternativas calculadas **offline** con la decisión cruda y la comparación guardadas (no hace"
      " falta re-ejecutar el modelo): *cruda* = sin regla; *completa* = regla `pj-v1` (tipo/función → DIFFERENT;"
      " modelo/capacidad/combo → DIFFERENT_MODEL); *ligera* = solo tipo o función en «no». Celda: % «mismo» en"
      " bandas 0.80–0.95 / en banda 0.95–1.0 / acuerdo con etiquetas libres (3 grupos juntos).")
    w("")
    w("| Config | cruda | completa | ligera |")
    w("|---|---|---|---|")
    for c in configs:
        rows = [r for (pid, cc), r in res.items() if cc == c and r["status"] == "ok"]
        cells = []
        for pol in ("cruda", "completa", "ligera"):
            def same(r, pol=pol):
                if pol == "completa":
                    return int(r["same_product"])
                raw = int(r["same_product_raw"] or 0)
                if pol == "cruda" or not raw:
                    return raw
                cp = json.loads(r["comparison"] or "{}")
                return 0 if ("no" in (str(cp.get("mismo_tipo", "")).lower(), str(cp.get("misma_funcion", "")).lower())) else 1
            low = [same(r) for r in rows if r["group"] in ("v080-085", "v085-090", "v090-095")]
            high = [same(r) for r in rows if r["group"] == "v095-100"]
            free = [int(same(r) == int(FREE_GROUPS[r["group"]])) for r in rows if r["group"] in FREE_GROUPS]
            cells.append(f"{pct(sum(low), len(low))} / {pct(sum(high), len(high))} / {pct(sum(free), len(free))}")
        w(f"| `{c}` | " + " | ".join(cells) + " |")
    w("")

    # ---- 8. Modo lista
    if lw:
        w("## 8. Modo lista (objetivo + hasta 8 candidatas en un prompt)")
        w("")
        w("Objetivo = producto semilla de un par de banda; candidatas = sus vecinos visuales de otros proveedores"
          " (orden por similitud; el socio del par se fuerza en la lista). Se compara el veredicto del modo lista"
          " para el par del benchmark con el del modo par del MISMO modelo en texto.")
        w("")
        w("| Config | Objetivos | Candidatas juzgadas | JSON/candidata inválida | Cómputo por candidata (s) | Cómputo por prompt (s) | «mismo» | Acuerdo con modo par (mismo modelo) | κ |")
        w("|---|---|---|---|---|---|---|---|---|")
        for c in sorted({r["config"] for r in lw}):
            rows = [r for r in lw if r["config"] == c]
            targets = {r["target_pid"] for r in rows}
            bad = sum(1 for r in rows if r["json_ok"] == "0")
            lat = [float(r["compute_s"] or r["latency_s"]) for r in rows if r["cached"] == "0"]
            per_prompt = defaultdict(float)
            for r in rows:
                if r["cached"] == "0":
                    per_prompt[r["target_pid"]] += float(r["compute_s"] or r["latency_s"])
            same = sum(int(r["same_product"]) for r in rows if r["json_ok"] == "1")
            x, y = [], []
            for r in rows:
                if r["pair_id"] and r["json_ok"] == "1":
                    pr = res.get((r["pair_id"], c))
                    if pr and pr["status"] == "ok":
                        x.append(r["same_product"])
                        y.append(pr["same_product"])
            agree = sum(1 for a, b in zip(x, y) if a == b)
            w(f"| `{c}` | {len(targets)} | {len(rows)} | {bad} ({pct(bad, len(rows))}) | "
              f"{fmt(statistics.fmean(lat) if lat else None)} | "
              f"{fmt(statistics.fmean(per_prompt.values()) if per_prompt else None, 1)} | "
              f"{same} ({pct(same, len(rows) - bad)}) | {agree}/{len(x)} ({pct(agree, len(x))}) | {fmt(cohen_kappa(x, y))} |")
        w("")
        pos = defaultdict(lambda: [0, 0])
        for r in lw:
            if r["json_ok"] == "1":
                pos[int(r["position"])][0] += int(r["same_product"])
                pos[int(r["position"])][1] += 1
        w("Sesgo de posición (todas las configuraciones de lista): % «mismo» por posición en la lista — "
          + ", ".join(f"pos {k}: {pct(v[0], v[1])}" for k, v in sorted(pos.items())) + ".")
        w("")

    # ---- 8b. Versiones de prompt
    twins = [c for c in configs if "@" in c]
    if twins:
        w("## 8b. Comparación de versiones de prompt (mismo modelo, mismos pares)")
        w("")
        w("Solo los pares juzgados por la versión nueva. Objetivos (orquestador, D-015): «mismo» ≥ 90 % en"
          " `titulo_identico_cross` y ≤ 10 % en `mismo_prov_titulo_distinto`. Celda: % «mismo» · % UNSURE · n.")
        w("")
        for tw in twins:
            base = tw.split("@")[0]
            ids = {pid for (pid, cc), r in res.items() if cc == tw and r["status"] == "ok"}
            w(f"**`{base}` (`{pj.PROMPT_VERSION if '@' not in base else ''}` por defecto = `pj-v1`) frente a `{tw}`**")
            w("")
            w("| Grupo | `" + base + "` | `" + tw + "` |")
            w("|---|---|---|")
            summary = {}
            for g in ["titulo_identico_cross", "mismo_prov_titulo_distinto", "v095-100"]:
                cells = []
                for c in (base, tw):
                    rows = [res[(pid, c)] for pid in ids if (pid, c) in res and res[(pid, c)]["status"] == "ok"
                            and res[(pid, c)]["group"] == g]
                    same = sum(int(r["same_product"]) for r in rows)
                    uns = sum(1 for r in rows if r["relation"] == "UNSURE")
                    summary[(c, g)] = (same, len(rows))
                    cells.append(f"{pct(same, len(rows))} · {pct(uns, len(rows))} · n={len(rows)}")
                w(f"| {g} | " + " | ".join(cells) + " |")
            for c in (base, tw):
                rows = [res[(pid, c)] for pid in ids if (pid, c) in res and res[(pid, c)]["status"] == "ok"]
                comp = [float(r["compute_s"]) for r in rows if r.get("compute_s") and r["cached"] == "0"]
                lat = [float(r["latency_s"]) for r in rows if r["cached"] == "0"]
                if not comp:  # veredictos cacheados: usar la latencia guardada en la corrida original
                    comp = [float(r["compute_s"]) for r in rows if r.get("compute_s")]
                    lat = [float(r["latency_s"]) for r in rows]
                s1, n1 = summary.get((c, "titulo_identico_cross"), (0, 0))
                s2, n2 = summary.get((c, "mismo_prov_titulo_distinto"), (0, 0))
                ok = n1 and n2 and s1 / n1 >= 0.90 and s2 / n2 <= 0.10
                w(f"- `{c}`: cómputo medio {fmt(statistics.fmean(comp) if comp else None)} s/par (p90 "
                  f"{fmt(percentile(comp, 90))}), pared {fmt(statistics.fmean(lat) if lat else None)} s; "
                  f"UNSURE total {sum(1 for r in rows if r['relation'] == 'UNSURE')}/{len(rows)}; "
                  f"**objetivos {'CUMPLIDOS' if ok else 'NO cumplidos'}** "
                  f"(título idéntico {pct(s1, n1)} ≥ 90 %; negativos duros {pct(s2, n2)} ≤ 10 %).")
            w("")
            vague = re.compile(r"(no mencionad|no especificad|desconocid|no aparece|no indica|sin informaci|"
                               r"^mism[oa]_|^combo_vs_suelto$|^misma_)", re.IGNORECASE)
            diff = [res[(pid, tw)] for pid in ids if res[(pid, tw)]["relation"] in ("DIFFERENT_MODEL", "DIFFERENT")]
            bad = [r for r in diff if vague.search(str(json.loads(r["comparison"] or "{}").get("_conflicto", "")).strip())]
            w(f"Conflictos no concretos en `{tw}`: {len(bad)} de {len(diff)} veredictos DIFFERENT_* nombran un campo"
              " de la lista o un dato que solo aparece en una publicación (p. ej. «X vs no mencionado»). Una regla"
              " más estricta los pasaría a UNSURE; no cambia el % «mismo».")
            w("")

    # ---- 9. Desacuerdos
    w("## 9. Desacuerdos para revisión humana (15)")
    w("")
    w("Pares donde las configuraciones no coinciden en «mismo producto», repartidos entre grupos (ronda por"
      " grupo; dentro de cada grupo, primero los más divididos). Imágenes: URL del CDN de la foto principal.")
    w("")
    dis = []
    for p in pairs:
        rs = [res.get((p["pair_id"], c)) for c in base_configs]
        if len(base_configs) < 2 or any(r is None or r["status"] != "ok" for r in rs):
            continue
        votes = [int(r["same_product"]) for r in rs]
        if len(set(votes)) > 1:
            split = min(sum(votes), len(votes) - sum(votes))
            dis.append((p, rs, split))
    by_group = defaultdict(list)
    for item in dis:
        by_group[item[0]["group"]].append(item)
    for g in by_group:
        by_group[g].sort(key=lambda t: (-t[2], -float(t[0]["visual_cos"] or 0)))
    picked = []
    while len(picked) < 15 and any(by_group.values()):
        for g in GROUP_ORDER:
            if by_group.get(g) and len(picked) < 15:
                picked.append(by_group[g].pop(0))
    w(f"Total de pares con desacuerdo: {len(dis)} de {sum(1 for p in pairs if all(res.get((p['pair_id'], c), {}).get('status') == 'ok' for c in base_configs))}.")
    w("")
    for n, (p, rs, _) in enumerate(picked, 1):
        w(f"**{n}. `{p['pair_id']}`** ({p['group']}, coseno visual {p['visual_cos'] or 'n/d'}, texto {p['text_cos'] or 'n/d'},"
          f" ratio de precio {p['price_ratio'] or 'n/d'})")
        w(f"- A `{p['pid_a']}` (proveedor {p['supplier_a']}, ${fmt(fnum(p['price_a']), 0)}): {p['title_a']} — {p['image_a']}")
        w(f"- B `{p['pid_b']}` (proveedor {p['supplier_b']}, ${fmt(fnum(p['price_b']), 0)}): {p['title_b']} — {p['image_b']}")
        w("- Veredictos: " + "; ".join(
            f"`{c}` → {r['relation']} ({float(r['confidence']):.2f})" + (f" [crudo {r['relation_raw']}]" if r["guard"] else "")
            for c, r in zip(base_configs, rs)))
        w("")

    w(MARKER)
    auto = "\n".join(L) + "\n"
    manual = ""
    if REPORT_MD.exists():
        old = REPORT_MD.read_text(encoding="utf-8")
        if MARKER in old:
            manual = old.split(MARKER, 1)[1].lstrip("\n")
    REPORT_MD.write_text(auto + ("\n" + manual if manual else ""), encoding="utf-8")
    log(f"Reporte → {REPORT_MD}")


def main() -> None:
    for stream in (sys.stdout, sys.stderr):  # cp1252 when redirected on Windows: '≥', '→', '×' (H-124)
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("sample")
    s.add_argument("--seed", type=int, default=42)
    s.add_argument("--n-seeds", type=int, default=400)
    s.add_argument("--per-band", type=int, default=25)
    s.add_argument("--per-free", type=int, default=20)
    r = sub.add_parser("run")
    r.add_argument("--configs", default="text:gemma3:4b,text:qwen3:8b,vision:qwen2.5vl:7b")
    r.add_argument("--listwise", default="", help="configs text:<modelo> para el experimento de lista")
    r.add_argument("--listwise-n", type=int, default=20)
    r.add_argument("--no-report", action="store_true")
    r.add_argument("--groups", default="", help="solo estos grupos (coma), p. ej. v080-085,v085-090")
    r.add_argument("--per-group", type=int, default=0, help="máximo de pares por grupo (espaciados por coseno)")
    sub.add_parser("report")
    args = ap.parse_args()
    {"sample": cmd_sample, "run": cmd_run, "report": cmd_report}[args.cmd](args)


if __name__ == "__main__":
    main()
