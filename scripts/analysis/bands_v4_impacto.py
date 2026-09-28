"""Impacto de ``bands-v4`` sobre un build publicado (``cv2.7``) sin reconstruirlo (agente-bandas-3, D-380…D-382).

    py scripts/analysis/bands_v4_impacto.py snapshot --build cv2.7        # 1) foto de solo lectura de la BD
    py scripts/analysis/bands_v4_impacto.py report --build cv2.7          # 2) informe (no toca la BD)

``snapshot`` guarda en ``raw_data/bands-v4/<build>/`` (fuera de git) lo que el informe necesita, en una sesión READ ONLY
y sin cargar los ≈ 10 M pares del build (memoria < 1.5 GB):

* el universo del build (``cluster_membership_v2``: producto → clúster PRODUCT) con proveedor, identidad ``sg-v1``,
  título, ``title_core``, precio, URL de foto, foto principal marcador (``placeholder_main_images``, sin la regla de
  3 KB, como ``bands-v3``) y si hoy es vendible;
* los pares que ``bands-v4`` puede cambiar: motivo ``VISUAL_TITLE``, o ``PRICE_GAP`` con la misma foto (visual ≥ 0.93
  o pHash ≤ 2), con sus señales de ``candidate_pairs`` y el ``p_same`` guardado del build;
* las aristas del grafo del build (ACCEPT y SAME_SUPPLIER con peso > 0) y los vetos, para repetir el average-linkage;
* la caché del juez (``pair_judgments`` vigentes, como ``--judge-cache-only``) sobre los pares que pueden cambiar;
* ``winners_v2`` del build (candidato, entregable, ``p_low``, k) por clúster.

``report``:

1. reclasifica los pares con ``bands-v3`` (control: debe dar el motivo guardado) y con ``bands-v4``; lo que ``bands-v4``
   deja GRAY pasa por la caché del juez y por ``ps2 · psb-v2`` con el ``p_same`` guardado (el juez en vivo no se simula);
2. repite la partición de ``cv2.7`` con las aristas guardadas (control: debe dar los clústeres publicados) y la de
   ``bands-v4`` sin las aristas ``VISUAL_TITLE`` que ya no se aceptan;
3. cuenta clústeres partidos, identidades por clúster, y candidatos / entregables de ``cv2.7`` tocados.
"""

from __future__ import annotations

import argparse
import json
import os
import pickle
import sys
import time
from collections import Counter
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

RAW = ROOT / "raw_data" / "bands-v4"
BAND_CODE = {"ACCEPT": 0, "SAME_SUPPLIER": 1, "REJECT": 2, "GRAY": 3}


def _django():
    import django

    django.setup()
    from django.db import connection

    with connection.cursor() as cur:
        cur.execute("SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY")
    return connection


def _fetch_df(connection, sql: str, params: list, cols: list[str], chunk: int = 200_000) -> pd.DataFrame:
    """Rows of ``sql`` converted to Python in chunks (as ``clustering_v2.data.load_pair_table``: the result set stays in
    libpq's memory and only ``chunk`` rows at a time become Python objects)."""
    import psycopg

    connection.ensure_connection()
    parts = []
    with psycopg.Cursor(connection.connection) as cur:
        cur.execute(sql, params)
        while True:
            rows = cur.fetchmany(chunk)
            if not rows:
                break
            parts.append(pd.DataFrame(rows, columns=cols))
    return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=cols)


# =============================================================================
# snapshot (read-only)
# =============================================================================
def snapshot(build: str, identity: str, out: Path) -> None:
    connection = _django()
    from saturation_engine.services import image_duplicates as dup
    from saturation_engine.services import supplier_identity as si
    from saturation_engine.services.clustering_v2 import arbiter as arb
    from saturation_engine.services.clustering_v2 import data
    from saturation_engine.services.clustering_v2.config import ARBITER_V1
    from saturation_engine.services.saturation_metrics import ELIGIBLE_LISTING_KINDS

    out.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    info: dict = {"build": build, "taken_at": datetime.now().isoformat(timespec="seconds")}

    def say(msg):
        print(f"[{time.perf_counter() - t0:6.1f}s] {msg}", flush=True)

    uni = _fetch_df(
        connection,
        """SELECT m.product_id, m.cluster_id, p.supplier_id, COALESCE(p.title, ''), COALESCE(p.title_core, ''),
                  CASE WHEN p.sale_price > 0 THEN p.sale_price::float8 END,
                  (p.url_image_s3 IS NOT NULL AND p.url_image_s3 <> ''),
                  (p.is_active AND p.listing_kind = ANY(%s) AND p.supplier_id IS NOT NULL)
           FROM cluster_membership_v2 m JOIN products p ON p.product_id = m.product_id
           WHERE m.build_version = %s AND m.level = 'PRODUCT' ORDER BY m.product_id""",
        [list(ELIGIBLE_LISTING_KINDS), build],
        ["pid", "cluster_id", "supplier_id", "title", "title_core", "price", "has_image_url", "sellable_now"])
    group_of = si.load_group_map(identity)
    uni["identity"] = [si.identity_of(group_of, s) for s in uni["supplier_id"]]
    say(f"universo: {len(uni):,} productos en {uni['cluster_id'].nunique():,} clústeres PRODUCT")
    marker = dup.placeholder_main_images(uni["pid"].astype(int).tolist(), small_files=False)
    uni["placeholder"] = uni["pid"].map(lambda p: p in marker)
    uni["placeholder_reason"] = uni["pid"].map(marker)
    say(f"fotos principales marcador: {len(marker):,}")
    uni.to_pickle(out / "universe.pkl")

    pairs = _fetch_df(
        connection,
        """SELECT d.pid_a, d.pid_b, d.supplier_a, d.supplier_b, d.same_supplier, d.band, d.reason, d.band_source,
                  d.fused, d.edge_weight, d.p_same, d.judge_relation,
                  cp.visual_cos, cp.title_cos_minilm, cp.title_cos_bge, cp.title_core_equal, cp.token_jaccard,
                  cp.price_ratio, cp.phash_min_hamming, cp.build_version
           FROM pair_decisions d JOIN candidate_pairs cp ON cp.pid_a = d.pid_a AND cp.pid_b = d.pid_b
           WHERE d.build_version = %s
             AND (d.reason = 'VISUAL_TITLE'
                  OR (d.reason = 'PRICE_GAP' AND (cp.visual_cos >= 0.93 OR cp.phash_min_hamming <= 2)))""",
        [build],
        ["pid_a", "pid_b", "supplier_a", "supplier_b", "same_supplier", "band", "reason", "band_source", "fused",
         "edge_weight", "p_same", "judge_relation", "visual_cos", "title_cos_minilm", "title_cos_bge",
         "title_core_equal", "token_jaccard", "price_ratio", "phash_min_hamming", "cp_build"])
    for c in ("fused", "edge_weight", "p_same", "visual_cos", "title_cos_minilm", "title_cos_bge", "token_jaccard",
              "price_ratio", "phash_min_hamming"):
        pairs[c] = pd.to_numeric(pairs[c], errors="coerce")
    pairs.to_pickle(out / "pairs.pkl")
    info["pairs_by_reason"] = pairs["reason"].value_counts().to_dict()
    info["pairs_cp_build"] = pairs["cp_build"].value_counts().to_dict()
    say(f"pares que bands-v4 puede cambiar: {info['pairs_by_reason']} (candidate_pairs {info['pairs_cp_build']})")

    edges = _fetch_df(
        connection,
        """SELECT pid_a, pid_b, CASE band WHEN 'ACCEPT' THEN 0 WHEN 'SAME_SUPPLIER' THEN 1 WHEN 'REJECT' THEN 2 ELSE 3 END,
                  edge_weight, fused, veto, (reason = 'VISUAL_TITLE'), same_supplier
           FROM pair_decisions
           WHERE build_version = %s AND ((band IN ('ACCEPT', 'SAME_SUPPLIER') AND edge_weight > 0) OR veto)""",
        [build], ["pid_a", "pid_b", "band", "weight", "fused", "veto", "is_vt", "same_supplier"])
    edges = edges.astype({"pid_a": "int64", "pid_b": "int64", "band": "int8", "weight": "float64",
                          "fused": "float64", "veto": "bool", "is_vt": "bool", "same_supplier": "bool"})
    edges.to_pickle(out / "edges.pkl")
    info["edges"] = {"n": len(edges), "by_band": edges["band"].value_counts().to_dict(),
                     "veto": int(edges["veto"].sum()), "visual_title": int(edges["is_vt"].sum())}
    say(f"aristas: {info['edges']}")

    rows = data.load_judgment_rows()
    keys = set(zip(pairs["pid_a"].astype(int), pairs["pid_b"].astype(int)))
    mine = [r for r in rows if (int(r["pid_a"]), int(r["pid_b"])) in keys]
    fresh, hinfo = data.fresh_judgment_rows(mine)
    best = arb.best_cached(fresh, trusted_models=ARBITER_V1["trusted_models"], allow_vision=False,
                           trusted_prompts=ARBITER_V1["trusted_prompt_versions"])
    with open(out / "judge.pkl", "wb") as fh:
        pickle.dump(best, fh)
    info["judge_cache"] = {"rows_total": len(rows), "rows_on_pairs": len(mine), **hinfo, "trusted_pairs": len(best)}
    say(f"caché del juez sobre esos pares: {info['judge_cache']}")

    win = _fetch_df(
        connection,
        """SELECT cluster_id, n_suppliers, p_low_saturation, is_candidate, is_deliverable, rank, rank_v2
           FROM winners_v2 WHERE build_version = %s""",
        [build], ["cluster_id", "k", "p_low", "is_candidate", "is_deliverable", "rank", "rank_v2"])
    win.to_pickle(out / "winners.pkl")
    info["winners"] = {"clusters": len(win), "candidates": int(win["is_candidate"].fillna(False).sum()),
                       "deliverables": int(win["is_deliverable"].fillna(False).sum())}
    say(f"winners_v2: {info['winners']}")
    (out / "snapshot.json").write_text(json.dumps(info, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    say(f"foto en {out}")


# =============================================================================
# report (no database)
# =============================================================================
def _catalog(uni: pd.DataFrame):
    from saturation_engine.services.clustering_v2.data import Catalog

    cat = Catalog(
        pids=uni["pid"].to_numpy(dtype=np.int64),
        suppliers=pd.to_numeric(uni["supplier_id"], errors="coerce").fillna(-1).to_numpy(dtype=np.int64),
        title=uni["title"].to_numpy(dtype=object), title_clean=uni["title"].to_numpy(dtype=object),
        title_core=uni["title_core"].to_numpy(dtype=object),
        price=pd.to_numeric(uni["price"], errors="coerce").to_numpy(dtype=np.float64),
        has_image_url=uni["has_image_url"].to_numpy(dtype=bool),
        has_visual=np.ones(len(uni), dtype=bool), n_images=np.ones(len(uni), dtype=np.int64),
        sellable=uni["sellable_now"].to_numpy(dtype=bool),
        identities=pd.to_numeric(uni["identity"], errors="coerce").fillna(-1).to_numpy(dtype=np.int64),
    )
    cat.placeholder_image = uni["placeholder"].to_numpy(dtype=bool)
    return cat


def classify_changed(pairs: pd.DataFrame, cat, judge: dict) -> pd.DataFrame:
    """v3 / v4 rule bands of the pairs that bands-v4 may change, then (v4 GRAY only) cached judge and ps2 · psb-v2."""
    from saturation_engine.services.clustering_v2 import bands as bd
    from saturation_engine.services.clustering_v2.config import ARBITER_V1, BANDS_V3, BANDS_V4, SCORER_V2

    pt = bd.PairTable(
        pid_a=pairs["pid_a"].to_numpy(dtype=np.int64), pid_b=pairs["pid_b"].to_numpy(dtype=np.int64),
        supplier_a=pd.to_numeric(pairs["supplier_a"], errors="coerce").fillna(-1).to_numpy(dtype=np.int64),
        supplier_b=pd.to_numeric(pairs["supplier_b"], errors="coerce").fillna(-1).to_numpy(dtype=np.int64),
        same_supplier=pairs["same_supplier"].to_numpy(dtype=bool),
        visual_cos=pairs["visual_cos"].to_numpy(dtype=np.float64),
        title_cos_minilm=pairs["title_cos_minilm"].to_numpy(dtype=np.float64),
        title_cos_bge=pairs["title_cos_bge"].to_numpy(dtype=np.float64),
        title_core_equal=pairs["title_core_equal"].to_numpy(dtype=bool),
        token_jaccard=pairs["token_jaccard"].to_numpy(dtype=np.float64),
        price_ratio=pairs["price_ratio"].to_numpy(dtype=np.float64),
        phash_min_hamming=pairs["phash_min_hamming"].to_numpy(dtype=np.float64),
    )
    na, nb = cat.node_of(pt.pid_a), cat.node_of(pt.pid_b)
    with np.errstate(invalid="ignore"):
        pt.price_lo = np.fmin(np.where(na >= 0, cat.price[np.clip(na, 0, None)], np.nan),
                              np.where(nb >= 0, cat.price[np.clip(nb, 0, None)], np.nan))
    bd.attach_catalog_context(pt, cat)
    out = pairs[["pid_a", "pid_b", "reason", "band", "p_same", "fused", "edge_weight", "visual_cos",
                 "token_jaccard", "title_core_equal", "price_ratio"]].copy()
    out["combo_signal"], out["replica_signal"] = pt.combo_signal, pt.replica_signal
    out["pack_signal"], out["placeholder_photo"] = pt.pack_signal, pt.placeholder_photo
    for name, cfg in (("v3", BANDS_V3), ("v4", BANDS_V4)):
        d = bd.classify_pairs(pt, cfg)
        out[f"rule_band_{name}"], out[f"rule_reason_{name}"] = d.band, d.reason
        if name == "v4":
            # cached judge (as --judge-cache-only), then the scorer on what is still GRAY
            idx = {k: i for i, k in enumerate(zip(pt.pid_a.tolist(), pt.pid_b.tolist()))}
            cached = {idx[k]: v for k, v in judge.items() if k in idx and d.band[idx[k]] == bd.GRAY
                      and not d.same_supplier[idx[k]]}
            bd.apply_verdicts(d, cached, policy=ARBITER_V1)
            ch = bd.apply_scorer(d, pairs["p_same"].to_numpy(dtype=np.float64), SCORER_V2)
            out["final_band_v4"], out["final_reason_v4"] = d.band, d.reason
            out["weight_v4"] = d.weight
            out.attrs["scorer"] = dict(ch)
            out.attrs["judge_applied"] = len(cached)
    return out


def replay_partition(cat, edges: pd.DataFrame, drop: np.ndarray | None = None):
    """Average-linkage + variant attach of the build over its stored edges (``cluster_products``); ``drop`` = rows of
    ``edges`` that are no longer edges."""
    from saturation_engine.services.clustering_v2 import bands as bd
    from saturation_engine.services.clustering_v2.config import CLUSTER_V1
    from saturation_engine.services.clustering_v2.products import cluster_products

    e = edges if drop is None else edges[~drop]
    n = len(e)
    band = np.where(e["band"].to_numpy() == 0, bd.ACCEPT, np.where(e["band"].to_numpy() == 1, bd.SAME_SUPPLIER,
                                                                   bd.REJECT)).astype(object)
    pt = bd.PairTable.from_records([]) if not n else bd.PairTable(
        pid_a=e["pid_a"].to_numpy(dtype=np.int64), pid_b=e["pid_b"].to_numpy(dtype=np.int64),
        supplier_a=np.full(n, -1, dtype=np.int64), supplier_b=np.full(n, -1, dtype=np.int64),
        same_supplier=e["same_supplier"].to_numpy(dtype=bool), visual_cos=np.full(n, np.nan),
        title_cos_minilm=np.full(n, np.nan), title_cos_bge=np.full(n, np.nan),
        title_core_equal=np.zeros(n, dtype=bool), token_jaccard=np.full(n, np.nan), price_ratio=np.full(n, np.nan),
        phash_min_hamming=np.full(n, np.nan))
    d = bd.Decisions(band=band, band_initial=band.copy(), reason=np.full(n, "x", dtype=object),
                     fused=e["fused"].to_numpy(dtype=np.float64), no_visual=np.zeros(n, dtype=bool),
                     weight=np.where(e["band"].to_numpy() <= 1, e["weight"].to_numpy(dtype=np.float64), 0.0),
                     join_method=np.full(n, None, dtype=object), veto=e["veto"].to_numpy(dtype=bool),
                     same_supplier=e["same_supplier"].to_numpy(dtype=bool))
    return cluster_products(cat, pt, d, None, CLUSTER_V1)


def same_partition(a: np.ndarray, b: np.ndarray) -> tuple[bool, int]:
    """(a and b are the same partition up to relabelling, number of nodes whose (a, b) pair of labels is not 1:1)."""
    key = pd.DataFrame({"a": a, "b": b})
    ab = key.groupby("a")["b"].nunique()
    ba = key.groupby("b")["a"].nunique()
    bad_a = set(ab[ab > 1].index)
    bad_b = set(ba[ba > 1].index)
    nbad = int((key["a"].isin(bad_a) | key["b"].isin(bad_b)).sum())
    return nbad == 0, nbad


def k_per_label(labels: np.ndarray, ident: np.ndarray, sellable: np.ndarray) -> np.ndarray:
    ok = sellable & (ident >= 0)
    k = np.zeros(int(labels.max()) + 1, dtype=np.int64)
    u = np.unique(labels[ok].astype(np.int64) * np.int64(10**10) + ident[ok])
    np.add.at(k, (u // np.int64(10**10)).astype(np.int64), 1)
    return k


def report(build: str, src: Path, out_md: Path) -> None:
    import django

    django.setup()  # only the ORM-free modules are used; setup for the imports of the services
    from saturation_engine.services import label_calibration as lcal

    t0 = time.perf_counter()
    info = json.loads((src / "snapshot.json").read_text(encoding="utf-8"))
    uni = pd.read_pickle(src / "universe.pkl")
    pairs = pd.read_pickle(src / "pairs.pkl")
    edges = pd.read_pickle(src / "edges.pkl")
    win = pd.read_pickle(src / "winners.pkl")
    with open(src / "judge.pkl", "rb") as fh:
        judge = pickle.load(fh)
    cat = _catalog(uni)
    L: list[str] = []

    def w(s=""):
        L.append(s)

    def table(h, rows):
        L.extend(lcal.md_table(h, rows))
        L.append("")

    def prop_(k, n, ci=True):
        return lcal.fmt_prop(k, n, ci=ci)

    w(f"# Impacto de `bands-v4` en `{build}` (sin reconstruir el build)")
    w()
    w(f"- Generado: {datetime.now():%Y-%m-%d %H:%M} por `py scripts/analysis/bands_v4_impacto.py report --build {build}` "
      f"sobre la foto de solo lectura de {info['taken_at']} (`snapshot`, `raw_data/bands-v4/{build}/`, fuera de git).")
    w(f"- Universo: {len(uni):,} productos, {uni['cluster_id'].nunique():,} clústeres PRODUCT; fotos principales "
      f"marcador hoy: {int(uni['placeholder'].sum()):,}. `winners_v2`: {info['winners']}.")
    w(f"- Juez: solo la caché vigente (`pair_judgments` de confianza, `qwen3:8b` · `pj-v2`, con `input_hash` al día): "
      f"{info['judge_cache']}. El juez en vivo de un build nuevo (60 min ≈ 346 pares) no se simula.")
    w()

    # ---- 1. pair bands
    ch = classify_changed(pairs, cat, judge)
    w("## 1. Pares que cambian de banda")
    w()
    ctrl = pd.crosstab(ch["reason"], ch["rule_reason_v3"])
    agree = sum(int(ctrl.loc[r, r]) for r in ctrl.index if r in ctrl.columns)
    w(f"Control: las reglas de `bands-v3` recalculadas hoy dan el motivo guardado en {agree:,} de {len(ch):,} pares "
      f"({agree / max(len(ch), 1):.2%}); las diferencias vienen de fotos marcador, precios o títulos que cambiaron "
      "después del build:")
    w()
    table(["motivo guardado"] + [f"`{c}`" for c in ctrl.columns],
          [[f"`{r}`"] + [int(x) for x in ctrl.loc[r].tolist()] for r in ctrl.index])
    w("Con `bands-v4` (reglas; después caché del juez y `ps2 · psb-v2` con el `p_same` guardado sobre lo que queda GRAY):")
    w()
    rows = []
    for (r0, rv4, fb, fr), g in ch.groupby(["reason", "rule_reason_v4", "final_band_v4", "final_reason_v4"]):
        rows.append([f"`{r0}`", f"`{rv4}`", fb, f"`{fr}`", len(g), f"{len(g) / len(ch[ch['reason'] == r0]):.1%}"])
    rows.sort(key=lambda r: (r[0], -r[4]))
    table(["motivo en cv2.7", "motivo reglas v4", "banda final v4", "motivo final v4", "pares", "% del motivo"], rows)
    w(f"Scorer sobre los GRAY de `bands-v4`: {ch.attrs.get('scorer')}; veredictos de la caché aplicados: "
      f"{ch.attrs.get('judge_applied')}.")
    w()

    # ---- 2. partition
    t1 = time.perf_counter()
    part3 = replay_partition(cat, edges)
    same, nbad = same_partition(part3.labels, uni["cluster_id"].to_numpy())
    w("## 2. Partición")
    w()
    w(f"Control: el average-linkage repetido con las {len(edges):,} aristas y vetos guardados de `{build}` "
      f"({'reproduce' if same else 'NO reproduce'} la partición publicada; nodos en clústeres que no casan 1:1: "
      f"{nbad:,}; {time.perf_counter() - t1:.0f} s).")
    w()
    ek = edges.set_index(["pid_a", "pid_b"]).index
    v4_final = ch.set_index(["pid_a", "pid_b"])
    vt_lost = v4_final[(v4_final["reason"] == "VISUAL_TITLE") & (v4_final["final_band_v4"] != "ACCEPT")].index
    drop = ek.isin(vt_lost)
    # a VT pair that bands-v4 still accepts (VISUAL_JACCARD, the scorer or a cached SAME) keeps its edge with the
    # weight bands-v4 gives it (the same floor 0.88 of AUTO_ACCEPT / SCORER / JUDGE 0.90)
    kept = v4_final[(v4_final["reason"] == "VISUAL_TITLE") & (v4_final["final_band_v4"] == "ACCEPT")]
    e4 = edges.copy()
    if len(kept):
        wmap = kept["weight_v4"]
        pos = ek.get_indexer(wmap.index)
        ok = pos >= 0
        e4.loc[e4.index[pos[ok]], "weight"] = wmap.to_numpy()[ok]
    t2 = time.perf_counter()
    part4 = replay_partition(cat, e4, drop=drop)
    w(f"`bands-v4`: se quitan {int(drop.sum()):,} aristas `VISUAL_TITLE` (quedan {len(kept):,} de esos pares como ACCEPT "
      f"por otra vía); partición repetida en {time.perf_counter() - t2:.0f} s.")
    w()
    lab3, lab4 = part3.labels, part4.labels
    ident = cat.identities
    sell = cat.sellable
    k3, k4 = k_per_label(lab3, ident, sell), k_per_label(lab4, ident, sell)
    n3 = np.bincount(lab3)
    n4 = np.bincount(lab4)
    # old cluster -> number of new clusters its members end in
    df = pd.DataFrame({"pid": cat.pids, "old": uni["cluster_id"].to_numpy(), "l3": lab3, "l4": lab4})
    split = df.groupby("l3")["l4"].nunique()
    merged_ = df.groupby("l4")["l3"].nunique()
    w(f"- Clústeres PRODUCT: `bands-v3` {len(n3):,} → `bands-v4` {len(n4):,} (+{len(n4) - len(n3):,}); multi-miembro "
      f"{int((n3 > 1).sum()):,} → {int((n4 > 1).sum()):,}; con ≥ 2 identidades {int((k3 >= 2).sum()):,} → "
      f"{int((k4 >= 2).sum()):,}.")
    w(f"- Clústeres de `bands-v3` que `bands-v4` parte: {int((split > 1).sum()):,} (en {int(split[split > 1].sum()):,} "
      f"piezas); clústeres de `bands-v4` que juntan piezas de dos de `bands-v3` (average-linkage con otro orden): "
      f"{int((merged_ > 1).sum()):,}.")
    w(f"- Productos que cambian de compañía (su clúster v4 no es su clúster v3): "
      f"{int((df.groupby('l3')['l4'].transform('nunique') > 1).sum()):,}.")
    w()
    kd = pd.DataFrame({"k": list(range(0, 6)) + ["≥ 6"]})
    rows = []
    for kk in list(range(0, 6)) + [6]:
        m3 = (k3 == kk) if kk < 6 else (k3 >= 6)
        m4 = (k4 == kk) if kk < 6 else (k4 >= 6)
        rows.append([kk if kk < 6 else "≥ 6", int(m3.sum()), int(m4.sum()), int(m4.sum()) - int(m3.sum())])
    table(["identidades k (vendibles hoy)", "clústeres `bands-v3`", "clústeres `bands-v4`", "diferencia"], rows)
    del kd
    # the judge: new GRAY pairs of class "a" (between two clusters, one of them with <= 2 identities; the queue of the
    # arbiter is built on the ACCEPT-only first pass, here approximated with the final v4 partition)
    ng = ch[ch["final_band_v4"] == "GRAY"]
    node = pd.Series(np.arange(len(cat.pids)), index=cat.pids)
    ia, ib = node.reindex(ng["pid_a"]).to_numpy(), node.reindex(ng["pid_b"]).to_numpy()
    okn = ~(np.isnan(ia) | np.isnan(ib))
    ia, ib = ia[okn].astype(np.int64), ib[okn].astype(np.int64)
    la4, lb4 = lab4[ia], lab4[ib]
    cls_a = (la4 != lb4) & ((k4[la4] <= 2) | (k4[lb4] <= 2))
    fz = ng["fused"].to_numpy()[okn]
    w(f"- Juez: de los {len(ng):,} pares que `bands-v4` deja GRAY, {int(cls_a.sum()):,} serían de clase «a» (entre dos "
      f"clústeres, uno con ≤ 2 identidades; aproximado con la partición final) con fusionado mediano "
      f"{np.nanmedian(fz[cls_a]) if cls_a.any() else float('nan'):.3f}. La cola «a» de `cv2.7` ya tenía 2,204,077 pares "
      "y el juez en vivo resolvió 346 en 60 min: la cola nueva no cabe en el presupuesto y la deciden el scorer y el "
      "modelo de ganadores (q = `p_same`).")
    w()

    # ---- 2b. co-clustering of the labelled pairs that the build did not use (b05-b08: 1,338 labels created after the
    #      start of the cv2.7 build, 2026-09-26 08:50 UTC; the build read 1,262)
    frame = ROOT / "docs" / "evidencia" / "bands-v4" / "etiquetas-senales.csv"
    if frame.exists():
        lf = pd.read_csv(frame, usecols=["pid_a", "pid_b", "label", "origin", "batch", "same_supplier"],
                         low_memory=False)
        lf.loc[lf["origin"] == "rule:visual_high", "batch"] = "b07"
        lf = lf[lf["batch"].isin(["b05", "b06", "b07", "b08"])]
        pos = pd.Series(np.arange(len(cat.pids)), index=cat.pids)
        ia, ib = pos.reindex(lf["pid_a"]).to_numpy(), pos.reindex(lf["pid_b"]).to_numpy()
        inu = ~(np.isnan(ia) | np.isnan(ib))
        lf = lf[inu].copy()
        ia, ib = ia[inu].astype(np.int64), ib[inu].astype(np.int64)
        lf["co3"], lf["co4"] = lab3[ia] == lab3[ib], lab4[ia] == lab4[ib]
        lf["y"] = lf["label"].map({"SAME": 1, "VARIANT": 1, "DIFFERENT": 0}).fillna(-1).astype(int)
        w("### 2.1 Co-agrupación de los pares etiquetados que `cv2.7` no usó (b05–b08, importados después del build)")
        w()
        w("Sin circularidad: esas 1,338 etiquetas se crearon después de que `cv2.7` leyera las suyas (1,262, a las 08:50 "
          "UTC del 26). «Juntos» = los dos "
          "listados quedan en el mismo clúster PRODUCT. Precisión = positivos / decididos entre los pares juntos; "
          "recobrado = positivos juntos / positivos.")
        w()
        rows = []
        for name, g in [("todos (b05–b08)", lf), *[(f"`{o}`", lf[lf["origin"] == o]) for o in
                                                    ("rule:visual_title", "rule:price_gap", "rule:visual_high",
                                                     "rule:low_signal")],
                        ("b05 + b08 (verif top-100 / top-300)", lf[lf["batch"].isin(["b05", "b08"])])]:
            dd = g[g["y"] >= 0]
            if not len(dd):
                continue
            cells = [name, len(dd), int((dd["y"] == 1).sum())]
            for col in ("co3", "co4"):
                j = dd[dd[col]]
                cells += [prop_(int((j["y"] == 1).sum()), len(j)), prop_(int((j["y"] == 1).sum()),
                                                                       int((dd["y"] == 1).sum()), ci=False)]
            rows.append(cells)
        table(["pares", "decididos", "positivos", "`bands-v3`: precisión juntos", "`bands-v3`: recobrado",
               "`bands-v4`: precisión juntos", "`bands-v4`: recobrado"], rows)

    # ---- 3. candidates / deliverables of cv2.7 touched
    w("## 3. Candidatos y entregables de `cv2.7` que toca el cambio")
    w()
    win = win.copy()
    win["is_candidate"] = win["is_candidate"].fillna(False).astype(bool)
    win["is_deliverable"] = win["is_deliverable"].fillna(False).astype(bool)
    old_of = dict(zip(df["pid"], df["old"]))
    split_old = set(df.loc[df.groupby("l3")["l4"].transform("nunique") > 1, "old"])
    # new GRAY pairs (not an edge any more, or a PRICE_GAP that is no longer REJECT) between two clusters
    newgray = ch[(ch["final_band_v4"] == "GRAY")]
    touch = Counter()
    for kind, g in newgray.groupby("reason"):
        cl = set(g["pid_a"].map(old_of).dropna().astype(int)) | set(g["pid_b"].map(old_of).dropna().astype(int))
        touch[kind] = cl
    cand = win[win["is_candidate"]]
    deliv = win[win["is_deliverable"]]
    rows = []
    for name, cl in (("partidos por `bands-v4`", split_old),
                     ("con un par nuevo GRAY de `VISUAL_TITLE`", touch.get("VISUAL_TITLE", set())),
                     ("con un par nuevo GRAY de `PRICE_GAP` misma foto", touch.get("PRICE_GAP", set()))):
        cl = set(cl)
        rows.append([name, len(cl), int(cand["cluster_id"].isin(cl).sum()), int(deliv["cluster_id"].isin(cl).sum()),
                     int(win[win["cluster_id"].isin(cl)]["k"].fillna(0).ge(3).sum())])
    table(["clústeres de cv2.7", "clústeres", "candidatos", "entregables", "con k ≥ 3 (no candidatos)"], rows)
    # pieces of split clusters: how many pieces have k <= 2 (could become candidates) and the pending gray between them
    pieces = df[df["old"].isin(split_old)]
    pk = pieces.groupby("l4").agg(old=("old", "first"), n=("pid", "size"))
    pk["k4"] = k4[pk.index.to_numpy()]
    pk["old_k"] = pk["old"].map(dict(zip(win["cluster_id"], win["k"])))
    pk["old_cand"] = pk["old"].isin(set(cand["cluster_id"]))
    rows = []
    for (oc, lo), g in pk.groupby([pk["old_cand"], pk["old_k"].fillna(0).clip(upper=4)]):
        rows.append(["sí" if oc else "no", f"{int(lo)}" if lo < 4 else "≥ 4", g["old"].nunique(), len(g),
                     int((g["k4"] <= 2).sum()), int((g["k4"] == 1).sum())])
    table(["clúster v3 candidato", "k del clúster v3", "clústeres v3", "piezas v4", "piezas con k ≤ 2", "piezas con k = 1"],
          rows)
    w(f"Tiempo total del informe: {time.perf_counter() - t0:.0f} s.")
    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_md.write_text("\n".join(L) + "\n", encoding="utf-8")
    ch.to_pickle(src / "changed_pairs_v4.pkl")
    pd.DataFrame({"pid": cat.pids, "old": uni["cluster_id"].to_numpy(), "l3": lab3, "l4": lab4}).to_pickle(
        src / "partitions.pkl")
    print("\n".join(L))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("stage", choices=["snapshot", "report"])
    ap.add_argument("--build", default="cv2.7")
    ap.add_argument("--identity", default="sg-v1")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    src = RAW / args.build
    if args.stage == "snapshot":
        snapshot(args.build, args.identity, src)
    else:
        report(args.build, src, Path(args.out) if args.out else
               ROOT / "docs" / "evidencia" / "bands-v4" / f"impacto-{args.build}.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
