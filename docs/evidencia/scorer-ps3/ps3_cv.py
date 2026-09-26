"""Scorer ``ps3``: validación cruzada por par sobre las 900 etiquetas CLAUDE, umbrales ``psb-v3`` y comparación con
``ps2`` (agente-ps3, H-330…H-339, D-300…D-309).

Script de evidencia (no es código de la aplicación: vive junto a sus salidas y solo usa funciones ya existentes de
``services/pair_scorer`` y ``services/label_calibration``; mismo protocolo que ``scripts/calib_scorer_cv.py``).

    # 1) CV pesada (CPU; lee mse_dev, no escribe la BD): OOF por par y por configuración
    py docs/evidencia/scorer-ps3/ps3_cv.py --stage cv
    # 2) informe (ligero): tablas, umbrales psb-v3, matrices de confusión, los 41 positivos GRAY de b03
    py docs/evidencia/scorer-ps3/ps3_cv.py --stage report --chosen ps3-w1
    # 3) procedencia del modelo final (tras ``train_pair_scorer --version ps3``)
    py docs/evidencia/scorer-ps3/ps3_cv.py --stage provenance --chosen ps3-w1
    # 4) impacto en la población (tras ``score_candidate_pairs --version ps3``): añade --population al informe

Protocolo de la CV (idéntico al de la calibración, D-211): los pares CLAUDE presentes en ``candidate_pairs`` se
reparten en 5 folds con ``GroupKFold`` sobre las componentes conexas del grafo de pares etiquetados (ningún producto
en dos folds); en cada fold y configuración se entrena el scorer completo (etiquetas libres ``psl-v1`` + CLAUDE de los
otros folds como ``pos_human``/``neg_human``, CV interna, isotónica, prior anclado en las reglas, variante ``main``)
**sin ninguna fila de los pares de prueba** (tampoco sus etiquetas libres) y se puntúan con ``Scorer.p_same``.

Configuraciones: ``libre`` (sin CLAUDE), ``ps2proto-w1`` (solo CLAUDE de b01+b02, peso 1: el protocolo de ``ps2``
reentrenado sobre los pares de hoy), ``ps3-w1`` y ``ps3-w3`` (las 900 CLAUDE, peso 1 y 3). ``ps2`` = el ``p_same``
guardado hoy en ``pair_scores`` (modelo de la mañana, entrenado con b01+b02: dentro de muestra para esos lotes).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "manage.py").exists())
sys.path.insert(0, str(ROOT))
from saturation_engine.console import utf8_stdio  # noqa: E402

utf8_stdio()
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from django.conf import settings  # noqa: E402
from django.db import connection  # noqa: E402

from saturation_engine.services import label_calibration as lcal  # noqa: E402
from saturation_engine.services import labels_common as lc  # noqa: E402
from saturation_engine.services.pair_scorer import calibrate as cal  # noqa: E402
from saturation_engine.services.pair_scorer import features as F  # noqa: E402
from saturation_engine.services.pair_scorer import labels as L  # noqa: E402
from saturation_engine.services.pair_scorer import predict as P  # noqa: E402
from saturation_engine.services.pair_scorer import train as T  # noqa: E402
from saturation_engine.services.pair_scorer.config import LABELS_V1, MODEL_V1, merged  # noqa: E402

HERE = Path(__file__).resolve().parent
CONFIGS = {
    "libre": {"labels": "libre", "hw": None},
    "ps2proto-w1": {"labels": "b01b02", "hw": 1.0},
    "ps3-w1": {"labels": "all", "hw": 1.0},
    "ps3-w3": {"labels": "all", "hw": 3.0},
    # sensibilidad: con ~105k filas libres, las CLAUDE pesan 0.7 % a peso 1 (en ps2 eran 10.5 % de 5,549)
    "ps3-w10": {"labels": "all", "hw": 10.0},
    "ps3-w20": {"labels": "all", "hw": 20.0},
}
DEFAULT_CONFIGS = "libre,ps2proto-w1,ps3-w1,ps3-w3"
PSB_V2 = {"accept": 0.50, "reject": 0.005}
REJECT_GRID = [0.0005, 0.001, 0.0015, 0.002, 0.0025, 0.003, 0.004, 0.005, 0.006, 0.008, 0.01, 0.015, 0.02]
ACCEPT_GRID = [0.10, 0.15, 0.20, 0.25, 0.30, 0.35, 0.40, 0.45, 0.50, 0.55, 0.60, 0.65, 0.70, 0.75, 0.80, 0.85,
               0.90, 0.95]
MAX_FNR, MAX_FPR = 0.02, 0.005
LABEL_ORDER = ["SAME", "VARIANT", "DIFFERENT", "UNSURE"]
BANDS = ["ACCEPT", "GRAY", "REJECT"]
OUT: list[str] = []


def w(line: str = "") -> None:
    OUT.append(line)


def table(header, rows) -> None:
    OUT.extend(lcal.md_table(header, rows))
    OUT.append("")


def fmt_t(t) -> str:
    return "—" if t is None or (isinstance(t, float) and not math.isfinite(t)) else f"{t:g}"


def retry_memory(fn, what: str, tries: int = 12, wait: float = 30.0):
    """Reintenta ``fn()`` si falla por memoria (la memoria comprometida de la máquina está al límite por otros
    procesos, H-279: los picos ajenos son transitorios). El cálculo es determinista: reintentar no cambia nada."""
    import gc

    for i in range(tries):
        try:
            return fn()
        except MemoryError as exc:
            gc.collect()
            print(f"[{datetime.now():%H:%M:%S}] sin memoria en {what} (intento {i + 1}/{tries}: {exc}); "
                  f"espero {wait:.0f} s", flush=True)
            time.sleep(wait)
    return fn()


MM_ROOT = ROOT / "raw_data" / "ps3_cv" / "mm"


def _mm_dir() -> Path:
    """Carpeta de los arrays en disco de este proceso (se borran las de procesos que ya terminaron)."""
    import shutil

    MM_ROOT.mkdir(parents=True, exist_ok=True)
    for old in MM_ROOT.iterdir():
        if old.name != str(os.getpid()):
            shutil.rmtree(old, ignore_errors=True)
    d = MM_ROOT / str(os.getpid())
    d.mkdir(exist_ok=True)
    return d


def load_pair_frame_streaming(build_version: str | None = None, chunk: int = 100_000) -> pd.DataFrame:
    """``features.load_pair_frame`` con el mismo SQL (``_PAIR_SQL``, mismo ORDER BY) y la misma conversión por
    columna, pero (1) con un cursor de servidor: el original usa un cursor de cliente y libpq recibe los 8.1 M de
    filas de una vez (con la memoria comprometida al límite, el socket falla: WinError 10055); y (2) con cada
    columna en un archivo de ``raw_data/ps3_cv/mm/<pid>/`` abierto como ``np.memmap`` de solo lectura: las páginas
    respaldadas por archivo no cuentan contra la memoria comprometida (H-279). Mismos valores y tipos."""
    from django.db import transaction

    where, params = "", None
    if build_version:
        where, params = "WHERE build_version = %s", [build_version]
    d = _mm_dir()
    i64 = ("pid_a", "pid_b", "supplier_a", "supplier_b")
    dtypes = {c: (np.int64 if c in i64 else bool if c in F._FLAG_COLUMNS else np.int32 if c in F._INT_COLUMNS
                  else np.float32) for c in F.PAIR_COLUMNS}
    connection.ensure_connection()
    fhs = {c: open(d / f"pairs-{c}.bin", "wb") for c in F.PAIR_COLUMNS}
    n = 0
    try:
        with transaction.atomic():
            with connection.connection.cursor(name="ps3_pair_frame") as cur:
                cur.itersize = chunk
                cur.execute(F._PAIR_SQL.format(where=where), params)
                while True:
                    rows = cur.fetchmany(chunk)
                    if not rows:
                        break
                    arr = np.array(rows, dtype=np.float64)
                    for j, col in enumerate(F.PAIR_COLUMNS):
                        v = arr[:, j]
                        if col in i64:
                            v = v.astype(np.int64)
                        elif col in F._FLAG_COLUMNS:
                            v = v > 0.5
                        elif col in F._INT_COLUMNS:
                            v = v.astype(np.int32)
                        else:
                            v = v.astype(np.float32)
                        v.tofile(fhs[col])
                    n += len(rows)
                    del arr, rows
    finally:
        for fh in fhs.values():
            fh.close()
    data = {c: (np.memmap(d / f"pairs-{c}.bin", dtype=dtypes[c], mode="r", shape=(n,)) if n
                else np.zeros(0, dtype=dtypes[c])) for c in F.PAIR_COLUMNS}
    return pd.DataFrame(data, copy=False)


_ORIG_BUILD_FEATURES = F.build_features
_ORIG_PSEUDO_RANKS = F.pseudo_cross_ranks


def build_features_chunked(pairs: pd.DataFrame, products, params=None, chunk: int = 1_000_000) -> pd.DataFrame:
    """``features.build_features`` por bloques de filas con el mismo resultado: los rangos pseudo-cruzados (lo único
    que depende de otras filas) se calculan una vez sobre el frame completo y cada bloque recibe su tramo; el resto
    de features es fila a fila. Evita el pico de ~20 arrays float64 de 8.1 M filas (H-279); la matriz resultante
    vive en un archivo abierto como ``np.memmap`` de solo lectura."""
    n = len(pairs)
    if n <= chunk:
        return _ORIG_BUILD_FEATURES(pairs, products, params)
    rk_full = _ORIG_PSEUDO_RANKS(pairs, params)
    pos_of = pd.Series(np.arange(n), index=pairs.index)
    path = _mm_dir() / f"X-{n}-{time.time_ns()}.bin"
    out = np.memmap(path, dtype=np.float32, mode="w+", shape=(n, len(F.ALL_FEATURES)))

    def _slice(frame, params_=None):
        idx = pos_of.loc[frame.index].to_numpy()
        return {k: v[idx] for k, v in rk_full.items()}

    F.pseudo_cross_ranks = _slice
    try:
        for i in range(0, n, chunk):
            part = _ORIG_BUILD_FEATURES(pairs.iloc[i:i + chunk], products, params)
            out[i:i + chunk] = part[list(F.ALL_FEATURES)].to_numpy(dtype=np.float32)
            del part
    finally:
        F.pseudo_cross_ranks = _ORIG_PSEUDO_RANKS
    del rk_full
    out.flush()
    del out
    ro = np.memmap(path, dtype=np.float32, mode="r", shape=(n, len(F.ALL_FEATURES)))
    return pd.DataFrame(ro, columns=list(F.ALL_FEATURES), index=pairs.index, copy=False)


def check_chunked_features(pairs: pd.DataFrame, products, n: int = 250_000, chunk: int = 60_000) -> str:
    """Compara el cálculo por bloques con el original sobre un sub-frame (debe ser idéntico, NaN incluidos)."""
    sub = pairs.iloc[:n]
    a = _ORIG_BUILD_FEATURES(sub, products).to_numpy(dtype=np.float32)
    b = build_features_chunked(sub, products, chunk=chunk).to_numpy(dtype=np.float32)
    same = np.array_equal(a, b, equal_nan=True)
    if not same:
        raise SystemExit("build_features_chunked difiere del original")
    return f"features por bloques == originales en {n:,} filas (bloques de {chunk:,})"


# todas las etapas (y los comandos lanzados con --stage command) cargan los pares por streaming y calculan las
# features por bloques; predict.score_pairs importa build_features por nombre: se parchea también allí
F.load_pair_frame = load_pair_frame_streaming
F.build_features = build_features_chunked
P.build_features = build_features_chunked


def stage_command(args) -> int:
    """Ejecuta un comando de gestión (train_pair_scorer / score_candidate_pairs) con el cargador por streaming."""
    import shlex

    from django.core.management import call_command

    argv = shlex.split(args.cmd_args or "")
    print(f"[{datetime.now():%H:%M:%S}] call_command({args.cmd!r}, {argv}) con features.load_pair_frame por "
          "cursor de servidor", flush=True)
    _orig_rules = T.rules_accept_mask
    T.rules_accept_mask = lambda pairs_, products_: retry_memory(lambda: _orig_rules(pairs_, products_),
                                                                 "ancla de reglas")
    # un fallo por memoria a mitad del comando no deja nada escrito (artefactos al final; pair_scores en una
    # transacción): se repite el comando entero
    retry_memory(lambda: call_command(args.cmd, *argv), args.cmd, tries=6, wait=60.0)
    print(f"[{datetime.now():%H:%M:%S}] fin de {args.cmd}", flush=True)
    return 0


def pair_key(a, b) -> np.ndarray:
    return np.asarray(a, dtype=np.int64) * (1 << 32) + np.asarray(b, dtype=np.int64)


def locate(pairs: pd.DataFrame, pid_a, pid_b) -> np.ndarray:
    keys = pair_key(pairs["pid_a"].to_numpy(), pairs["pid_b"].to_numpy())
    kl = pair_key(pid_a, pid_b)
    order = np.argsort(keys, kind="stable")
    sk = keys[order]
    pos = np.clip(np.searchsorted(sk, kl), 0, len(sk) - 1)
    return np.where(sk[pos] == kl, order[pos], -1).astype(np.int64)


def agg_hash(pid_a, pid_b, hashes) -> str:
    """SHA-1 de las líneas ``pid_a:pid_b:features_hash`` ordenadas por par (huella de un conjunto de filas)."""
    h = hashlib.sha1()
    for a, b, x in sorted(zip(map(int, pid_a), map(int, pid_b), hashes)):
        h.update(f"{a}:{b}:{x}\n".encode())
    return h.hexdigest()


# =============================================================================
# Etapa cv
# =============================================================================
def stage_cv(args) -> int:
    t0 = time.perf_counter()

    def say(msg):
        print(f"[{time.perf_counter() - t0:7.1f}s] {msg}", flush=True)

    names = [c.strip() for c in args.configs.split(",") if c.strip()]
    for n in names:
        if n not in CONFIGS:
            raise SystemExit(f"configuración desconocida {n!r}; válidas {sorted(CONFIGS)}")
    pairs = retry_memory(lambda: F.load_pair_frame(args.pairs_build), "carga de pares")
    products = F.load_product_table()
    say(f"pares {args.pairs_build}: {len(pairs):,} ({int((~pairs['same_supplier']).sum()):,} entre proveedores); "
        f"productos {len(products):,}")
    say(check_chunked_features(pairs, products))
    X = retry_memory(lambda: F.build_features(pairs, products), "features")
    say(f"features {F.FEATURES_VERSION}: {X.shape}")
    # columnas que ya no usan build_labels, train_scorer (variante main) ni source_diagnostics: fuera (~0.3 GB)
    drop = [c for c in ("r_vis_ab", "r_vis_ba", "r_mini_ab", "r_mini_ba", "r_bge_ab", "r_bge_ba", "n_lanes_raw",
                        "lane_title_core", "lane_phash", "mutual_visual", "mutual_title", "rank_title",
                        "visual_max_img") if c in pairs.columns]
    pairs = pairs.drop(columns=drop)
    import gc

    gc.collect()
    # El ancla de π_T (fracción de pares que acepta BANDS_V1) no depende de las etiquetas: se calcula una vez y
    # train_scorer la recibe de esta caché (mismo resultado; evita ~1 GB de pico por fold, H-279).
    rules_cached = retry_memory(lambda: T.rules_accept_mask(pairs, products), "ancla de reglas")
    _orig_rules = T.rules_accept_mask

    def _rules_cached(pairs_, products_):
        return rules_cached if (pairs_ is pairs and products_ is products) else _orig_rules(pairs_, products_)

    T.rules_accept_mask = _rules_cached
    say(f"ancla de reglas BANDS_V1: {int(rules_cached.sum()):,} pares ACCEPT (caché)")
    phash = L.load_phash_pairs(LABELS_V1["phash_max_hamming"])
    judgments = L.load_judgments()
    trusted = L.load_trusted_labels()
    claude_all = {k: lab for k, (lab, src) in trusted.items() if src == lc.SOURCE_CLAUDE}
    human_other = {k: (lab, src) for k, (lab, src) in trusted.items() if src != lc.SOURCE_CLAUDE}
    batch_of = lcal.batch_of_pairs(Path(args.batches_dir))
    say(f"pHash {len(phash):,}; juez {len(judgments):,}; etiquetas CLAUDE {len(claude_all)}; otras {len(human_other)}")

    lab = lcal.load_label_frame(lc.SOURCE_CLAUDE, Path(args.batches_dir))
    lab = lcal.attach_scores(lab, args.ref_version, col="p_ps2")
    lab = lcal.attach_decisions(lab, args.ref_build, prefix="cv_")
    lab["row"] = locate(pairs, lab["pid_a"], lab["pid_b"])
    lab["in_pairs"] = lab["row"] >= 0
    ss = pairs["same_supplier"].to_numpy(dtype=bool)
    lab["same_supplier_pair"] = np.where(lab["in_pairs"], ss[np.maximum(lab["row"].to_numpy(), 0)], False)
    ev = np.flatnonzero(lab["in_pairs"].to_numpy())
    lab["fold"] = -1
    lab.loc[ev, "fold"] = T.assign_folds(lab.loc[ev, "pid_a"], lab.loc[ev, "pid_b"], args.folds)
    integ = T.fold_integrity(lab.loc[ev, "pid_a"], lab.loc[ev, "pid_b"], lab.loc[ev, "fold"])
    say(f"CLAUDE: {len(lab)} pares; en candidate_pairs {len(ev)} (mismo proveedor "
        f"{int(lab['same_supplier_pair'].sum())}); folds {integ}")
    if integ["products_in_several_folds"]:
        raise SystemExit("fuga entre folds")

    feats = list(MODEL_V1.get("features") or F.MODEL_FEATURES_V1) if hasattr(F, "MODEL_FEATURES_V1") else None
    work = Path(args.work_dir)
    cache: dict = {}

    def human_set(kind: str, test_keys: set):
        if kind == "libre":
            base = {}
        elif kind == "b01b02":
            base = {k: v for k, v in claude_all.items() if batch_of.get(k) in ("b01", "b02")}
        else:
            base = dict(claude_all)
        h = {k: v for k, v in base.items() if k not in test_keys}
        h.update({k: lb for k, (lb, _s) in human_other.items() if k not in test_keys})
        src = {k: (human_other[k][1] if k in human_other else lc.SOURCE_CLAUDE) for k in h}
        return h, src

    def labels_for(kind: str, k: int, test_keys: set):
        key = (kind, -1 if (kind == "libre" and not human_other) else k)
        if key not in cache:
            h, src = human_set(kind, test_keys)
            t1 = time.perf_counter()
            cache[key] = retry_memory(lambda: L.build_labels(pairs, products, phash, judgments, h, human_sources=src),
                                      f"etiquetas {kind}")
            say(f"etiquetas {kind} fold {k}: {cache[key].stats['n_labels']:,} filas "
                f"({time.perf_counter() - t1:.0f} s)")
        return cache[key]

    folds = lab["fold"].to_numpy()
    fold_info = []
    for name in names:
        c = CONFIGS[name]
        lab[f"p_{name}"] = np.nan
        lab[f"raw_{name}"] = np.nan
        for k in range(args.folds):
            t1 = time.perf_counter()
            test = folds == k
            test_keys = set(zip(lab.loc[test, "pid_a"].astype(int), lab.loc[test, "pid_b"].astype(int)))
            ls = labels_for(c["labels"], k, test_keys)
            fr, n_drop = L.drop_pairs(ls.frame, test_keys)
            cfg = merged(MODEL_V1, human_weight=c["hw"] if c["hw"] is not None else 1.0)
            out_dir = work / f"{name}-f{k}"
            # reanudación: un fold ya entrenado con el mismo conjunto de prueba y de entrenamiento se reutiliza
            sig = hashlib.sha1(json.dumps([name, c, sorted(test_keys), int(len(fr)), int(fr["y"].sum())],
                                          default=str).encode()).hexdigest()
            done = out_dir / "fold-done.json"
            if done.exists() and json.loads(done.read_text(encoding="utf-8")).get("sig") == sig                     and (out_dir / "model.txt").exists():
                man = json.loads((out_dir / "manifest.json").read_text(encoding="utf-8"))
                say(f"{name} fold {k}: reanudado desde {out_dir.name}")
            else:
                man = retry_memory(lambda: T.train_scorer(f"cv-{name}-f{k}", pairs, X, fr, ls.stats, judgments=None,
                                                          cfg=cfg, variants=["main"], out_dir=out_dir,
                                                          products=products), f"{name} fold {k}")
                done.write_text(json.dumps({"sig": sig, "at": datetime.now().isoformat()}), encoding="utf-8")
            sc = P.Scorer.load(out_dir)
            rows = lab.loc[test, "row"].to_numpy()
            Xt = X.iloc[rows]
            lab.loc[test, f"p_{name}"] = sc.p_same(Xt)
            lab.loc[test, f"raw_{name}"] = sc.raw(Xt)
            if feats is None:
                feats = list(sc.features)
            hl = ls.stats["human_label_counts"]
            n_h_test = int(sum(1 for kk in test_keys if kk in claude_all))
            fold_info.append({
                "config": name, "fold": k, "n_train_labels": int(len(fr)), "dropped_test_rows": int(n_drop),
                "n_test": int(test.sum()), "claude_test": n_h_test,
                "human_pos": int(hl["pos"]), "human_neg": int(hl["neg"]),
                "cv_auc_inner": man["cv"]["main"]["summary"]["roc_auc"]["mean"],
                "reject_below_fnr": man["bands"]["reject_below_fnr"],
                "pi_L": man["calibration"]["pi_labelled"],
                "pi_T": {kk: v["pi"] for kk, v in man["calibration"]["pi_target"].items()},
                "seconds": round(time.perf_counter() - t1, 1),
            })
            say(f"{name} fold {k}: prueba {int(test.sum())}, entrenamiento {len(fr):,} filas ({n_drop} quitadas); "
                f"pos_human {hl['pos']} neg_human {hl['neg']}; AUC interna "
                f"{man['cv']['main']['summary']['roc_auc']['mean']:.4f}; pi_T "
                f"{ {kk: round(v['pi'], 5) for kk, v in man['calibration']['pi_target'].items()} } "
                f"({time.perf_counter() - t1:.0f} s)")

    # huella de las features de los pares CLAUDE en esta corrida (para comparar con el modelo final)
    feats = feats or list(P.Scorer.load(work / f"{names[0]}-f0").features)
    fh = np.full(len(lab), None, dtype=object)
    fh[ev] = P.features_hashes(X.iloc[lab.loc[ev, "row"].to_numpy()][feats])
    lab["features_hash"] = fh
    # conjunto de etiquetas completo de ps3 (todas las CLAUDE): conteos por lote y huella de sus filas
    h_full, src_full = human_set("all", set())
    ls_full = retry_memory(lambda: L.build_labels(pairs, products, phash, judgments, h_full, human_sources=src_full),
                           "etiquetas completas")
    fr_full = ls_full.frame
    full_fh = P.features_hashes(X.iloc[fr_full["pair_idx"].to_numpy()][feats])
    meta = {
        "generated": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "db": settings.DATABASES["default"]["NAME"], "pairs_build": args.pairs_build,
        "n_pairs": int(len(pairs)), "n_cross": int((~pairs["same_supplier"]).sum()),
        "n_products": int(len(products)), "features": feats, "features_version": F.FEATURES_VERSION,
        "folds": integ, "configs": names, "ref_version": args.ref_version, "ref_build": args.ref_build,
        "fold_info": fold_info, "seconds": round(time.perf_counter() - t0, 1),
        "full_labels": {
            "n_labels": int(ls_full.stats["n_labels"]), "n_pos": int(ls_full.stats["n_pos"]),
            "n_neg": int(ls_full.stats["n_neg"]), "human_label_counts": ls_full.stats["human_label_counts"],
            "by_primary_source": ls_full.stats["by_primary_source"],
            "features_hash_rows": agg_hash(fr_full["pid_a"], fr_full["pid_b"], full_fh),
        },
        "features_hash_claude_pairs": agg_hash(lab.loc[ev, "pid_a"], lab.loc[ev, "pid_b"], fh[ev]),
    }
    out_csv = HERE / f"oof-ps3{args.tag}.csv"
    cols = ["pid_a", "pid_b", "label", "y", "origin", "batch", "conf", "in_pairs", "same_supplier_pair", "fold",
            "p_ps2", "cv_band", "cv_band_initial", "cv_reason", "cv_band_source", "cv_p_same", "cv_scorer_version",
            "features_hash"]
    for n in names:
        cols += [f"p_{n}", f"raw_{n}"]
    lab[cols].to_csv(out_csv, index=False)
    fr_full[["pid_a", "pid_b", "y", "source"]].assign(features_hash=full_fh).to_csv(
        Path(args.work_dir) / f"full-labels-ps3{args.tag}.csv", index=False)
    (HERE / f"cv-meta{args.tag}.json").write_text(json.dumps(T.sanitize(meta), indent=1, ensure_ascii=False,
                                                  default=T._json_default), encoding="utf-8")
    say(f"OOF -> {out_csv}; meta -> {HERE / f'cv-meta{args.tag}.json'}")
    return 0


# =============================================================================
# Métricas
# =============================================================================
def metrics(y, p, accept, reject) -> dict:
    y = np.asarray(y)
    p = np.asarray(p, dtype=np.float64)
    has = np.isfinite(p)
    acc, rej = has & (p >= accept), has & (p < reject)
    npos, nneg = int(((y == 1) & has).sum()), int(((y == 0) & has).sum())
    tp, fp = int((acc & (y == 1)).sum()), int((acc & (y == 0)).sum())
    fn = int((rej & (y == 1)).sum())
    return {"n": int(has.sum()), "pos": npos, "neg": nneg, "accept": int(acc.sum()), "tp": tp, "fp": fp,
            "reject": int(rej.sum()), "fn_reject": fn, "tn_reject": int((rej & (y == 0)).sum()),
            "gray": int((has & ~acc & ~rej).sum()), "auc": lcal.auc(y[has], p[has])}


def recall_at_fp(y, p, max_fp: int) -> tuple[float, int, float]:
    """Mayor recobrado con a lo sumo ``max_fp`` negativos por encima del umbral (sin rejilla): (recobrado, TP, t)."""
    y = np.asarray(y)
    p = np.asarray(p, dtype=np.float64)
    m = np.isfinite(p) & (y >= 0)
    y, p = y[m], p[m]
    neg = np.sort(p[y == 0])[::-1]
    pos = p[y == 1]
    if not len(pos):
        return float("nan"), 0, float("nan")
    # umbral justo por encima del (max_fp+1)-ésimo negativo más alto
    t = np.nextafter(neg[max_fp], np.inf) if len(neg) > max_fp else -np.inf
    tp = int((pos >= t).sum())
    return tp / len(pos), tp, float(t)


def boot_auc_diff(y, pa, pb, groups, n_boot=2000, seed=7) -> tuple[float, float, float]:
    """Diferencia de AUC (a − b) con bootstrap por componentes conexas (IC 95 %)."""
    y = np.asarray(y)
    pa, pb = np.asarray(pa, float), np.asarray(pb, float)
    m = (y >= 0) & np.isfinite(pa) & np.isfinite(pb)
    y, pa, pb, g = y[m], pa[m], pb[m], np.asarray(groups)[m]
    ug, inv = np.unique(g, return_inverse=True)
    idx_by_g = [np.flatnonzero(inv == i) for i in range(len(ug))]
    rng = np.random.default_rng(seed)
    d0 = lcal.auc(y, pa) - lcal.auc(y, pb)
    ds = []
    for _ in range(n_boot):
        pick = np.concatenate([idx_by_g[i] for i in rng.integers(0, len(ug), len(ug))])
        yy = y[pick]
        if (yy == 1).sum() == 0 or (yy == 0).sum() == 0:
            continue
        ds.append(lcal.auc(yy, pa[pick]) - lcal.auc(yy, pb[pick]))
    lo, hi = np.percentile(ds, [2.5, 97.5])
    return float(d0), float(lo), float(hi)


def band_of(p, accept, reject) -> np.ndarray:
    p = np.asarray(p, dtype=np.float64)
    out = np.where(p >= accept, "ACCEPT", np.where(p < reject, "REJECT", "GRAY")).astype(object)
    out[~np.isfinite(p)] = "sin p"
    return out


def confusion_rows(df: pd.DataFrame, band: np.ndarray) -> list[list]:
    rows = []
    cols = BANDS + (["sin p"] if (band == "sin p").any() else [])
    for labn in LABEL_ORDER:
        m = (df["label"] == labn).to_numpy()
        rows.append([labn, *[int((band[m] == b).sum()) for b in cols], int(m.sum())])
    rows.append(["**total**", *[int((band == b).sum()) for b in cols], int(len(band))])
    return rows, cols


# =============================================================================
# Etapa report
# =============================================================================
def stage_report(args) -> int:
    t0 = time.perf_counter()
    lab = pd.read_csv(HERE / "oof-ps3.csv")
    meta = json.loads((HERE / "cv-meta.json").read_text(encoding="utf-8"))
    names = list(meta["configs"])
    for extra in sorted(HERE.glob("cv-meta-*.json")):
        tag = extra.stem[len("cv-meta"):]
        em = json.loads(extra.read_text(encoding="utf-8"))
        ex = pd.read_csv(HERE / f"oof-ps3{tag}.csv")
        if not (ex["pid_a"].equals(lab["pid_a"]) and ex["pid_b"].equals(lab["pid_b"])
                and ex["fold"].equals(lab["fold"])):
            raise SystemExit(f"{extra.name}: otros pares o folds")
        for n in em["configs"]:
            if n not in names:
                lab[f"p_{n}"], lab[f"raw_{n}"] = ex[f"p_{n}"], ex[f"raw_{n}"]
                names.append(n)
        meta["fold_info"] = meta["fold_info"] + [f for f in em["fold_info"] if f["config"] not in meta["configs"]]
        meta["seconds"] += em["seconds"]
    chosen = args.chosen
    ev = lab[lab["in_pairs"]].reset_index(drop=True)
    y = ev["y"].to_numpy()
    models = {"ps2": ev["p_ps2"].to_numpy(dtype=float), **{n: ev[f"p_{n}"].to_numpy(dtype=float) for n in names}}
    groups = T.component_groups(ev["pid_a"], ev["pid_b"])
    final_oof = None
    fo_path = Path(args.final_dir) / "oof.csv"
    if fo_path.exists():
        final_oof = pd.read_csv(fo_path)

    w("# Scorer `ps3`: validación cruzada sobre las 900 etiquetas CLAUDE, umbrales `psb-v3` y comparación con `ps2`")
    w()
    w(f"- Generado: {datetime.now():%Y-%m-%d %H:%M} (CV: {meta['generated']}, {meta['seconds'] / 60:.0f} min) · "
      f"BD `{meta['db']}` · pares `{meta['pairs_build']}` ({meta['n_pairs']:,}; {meta['n_cross']:,} entre "
      f"proveedores) · features `{meta['features_version']}`")
    w("- Comandos (orden completo en `docs/evidencia/2026-09-26-scorer-ps3.md` §1): "
      "`py docs/evidencia/scorer-ps3/ps3_cv.py --stage cv`, "
      "`py docs/evidencia/scorer-ps3/ps3_cv.py --stage cv --configs ps3-w10,ps3-w20 --tag=-extra` y "
      f"`py docs/evidencia/scorer-ps3/ps3_cv.py --stage report --chosen {chosen}"
      + (" --population" if args.population else "") + "`")
    nb = lab.groupby("batch").agg(n=("y", "size"), en_pares=("in_pairs", "sum"))
    w(f"- Etiquetas CLAUDE: {len(lab)} ({', '.join(f'{b} {int(r.n)}' for b, r in nb.iterrows())}); en "
      f"`candidate_pairs` {int(lab['in_pairs'].sum())} ({', '.join(f'{b} {int(r.en_pares)}' for b, r in nb.iterrows())}). "
      "Los pares que ya no están en los pares de hoy no tienen features: no entran ni en la CV ni en el entrenamiento.")
    w(f"- Folds: GroupKFold ({len(meta['folds']['fold_sizes'])}) sobre componentes conexas de los pares CLAUDE; "
      f"productos en dos folds: {meta['folds']['products_in_several_folds']}; tamaños "
      f"{meta['folds']['fold_sizes']}. En cada fold el scorer completo se entrena sin ninguna fila de los pares de "
      "prueba (tampoco sus etiquetas libres) y los puntúa con `Scorer.p_same` (escala de la población).")
    w("- Modelos: `ps2` = `p_same` guardado en `pair_scores` (modelo de la mañana `fccb9d05…`, entrenado con b01+b02 "
      "sobre los pares de la noche; **dentro de muestra para b01/b02**, fuera de muestra para b03); `libre` = sin "
      "CLAUDE; `ps2proto-w1` = CLAUDE solo de b01+b02 (protocolo de `ps2` sobre los pares de hoy); `ps3-wN` = las 900 "
      "CLAUDE (las 729 con features) con peso N: 1 y 3 (encargo), 10 y 20 (sensibilidad). Todos menos `ps2` son "
      "fuera de fold.")
    w("- UNSURE: fuera de AUC, precisión, FPR y FNR; dentro de la fracción GRAY.")
    w()

    # ---------------------------------------------------------------- 1. métricas
    w("## 1. Métricas fuera de fold (umbrales `psb-v2`: ACCEPT p ≥ 0.50 y p ≥ 0.90, REJECT p < 0.005)")
    w()
    rows = []
    for n, p in models.items():
        m50 = metrics(y, p, 0.50, PSB_V2["reject"])
        m90 = metrics(y, p, 0.90, PSB_V2["reject"])
        rows.append([f"`{n}`", m50["n"], m50["auc"],
                     f"{m50['accept']} · {lcal.fmt_prop(m50['tp'], m50['tp'] + m50['fp'])}",
                     lcal.fmt_prop(m50["tp"], m50["pos"], ci=False),
                     f"{m90['accept']} · {lcal.fmt_prop(m90['tp'], m90['tp'] + m90['fp'], ci=False)}",
                     lcal.fmt_prop(m90["tp"], m90["pos"], ci=False),
                     f"{m50['reject']} · {m50['fn_reject']}/{m50['pos']}",
                     lcal.fmt_prop(m50["gray"], m50["n"], ci=False)])
    table(["modelo", "pares con p", "AUC", "ACCEPT ≥ 0.50 · precisión", "recobrado ≥ 0.50", "ACCEPT ≥ 0.90 · precisión",
           "recobrado ≥ 0.90", "REJECT < 0.005 · FN", "GRAY [0.005, 0.50)"], rows)

    w("### 1.1 AUC por lote y por cola")
    w()
    rows = []
    for key, col in (("lote", "batch"), ("cola", "origin")):
        for g, sub in ev.groupby(col):
            idx = sub.index.to_numpy()
            r = [f"{key} `{g}` ({len(sub)}; {int((sub['y'] == 1).sum())} pos, {int((sub['y'] == 0).sum())} neg)"]
            for n, p in models.items():
                r.append(lcal.auc(y[idx], p[idx]))
            rows.append(r)
    table(["subconjunto", *[f"`{n}`" for n in models]], rows)

    w("### 1.2 Diferencia de AUC con IC 95 % (bootstrap por componentes conexas, 2,000 réplicas)")
    w()
    rows = []
    comps = [(chosen, b, "todos") for b in models if b != chosen] + [(chosen, "ps2", "b03"),
                                                                       (chosen, "ps2proto-w1", "b03")]
    for a, b, sub in comps:
        if a not in models or b not in models:
            continue
        m = np.ones(len(ev), bool) if sub == "todos" else (ev["batch"] == sub).to_numpy()
        d, lo, hi = boot_auc_diff(y[m], models[a][m], models[b][m], groups[m])
        rows.append([f"`{a}` − `{b}`", sub, f"{d:+.3f}", f"[{lo:+.3f}, {hi:+.3f}]"])
    table(["comparación", "pares", "ΔAUC", "IC 95 %"], rows)

    w("### 1.3 Recobrado a FPR igual (sin umbral fijo: mayor recobrado con ≤ k DIFFERENT por encima)")
    w()
    nneg = int((y == 0).sum())
    rows = []
    for k in (0, 1, 2, 3, 5):
        r = [f"≤ {k} FP (FPR ≤ {100 * k / max(nneg, 1):.2f} %)"]
        for n, p in models.items():
            rec, tp, t = recall_at_fp(y, p, k)
            r.append(f"{tp} ({100 * rec:.1f} %) · t {t:.3g}")
        rows.append(r)
    table(["FP permitidos", *[f"`{n}`" for n in models]], rows)
    w(f"Recobrado sobre {int((y == 1).sum())} positivos; FPR sobre {nneg} DIFFERENT. `t` = umbral en la escala de "
      "cada modelo (no comparable entre `ps2` y los reentrenados: el prior de la población cambió, §4).")
    w()
    m03 = (ev["batch"] == "b03").to_numpy()
    rows = []
    for k in (0, 1, 2, 3):
        r = [f"≤ {k} FP"]
        for n, p in models.items():
            rec, tp, t = recall_at_fp(y[m03], p[m03], k)
            r.append(f"{tp} ({100 * rec:.1f} %)")
        rows.append(r)
    w(f"Solo b03 (fuera de muestra también para `ps2`; {int((y[m03] == 1).sum())} positivos, "
      f"{int((y[m03] == 0).sum())} DIFFERENT):")
    w()
    table(["FP permitidos", *[f"`{n}`" for n in models]], rows)

    # ---------------------------------------------------------------- 2. fiabilidad
    w("## 2. Fiabilidad por tramo de `p_same` (positivos / decisivos)")
    w()
    bins = [0.0, 0.005, 0.05, 0.2, 0.5, 0.9, 1.0000001]
    rows = []
    for lo_, hi_ in zip(bins[:-1], bins[1:]):
        r = [f"[{lo_:g}, {min(hi_, 1):g}{']' if hi_ > 1 else ')'}"]
        for n, p in models.items():
            m = (p >= lo_) & (p < hi_) & (y >= 0)
            k_, n_ = int((y[m] == 1).sum()), int(m.sum())
            r.append(f"{k_}/{n_}" + (f" ({100 * k_ / n_:.0f} %)" if n_ else ""))
        rows.append(r)
    table(["tramo de p", *[f"`{n}`" for n in models]], rows)

    w("### 2.1 Solo la muestra probabilística (colas `gray` + `random`: elegidas por las señales del par)")
    w()
    prob = ev["origin"].isin(["candidate_pairs:gray", "candidate_pairs:random"]).to_numpy()
    rows = []
    for lo_, hi_ in zip(bins[:-1], bins[1:]):
        r = [f"[{lo_:g}, {min(hi_, 1):g}{']' if hi_ > 1 else ')'}"]
        for n, p in models.items():
            m = prob & (p >= lo_) & (p < hi_) & (y >= 0)
            k_, n_ = int((y[m] == 1).sum()), int(m.sum())
            r.append(f"{k_}/{n_}" + (f" ({100 * k_ / n_:.0f} %)" if n_ else ""))
        rows.append(r)
    table(["tramo de p", *[f"`{n}`" for n in models]], rows)
    rows = []
    for n, p in models.items():
        m = prob & (y >= 0) & np.isfinite(p)
        rows.append([f"`{n}`", int(m.sum()), f"{p[m].mean():.3f}", f"{y[m].mean():.3f}",
                     f"{p[m & (y == 1)].mean():.3f}", f"{p[m & (y == 0)].mean():.3f}"])
    table(["modelo", "pares decididos", "p medio", "fracción positiva", "p medio positivos", "p medio DIFFERENT"],
          rows)
    w("La cola `gray` corta en visual [0.80, 0.95) y `random` es uniforme: la mezcla no es la de la población, así "
      "que el p medio no tiene por qué igualar la fracción positiva; la tabla por tramos sí compara P(mismo | p).")
    w()

    # ---------------------------------------------------------------- 3. umbrales psb-v3
    w(f"## 3. Umbrales `psb-v3` para `{chosen}` (FNR ≤ 2 % en REJECT, FPR ≤ 0.5 % en ACCEPT)")
    w()
    p_ch = models[chosen]
    npos = int((y == 1).sum())
    fo_y = fo_p = fo_hard = None
    if final_oof is not None:
        fo_y = final_oof["y"].to_numpy()
        fo_p = final_oof["p_target"].to_numpy(dtype=float)
        fo_hard = (fo_y == 0) & (final_oof["source"].astype(str) != L.NEG_CLEAR).to_numpy()
        fsz = final_oof["fold"].value_counts().sort_index().to_dict()
        w(f"Columna informativa: el `oof.csv` del modelo final (`models/pair_scorer/{Path(args.final_dir).name}`), "
          f"{len(final_oof):,} filas de entrenamiento fuera de fold de la CV interna de `train_pair_scorer`, "
          f"{int((fo_y == 1).sum()):,} positivas y {int(fo_hard.sum()):,} negativas duras (todas menos `neg_clear`). "
          f"**No decide el umbral:** con los pares de hoy los folds de esa CV interna están degenerados "
          f"(tamaños {fsz}: las componentes conexas del grafo de etiquetas forman una gigante), así que la mayoría "
          "de esas predicciones sale de un modelo entrenado con el 13 % de las filas (H-334).")
        w()
    rows = []
    rej_ok = []
    for t in REJECT_GRID:
        fn = int(((p_ch < t) & (y == 1)).sum())
        nr = int((p_ch < t).sum())
        r = [fmt_t(t), f"{fn}/{npos} = {100 * fn / npos:.1f} %", nr]
        ok = fn / npos <= MAX_FNR
        if fo_p is not None:
            fn2 = int(((fo_p < t) & (fo_y == 1)).sum())
            np2 = int((fo_y == 1).sum())
            r.append(f"{fn2}/{np2} = {100 * fn2 / np2:.2f} %")
        r.append("sí" if ok else "no")
        rows.append(r)
        if ok:
            rej_ok.append(t)
    table(["REJECT si p <", "FN CLAUDE (fuera de fold)", "pares CLAUDE bajo t", *(
        ["FN todas las positivas (oof interno, informativo)"] if fo_p is not None else []),
           "cumple FNR ≤ 2 % (CLAUDE)"], rows)
    rows = []
    acc_ok = []
    for t in ACCEPT_GRID:
        tp = int(((p_ch >= t) & (y == 1)).sum())
        fp = int(((p_ch >= t) & (y == 0)).sum())
        r = [fmt_t(t), f"{tp + fp}", f"{fp}/{nneg} = {100 * fp / nneg:.2f} %", lcal.fmt_prop(tp, tp + fp),
             f"{tp}/{npos} = {100 * tp / npos:.1f} %"]
        ok = fp / nneg <= MAX_FPR
        if fo_p is not None:
            fp2 = int(((fo_p >= t) & fo_hard).sum())
            r.append(f"{fp2}/{int(fo_hard.sum())} = {100 * fp2 / fo_hard.sum():.2f} %")
        r.append("sí" if ok else "no")
        rows.append(r)
        if ok:
            acc_ok.append(t)
    table(["ACCEPT si p ≥", "ACCEPT CLAUDE", "FP / DIFFERENT CLAUDE", "precisión", "recobrado", *(
        ["FPR negativos duros (oof interno, informativo)"] if fo_p is not None else []),
           "cumple FPR ≤ 0.5 % (CLAUDE)"], rows)
    t_rej = max(rej_ok) if rej_ok else float("nan")
    t_acc = min(acc_ok) if acc_ok else float("nan")
    if args.accept is not None:
        t_acc = args.accept
    if args.reject is not None:
        t_rej = args.reject
    w(f"**Regla:** REJECT = mayor valor de la rejilla con FNR ≤ 2 % sobre los positivos CLAUDE fuera de fold; ACCEPT = "
      f"menor valor de la rejilla con FPR ≤ 0.5 % sobre los DIFFERENT CLAUDE fuera de fold. **`psb-v3` = ACCEPT p ≥ "
      f"{fmt_t(t_acc)}, REJECT p < {fmt_t(t_rej)}.** Con {npos} positivos, FNR ≤ 2 % permite "
      f"{int(math.floor(MAX_FNR * npos))} por debajo; con {nneg} DIFFERENT, FPR ≤ 0.5 % permite "
      f"{int(math.floor(MAX_FPR * nneg))} por encima: los dos umbrales son ruidosos (un par cambia la decisión).")
    w()
    m3 = metrics(y, p_ch, t_acc, t_rej)
    m2 = metrics(y, models["ps2"], PSB_V2["accept"], PSB_V2["reject"])
    rows = []
    for n, m, th in ((f"`ps2` · `psb-v2` (dentro de muestra b01/b02)", m2, "0.50 / 0.005"),
                     (f"`{chosen}` · `psb-v3` (fuera de fold)", m3, f"{fmt_t(t_acc)} / {fmt_t(t_rej)}")):
        rows.append([n, th, m["n"], f"{m['accept']} · {lcal.fmt_prop(m['tp'], m['tp'] + m['fp'])}",
                     lcal.fmt_prop(m["tp"], m["pos"], ci=False), lcal.fmt_prop(m["fp"], m["neg"], ci=False),
                     f"{m['reject']} · {lcal.fmt_prop(m['fn_reject'], m['pos'], ci=False)}",
                     lcal.fmt_prop(m["gray"], m["n"], ci=False)])
    table(["modelo · bandas", "ACCEPT / REJECT", "pares", "ACCEPT · precisión", "recobrado", "FPR ACCEPT",
           "REJECT · FNR", "GRAY"], rows)
    # mismo cuadro solo b03
    rows = []
    for n, p, (ta, tr) in (("`ps2` · `psb-v2`", models["ps2"], (PSB_V2["accept"], PSB_V2["reject"])),
                           (f"`{chosen}` · `psb-v3`", p_ch, (t_acc, t_rej))):
        m = metrics(y[m03], p[m03], ta, tr)
        rows.append([n, m["n"], m["auc"], f"{m['accept']} · {lcal.fmt_prop(m['tp'], m['tp'] + m['fp'])}",
                     lcal.fmt_prop(m["tp"], m["pos"], ci=False), lcal.fmt_prop(m["fp"], m["neg"], ci=False),
                     f"{m['reject']} · {lcal.fmt_prop(m['fn_reject'], m['pos'], ci=False)}",
                     lcal.fmt_prop(m["gray"], m["n"], ci=False)])
    w("Solo b03 (fuera de muestra para los dos):")
    w()
    table(["modelo · bandas", "pares", "AUC", "ACCEPT · precisión", "recobrado", "FPR ACCEPT", "REJECT · FNR",
           "GRAY"], rows)

    # ---------------------------------------------------------------- 4. matrices de confusión
    w(f"## 4. Matrices de confusión fuera de fold (`{chosen}` · `psb-v3`) por lote y por cola")
    w()
    band3 = band_of(p_ch, t_acc, t_rej)
    band2 = band_of(models["ps2"], PSB_V2["accept"], PSB_V2["reject"])
    for key, col in (("lote", "batch"), ("cola", "origin")):
        for g, sub in ev.groupby(col):
            idx = sub.index.to_numpy()
            r3, c3 = confusion_rows(sub, band3[idx])
            r2, c2 = confusion_rows(sub, band2[idx])
            w(f"**{key} `{g}`** — `{chosen}` · `psb-v3` | `ps2` · `psb-v2`")
            w()
            merged_rows = [[a[0], *a[1:], " ", *b[1:]] for a, b in zip(r3, r2)]
            table(["etiqueta", *[f"{c} (ps3)" for c in c3], "total", " ", *[f"{c} (ps2)" for c in c2], "total "],
                  merged_rows)

    # ---------------------------------------------------------------- 5. los 41 positivos GRAY de b03
    w("## 5. Positivos de b03 que siguen GRAY en `cv2.5`")
    w()
    alln = lab.copy()
    alln["p_ch"] = alln[f"p_{chosen}"]
    circ = alln["cv_band_source"].isin(["HUMAN", "CLAUDE"])
    g03 = (alln["batch"] == "b03") & (alln["cv_band"] == "GRAY") & ~circ
    pos = alln["label"].isin(["SAME", "VARIANT"])
    sel = alln[g03 & pos]
    w(f"Selección: lote `b03`, banda final `GRAY` en `{meta['ref_build']}`, no decidida por una etiqueta: "
      f"**{len(sel)} positivos** ({int((sel['label'] == 'SAME').sum())} SAME + {int((sel['label'] == 'VARIANT').sum())} "
      f"VARIANT; sin p fuera de fold: {int(sel['p_ch'].isna().sum())}).")
    w()
    rows = []
    for ta in sorted({t_acc, 0.3, 0.4, 0.5, 0.6, 0.7} | ({args.accept} if args.accept else set())):
        acc_pos = sel[(sel["p_ch"] >= ta)]
        rej_pos = sel[(sel["p_ch"] < t_rej)]
        dif = alln[g03 & (alln["label"] == "DIFFERENT")]
        uns = alln[g03 & (alln["label"] == "UNSURE")]
        alldif = ev[ev["label"] == "DIFFERENT"]
        rows.append([("**" if ta == t_acc else "") + fmt_t(ta) + ("**" if ta == t_acc else ""),
                     f"{len(acc_pos)}/{len(sel)} ({int((acc_pos['label'] == 'SAME').sum())} SAME, "
                     f"{int((acc_pos['label'] == 'VARIANT').sum())} VARIANT)",
                     f"{len(rej_pos)}", f"{int((dif['p_ch'] >= ta).sum())}/{len(dif)}",
                     f"{int((dif['p_ch'] < t_rej).sum())}/{len(dif)}",
                     f"{int((uns['p_ch'] >= ta).sum())}/{len(uns)}",
                     f"{int((alldif[f'p_{chosen}'] >= ta).sum())}/{len(alldif)}"])
    table(["ACCEPT si p ≥", "positivos GRAY → ACCEPT", f"positivos GRAY → REJECT (p < {fmt_t(t_rej)})",
           "DIFFERENT GRAY b03 → ACCEPT", f"DIFFERENT GRAY b03 → REJECT (p < {fmt_t(t_rej)})",
           "UNSURE GRAY b03 → ACCEPT", "DIFFERENT CLAUDE con p → ACCEPT"], rows)
    if len(sel):
        s2 = lcal.attach_products(sel[["pid_a", "pid_b", "label", "origin", "p_ps2", "p_ch"]].copy())
        s2 = s2.sort_values("p_ch", ascending=False)
        rows = []
        for _, r in s2.iterrows():
            b = band_of(np.array([r["p_ch"]]), t_acc, t_rej)[0]
            rows.append([f"{int(r['pid_a'])}–{int(r['pid_b'])}", r["label"], str(r["origin"]).split(":")[-1],
                         f"{r['p_ps2']:.3f}", f"{r['p_ch']:.3f}", b,
                         (str(r["title_a"] or "")[:38] + " / " + str(r["title_b"] or "")[:38])])
        w("<details><summary>Los positivos GRAY, uno por fila (orden por p de ps3)</summary>")
        w()
        table(["par", "etiqueta", "cola", "p ps2", f"p {chosen} (OOF)", "banda psb-v3", "títulos A / B"], rows)
        w("</details>")
        w()

    # ---------------------------------------------------------------- 6. población
    pop_path = HERE / "population-ps3.json"
    if args.population and pop_path.exists():
        pop = json.loads(pop_path.read_text(encoding="utf-8"))
        d = pop["decided_by_scorer"]
        w(f"## 6. Población (sin escribir `pair_scores`): pares que el scorer decide en `{d['build']}`")
        w()
        w(f"`--stage population`: `{pop['version']}` puntuado en memoria sobre los {pop['n_cross']:,} pares entre "
          f"proveedores de `{pop['pairs_build']}` (modelo `{pop['model_sha1'][:8]}…`); `{pop['ref']['version']}` leído "
          f"de `pair_scores` ({pop['ref']['rows']:,} filas, {pop['ref']['scored_at'][:16]} UTC). Pares decididos por el "
          f"scorer en `{d['build']}` = entre proveedores, GRAY tras reglas, juez y etiquetas (`band = GRAY` o motivo "
          f"`SCORER_*`): {d['pairs']:,}.")
        w()
        mat = d["matrix_ps2_to_ps3"]
        cols3 = [c for c in ("ACCEPT", "GRAY", "REJECT", "sin p") if any(mat.get(f"{b}->{c}", 0) for b in
                                                                          ("ACCEPT", "GRAY", "REJECT"))]
        rows = []
        for b2 in ("ACCEPT", "GRAY", "REJECT"):
            rows.append([f"`ps2` · `psb-v2` {b2}", *[mat.get(f"{b2}->{c}", 0) for c in cols3],
                         sum(mat.get(f"{b2}->{c}", 0) for c in cols3)])
        rows.append(["**total**", *[sum(mat.get(f"{b2}->{c}", 0) for b2 in ("ACCEPT", "GRAY", "REJECT"))
                                    for c in cols3], d["pairs"]])
        table([f"`ps2` · `psb-v2` → `ps3` · `psb-v3` ({fmt_t(pop['psb_v3']['accept'])} / "
               f"{fmt_t(pop['psb_v3']['reject'])})", *cols3, "total"], rows)
        r = pop["ref"]
        b3 = pop["bands_psb_v3"]
        table(["versión", "pares entre proveedores", "suma de p (pares del mismo producto esperados)", "ACCEPT", "REJECT",
               "mediana p", "p99"],
              [[f"`{r['version']}` · `psb-v2` (guardado)", r["rows"], f"{r['sum_p']:,.0f}", r["accept_0_50"],
                r["reject_0_005"], "—", "—"],
               [f"`{pop['version']}` · `psb-v3` (en memoria)", pop["n_cross"], f"{pop['sum_p']:,.0f}", b3["ACCEPT"],
                b3["REJECT"], f"{pop['p_quantiles']['q500']:.5f}", f"{pop['p_quantiles']['q990']:.3f}"]])
        w(f"Suma de p de `{pop['version']}` sobre los pares que siguen GRAY con `ps2` en `{d['build']}`: "
          f"{d['sum_p_ps3_over_gray_ps2']:,.0f}. π_T de `{pop['version']}`: "
          f"{', '.join(f'{k} {v:.4f}' for k, v in pop['pi_target'].items())}.")
        w()

    # ---------------------------------------------------------------- 7. folds
    w("## 7. Entrenamientos por fold")
    w()
    table(["config", "fold", "filas de entrenamiento", "filas quitadas (pares de prueba)", "prueba (CLAUDE)",
           "pos_human", "neg_human", "AUC CV interna", "π_L", "π_T visual / sin visual", "s"],
          [[f["config"], f["fold"], f["n_train_labels"], f["dropped_test_rows"], f"{f['n_test']} ({f['claude_test']})",
            f["human_pos"], f["human_neg"], f["cv_auc_inner"], f"{f['pi_L']:.4f}",
            f"{f['pi_T']['visual']:.5f} / {f['pi_T']['no_visual']:.5f}", f["seconds"]] for f in meta["fold_info"]])

    text = "\n".join(OUT).rstrip() + "\n"
    out = Path(args.out) if args.out else HERE / "scorer-cv-ps3.md"
    out.write_text(text, encoding="utf-8")
    summary = {"chosen": chosen, "psb_v3": {"accept": t_acc, "reject": t_rej},
               "metrics_chosen_psb_v3": m3, "metrics_ps2_psb_v2": m2,
               "gray_b03_positives": int(len(sel)),
               "gray_b03_resolved_accept": int((sel["p_ch"] >= t_acc).sum()),
               "gray_b03_rejected": int((sel["p_ch"] < t_rej).sum()),
               "gray_b03_different_accepted": int(((alln["batch"] == "b03") & (alln["cv_band"] == "GRAY") & ~circ
                                                   & (alln["label"] == "DIFFERENT") & (alln["p_ch"] >= t_acc)).sum()),
               "auc": {n: lcal.auc(y, p) for n, p in models.items()}}
    (HERE / "summary-ps3.json").write_text(json.dumps(T.sanitize(summary), indent=1, ensure_ascii=False),
                                           encoding="utf-8")
    print(f"informe -> {out} ({time.perf_counter() - t0:.0f} s)")
    print(json.dumps(T.sanitize(summary), ensure_ascii=False))
    return 0


# =============================================================================
# Etapa provenance
# =============================================================================
def stage_provenance(args) -> int:
    t0 = time.perf_counter()
    mdir = Path(args.final_dir)
    man_path = mdir / "manifest.json"
    man = json.loads(man_path.read_text(encoding="utf-8"))
    meta = json.loads((HERE / "cv-meta.json").read_text(encoding="utf-8"))
    oof = pd.read_csv(mdir / "oof.csv")
    sc = P.Scorer.load(mdir)
    pairs = F.load_pair_frame(args.pairs_build)
    products = F.load_product_table()
    rows = locate(pairs, oof["pid_a"], oof["pid_b"])
    if (rows < 0).any():
        raise SystemExit(f"{int((rows < 0).sum())} filas de entrenamiento ya no están en candidate_pairs")
    sub = pairs.iloc[np.unique(rows)]
    # las features dependen de la tabla de productos y de los rangos pseudo-cruzados (calculados sobre todo el frame)
    X = F.build_features(pairs, products)
    fh = P.features_hashes(X.iloc[rows][sc.features])
    fh_rows = agg_hash(oof["pid_a"], oof["pid_b"], fh)
    lab = pd.read_csv(HERE / "oof-ps3.csv")
    ev = lab[lab["in_pairs"]]
    r2 = locate(pairs, ev["pid_a"], ev["pid_b"])
    fh_claude = P.features_hashes(X.iloc[r2][sc.features])
    changed = int(sum(a != b for a, b in zip(fh_claude, ev["features_hash"].astype(str))))
    with connection.cursor() as cur:
        cur.execute("SELECT count(*), min(created_at), max(created_at) FROM candidate_pairs WHERE build_version = %s",
                    [args.pairs_build])
        n_cp, cmin, cmax = cur.fetchone()
    claude_used = oof[oof["source"].isin([L.POS_HUMAN, L.NEG_HUMAN])]
    batch_of = lcal.batch_of_pairs(Path(args.batches_dir))
    used_by_batch: dict = {}
    for a, b, yy in zip(claude_used["pid_a"], claude_used["pid_b"], claude_used["y"]):
        bt = batch_of.get((int(a), int(b)), "(sin lote)")
        d = used_by_batch.setdefault(bt, {"pos": 0, "neg": 0})
        d["pos" if yy == 1 else "neg"] += 1
    by_batch_all = lab.groupby("batch").apply(
        lambda g: {"etiquetas": int(len(g)), "en_candidate_pairs": int(g["in_pairs"].sum()),
                   "SAME": int((g["label"] == "SAME").sum()), "VARIANT": int((g["label"] == "VARIANT").sum()),
                   "DIFFERENT": int((g["label"] == "DIFFERENT").sum()), "UNSURE": int((g["label"] == "UNSURE").sum())},
        include_groups=False).to_dict()
    summ = json.loads((HERE / "summary-ps3.json").read_text(encoding="utf-8")) if (HERE / "summary-ps3.json").exists() else {}
    prov = {
        "pairs_build_version": args.pairs_build,
        "pairs_build_rows": int(n_cp), "pairs_build_created_at": [str(cmin), str(cmax)],
        "features_version": F.FEATURES_VERSION,
        "features_hash": fh_rows,
        "features_hash_def": "SHA-1 de las líneas 'pid_a:pid_b:features_hash' (ordenadas) de las filas de oof.csv; "
                             "features_hash por fila = predict.features_hashes (el de pair_scores)",
        "features_hash_computed_at": datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
        "features_hash_claude_pairs_cv": meta.get("features_hash_claude_pairs"),
        "claude_pairs_features_changed_since_cv": changed,
        "model_sha1": P.model_fingerprint(mdir),
        "human_weight": man["config"].get("human_weight"),
        "labels_trusted_by_batch": by_batch_all,
        "labels_claude_used_in_training_by_batch": used_by_batch,
        "bands_proposed": {"version": "psb-v3", **summ.get("psb_v3", {}), "status": "propuesta (D-301); D-300 propone no adoptar ps3 en el build de la mañana"},
        "evidence": "docs/evidencia/2026-09-26-scorer-ps3.md",
    }
    for dest in (man_path, ROOT / "docs" / "evidencia" / "pair-scorer" / f"manifest-{man['version']}.json"):
        m = json.loads(dest.read_text(encoding="utf-8")) if dest.exists() else dict(man)
        m.update({"pairs_build_version": prov["pairs_build_version"], "features_hash": prov["features_hash"],
                  "model_sha1": prov["model_sha1"], "provenance": prov})
        dest.write_text(json.dumps(T.sanitize(m), indent=1, ensure_ascii=False, default=T._json_default),
                        encoding="utf-8")
        print(f"procedencia -> {dest}")
    print(json.dumps(T.sanitize(prov), ensure_ascii=False, indent=1))
    print(f"{time.perf_counter() - t0:.0f} s; filas de entrenamiento {len(oof):,} ({len(sub):,} pares distintos)")
    return 0


# =============================================================================
# Etapa population (sin escribir la BD): ps3 · psb-v3 frente a ps2 · psb-v2 sobre los pares que decide el scorer
# =============================================================================
def stage_population(args) -> int:
    from django.db import transaction

    t0 = time.perf_counter()

    def say(msg):
        print(f"[{time.perf_counter() - t0:7.1f}s] {msg}", flush=True)

    summ = json.loads((HERE / "summary-ps3.json").read_text(encoding="utf-8"))
    t_acc = args.accept if args.accept is not None else summ["psb_v3"]["accept"]
    t_rej = args.reject if args.reject is not None else summ["psb_v3"]["reject"]
    sc = P.Scorer.load(Path(args.final_dir))
    pairs = retry_memory(lambda: F.load_pair_frame(args.pairs_build), "carga de pares")
    products = F.load_product_table()
    X = retry_memory(lambda: F.build_features(pairs, products), "features")
    cross = ~pairs["same_supplier"].to_numpy(dtype=bool)
    say(f"pares {len(pairs):,}; entre proveedores {int(cross.sum()):,}")
    p3 = np.full(len(pairs), np.nan)
    step = 500_000
    for i in range(0, len(pairs), step):
        blk = np.arange(i, min(i + step, len(pairs)))
        blk = blk[cross[blk]]
        if len(blk):
            p3[blk] = retry_memory(lambda: sc.p_same(X.iloc[blk]), "p_same")
    pc = p3[cross]
    hv = X["has_visual"].to_numpy()[cross] > 0.5
    out = {"version": args.new_version, "model_sha1": sc.model_sha1, "pi_target": sc.pi_target,
           "pairs_build": args.pairs_build, "n_cross": int(cross.sum()), "psb_v3": {"accept": t_acc, "reject": t_rej},
           "sum_p": float(pc.sum()), "sum_p_visual": float(pc[hv].sum()), "sum_p_no_visual": float(pc[~hv].sum()),
           "p_quantiles": {f"q{int(q * 1000):03d}": float(np.quantile(pc, q)) for q in
                           (0.1, 0.25, 0.5, 0.75, 0.9, 0.99, 0.999)},
           "bands_psb_v3": {"ACCEPT": int((pc >= t_acc).sum()), "REJECT": int((pc < t_rej).sum()),
                            "GRAY": int(((pc >= t_rej) & (pc < t_acc)).sum())},
           "bands_psb_v2_scale": {"ACCEPT": int((pc >= 0.5).sum()), "REJECT": int((pc < 0.005).sum())}}
    say(f"ps3: suma p {out['sum_p']:.0f}; bandas psb-v3 {out['bands_psb_v3']}")
    with connection.cursor() as cur:
        cur.execute("SET statement_timeout = '900s'")
        cur.execute("""SELECT count(*), sum(p_same), count(*) FILTER (WHERE p_same >= 0.5),
                              count(*) FILTER (WHERE p_same < 0.005), max(scored_at)
                       FROM pair_scores WHERE model_version = %s""", [args.ref_version])
        n2, s2, a2, r2, at2 = cur.fetchone()
    out["ref"] = {"version": args.ref_version, "rows": int(n2), "sum_p": float(s2), "accept_0_50": int(a2),
                  "reject_0_005": int(r2), "scored_at": str(at2)}
    say(f"{args.ref_version}: {out['ref']}")
    # pares que el scorer decide en el build de referencia: GRAY tras reglas, juez y etiquetas
    keys, b2 = [], []
    with transaction.atomic():
        with connection.connection.cursor(name="ps3_decisions") as cur:
            cur.itersize = 200_000
            cur.execute("""SELECT pid_a, pid_b, CASE WHEN band = 'GRAY' THEN 0 WHEN reason = 'SCORER_ACCEPT' THEN 1
                                                     ELSE 2 END
                           FROM pair_decisions
                           WHERE build_version = %s AND NOT same_supplier
                             AND (band = 'GRAY' OR reason IN ('SCORER_ACCEPT', 'SCORER_REJECT'))""",
                        [args.ref_build])
            while True:
                rows = cur.fetchmany(200_000)
                if not rows:
                    break
                arr = np.array(rows, dtype=np.int64)
                keys.append(arr[:, :2])
                b2.append(arr[:, 2])
    kk = np.concatenate(keys)
    b2 = np.concatenate(b2)
    rows = locate(pairs, kk[:, 0], kk[:, 1])
    pd3 = np.where(rows >= 0, p3[np.maximum(rows, 0)], np.nan)
    b3 = np.where(np.isnan(pd3), 3, np.where(pd3 >= t_acc, 1, np.where(pd3 < t_rej, 2, 0)))
    names = {0: "GRAY", 1: "ACCEPT", 2: "REJECT", 3: "sin p"}
    mat = {f"{names[i]}->{names[j]}": int(((b2 == i) & (b3 == j)).sum()) for i in (0, 1, 2) for j in (0, 1, 2, 3)}
    gray_now = b2 == 0
    out["decided_by_scorer"] = {
        "build": args.ref_build, "pairs": int(len(b2)), "matrix_ps2_to_ps3": mat,
        "sum_p_ps3_over_gray_ps2": float(np.nansum(pd3[gray_now])),
        "not_in_pairs": int((rows < 0).sum()),
    }
    say(f"decididos por el scorer en {args.ref_build}: {len(b2):,}; matriz {mat}")
    (HERE / "population-ps3.json").write_text(json.dumps(T.sanitize(out), indent=1, ensure_ascii=False),
                                              encoding="utf-8")
    say(f"-> {HERE / 'population-ps3.json'}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--stage", choices=["cv", "report", "provenance", "command", "population"], required=True)
    ap.add_argument("--cmd", default=None, help="--stage command: train_pair_scorer | score_candidate_pairs")
    ap.add_argument("--cmd-args", default=None, help="--stage command: argumentos del comando entre comillas")
    ap.add_argument("--pairs-build", default="rv2.1")
    ap.add_argument("--configs", default=DEFAULT_CONFIGS)
    ap.add_argument("--tag", default="", help="sufijo de las salidas de --stage cv (p. ej. -extra)")
    ap.add_argument("--folds", type=int, default=5)
    ap.add_argument("--work-dir", default=str(ROOT / "raw_data" / "ps3_cv"))
    ap.add_argument("--batches-dir", default=str(ROOT / "docs" / "evidencia" / "etiquetas-claude" / "batches"))
    ap.add_argument("--ref-version", default="ps2", help="pair_scores de referencia")
    ap.add_argument("--ref-build", default="cv2.5", help="build de pair_decisions de referencia")
    ap.add_argument("--new-version", default="ps3")
    ap.add_argument("--chosen", default="ps3-w1")
    ap.add_argument("--final-dir", default=str(ROOT / "models" / "pair_scorer" / "ps3"))
    ap.add_argument("--accept", type=float, default=None, help="fuerza el umbral ACCEPT de psb-v3")
    ap.add_argument("--reject", type=float, default=None, help="fuerza el umbral REJECT de psb-v3")
    ap.add_argument("--population", action="store_true", help="añade el impacto en la población (lee pair_scores)")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    return {"cv": stage_cv, "report": stage_report, "provenance": stage_provenance,
            "command": stage_command, "population": stage_population}[args.stage](args)


if __name__ == "__main__":
    raise SystemExit(main())
