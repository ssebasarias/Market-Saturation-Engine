"""Calibración de reglas, scorer y bandas con las etiquetas de confianza (agente-calibracion, D-210…D-216).

Una fila por par etiquetado (por defecto la fuente ``CLAUDE``: la etiqueta más reciente del par) con sus
señales de ``candidate_pairs``, la decisión de un build (``pair_decisions``), ``p_same`` de ``pair_scores``
y los datos de producto. Encima, piezas puras (probadas con datos sintéticos en
``tests/test_label_calibration.py``):

* ``rule_bands``: banda y motivo que dan unas bandas (``bands-v1`` / ``bands-v2``) **sin** etiquetas, a
  partir de las señales, igual que ``classify_pairs`` en el build;
* ``final_bands``: las reglas y, sobre lo que sigue GRAY entre proveedores, el scorer (paso 5b del build);
* ``outcome_table``: aciertos y errores de ACCEPT / REJECT por grupo, con intervalo de Wilson;
* ``stratified_estimate``: estimación poblacional con las colas que son muestras de probabilidad
  (``candidate_pairs:random`` = todos los pares candidatos entre proveedores; ``candidate_pairs:gray`` = los
  de ``visual_cos`` en [0.80, 0.95), en orden md5 del par). Las colas ``winners`` / ``intra`` buscan pares
  difíciles alrededor de los candidatos: sirven para ver errores, no para estimar tasas (D-115, D-123).

Solo lee la BD.
"""

from __future__ import annotations

import json
import math
from collections import defaultdict
from pathlib import Path
from typing import Iterable, Mapping

import numpy as np
import pandas as pd

from saturation_engine.services import labels_common as lc
from saturation_engine.services.clustering_v2 import bands as bd

POSITIVE = lc.POSITIVE_LABELS
NEGATIVE = lc.NEGATIVE_LABELS
LABEL_ORDER = ("SAME", "VARIANT", "DIFFERENT", "UNSURE")

#: colas que son muestras de probabilidad (y su marco muestral)
ORIGIN_RANDOM = "candidate_pairs:random"
ORIGIN_GRAY = "candidate_pairs:gray"
GRAY_BAND = (0.80, 0.95)  # views/v2/review.DEFAULT_BAND


# =============================================================================
# Piezas puras
# =============================================================================
def binary(label: str | None) -> int:
    """1 = SAME/VARIANT, 0 = DIFFERENT, -1 = UNSURE / otra cosa."""
    lab = str(label or "").upper()
    return 1 if lab in POSITIVE else 0 if lab in NEGATIVE else -1


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """Intervalo de Wilson al 95 % de una proporción k/n ((nan, nan) si n = 0)."""
    if n <= 0:
        return float("nan"), float("nan")
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return max(0.0, c - h), min(1.0, c + h)


def fmt_prop(k: int, n: int, ci: bool = True) -> str:
    if n <= 0:
        return "—"
    s = f"{k}/{n} = {100.0 * k / n:.1f} %"
    if ci:
        lo, hi = wilson(k, n)
        s += f" [{100 * lo:.0f}–{100 * hi:.0f}]"
    return s


def pair_table(df: pd.DataFrame) -> bd.PairTable:
    """``PairTable`` de las filas de ``df`` (columnas de ``candidate_pairs`` + ``price_lo`` y, si están, el
    contexto de catálogo ``title_core_freq`` / ``both_have_image`` / ``model_conflict``)."""
    def f(col):
        return pd.to_numeric(df[col], errors="coerce").to_numpy(dtype=np.float64) if col in df else np.full(len(df), np.nan)

    def i(col):
        return pd.to_numeric(df[col], errors="coerce").fillna(-1).to_numpy(dtype=np.int64)

    def b(col):
        return df[col].fillna(False).to_numpy(dtype=bool) if col in df else np.zeros(len(df), dtype=bool)

    kw = {}
    if "title_core_freq" in df:
        kw["title_core_freq"] = i("title_core_freq")
    if "both_have_image" in df:
        kw["both_have_image"] = pd.to_numeric(df["both_have_image"], errors="coerce").fillna(-1).to_numpy(dtype=np.int8)
    if "model_conflict" in df:
        kw["model_conflict"] = b("model_conflict")
    if "pack_signal" in df:  # bands-v3 (D-330)
        kw["pack_signal"] = b("pack_signal")
    if "placeholder_photo" in df:  # bands-v3 (D-331): 1 / 0 / -1 unknown
        kw["placeholder_photo"] = pd.to_numeric(df["placeholder_photo"], errors="coerce").fillna(-1).to_numpy(
            dtype=np.int8)
    for col in ("combo_signal", "replica_signal"):  # bands-v4 (D-380)
        if col in df:
            kw[col] = b(col)
    return bd.PairTable(
        pid_a=df["pid_a"].to_numpy(dtype=np.int64), pid_b=df["pid_b"].to_numpy(dtype=np.int64),
        supplier_a=i("supplier_a"), supplier_b=i("supplier_b"), same_supplier=b("same_supplier"),
        visual_cos=f("visual_cos"), title_cos_minilm=f("title_cos_minilm"), title_cos_bge=f("title_cos_bge"),
        title_core_equal=b("title_core_equal"), token_jaccard=f("token_jaccard"), price_ratio=f("price_ratio"),
        phash_min_hamming=f("phash_min_hamming"), price_lo=f("price_lo"), **kw,
    )


def rule_bands(df: pd.DataFrame, cfg: Mapping) -> tuple[np.ndarray, np.ndarray]:
    """(banda, motivo) de las reglas ``cfg`` sobre las señales, **sin** etiquetas (``band_initial``)."""
    b, r, _ = rule_decisions(df, cfg)
    return b, r


def rule_decisions(df: pd.DataFrame, cfg: Mapping) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """``rule_bands`` más la máscara de pares que el scorer no puede aceptar (bands-v3: foto marcador, D-331;
    ``Decisions.scorer_no_accept``), para ``final_bands(..., no_accept=...)``."""
    if not len(df):
        return np.array([], dtype=object), np.array([], dtype=object), np.zeros(0, dtype=bool)
    d = bd.classify_pairs(pair_table(df), cfg)
    return d.band, d.reason, d.scorer_no_accept


def final_bands(rule_band: np.ndarray, rule_reason: np.ndarray, same_supplier: np.ndarray, p_same: np.ndarray,
                accept: float, reject: float, no_accept: np.ndarray | None = None,
                ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Banda final (reglas → scorer sobre lo que sigue GRAY entre proveedores, paso 5b del build):
    ``(banda, motivo, fuente)`` con fuente RULES / SCORER / None (sigue GRAY). Sin juez ni etiquetas.
    ``no_accept``: pares que el scorer no puede aceptar (``rule_decisions``; bands-v3), igual que ``apply_scorer``."""
    band = np.asarray(rule_band, dtype=object).copy()
    reason = np.asarray(rule_reason, dtype=object).copy()
    src = np.where(band != bd.GRAY, bd.SRC_RULES, None).astype(object)
    sb = bd.scorer_band(p_same, accept, reject)
    gray = (band == bd.GRAY) & ~np.asarray(same_supplier, dtype=bool)
    blocked = np.zeros(len(band), dtype=bool) if no_accept is None else np.asarray(no_accept, dtype=bool)
    acc, rej = gray & (sb == bd.ACCEPT) & ~blocked, gray & (sb == bd.REJECT)
    band[acc], reason[acc], src[acc] = bd.ACCEPT, bd.R_SCORER_ACCEPT, bd.SRC_SCORER
    band[rej], reason[rej], src[rej] = bd.REJECT, bd.R_SCORER_REJECT, bd.SRC_SCORER
    return band, reason, src


def outcome_row(labels: Iterable[str], bands: Iterable[str]) -> dict:
    """Conteos etiqueta × banda y métricas de una lista de pares.

    * ``prec_accept`` = positivos / (positivos + DIFFERENT) entre los ACCEPT (UNSURE fuera);
    * ``npv_reject`` = DIFFERENT / (DIFFERENT + positivos) entre los REJECT;
    * ``recall`` = positivos en ACCEPT / positivos; ``fnr_reject`` = positivos en REJECT / positivos;
    * ``gray_share`` = pares GRAY / pares.
    """
    c: dict[str, int] = defaultdict(int)
    n = 0
    for lab, band in zip(labels, bands):
        n += 1
        y = binary(lab)
        key = {1: "pos", 0: "neg", -1: "uns"}[y]
        b = str(band) if band is not None else "NONE"
        if b == bd.SAME_SUPPLIER:
            b = "SS"
        c[f"{b}_{key}"] += 1
        c[key] += 1
        c[b] += 1
    ap, an = c["ACCEPT_pos"], c["ACCEPT_neg"]
    rp, rn = c["REJECT_pos"], c["REJECT_neg"]
    return {
        "n": n, "pos": c["pos"], "neg": c["neg"], "uns": c["uns"],
        "accept": c["ACCEPT"], "accept_pos": ap, "accept_neg": an, "accept_uns": c["ACCEPT_uns"],
        "reject": c["REJECT"], "reject_neg": rn, "reject_pos": rp, "reject_uns": c["REJECT_uns"],
        "gray": c["GRAY"], "gray_pos": c["GRAY_pos"], "gray_neg": c["GRAY_neg"], "gray_uns": c["GRAY_uns"],
        "prec_accept": ap / (ap + an) if (ap + an) else float("nan"),
        "npv_reject": rn / (rn + rp) if (rn + rp) else float("nan"),
        "recall": ap / c["pos"] if c["pos"] else float("nan"),
        "fnr_reject": rp / c["pos"] if c["pos"] else float("nan"),
        "gray_share": c["GRAY"] / n if n else float("nan"),
    }


def outcome_table(df: pd.DataFrame, band_col: str, group_col: str | None = None) -> pd.DataFrame:
    """``outcome_row`` por valor de ``group_col`` (o una sola fila «todos»)."""
    rows = []
    groups = [("todos", df)] if group_col is None else [(k, g) for k, g in df.groupby(group_col, dropna=False)]
    for key, g in groups:
        rows.append({"group": key, **outcome_row(g["label"], g[band_col])})
    return pd.DataFrame(rows)


def in_gray_frame(visual_cos) -> np.ndarray:
    """El par cae en el marco de la cola ``gray`` (visual en [0.80, 0.95))."""
    v = pd.to_numeric(pd.Series(visual_cos), errors="coerce").to_numpy(dtype=np.float64)
    with np.errstate(invalid="ignore"):
        return np.isfinite(v) & (v >= GRAY_BAND[0]) & (v < GRAY_BAND[1])


def stratified_weights(df: pd.DataFrame, n_gray_frame: int, n_rest: int) -> np.ndarray:
    """Peso de cada par de las colas ``random`` y ``gray`` para estimar conteos del universo de pares
    candidatos entre proveedores (0 para las demás colas).

    Dos estratos: G = visual en [0.80, 0.95) (``n_gray_frame`` pares) y R = el resto (``n_rest``). En G la
    muestra son los pares de ``gray`` más los de ``random`` que caen en G; en R, los de ``random`` fuera de G.
    Peso = tamaño del estrato / tamaño de su muestra. Pure.
    """
    origin = df["origin"].to_numpy(dtype=object)
    g = in_gray_frame(df["visual_cos"])
    in_g = ((origin == ORIGIN_GRAY) & g) | ((origin == ORIGIN_RANDOM) & g)
    in_r = (origin == ORIGIN_RANDOM) & ~g
    w = np.zeros(len(df), dtype=np.float64)
    if in_g.sum():
        w[in_g] = n_gray_frame / in_g.sum()
    if in_r.sum():
        w[in_r] = n_rest / in_r.sum()
    return w


def stratified_estimate(labels: Iterable[str], bands: Iterable[str], weights: np.ndarray) -> dict:
    """Conteos ponderados etiqueta × banda (UNSURE fuera) y precisión de ACCEPT estimada en la población."""
    acc = defaultdict(float)
    for lab, band, w in zip(labels, bands, weights):
        if w <= 0:
            continue
        y = binary(lab)
        if y < 0:
            continue
        acc[(str(band), y)] += float(w)
    ap, an = acc[(bd.ACCEPT, 1)], acc[(bd.ACCEPT, 0)]
    rp = acc[(bd.REJECT, 1)]
    pos = sum(v for (b, y), v in acc.items() if y == 1)
    return {"accept_pos": ap, "accept_neg": an, "reject_pos": rp, "pos": pos,
            "gray_pos": acc[(bd.GRAY, 1)], "gray_neg": acc[(bd.GRAY, 0)],
            "prec_accept": ap / (ap + an) if (ap + an) else float("nan"),
            "recall": ap / pos if pos else float("nan")}


def batch_of_pairs(batches_dir: Path) -> dict[tuple[int, int], str]:
    """Lote de cada par según los ``pairs.json`` de ``batches/<lote>/`` (el primero gana)."""
    out: dict[tuple[int, int], str] = {}
    for pj in sorted(Path(batches_dir).glob("*/pairs.json")):
        try:
            recs = json.loads(pj.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for r in recs:
            a, b = int(r["pid_a"]), int(r["pid_b"])
            out.setdefault((min(a, b), max(a, b)), pj.parent.name)
    return out


# =============================================================================
# Cargadores (solo lectura)
# =============================================================================
def _q(sql: str, params=None) -> list[tuple]:
    from django.db import connection

    with connection.cursor() as cur:
        cur.execute(sql, params or [])
        return cur.fetchall()


def load_label_frame(source: str = lc.SOURCE_CLAUDE, batches_dir: Path | None = None) -> pd.DataFrame:
    """Una fila por par con etiqueta de ``source`` (la más reciente): ``pid_a < pid_b``, ``label``, ``y``,
    ``origin``, ``conf`` (de ``[conf=…]`` en ``notes``), ``notes``, ``labeled_by`` y ``batch``."""
    from saturation_engine.services.claude_labels import confidence_of

    lc.check_sources([source])
    rows = _q(
        """SELECT LEAST(pid_a, pid_b), GREATEST(pid_a, pid_b), upper(label), origin, notes, labeled_by
           FROM pair_labels WHERE source = %s AND pid_a <> pid_b
           ORDER BY COALESCE(updated_at, created_at), id""",
        [source],
    )
    latest: dict[tuple[int, int], tuple] = {}
    for a, b, lab, origin, notes, by in rows:
        latest[(int(a), int(b))] = (lab, origin, notes, by)
    batches = batch_of_pairs(batches_dir) if batches_dir else {}
    recs = []
    for (a, b), (lab, origin, notes, by) in sorted(latest.items()):
        recs.append({"pid_a": a, "pid_b": b, "label": lab, "y": binary(lab), "origin": origin or "(sin origen)",
                     "conf": confidence_of(notes), "notes": notes, "labeled_by": by,
                     "batch": batches.get((a, b), "(sin lote)")})
    return pd.DataFrame(recs, columns=["pid_a", "pid_b", "label", "y", "origin", "conf", "notes", "labeled_by",
                                       "batch"])


def _pair_arrays(df: pd.DataFrame) -> list:
    return [df["pid_a"].astype("int64").tolist(), df["pid_b"].astype("int64").tolist()]


def _merge(df: pd.DataFrame, rows: list[tuple], cols: list[str]) -> pd.DataFrame:
    extra = pd.DataFrame(rows, columns=["pid_a", "pid_b", *cols])
    if len(extra):
        extra["pid_a"] = extra["pid_a"].astype("int64")
        extra["pid_b"] = extra["pid_b"].astype("int64")
    out = df.merge(extra, on=["pid_a", "pid_b"], how="left")
    return out


def attach_signals(df: pd.DataFrame) -> pd.DataFrame:
    """Señales de ``candidate_pairs`` (``in_candidates`` = el par existe en la tabla)."""
    cols = ["supplier_a", "supplier_b", "same_supplier", "visual_cos", "title_cos_minilm", "title_cos_bge",
            "title_core_equal", "token_jaccard", "price_ratio", "phash_min_hamming", "cp_build"]
    rows = _q(
        """SELECT c.pid_a, c.pid_b, c.supplier_a, c.supplier_b, c.same_supplier, c.visual_cos, c.title_cos_minilm,
                  c.title_cos_bge, c.title_core_equal, c.token_jaccard, c.price_ratio, c.phash_min_hamming,
                  c.build_version
           FROM unnest(%s::bigint[], %s::bigint[]) AS s(a, b)
           JOIN candidate_pairs c ON c.pid_a = s.a AND c.pid_b = s.b""",
        _pair_arrays(df),
    )
    out = _merge(df, rows, cols)
    out["in_candidates"] = out["cp_build"].notna()
    for c in ("visual_cos", "title_cos_minilm", "title_cos_bge", "token_jaccard", "price_ratio", "phash_min_hamming"):
        out[c] = pd.to_numeric(out[c], errors="coerce")
    return out


def attach_decisions(df: pd.DataFrame, build: str, prefix: str = "d_") -> pd.DataFrame:
    """``pair_decisions`` de ``build``: banda final, inicial, motivo, fuente, ``p_same`` guardado, etc."""
    cols = ["band", "band_initial", "reason", "band_source", "p_same", "scorer_version", "fused", "no_visual",
            "join_method", "judge_relation"]
    rows = _q(
        f"""SELECT d.pid_a, d.pid_b, {', '.join('d.' + c for c in cols)}
            FROM unnest(%s::bigint[], %s::bigint[]) AS s(a, b)
            JOIN pair_decisions d ON d.pid_a = s.a AND d.pid_b = s.b AND d.build_version = %s""",
        [*_pair_arrays(df), build],
    )
    return _merge(df, rows, [prefix + c for c in cols])


def attach_scores(df: pd.DataFrame, version: str, col: str | None = None) -> pd.DataFrame:
    """``pair_scores.p_same`` de ``version`` en la columna ``col`` (``p_<version>`` por defecto)."""
    col = col or f"p_{version}"
    rows = _q(
        """SELECT p.pid_a, p.pid_b, p.p_same FROM unnest(%s::bigint[], %s::bigint[]) AS s(a, b)
           JOIN pair_scores p ON p.pid_a = s.a AND p.pid_b = s.b AND p.model_version = %s""",
        [*_pair_arrays(df), version],
    )
    out = _merge(df, rows, [col])
    out[col] = pd.to_numeric(out[col], errors="coerce")
    return out


def attach_products(df: pd.DataFrame) -> pd.DataFrame:
    """Título, ``title_core``, precio, proveedor (y su ``store_name``) y foto de los dos lados; ``price_lo``."""
    pids = sorted(set(df["pid_a"].astype(int)) | set(df["pid_b"].astype(int)))
    rows = _q(
        """SELECT p.product_id, p.title, COALESCE(p.title_core, ''), p.sale_price::float8, p.supplier_id,
                  COALESCE(s.store_name, s.name, ''), (p.url_image_s3 IS NOT NULL AND p.url_image_s3 <> ''),
                  p.is_active AND p.listing_kind = 'PRODUCT'
           FROM products p LEFT JOIN suppliers s ON s.supplier_id = p.supplier_id
           WHERE p.product_id = ANY(%s)""",
        [pids],
    )
    info = {int(r[0]): r[1:] for r in rows}
    out = df.copy()
    for side in ("a", "b"):
        vals = [info.get(int(p), (None,) * 7) for p in out[f"pid_{side}"]]
        out[f"title_{side}"] = [v[0] for v in vals]
        out[f"title_core_{side}"] = [v[1] for v in vals]
        out[f"price_{side}"] = [np.nan if v[2] is None or v[2] <= 0 else float(v[2]) for v in vals]
        out[f"supplier_id_{side}"] = [v[3] for v in vals]
        out[f"store_{side}"] = [v[4] for v in vals]
        out[f"has_image_{side}"] = [bool(v[5]) for v in vals]
        out[f"sellable_{side}"] = [bool(v[6]) for v in vals]
    out["price_lo"] = np.fmin(out["price_a"].to_numpy(dtype=np.float64), out["price_b"].to_numpy(dtype=np.float64))
    return out


def attach_context(df: pd.DataFrame, catalog) -> pd.DataFrame:
    """Contexto de catálogo de bands-v2 y bands-v3 (``bands.attach_catalog_context``) como columnas
    (``placeholder_photo`` solo si el catálogo trae ``placeholder_image``, ``data.attach_placeholder_images``)."""
    pt = pair_table(df)
    bd.attach_catalog_context(pt, catalog)
    out = df.copy()
    out["title_core_freq"] = pt.title_core_freq
    out["both_have_image"] = pt.both_have_image
    out["model_conflict"] = pt.model_conflict
    out["pack_signal"] = pt.pack_signal
    out["placeholder_photo"] = pt.placeholder_photo
    out["combo_signal"] = pt.combo_signal
    out["replica_signal"] = pt.replica_signal
    return out


def load_full_frame(build: str, scorer_versions: Iterable[str] = ("ps1",), source: str = lc.SOURCE_CLAUDE,
                    batches_dir: Path | None = None, catalog=None) -> pd.DataFrame:
    """Etiquetas + señales + decisión del build + scores + productos (+ contexto si hay ``catalog``)."""
    df = load_label_frame(source, batches_dir)
    df = attach_signals(df)
    df = attach_decisions(df, build)
    for v in scorer_versions:
        df = attach_scores(df, v)
    df = attach_products(df)
    if catalog is not None:
        df = attach_context(df, catalog)
    return df


# =============================================================================
# Markdown
# =============================================================================
def md_cell(x) -> str:
    if x is None:
        return "—"
    if isinstance(x, float):
        if math.isnan(x):
            return "—"
        return f"{x:.3f}"
    if isinstance(x, (int, np.integer)):
        return f"{int(x):,}"
    return str(x).replace("|", "/").replace("\n", " ")


def md_table(header: list[str], rows: list[list], align_first_left: bool = True) -> list[str]:
    """Líneas de una tabla markdown (la primera columna a la izquierda, el resto a la derecha)."""
    out = ["| " + " | ".join(header) + " |",
           "|" + "|".join("---" if (i == 0 and align_first_left) else "---:" for i in range(len(header))) + "|"]
    for r in rows:
        out.append("| " + " | ".join(md_cell(x) for x in r) + " |")
    return out


def auc(y, score) -> float:
    """ROC-AUC con empates promediados (nan si falta una clase). Pure."""
    y = np.asarray(y, dtype=np.int64)
    s = np.asarray(score, dtype=np.float64)
    ok = np.isfinite(s) & (y >= 0)
    y, s = y[ok], s[ok]
    n1, n0 = int((y == 1).sum()), int((y == 0).sum())
    if not n1 or not n0:
        return float("nan")
    ranks = pd.Series(s).rank(method="average").to_numpy()
    return float((ranks[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))
