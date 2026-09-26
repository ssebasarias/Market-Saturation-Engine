"""E2 (agente-experimentos, D-251): features ``psf-v2`` (CSLS, k-ocurrencia, TF-IDF de títulos, frecuencia del
``title_core``, códigos de modelo, ráfaga de imágenes) y el scorer de experimento ``psx1`` = ``psf-v1`` + ``psf-v2``.

    py scripts/exp/psf_v2.py --out docs/evidencia/exp-fusion-psf2/e2-psf-v2.md \
        --oof-csv docs/evidencia/exp-fusion-psf2/e2-oof.csv --model-dir models/pair_scorer/psx1 \
        --manifest-out docs/evidencia/exp-fusion-psf2/manifest-psx1.json

Receta de ``ps2`` (``train_pair_scorer --human-weight 1``: etiquetas libres ``psl-v1`` + CLAUDE como ``pos_human`` /
``neg_human``, LightGBM monótono, enmascarado balanceado, copias sin foto, isotónica y prior anclado en las reglas)
sobre un **subconjunto** de ``candidate_pairs`` (nunca los 8 M de pares en memoria):

* todos los pares etiquetados (CLAUDE), juzgados y de pHash libre, y todas las positivas libres por ``title_core``
  (cross, ``title_core`` igual, visual ≥ 0.70);
* una fracción md5 de las negativas «claras» (``--clear-frac``; la receta las recorta a tantas como positivas);
* las negativas del mismo proveedor con categorías disjuntas (misma selección y tope por proveedor que ``build_labels``)
  submuestreadas a ``--same-cat-max``, más **todos** los pares entre proveedores de sus productos (los rangos «como si
  fuera entre proveedores» de ``pseudo_cross_ranks`` los necesitan);
* una muestra md5 uniforme de pares entre proveedores (``--pop-frac``) para el prior de la población (π_T por el ancla
  de las reglas); el resto del subconjunto no entra en π_T.

Validación: la misma que ``calib_scorer_cv.py`` (5 folds agrupados por componentes de los pares CLAUDE; en cada fold el
scorer completo se entrena sin **ninguna** fila de los pares de prueba) para ``ps2r`` (``psf-v1``, la receta de
``ps2`` con las 900 etiquetas) y ``psx1`` (``psf-v1`` + ``psf-v2``); ``human_weight`` 1. El modelo final ``psx1``
(todas las etiquetas) va a ``--model-dir`` con su ``manifest.json``.
"""

from __future__ import annotations

import argparse
import gc
import json
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from saturation_engine.console import utf8_stdio  # noqa: E402

utf8_stdio()
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from saturation_engine.services import evidence_fusion as ef  # noqa: E402
from saturation_engine.services import label_calibration as lcal  # noqa: E402
from saturation_engine.services import labels_common as lc  # noqa: E402
from saturation_engine.services.pair_scorer import features as F  # noqa: E402
from saturation_engine.services.pair_scorer import features_v2 as F2  # noqa: E402
from saturation_engine.services.pair_scorer import labels as L  # noqa: E402
from saturation_engine.services.pair_scorer import predict as P  # noqa: E402
from saturation_engine.services.pair_scorer import train as T  # noqa: E402
from saturation_engine.services.pair_scorer.config import LABELS_V1, MODEL_V1, merged  # noqa: E402

OUT: list[str] = []


def w(line: str = "") -> None:
    OUT.append(line)


def _git(*args) -> str:
    try:
        return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True).stdout.strip()
    except OSError:
        return "?"


def md5_cut(frac: float) -> str:
    """Hex prefix so that md5(key) < prefix keeps ≈ frac of the keys."""
    v = int(max(min(frac, 1.0), 1e-6) * 0xFFFFFFFF)
    return f"{v:08x}"


def load_pairs(where: str, params: list | None = None, chunk: int = 100_000) -> pd.DataFrame:
    """``features.load_pair_frame`` with an arbitrary WHERE (same columns and parsing)."""
    import psycopg
    from django.db import connection

    connection.ensure_connection()
    cols: dict[str, list] = {c: [] for c in F.PAIR_COLUMNS}
    with psycopg.Cursor(connection.connection) as cur:
        cur.execute(F._PAIR_SQL.format(where=where), params)
        while True:
            rows = cur.fetchmany(chunk)
            if not rows:
                break
            arr = np.array(rows, dtype=np.float64)
            for j, col in enumerate(F.PAIR_COLUMNS):
                v = arr[:, j]
                if col in ("pid_a", "pid_b", "supplier_a", "supplier_b"):
                    cols[col].append(v.astype(np.int64))
                elif col in F._FLAG_COLUMNS:
                    cols[col].append(v > 0.5)
                elif col in F._INT_COLUMNS:
                    cols[col].append(v.astype(np.int32))
                else:
                    cols[col].append(v.astype(np.float32))
            del arr, rows
    data = {}
    for col, parts in cols.items():
        if parts:
            data[col] = np.concatenate(parts)
        else:
            dt = np.int64 if col in ("pid_a", "pid_b", "supplier_a", "supplier_b") else (
                bool if col in F._FLAG_COLUMNS else (np.int32 if col in F._INT_COLUMNS else np.float32))
            data[col] = np.zeros(0, dtype=dt)
    return pd.DataFrame(data)


def keys_where(keys) -> tuple[str, list]:
    a = [int(k[0]) for k in keys]
    b = [int(k[1]) for k in keys]
    return ("WHERE (pid_a, pid_b) IN (SELECT x, y FROM unnest(%s::bigint[], %s::bigint[]) AS k(x, y))", [a, b])


def same_cat_selection(products, cap_per_supplier: int, max_rows: int, seed: int) -> list[tuple[int, int]]:
    """NEG_SAME_CAT pool of ``build_labels`` (same supplier, different title_core, disjoint categories, no same photo,
    per-supplier cap) over every same-supplier candidate pair, then a seeded subsample of ``max_rows``."""
    from django.db import connection

    with connection.cursor() as cur:
        cur.execute("""SELECT pid_a, pid_b, COALESCE(supplier_a, -1), COALESCE(phash_min_hamming::float8, 'NaN'),
                              COALESCE(visual_cos, 'NaN')
                       FROM candidate_pairs WHERE same_supplier AND NOT title_core_equal""")
        rows = np.array(cur.fetchall(), dtype=np.float64)
    if not len(rows):
        return []
    pa, pb, sup = rows[:, 0].astype(np.int64), rows[:, 1].astype(np.int64), rows[:, 2].astype(np.int64)
    disj = L.disjoint_categories(products, pa, pb, LABELS_V1["generic_categories"])
    ph, vis = rows[:, 3], rows[:, 4]
    same_photo = (np.nan_to_num(ph, nan=99.0) <= LABELS_V1.get("same_cat_exclude_phash_max", -1)) | (
        np.nan_to_num(vis, nan=-1.0) >= LABELS_V1.get("same_cat_exclude_visual_min", 2.0))
    pool = np.flatnonzero(disj & ~same_photo)
    rng = np.random.default_rng(seed + 1)
    keep = []
    for s_id in np.unique(sup[pool]):
        members = pool[sup[pool] == s_id]
        if len(members) > cap_per_supplier:
            members = np.sort(rng.choice(members, size=cap_per_supplier, replace=False))
        keep.append(members)
    pool = np.sort(np.concatenate(keep)) if keep else pool
    if len(pool) > max_rows:
        pool = np.sort(np.random.default_rng(seed).choice(pool, size=max_rows, replace=False))
    return list(zip(pa[pool].tolist(), pb[pool].tolist()))


def build_subset(args, products, phash, judgments, claude_keys, say) -> tuple[pd.DataFrame, np.ndarray, dict]:
    parts, info = [], {}
    judged = {(min(int(j["pid_a"]), int(j["pid_b"])), max(int(j["pid_a"]), int(j["pid_b"]))) for j in judgments}
    ph = {(min(a, b), max(a, b)) for a, b in zip(phash["pid_a"].tolist(), phash["pid_b"].tolist())}
    keys = sorted(set(claude_keys) | judged | ph)
    wh, pr = keys_where(keys)
    parts.append(load_pairs(wh, pr))
    info["labelled_judged_phash"] = len(parts[-1])
    parts.append(load_pairs("WHERE NOT same_supplier AND title_core_equal AND visual_cos >= %s",
                            [LABELS_V1["title_core_visual_min"]]))
    info["pos_title_pool"] = len(parts[-1])
    parts.append(load_pairs("WHERE NOT same_supplier AND visual_cos < %s AND title_cos_minilm < %s "
                            "AND md5(pid_a::text || '-' || pid_b::text) < %s",
                            [LABELS_V1["clear_neg_visual_below"], LABELS_V1["clear_neg_title_below"],
                             md5_cut(args.clear_frac)]))
    info["clear_sample"] = len(parts[-1])
    pop = load_pairs("WHERE NOT same_supplier AND md5(pid_a::text || ':' || pid_b::text) < %s", [md5_cut(args.pop_frac)])
    info["population_sample"] = len(pop)
    parts.append(pop)
    sc = same_cat_selection(products, int(LABELS_V1["same_cat_cap_per_supplier"]), args.same_cat_max, 42)
    info["same_cat_selected"] = len(sc)
    if sc:
        wh, pr = keys_where(sc)
        parts.append(load_pairs(wh, pr))
    fr = pd.concat(parts, ignore_index=True).drop_duplicates(["pid_a", "pid_b"]).reset_index(drop=True)
    same = fr["same_supplier"].to_numpy(dtype=bool)
    owners = sorted(set(fr.loc[same, "pid_a"].tolist()) | set(fr.loc[same, "pid_b"].tolist()))
    info["same_supplier_rows"] = int(same.sum())
    if owners:
        lane_ab = " OR ".join(f"COALESCE((lane_ranks->'{k}'->>0)::int, 0) > 0" for k in F.KNN_LANES)
        lane_ba = " OR ".join(f"COALESCE((lane_ranks->'{k}'->>1)::int, 0) > 0" for k in F.KNN_LANES)
        inc = load_pairs(f"WHERE NOT same_supplier AND ((pid_a = ANY(%s) AND ({lane_ab})) OR "
                         f"(pid_b = ANY(%s) AND ({lane_ba})))", [owners, owners])
        info["incident_cross_rows"] = len(inc)
        fr = pd.concat([fr, inc], ignore_index=True).drop_duplicates(["pid_a", "pid_b"]).reset_index(drop=True)
    fr = fr.sort_values(["pid_a", "pid_b"]).reset_index(drop=True)
    pk = pop["pid_a"].to_numpy(dtype=np.int64) * (1 << 32) + pop["pid_b"].to_numpy(dtype=np.int64)
    fk = fr["pid_a"].to_numpy(dtype=np.int64) * (1 << 32) + fr["pid_b"].to_numpy(dtype=np.int64)
    in_pop = np.isin(fk, pk)
    info["subset_rows"] = len(fr)
    say(f"subconjunto: {info}")
    return fr, in_pop, info


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--folds", type=int, default=5)
    ap.add_argument("--clear-frac", type=float, default=0.35)
    ap.add_argument("--pop-frac", type=float, default=1 / 64)
    ap.add_argument("--same-cat-max", type=int, default=4000)
    ap.add_argument("--work-dir", default=str(ROOT / "raw_data" / "exp_psf2_cv"))
    ap.add_argument("--model-dir", default=str(ROOT / "models" / "pair_scorer" / "psx1"))
    ap.add_argument("--version", default="psx1")
    ap.add_argument("--batches-dir", default=str(ROOT / "docs" / "evidencia" / "etiquetas-claude" / "batches"))
    ap.add_argument("--ps2-oof-csv", default=str(ROOT / "docs" / "evidencia" / "calibracion" / "scorer-cv-oof.csv"))
    ap.add_argument("--configs", default="ps2r,psx1")
    ap.add_argument("--out", required=True)
    ap.add_argument("--oof-csv", default=None)
    ap.add_argument("--manifest-out", default=None)
    ap.add_argument("--skip-final", action="store_true")
    args = ap.parse_args()
    if args.version.startswith("ps3") or "ps3" in Path(args.model_dir).parts:
        raise SystemExit("ps3 es del agente-ps3: use otro nombre")
    t0 = time.perf_counter()

    def say(msg):
        try:
            import psutil

            rss = f" rss={psutil.Process().memory_info().rss / 2**20:,.0f} MB"
        except Exception:  # noqa: BLE001
            rss = ""
        print(f"[{time.perf_counter() - t0:7.1f}s]{rss} {msg}", flush=True)

    products = F.load_product_table()
    phash = L.load_phash_pairs(LABELS_V1["phash_max_hamming"])
    judgments = L.load_judgments()
    trusted = L.load_trusted_labels()
    claude_all = {k: lab for k, (lab, src) in trusted.items() if src == lc.SOURCE_CLAUDE}
    human_other = {k: (lab, src) for k, (lab, src) in trusted.items() if src != lc.SOURCE_CLAUDE}
    say(f"productos {len(products):,}; pHash {len(phash):,}; juicios {len(judgments):,}; CLAUDE {len(claude_all)}")
    pairs, in_pop, sub_info = build_subset(args, products, phash, judgments, list(claude_all), say)
    X1 = F.build_features(pairs, products)
    say(f"psf-v1 {X1.shape}")
    aggs = F2.load_lane_aggregates()
    say("agregados por carril listos")
    pids = np.union1d(pairs["pid_a"].to_numpy(), pairs["pid_b"].to_numpy())
    ps = F2.load_product_stats(pids, aggs)
    del aggs
    gc.collect()
    X2 = F2.pair_features_v2(pairs, ps)
    del ps
    gc.collect()
    X = pd.concat([X1, X2], axis=1)
    del X1, X2
    say(f"features psf-v1 + psf-v2 {X.shape}")
    # prior population: only the uniform sample counts as "cross-supplier candidate pairs"
    pairs_prior = pairs.copy()
    pairs_prior["same_supplier"] = pairs_prior["same_supplier"].to_numpy(dtype=bool) | ~in_pop

    lab_df = lcal.load_label_frame(lc.SOURCE_CLAUDE, Path(args.batches_dir))
    lab_df = lcal.attach_decisions(lab_df, "cv2.3", prefix="d3_")
    keys = pairs["pid_a"].to_numpy(dtype=np.int64) * (1 << 32) + pairs["pid_b"].to_numpy(dtype=np.int64)
    kl = lab_df["pid_a"].to_numpy(dtype=np.int64) * (1 << 32) + lab_df["pid_b"].to_numpy(dtype=np.int64)
    pos = np.clip(np.searchsorted(keys, kl), 0, len(keys) - 1)
    found = keys[pos] == kl
    n_lab_all = len(lab_df)
    lab_df["row"] = np.where(found, pos, -1)
    lab_df = lab_df[lab_df["row"] >= 0].reset_index(drop=True)
    lab_df["fold"] = T.assign_folds(lab_df["pid_a"], lab_df["pid_b"], args.folds)
    integ = T.fold_integrity(lab_df["pid_a"], lab_df["pid_b"], lab_df["fold"])
    say(f"CLAUDE en el subconjunto: {len(lab_df)} de {n_lab_all}; folds {integ}")

    base_mono = dict(MODEL_V1["monotone"])
    configs = {
        "ps2r": list(F.MODEL_FEATURES_V1),
        "psx1": list(F.MODEL_FEATURES_V1) + list(F2.FEATURES_V2),
    }
    configs = {k: v for k, v in configs.items() if k in args.configs.split(",")}

    def cfg_for(feats):
        return merged(MODEL_V1, human_weight=1.0, features=list(feats), monotone={**base_mono, **F2.MONOTONE_V2},
                      mask_title_extra=list(F2.TITLE_GROUP_V2), mask_phash_extra=list(F2.PHASH_GROUP_V2),
                      visual_drop_nan_extra=list(F2.VISUAL_DROP_V2))

    oof = {name: np.full(len(lab_df), np.nan) for name in configs}
    fold_info = []
    work = Path(args.work_dir)
    for name, feats in configs.items():
        for k in range(args.folds):
            test = lab_df["fold"].to_numpy() == k
            test_keys = set(zip(lab_df.loc[test, "pid_a"].astype(int), lab_df.loc[test, "pid_b"].astype(int)))
            human = {kk: lab for kk, lab in claude_all.items() if kk not in test_keys}
            human.update({kk: lab for kk, (lab, _s) in human_other.items() if kk not in test_keys})
            src = {kk: (human_other[kk][1] if kk in human_other else lc.SOURCE_CLAUDE) for kk in human}
            ls = L.build_labels(pairs, products, phash, judgments, human, human_sources=src)
            fr, n_drop = L.drop_pairs(ls.frame, test_keys)
            out_dir = work / f"{name}-f{k}"
            man = T.train_scorer(f"cv-{name}-f{k}", pairs_prior, X, fr, ls.stats, judgments=None, cfg=cfg_for(feats),
                                 variants=["main"], out_dir=out_dir, products=products)
            sc = P.Scorer.load(out_dir)
            oof[name][test] = sc.p_same(X.iloc[lab_df.loc[test, "row"].to_numpy()])
            fold_info.append({"config": name, "fold": k, "n_train": len(fr), "dropped": n_drop, "n_test": int(test.sum()),
                              "cv_auc": man["cv"]["main"]["summary"]["roc_auc"]["mean"],
                              "pi_T": {kk: round(v["pi"], 5) for kk, v in man["calibration"]["pi_target"].items()},
                              "labels": {s: man["labels"]["by_primary_source"].get(s, 0)
                                         for s in sorted(man["labels"]["by_primary_source"])}})
            say(f"{name} fold {k}: {int(test.sum())} de prueba; {len(fr):,} filas; AUC interna "
                f"{man['cv']['main']['summary']['roc_auc']['mean']:.4f}")
            del ls, fr, man, sc
            gc.collect()

    final_man = None
    if not args.skip_final and "psx1" in configs:
        human = dict(claude_all)
        human.update({kk: lab for kk, (lab, _s) in human_other.items()})
        src = {kk: (human_other[kk][1] if kk in human_other else lc.SOURCE_CLAUDE) for kk in human}
        ls = L.build_labels(pairs, products, phash, judgments, human, human_sources=src)
        final_man = T.train_scorer(args.version, pairs_prior, X, ls.frame, ls.stats, judgments=None,
                                   cfg=cfg_for(configs["psx1"]), variants=["main"], out_dir=Path(args.model_dir),
                                   products=products)
        final_man["features_version"] = "psf-v1+psf-v2x"
        final_man["experiment"] = {"script": "scripts/exp/psf_v2.py", "subset": sub_info,
                                   "note": "experimento (E2, D-251): no puntuar pair_scores con este modelo"}
        md = Path(args.model_dir)
        m = json.loads((md / "manifest.json").read_text(encoding="utf-8"))
        m.update({"features_version": final_man["features_version"], "experiment": final_man["experiment"]})
        (md / "manifest.json").write_text(json.dumps(m, indent=1, default=str), encoding="utf-8")
        s = json.loads((md / "scoring.json").read_text(encoding="utf-8"))
        s["features_version"] = final_man["features_version"]
        (md / "scoring.json").write_text(json.dumps(s, indent=1), encoding="utf-8")
        if args.manifest_out:
            Path(args.manifest_out).write_text(json.dumps(T.sanitize(m), indent=1, default=str), encoding="utf-8")
        say(f"modelo final {args.version} -> {md}")

    # ── evaluation ──
    y = lab_df["y"].to_numpy()
    ref = pd.read_csv(args.ps2_oof_csv)[["pid_a", "pid_b", "p_ps2-w1"]]
    d = lab_df.merge(ref, on=["pid_a", "pid_b"], how="left")
    d = lcal.attach_scores(d, "ps2")
    p_ref = np.where(d["p_ps2-w1"].notna(), d["p_ps2-w1"], d["p_ps2"]).astype(np.float64)
    cols = {"ps2 (referencia: OOF-600 / guardado b03)": p_ref, **{f"{k} (CV)": v for k, v in oof.items()}}
    origin = lab_df["origin"].to_numpy(dtype=object)
    batch = lab_df["batch"].to_numpy(dtype=object)
    subsets = {"todas": np.ones(len(lab_df), dtype=bool),
               "winners + intra": np.isin(origin, ["pair_decisions:winner_neighbor", "clusters_v2:intra"]),
               "gray": origin == "candidate_pairs:gray", "random": origin == "candidate_pairs:random",
               "b01 + b02": np.isin(batch, ["b01", "b02"]), "b03": batch == "b03"}
    rule_acc = lab_df["d3_reason"].isin(["TITLE_EXACT", "VISUAL_TITLE"]).to_numpy()
    fa = ((lab_df["d3_band"] == "ACCEPT") & (lab_df["label"] == "DIFFERENT")).to_numpy()

    w(f"# E2 · Features `psf-v2` y scorer de experimento `{args.version}`")
    w()
    w(f"- Generado: {datetime.now():%Y-%m-%d %H:%M} · rama `{_git('rev-parse', '--abbrev-ref', 'HEAD')}` · commit "
      f"`{_git('rev-parse', '--short', 'HEAD')}` · {time.perf_counter() - t0:.0f} s · solo lectura de la BD")
    w(f"- Comando: `py scripts/exp/psf_v2.py --clear-frac {args.clear_frac} --pop-frac {args.pop_frac:.6f} "
      f"--same-cat-max {args.same_cat_max} --out {args.out}"
      + (f" --oof-csv {args.oof_csv}" if args.oof_csv else "") + f" --model-dir {args.model_dir}"
      + (f" --manifest-out {args.manifest_out}" if args.manifest_out else "") + "`")
    w(f"- Subconjunto de `candidate_pairs`: {sub_info}.")
    w(f"- Etiquetas CLAUDE en el subconjunto: {len(lab_df)} de {n_lab_all} ({int((y == 1).sum())} positivas, "
      f"{int((y == 0).sum())} DIFFERENT, {int((y < 0).sum())} UNSURE); folds {integ}.")
    w("- `ps2r` = receta de `ps2` (`psf-v1`) reentrenada en cada fold con las etiquetas libres del subconjunto + CLAUDE "
      "de los otros folds; `psx1` = lo mismo con `psf-v1` + `psf-v2`. Referencia `ps2` = el modelo desplegado (OOF de la "
      "calibración para b01/b02, guardado para b03).")
    w()
    w("## 1. AUC fuera de fold (UNSURE fuera)")
    w()
    hdr = ["subconjunto", "n (pos)"] + list(cols)
    w("| " + " | ".join(hdr) + " |")
    w("|" + "|".join(["---"] + ["---:"] * (len(hdr) - 1)) + "|")
    for sname, m in {**subsets, "reglas ACCEPT de cv2.3 (TITLE_EXACT + VISUAL_TITLE)": rule_acc}.items():
        yy = y[m]
        w(f"| {sname} | {int((yy >= 0).sum())} ({int((yy == 1).sum())}) | "
          + " | ".join(f"{ef.auc(yy, p[m]):.3f}" for p in cols.values()) + " |")
    w()
    # paired bootstrap of the AUC difference psx1 - ps2r
    if "psx1" in oof and "ps2r" in oof:
        rng = np.random.default_rng(7)
        dec = np.flatnonzero(y >= 0)
        diffs = []
        for _ in range(1000):
            b = rng.choice(dec, size=len(dec), replace=True)
            diffs.append(ef.auc(y[b], oof["psx1"][b]) - ef.auc(y[b], oof["ps2r"][b]))
        diffs = np.array(diffs)
        d0 = ef.auc(y, oof["psx1"]) - ef.auc(y, oof["ps2r"])
        w(f"ΔAUC `psx1` − `ps2r` (todas) = **{d0:+.4f}**, bootstrap pareado 95 % "
          f"[{np.nanpercentile(diffs, 2.5):+.4f}, {np.nanpercentile(diffs, 97.5):+.4f}] (1,000 réplicas por par).")
        w()
    w(f"## 2. Los {int(fa.sum())} falsos ACCEPT de `cv2.3` y los positivos (umbral `psb-v2` ACCEPT p ≥ 0.50)")
    w()
    w("| scorer | falsos ACCEPT de cv2.3 con p < 0.5 | positivos con p ≥ 0.5 (de " + str(int((y == 1).sum()))
      + ") | falsos con p ≥ 0.5 (DIFFERENT) | precisión a p ≥ 0.5 | positivos con p < 0.005 |")
    w("|---|---:|---:|---:|---:|---:|")
    for name, p in cols.items():
        acc = np.nan_to_num(p, nan=-1) >= 0.5
        tp, fp = int((acc & (y == 1)).sum()), int((acc & (y == 0)).sum())
        w(f"| {name} | {int((np.nan_to_num(p[fa], nan=0) < 0.5).sum())}/{int(fa.sum())} | {tp} | {fp} | "
          f"{(tp / (tp + fp)) if tp + fp else float('nan'):.3f} | {int(((np.nan_to_num(p, nan=1) < 0.005) & (y == 1)).sum())} |")
    w()
    w("## 3. Por fold")
    w()
    w("| config | fold | filas de entrenamiento | quitadas | prueba | AUC interna | π_T | etiquetas por fuente |")
    w("|---|---:|---:|---:|---:|---:|---|---|")
    for f in fold_info:
        w(f"| {f['config']} | {f['fold']} | {f['n_train']:,} | {f['dropped']} | {f['n_test']} | {f['cv_auc']:.4f} | "
          f"{f['pi_T']} | {f['labels']} |")
    w()
    if final_man is not None:
        w(f"## 4. Modelo final `{args.version}` (todas las etiquetas)")
        w()
        imp = final_man.get("importance_final_gain") or {}
        tot = sum(imp.values()) or 1.0
        w("Importancia (ganancia, fracción): " + ", ".join(
            f"`{k}` {v / tot:.3f}" for k, v in sorted(imp.items(), key=lambda kv: -kv[1])[:18]) + ".")
        w()
        w(f"- CV interna (todas las etiquetas del subconjunto): AUC {final_man['cv']['main']['summary']['roc_auc']['mean']:.4f}; "
          f"bandas del manifiesto: ACCEPT {final_man['bands']['accept_at']}, REJECT FNR {final_man['bands']['reject_below_fnr']}.")
        w(f"- π_T: {{{', '.join(f'{k}: {v['pi']:.5f}' for k, v in final_man['calibration']['pi_target'].items())}}}.")
        w()
    Path(args.out).write_text("\n".join(OUT).rstrip() + "\n", encoding="utf-8")
    if args.oof_csv:
        o = lab_df[["pid_a", "pid_b", "label", "y", "origin", "batch", "fold"]].copy()
        o["p_ps2_ref"] = np.round(p_ref, 6)
        for k, v in oof.items():
            o[f"p_{k}"] = np.round(v, 6)
        o.to_csv(args.oof_csv, index=False)
    say(f"informe -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
