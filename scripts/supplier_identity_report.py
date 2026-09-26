"""Efecto de contar identidades de proveedor (``supplier_groups``) en vez de cuentas sobre los ganadores de un build
(D-221). Solo lectura: puntúa el build dos veces en memoria (``--supplier-identity none`` y la versión) y compara;
no escribe ``winners_v2``.

    py scripts/supplier_identity_report.py --build cv2.3 --version sg-v1 \
        --out docs/evidencia/supplier-identity/winners-cv2.3-identidad.md
    py scripts/supplier_identity_report.py --build cv2.7 --sample 5000 --top 100 \
        --out docs/evidencia/manana/identidad-cv2.7.md

**Muestra** (H-373: el build entero no terminó en 20 min con 167,740 listados). ``--sample N`` puntúa una muestra
estratificada de ≈ N clústeres PRODUCT y ``--top N`` añade en censo los N primeros entregables persistidos
(``rank_v2``; ``rank`` si el build no tiene ranking). Estratos, con datos baratos (listados de hoy y ``winners_v2``
persistido): ``top``; ``cuentas>identidades`` con ≤ 2 identidades (en censo si cabe en la mitad de la muestra);
``candidato`` (``is_candidate`` persistido); ``k≤2 no candidato``. Los clústeres con ≥ 3 identidades no se puntúan: con
k > 2 en las dos cuentas no son elegibles en ninguna (sus transiciones de k salen exactas de los listados de hoy), y sus
miles de pares pendientes harían ~100 veces más lento el soporte del posterior de toda la muestra (H-381). Los
clústeres sin listados vendibles hoy no entran en ninguna medida. Asignación proporcional con un mínimo por estrato y
semilla fija. El prior, λ, ``cluster_of`` y las familias salen del build entero (``load_build(cluster_ids=...)``); los
pares, sus etiquetas y ``pair_scores`` solo de los miembros de la muestra. Los candidatos se eligen con la FDR
bayesiana **ponderada** (peso N_h / n_h), que estima el corte del build entero; el informe da las cifras de la
muestra y su estimación ponderada en el build. Con solo ``--top`` se puntúa la cabeza con el corte ``p_cutoff``
persistido del build y no hay estimaciones.

Las cuentas y las identidades se cuentan con los listados activos de hoy (como ``score_winners_v2``).

El ``q`` de los pares grises sale de ``pair_scores`` del scorer **con el que se puntuaron los ganadores del
build** (``build_registry``: ``summary.winners.pair_scores.model_version``, p. ej. ``ps2`` en ``cv2.5``; H-278).
``--pair-scores-version`` lo fuerza; un build sin registro usa el defecto de ``WINNERS_V1`` (``ps1``) y el
informe lo dice. π y el desplazamiento de ``q`` (``--pi``, ``--q-logit-shift``) salen por defecto de
``winners_v2.breakdown.params`` del build (en ``cv2.7``: 0.6897 y 1.73), para que la puntuación con identidades
sea la del build publicado; un build sin esos parámetros usa los de ``WINNERS_V1``.
"""

from __future__ import annotations

import argparse
import os
import random
import sys
import time
from collections import Counter
from collections.abc import Iterable, Mapping
from datetime import datetime
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from saturation_engine.console import utf8_stdio  # noqa: E402

utf8_stdio()
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

from django.conf import settings  # noqa: E402
from django.db import connection  # noqa: E402

from saturation_engine.services import build_scorer  # noqa: E402
from saturation_engine.services import supplier_identity as si  # noqa: E402
from saturation_engine.services.saturation_metrics import ELIGIBLE_LISTING_KINDS  # noqa: E402
from saturation_engine.services.winners_v2 import config as wconfig  # noqa: E402
from saturation_engine.services.pair_scorer import provenance  # noqa: E402
from saturation_engine.services.winners_v2.pair_scores import attach_pair_scores, load_pair_scores  # noqa: E402
from saturation_engine.services.winners_v2.scoring import load_build, score_build  # noqa: E402

SAMPLE_SEED = 20260926
MIN_PER_STRATUM = 100
TOP, MORE_ACCOUNTS, CANDIDATE = "top", "cuentas>identidades", "candidato"
STRATA = (TOP, MORE_ACCOUNTS, CANDIDATE, "k≤2 no candidato")
NOT_SCORED = "≥ 3 identidades (no se puntúa)"
NO_SELLABLE = "sin vendibles"
STATUSES = ("VERIFIED", "PENDING", "UNVERIFIED", "REJECTED")
#: support of the posterior sized for at most this many suppliers (``score_build`` ``smax_k_cap``, H-381): only clusters
#: with hundreds of pending suppliers need more and their P(S ≤ 2) is ~0 either way
SMAX_K_CAP = 60


def cell(x) -> str:
    if x is None:
        return "—"
    if isinstance(x, bool):
        return "sí" if x else "no"
    if isinstance(x, int):
        return f"{x:,}"
    if isinstance(x, float):
        return f"{x:.3f}"
    return str(x).replace("|", "/")


def table(header, rows, left=1) -> list[str]:
    out = ["| " + " | ".join(header) + " |",
           "|" + "|".join("---" if i < left else "---:" for i in range(len(header))) + "|"]
    return out + ["| " + " | ".join(cell(x) for x in r) + " |" for r in rows] + [""]


def est(x: float) -> str:
    return f"≈ {x:,.0f}"


def winners_config(build: str, pair_scores_version: str | None = None) -> tuple[dict, build_scorer.BuildScorer]:
    """Config de ``score_winners_v2`` con el scorer de pares del build (H-278) y de dónde salió."""
    scorer = build_scorer.resolve(build, prefer=build_scorer.PREFER_WINNERS, version=pair_scores_version,
                                  default_version=wconfig.WINNERS_V1["pair_scores_version"])
    return wconfig.merged(pair_scores_version=scorer.version), scorer


def build_params(build: str) -> dict:
    """π, desplazamiento de ``q`` y ``p_cutoff`` con que se puntuaron los ganadores persistidos (``breakdown``)."""
    with connection.cursor() as cur:
        cur.execute("""SELECT breakdown->'params'->>'pi', breakdown->'params'->>'q_gray_logit_shift',
                              breakdown->'fdr'->>'p_cutoff'
                       FROM winners_v2 WHERE build_version = %s AND breakdown ? 'params' LIMIT 1""", [build])
        row = cur.fetchone()
    f = lambda x: None if x in (None, "") else float(x)  # noqa: E731
    return {"pi": f(row[0]), "q_gray_logit_shift": f(row[1]), "p_cutoff": f(row[2])} if row else {}


def score(build: str, identity: str, say, cfg: dict | None = None, cluster_ids=None, row_cache: dict | None = None):
    """(puntuación, segundos, resumen de ``attach_pair_scores``); ``cluster_ids`` = solo esa muestra; ``row_cache``
    compartido entre las dos cargas (cuentas e identidades leen los mismos pares)."""
    cfg = cfg or wconfig.merged()
    t0 = time.perf_counter()
    data = load_build(build, cfg=cfg, supplier_identity=identity, progress=say, cluster_ids=cluster_ids,
                      row_cache=row_cache)
    if cluster_ids is not None and row_cache is not None and cfg.get("use_pair_scores"):
        # the p_same of the sample's pairs are read once: both loads have the same evidence pairs (H-381)
        if "pair_scores" not in row_cache:
            wanted = [(p.member_pid, p.other_pid) for cl in data.clusters for p in cl.pairs]
            row_cache["pair_scores"] = load_pair_scores(cfg["pair_scores_version"],
                                                        cfg.get("pair_scores_features_version"), wanted)
        arr, linfo = row_cache["pair_scores"]
        ps_info = attach_pair_scores(data, cfg, scores=arr)
        ps_info.update({k: v for k, v in linfo.items() if k not in ("available", "n_rows_other_features")})
        warn = provenance.warning_text(linfo, cfg.get("pair_scores_version"))
        if warn:
            ps_info["provenance_warning"] = warn
    else:
        ps_info = attach_pair_scores(data, cfg, only_evidence_pairs=cluster_ids is not None)
    say(f"pair_scores: {ps_info.get('n_with_score', 0):,} pares con p_same")
    res = score_build(data, cfg)
    say(f"puntuación {identity}: {len(res.rows):,} clústeres")
    return res, round(time.perf_counter() - t0, 1), ps_info


# ── muestra ──────────────────────────────────────────────────────────────────
def cluster_frame(build: str, version: str | None) -> dict[int, tuple[int, int]]:
    """``{cluster_id: (cuentas, identidades)}`` de cada clúster PRODUCT del build con los listados vendibles de hoy
    (la regla de ``load_build``: activo, tipo vendible, proveedor no nulo)."""
    group_of = si.load_group_map(version)
    sups: dict[int, set] = {}
    with connection.cursor() as cur:
        cur.execute("SELECT cluster_id FROM clusters_v2 WHERE build_version = %s AND level = 'PRODUCT'", [build])
        for (cid,) in cur.fetchall():
            sups[int(cid)] = set()
        cur.execute(
            """SELECT m.cluster_id, p.supplier_id FROM cluster_membership_v2 m
               JOIN clusters_v2 c ON c.cluster_id = m.cluster_id
               JOIN products p ON p.product_id = m.product_id
               WHERE c.build_version = %s AND c.level = 'PRODUCT' AND m.level = 'PRODUCT'
                 AND p.is_active AND p.listing_kind = ANY(%s) AND p.supplier_id IS NOT NULL""",
            [build, list(ELIGIBLE_LISTING_KINDS)])
        for cid, sup in cur.fetchall():
            sups.setdefault(int(cid), set()).add(int(sup))
    return {cid: (len(s), len({si.identity_of(group_of, x) for x in s})) for cid, s in sups.items()}


def persisted_winners(build: str) -> dict[int, tuple[bool, int | None, int | None]]:
    """``{cluster_id: (is_candidate, rank_v2, rank)}`` de ``winners_v2``."""
    with connection.cursor() as cur:
        cur.execute("SELECT cluster_id, is_candidate, rank_v2, rank FROM winners_v2 WHERE build_version = %s",
                    [build])
        return {int(c): (bool(ic), rv2, r) for c, ic, rv2, r in cur.fetchall()}


def head_of_list(winners: Mapping[int, tuple], n: int) -> list[int]:
    """Los ``n`` primeros entregables por ``rank_v2``; sin ranking, los candidatos por ``rank`` (pura)."""
    if n <= 0:
        return []
    by_v2 = sorted((v[1], c) for c, v in winners.items() if v[1] is not None)
    if by_v2:
        return [c for _, c in by_v2[:n]]
    return [c for _, c in sorted((v[2], c) for c, v in winners.items() if v[0] and v[2] is not None)[:n]]


def assign_strata(frame: Mapping[int, tuple[int, int]], winners: Mapping[int, tuple],
                  top_ids: Iterable[int] = ()) -> dict[str, list[int]]:
    """Estrato de cada clúster (pura). ``sin vendibles`` = sin listados vendibles hoy (fuera de toda medida);
    ``≥ 3 identidades`` = no elegible ni contando cuentas ni identidades (no se puntúa)."""
    top = set(top_ids)
    out: dict[str, list[int]] = {h: [] for h in (*STRATA, NOT_SCORED, NO_SELLABLE)}
    for cid in sorted(frame):
        n_acc, n_idn = frame[cid]
        if cid in top:
            h = TOP
        elif n_acc == 0:
            h = NO_SELLABLE
        elif n_idn >= 3:
            h = NOT_SCORED
        elif n_acc > n_idn:
            h = MORE_ACCOUNTS
        elif winners.get(cid, (False,))[0]:
            h = CANDIDATE
        else:
            h = "k≤2 no candidato"
        out[h].append(cid)
    return out


def allocate(sizes: Mapping[str, int], n: int, census: Iterable[str] = (),
             min_per: int = MIN_PER_STRATUM) -> dict[str, int]:
    """Tamaño de muestra por estrato (pura): los estratos de ``census`` enteros; lo que queda de ``n``, proporcional
    al tamaño del estrato, con al menos ``min(min_per, N_h)`` y como mucho ``N_h``."""
    census = set(census)
    alloc = {h: int(sizes[h]) for h in sizes if h in census}
    rest = {h: int(N) for h, N in sizes.items() if h not in census and N > 0}
    budget = max(0, n - sum(alloc.values()))
    total = sum(rest.values())
    for h, N in rest.items():
        k = round(budget * N / total) if total else 0
        alloc[h] = min(N, max(min(min_per, N), k))
    for h in sizes:
        alloc.setdefault(h, 0)
    return alloc


def stratified_sample(strata: Mapping[str, list[int]], alloc: Mapping[str, int],
                      seed: int = SAMPLE_SEED) -> dict[str, list[int]]:
    """Muestra aleatoria simple sin reemplazo dentro de cada estrato; reproducible (semilla por estrato; pura)."""
    out: dict[str, list[int]] = {}
    for h, ids in strata.items():
        pool = sorted(ids)
        k = min(int(alloc.get(h, 0)), len(pool))
        out[h] = pool if k >= len(pool) else sorted(random.Random(f"{seed}:{h}").sample(pool, k))
    return out


def weighted_fdr_select(p_low, weights, alpha: float, lfdr_max: float = 1.0):
    """FDR bayesiana ponderada (pura): el prefijo más largo, por ``p_low`` descendente, cuya media **ponderada** de
    lfdr = 1 − p es ≤ ``alpha``, cortado donde lfdr > ``lfdr_max``. Con pesos 1 es ``stats.bayes_fdr_select``.
    Devuelve (máscara, FDR estimada del conjunto, corte de p)."""
    p = np.asarray(list(p_low), dtype=float)
    w = np.asarray(list(weights), dtype=float)
    mask = np.zeros(p.size, dtype=bool)
    if not p.size:
        return mask, 0.0, None
    order = np.argsort(-p, kind="stable")
    lfdr = 1.0 - p[order]
    running = np.cumsum(w[order] * lfdr) / np.cumsum(w[order])  # non-decreasing: lfdr ascends
    n = int(np.searchsorted(running, alpha + 1e-12, side="right"))
    n = min(n, int(np.searchsorted(lfdr, lfdr_max + 1e-12, side="right")))
    mask[order[:n]] = True
    return mask, (float(running[n - 1]) if n else 0.0), (float(p[order[n - 1]]) if n else None)


def reselect(res, weight_of: Mapping[int, float], cfg: Mapping, p_cutoff: float | None = None) -> dict:
    """Candidatos de una muestra (en el sitio): FDR ponderada, o ``p_low ≥ p_cutoff`` si se da (solo la cabeza).
    ``rank`` queda en el orden v1 **dentro de la muestra**."""
    elig = [r for r in res.rows if r.eligible and r.p_low is not None]
    for r in res.rows:
        r.is_candidate, r.rank = False, None
    if p_cutoff is None:
        mask, fdr, cut = weighted_fdr_select([r.p_low for r in elig], [weight_of[r.cluster_id] for r in elig],
                                             float(cfg["alpha"]), res.lfdr_max)
    else:
        mask = [r.p_low >= p_cutoff - 1e-12 and 1.0 - r.p_low <= res.lfdr_max + 1e-12 for r in elig]
        fdr, cut = None, p_cutoff
    for r, m in zip(elig, mask):
        r.is_candidate = bool(m)
    cands = sorted((r for r in res.rows if r.is_candidate),
                   key=lambda r: (-r.winner_score, -(r.p_low or 0), r.cluster_id))
    for i, r in enumerate(cands, 1):
        r.rank = i
    return {"fdr": fdr, "p_cutoff": cut, "n": len(cands)}


# ── informe ──────────────────────────────────────────────────────────────────
def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--build", default="cv2.3")
    ap.add_argument("--version", default=si.DEFAULT_IDENTITY_VERSION)
    ap.add_argument("--examples", type=int, default=15)
    ap.add_argument("--pair-scores-version", default=None,
                    help="versión de pair_scores para q (defecto: la de los ganadores del build en build_registry)")
    ap.add_argument("--sample", type=int, default=0,
                    help="muestra estratificada de ≈ N clústeres (0 = el build entero, lento a ≥ 160k listados)")
    ap.add_argument("--top", type=int, default=0, help="N primeros entregables persistidos en censo")
    ap.add_argument("--seed", type=int, default=SAMPLE_SEED)
    ap.add_argument("--min-per-stratum", type=int, default=MIN_PER_STRATUM)
    ap.add_argument("--pi", type=float, default=None, help="defecto: el de winners_v2.breakdown.params del build")
    ap.add_argument("--q-logit-shift", type=float, default=None,
                    help="defecto: el de winners_v2.breakdown.params del build")
    ap.add_argument("--smax-k-cap", type=int, default=SMAX_K_CAP,
                    help=f"soporte del posterior para ≤ N proveedores (defecto {SMAX_K_CAP}; 0 = el de score_winners_v2)")
    ap.add_argument("--out", default=None)
    args = ap.parse_args(argv)
    t0 = time.perf_counter()
    try:  # memory next to each step (H-373: the whole build peaked at 8.3 GB)
        import psutil

        _proc = psutil.Process()
        mem = lambda: f" · {_proc.memory_info().rss / 2**20:,.0f} MB"  # noqa: E731
    except ImportError:  # pragma: no cover
        mem = lambda: ""  # noqa: E731
    say = lambda m: print(f"  [{time.perf_counter() - t0:6.1f} s{mem()}] {m}", file=sys.stderr, flush=True)  # noqa: E731

    with connection.cursor() as cur:
        cur.execute("SELECT count(*), max(created_at) FROM supplier_groups WHERE version = %s", [args.version])
        n_rows, built = cur.fetchone()
        cur.execute("SELECT count(*) FROM suppliers")
        (n_sup,) = cur.fetchone()
    cfg, scorer = winners_config(args.build, args.pair_scores_version)
    params = build_params(args.build)
    pi = args.pi if args.pi is not None else params.get("pi")
    shift = args.q_logit_shift if args.q_logit_shift is not None else params.get("q_gray_logit_shift")
    # the report never shows p_low_lb and the pessimistic bound is half of the scoring time (H-381)
    cfg = wconfig.merged(cfg, pi=pi, q_gray_logit_shift=shift, compute_p_low_lb=False,
                         smax_k_cap=args.smax_k_cap or None)
    say(f"q de pair_scores: {scorer.version} ({scorer.source}); π {cfg['pi']}, q +{cfg['q_gray_logit_shift']}")

    sampled = args.sample > 0
    head_only = not sampled and args.top > 0
    winners = persisted_winners(args.build) if (sampled or args.top) else {}
    strata: dict[str, list[int]] = {}
    chosen: dict[str, list[int]] = {}
    weight_of: dict[int, float] = {}
    cluster_ids = None
    if sampled or head_only:
        frame = cluster_frame(args.build, args.version)
        top_ids = head_of_list(winners, args.top)
        strata = assign_strata(frame, winners, top_ids)
        sizes = {h: len(strata[h]) for h in STRATA}
        if head_only:
            alloc = {h: (sizes[h] if h == TOP else 0) for h in STRATA}
        else:
            census = [TOP] + ([MORE_ACCOUNTS] if sizes[MORE_ACCOUNTS] <= args.sample / 2 else [])
            alloc = allocate(sizes, args.sample, census, args.min_per_stratum)
        chosen = stratified_sample({h: strata[h] for h in STRATA}, alloc, args.seed)
        for h in STRATA:
            for c in chosen[h]:
                weight_of[c] = sizes[h] / len(chosen[h])
        cluster_ids = sorted(weight_of)
        say(f"muestra: {len(cluster_ids):,} de {sum(sizes.values()):,} clústeres con vendibles "
            + ", ".join(f"{h} {len(chosen[h]):,}/{sizes[h]:,}" for h in STRATA))

    row_cache: dict = {}  # the second load (identities) reuses the rows of the first (accounts)
    acc, t_acc, _ = score(args.build, "none", say, cfg, cluster_ids, row_cache)
    idn, t_idn, ps_info = score(args.build, args.version, say, cfg, cluster_ids, row_cache)
    row_cache.clear()
    sel_acc = sel_idn = None
    if cluster_ids is not None:
        cut = params.get("p_cutoff") if head_only else None
        sel_acc = reselect(acc, weight_of, cfg, cut)
        sel_idn = reselect(idn, weight_of, cfg, cut)
    else:
        weight_of = {r.cluster_id: 1.0 for r in idn.rows}
    A = {r.cluster_id: r for r in acc.rows}
    B = {r.cluster_id: r for r in idn.rows}
    meta = {c.cluster_id: c for c in idn.data.clusters}
    W = lambda rows: sum(weight_of[r.cluster_id] for r in rows)  # noqa: E731
    show_est = sampled

    out: list[str] = []
    w = out.append
    what = ("muestra estratificada" if sampled else "cabeza de la lista" if head_only else "build entero")
    w(f"# Ganadores de `{args.build}` contando identidades `{args.version}` frente a cuentas ({what})")
    w("")
    w(f"- Generado: {datetime.now():%Y-%m-%d %H:%M} · BD `{settings.DATABASES['default']['NAME']}` · "
      f"`supplier_groups` {args.version}: {n_rows:,} filas (construida {built:%Y-%m-%d %H:%M} UTC); "
      f"`suppliers` hoy: {n_sup:,}")
    w(f"- Comando: `py scripts/supplier_identity_report.py --build {args.build} --version {args.version}"
      + (f" --pair-scores-version {args.pair_scores_version}" if args.pair_scores_version else "")
      + (f" --sample {args.sample}" if sampled else "") + (f" --top {args.top}" if args.top else "")
      + (f" --seed {args.seed}" if args.seed != SAMPLE_SEED else "")
      + (f" --pi {args.pi}" if args.pi is not None else "")
      + (f" --q-logit-shift {args.q_logit_shift}" if args.q_logit_shift is not None else "")
      + (f" --smax-k-cap {args.smax_k_cap}" if args.smax_k_cap != SMAX_K_CAP else "")
      + (f" --out {Path(args.out).as_posix()}" if args.out else "") + "`")
    w("- Solo lectura: dos puntuaciones en memoria con la config de `score_winners_v2` (`WINNERS_V1`), una con "
      "`--supplier-identity none` y otra con la versión. No escribe `winners_v2`. Sin la cota pesimista `p_low_lb` "
      f"(no se muestra) y con el soporte del posterior para ≤ {args.smax_k_cap or '—'} proveedores "
      "(`smax_k_cap`; 0 = el de `score_winners_v2`). "
      f"Tiempo: {t_acc} s + {t_idn} s (total {time.perf_counter() - t0:.0f} s).")
    w(f"- q desde `pair_scores` `{scorer.version}` ({scorer.source}); "
      f"{ps_info.get('n_with_score', 0):,} pares de evidencia con puntuación, builds de pares vigentes "
      f"{ps_info.get('pairs_builds_current') or '—'}. π = {cfg['pi']} y `q_gray_logit_shift` = "
      f"{cfg['q_gray_logit_shift']} ({'opción' if args.pi is not None or args.q_logit_shift is not None else 'winners_v2.breakdown.params del build' if params else 'defecto de WINNERS_V1'}).")
    if ps_info.get("provenance_warning"):
        w(f"- **Aviso de procedencia:** {ps_info['provenance_warning']}")
    if sampled:
        n_all = sum(len(strata[h]) for h in (*STRATA, NOT_SCORED))
        w(f"- **Es una muestra, no el build entero (H-373):** {len(cluster_ids):,} de {n_all:,} clústeres PRODUCT con "
          f"listados vendibles hoy ({len(strata[NO_SELLABLE]):,} sin vendibles no entran en ninguna medida; "
          f"{len(strata[NOT_SCORED]):,} con ≥ 3 identidades no se puntúan: no son elegibles en ninguna de las dos "
          f"cuentas); semilla {args.seed}. Prior, λ y `cluster_of` del build entero; pares y `pair_scores` solo de la "
          "muestra. Los "
          "candidatos salen de la FDR bayesiana ponderada por N_h / n_h (estima el corte del build: "
          f"cuentas p ≥ {cell(sel_acc['p_cutoff'])}, identidades p ≥ {cell(sel_idn['p_cutoff'])}). «muestra» = "
          "clústeres de la muestra; «≈ build» = estimación ponderada (Horvitz–Thompson por estrato). Los estratos "
          "en censo (peso 1) dan cifras exactas.")
    elif head_only:
        w(f"- **Solo la cabeza de la lista:** los {len(cluster_ids):,} primeros entregables persistidos; candidato = "
          f"elegible con p ≥ `p_cutoff` persistido del build ({cell(params.get('p_cutoff'))}). Sin estimaciones del "
          "build.")
    w("")
    if sampled or head_only:
        w("### Estratos")
        w("")
        out += table(["estrato", "clústeres en el build", "en la muestra", "peso"],
                     [[h, len(strata[h]), len(chosen[h]),
                       f"{len(strata[h]) / len(chosen[h]):.2f}" if chosen[h] else "—"] for h in STRATA]
                     + [[NOT_SCORED, len(strata[NOT_SCORED]), 0, "—"], [NO_SELLABLE, len(strata[NO_SELLABLE]), 0, "—"]])

    w("## 1. Resumen")
    w("")
    thr = int(cfg["winner_threshold"])
    measures = [("clústeres con ≤ 2 proveedores", lambda r: 1 <= r.k <= thr), ("elegibles", lambda r: r.eligible),
                (f"candidatos (FDR bayesiana α {cfg['alpha']:.2f})", lambda r: r.is_candidate)]
    measures += [(f"estado {s}", (lambda s: lambda r: r.status == s)(s)) for s in STATUSES]
    measures += [("clústeres con menos identidades que cuentas", lambda r: (r.n_accounts or 0) > r.k)]
    rows = []
    for lab, pred in measures:
        a = [r for r in acc.rows if pred(r)]
        b = [r for r in idn.rows if pred(r)]
        row = [lab, len(a), len(b), len(b) - len(a)]
        if show_est:
            if lab.startswith("clústeres con"):  # exact over the whole build: today's listings (frame)
                fa = sum(1 for n_acc, n_idn in frame.values() if (1 <= n_acc <= thr if "≤ 2" in lab else n_acc > n_idn))
                fb = sum(1 for n_acc, n_idn in frame.values() if (1 <= n_idn <= thr if "≤ 2" in lab else n_acc > n_idn))
                row += [f"{fa:,} (exacto)", f"{fb:,} (exacto)", f"{fb - fa:,} (exacto)"]
            else:
                row += [est(W(a)), est(W(b)), est(W(b) - W(a))]
        rows.append(row)
    fa = sel_acc["fdr"] if sel_acc else acc.fdr.fdr
    fb = sel_idn["fdr"] if sel_idn else idn.fdr.fdr
    rows.append(["FDR del conjunto" + (" (ponderada)" if show_est else ""), fa, fb, None]
                + ([None, None, None] if show_est else []))
    head = ["medida", "cuentas", f"identidades {args.version}", "diferencia"]
    if show_est:
        head = ["medida", "cuentas (muestra)", f"identidades {args.version} (muestra)", "diferencia (muestra)",
                "cuentas ≈ build", "identidades ≈ build", "diferencia ≈ build"]
    out += table(head, rows)
    if show_est:
        w(f"Los estados se cuentan sobre los clústeres puntuados (≤ 2 identidades); los {len(strata[NOT_SCORED]):,} con "
          "≥ 3 identidades no se puntúan (no son elegibles ni candidatos en ninguna de las dos cuentas).")
        w("")
    if winners:
        sample_ids = list(B)
        persisted_c = sum(1 for v in winners.values() if v[0])
        agree = sum(1 for c in sample_ids if bool(winners.get(c, (False,))[0]) == B[c].is_candidate)
        w(f"Comprobación con la lista persistida (`winners_v2` de `{args.build}`, puntuada con las identidades del "
          f"build{'' if args.pi is None and args.q_logit_shift is None else ' y otra π / q'}): "
          f"`is_candidate` coincide con la puntuación por identidades en {agree:,} de {len(sample_ids):,} clústeres "
          "de la muestra "
          f"({100 * agree / max(1, len(sample_ids)):.1f} %); candidatos persistidos {persisted_c:,}"
          + (f", estimados aquí con identidades {est(W([r for r in idn.rows if r.is_candidate]))}" if show_est else "")
          + ". Las diferencias vienen de los listados que el loader cambió desde la puntuación y, en la muestra, del "
            "corte estimado.")
        w("")
    if args.top:
        top_ids = set(chosen.get(TOP, []))
        ta = sum(1 for c in top_ids if A[c].is_candidate)
        tb = sum(1 for c in top_ids if B[c].is_candidate)
        changed = [c for c in sorted(top_ids, key=lambda c: winners[c][1] or 10**9)
                   if A[c].is_candidate != B[c].is_candidate or A[c].k != B[c].k]
        w(f"**Cabeza (censo de los {len(top_ids):,} primeros entregables):** candidatos contando cuentas {ta:,}, "
          f"contando identidades {tb:,}; {len(changed):,} cambian de k o de candidato"
          + (": " + "; ".join(f"`{c}` rank_v2 {winners[c][1]} k {A[c].k}→{B[c].k} "
                              f"{'candidato' if A[c].is_candidate else 'no'}→{'candidato' if B[c].is_candidate else 'no'}"
                              for c in changed[:args.examples]) if changed else "") + ".")
        w("")

    w("## 2. Clústeres cuyo conteo cambia (cuentas → identidades)")
    w("")
    trans: Counter = Counter()
    trans_w: Counter = Counter()
    cand: Counter = Counter()
    for cid, b in B.items():
        a = A[cid]
        if b.k != a.k:
            key = (a.k, b.k)
            trans[key] += 1
            trans_w[key] += weight_of[cid]
            cand[(key, "before")] += a.is_candidate
            cand[(key, "after")] += b.is_candidate
    hdr = ["cuentas", "identidades", "clústeres", "candidatos antes", "candidatos después"]
    if show_est:
        hdr = ["cuentas", "identidades", "clústeres (muestra)", "clústeres ≈ build", "candidatos antes (muestra)",
               "candidatos después (muestra)"]
    out += table(hdr, [[k[0], k[1], n] + ([est(trans_w[k])] if show_est else [])
                       + [cand[(k, "before")], cand[(k, "after")]] for k, n in sorted(trans.items())], left=0)
    if sampled:
        exact = Counter((n_acc, n_idn) for n_acc, n_idn in frame.values() if n_acc != n_idn)
        w(f"Transiciones exactas en el build entero (listados de hoy, sin puntuar): "
          + ", ".join(f"{a} → {b}: {n:,}" for (a, b), n in sorted(exact.items())) + ".")
        w("")
        if len(chosen[MORE_ACCOUNTS]) == len(strata[MORE_ACCOUNTS]):
            w(f"El estrato `{MORE_ACCOUNTS}` (≤ 2 identidades) está en censo, como la cabeza: los candidatos antes y "
              "después de esta tabla son los del build entero para esas transiciones.")
            w("")
    # pending units that pointed to another account of the same identity disappear
    pa = sum(len(r.evidence.units) for r in acc.rows)
    pb = sum(len(r.evidence.units) for r in idn.rows)
    ga = sum(r.evidence.n_gray_pending for r in acc.rows)
    gb = sum(r.evidence.n_gray_pending for r in idn.rows)
    w(f"Unidades pendientes (otros clústeres o cuentas que podrían ser el mismo producto): {pa:,} → {pb:,}; pares "
      f"grises pendientes que podrían añadir un proveedor: {ga:,} → {gb:,} (un par hacia otra cuenta de la misma "
      "identidad ya no añade proveedor)." + (" Cifras de la muestra." if sampled or head_only else ""))
    w("")

    moved_in = sorted((B[c] for c in B if B[c].is_candidate and not A[c].is_candidate), key=lambda r: r.rank)
    moved_out = sorted((A[c] for c in A if A[c].is_candidate and not B[c].is_candidate), key=lambda r: r.rank)
    w(f"## 3. Entran {len(moved_in):,} candidatos y salen {len(moved_out):,}"
      + (f" (≈ build: entran {W(moved_in):,.0f}, salen {W(moved_out):,.0f})" if show_est else ""))
    w("")
    reasons_in = Counter("k baja" if B[r.cluster_id].k < A[r.cluster_id].k else "p_low sube sin cambiar k"
                         for r in moved_in)
    reasons_out = Counter("k baja" if B[r.cluster_id].k < A[r.cluster_id].k else "corte FDR / p_low"
                          for r in moved_out)
    w("Entran: " + (", ".join(f"{k} {v:,}" for k, v in reasons_in.items()) or "—")
      + ". Salen: " + (", ".join(f"{k} {v:,}" for k, v in reasons_out.items()) or "—") + "."
      + (" «rank» = orden v1 dentro de la muestra." if sampled or head_only else ""))
    w("")
    ex = [r for r in moved_in if B[r.cluster_id].k < A[r.cluster_id].k][:args.examples]
    if ex:
        w("Ejemplos de los que entran porque sus cuentas son menos identidades:")
        w("")
        out += table(["cluster_id", "título", "cuentas → identidades", "P(S ≤ 2) antes → después",
                      "rank después"],
                     [[str(r.cluster_id), (r.canonical_title or "")[:48],
                       f"{A[r.cluster_id].k} → {r.k}", f"{A[r.cluster_id].p_low:.3f} → {r.p_low:.3f}", r.rank]
                      for r in ex], left=2)
    w("## 4. Candidatos de 2 cuentas que son un solo proveedor")
    w("")
    two_one = sorted((B[c] for c in B if A[c].k == 2 and B[c].k == 1 and A[c].is_candidate),
                     key=lambda r: A[r.cluster_id].rank)
    w(f"{len(two_one):,} candidatos de `{args.build}` con 2 cuentas pasan a 1 identidad"
      + (f" (≈ build {W(two_one):,.0f})" if show_est else "") + "; siguen siendo candidatos "
      f"{sum(1 for r in two_one if r.is_candidate):,}. P(S ≤ 2) media {sum(A[r.cluster_id].p_low for r in two_one) / max(1, len(two_one)):.3f} → "
      f"{sum(r.p_low for r in two_one) / max(1, len(two_one)):.3f}.")
    w("")
    out += table(["cluster_id", "título", "cuentas (una identidad)", "rank antes → después"],
                 [[str(r.cluster_id), (r.canonical_title or "")[:44],
                   " · ".join(str(m.supplier_id) for m in sorted({m.supplier_id: m for m in
                                                                   meta[r.cluster_id].eligible_members}.values(),
                                                                  key=lambda m: m.supplier_id)),
                   f"{A[r.cluster_id].rank} → {r.rank}"] for r in two_one[:args.examples]], left=2)

    text = "\n".join(out).rstrip() + "\n"
    if args.out:
        p = Path(args.out)
        p = p if p.is_absolute() else ROOT / p
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
        print(f"informe -> {p} ({time.perf_counter() - t0:.0f} s)")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
