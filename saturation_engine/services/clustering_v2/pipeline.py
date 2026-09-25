"""End-to-end clustering v2 build: load -> bands -> judge -> average-linkage -> families -> persist."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from typing import Callable

import numpy as np

from . import arbiter as arb
from . import bands as bd
from . import data
from .config import ARBITER_V1, BANDS_V1, CLUSTER_V1, FAMILY_V1, merged
from .families import FamilyResult, build_families
from .products import Graph, cluster_products, cluster_summary, describe_clusters

log = logging.getLogger(__name__)


@dataclass
class BuildOptions:
    build_version: str
    use_judge: bool = True
    judge_budget_minutes: float = 60.0
    judge_max_pairs: int | None = None
    judge_cache_only: bool = False
    vision: bool = True
    vision_share: float = 0.35
    cut: float | None = None
    limit_products: int | None = None
    pairs_build: str | None = None
    text_model: str | None = None
    vision_model: str | None = None
    families: bool = True
    bands_cfg: dict = field(default_factory=lambda: dict(BANDS_V1))
    cluster_cfg: dict = field(default_factory=lambda: dict(CLUSTER_V1))
    family_cfg: dict = field(default_factory=lambda: dict(FAMILY_V1))
    arbiter_cfg: dict = field(default_factory=lambda: dict(ARBITER_V1))

    def resolved(self) -> "BuildOptions":
        self.cluster_cfg = merged(self.cluster_cfg, cut=self.cut)
        self.arbiter_cfg = merged(self.arbiter_cfg, text_model=self.text_model, vision_model=self.vision_model,
                                  vision=self.vision)
        return self


@dataclass
class BuildResult:
    options: BuildOptions
    catalog: data.Catalog
    pairs: bd.PairTable
    decisions: bd.Decisions
    clusters: object
    families: FamilyResult
    summary: dict
    partition: object = None
    first_pass: dict = field(default_factory=dict)


def _timer():
    t0 = time.perf_counter()
    marks: dict[str, float] = {}
    last = [t0]

    def mark(name: str) -> float:
        now = time.perf_counter()
        marks[name] = round(now - last[0], 2)
        last[0] = now
        return marks[name]

    return marks, mark, t0


def run_build(opts: BuildOptions, progress: Callable[[str], None] | None = None,
              backend: arb.JudgeBackend | None = None) -> BuildResult:
    say = progress or (lambda msg: log.info(msg))
    opts.resolved()
    marks, mark, t0 = _timer()

    # 1) data ------------------------------------------------------------------------------
    cat = data.load_catalog(limit=opts.limit_products)
    say(f"[carga] universo: {len(cat):,} listings activos vendibles "
        f"({int(cat.has_visual.sum()):,} con visual); {mark('load_catalog')} s")
    pt, pinfo = data.load_pair_table(cat, build_version=opts.pairs_build)
    say(f"[carga] candidate_pairs: {pinfo['n_loaded']:,} leídos, {pinfo['n_in_universe']:,} dentro del universo; "
        f"{mark('load_pairs')} s")
    labels_h = data.load_human_labels()
    sup_of = {int(p): int(s) for p, s in zip(cat.pids.tolist(), cat.suppliers.tolist())}
    if labels_h:
        in_uni = {k: v for k, v in labels_h.items() if k[0] in sup_of and k[1] in sup_of}
        pt = bd.add_label_only_pairs(pt, in_uni, sup_of)
        labels_h = in_uni
    say(f"[carga] etiquetas humanas: {len(labels_h)}")

    # 2) bands -------------------------------------------------------------------------------
    d = bd.classify_pairs(pt, opts.bands_cfg, human_labels=labels_h or None)
    bands0 = bd.band_counts(d)
    say(f"[bandas] {bands0['cross_supplier_band']} (entre proveedores); {mark('bands')} s")

    judge_info: dict = {"enabled": bool(opts.use_judge), "cache_only": bool(opts.judge_cache_only)}
    # 3) cached verdicts (judge runs only; the --no-judge baseline stays pure)
    if opts.use_judge:
        rows = data.load_judgment_rows()
        best = arb.best_cached(rows)
        idx = pt.index()
        cached = {}
        for key, out in best.items():
            k = idx.get(key)
            if k is not None and d.band[k] == bd.GRAY and not d.same_supplier[k] and arb.usable_cached(out,
                                                                                                   opts.arbiter_cfg):
                cached[k] = out
        ch = bd.apply_verdicts(d, cached)
        judge_info["cache_rows"] = len(rows)
        judge_info["cache_applied"] = dict(ch)
        say(f"[juez] caché pair_judgments: {len(rows)} filas, aplicadas a {len(cached)} pares grises {dict(ch)}")

    # 4) first pass (ACCEPT-only) -> priorities --------------------------------------------------
    g = Graph.build(cat, pt)
    part1 = cluster_products(cat, pt, d, g, opts.cluster_cfg)
    q = arb.prioritize_gray(d, pt, cat.node_of, part1.labels, cat.suppliers, cat.sellable)
    d.judge_priority[:] = q.prio
    nsup1 = arb.cluster_supplier_table(part1.labels, cat.suppliers, cat.sellable)[0]
    first = {
        "n_clusters": int(len(nsup1)),
        "clusters_le2": int((nsup1 <= 2).sum()),
        "gray_queue": q.counts,
        "partition": part1.diag,
    }
    say(f"[1.a pasada] {first['n_clusters']:,} clústeres, {first['clusters_le2']:,} con ≤2 proveedores; "
        f"cola gris {q.counts}; {mark('first_pass')} s")

    # 5) live judge ----------------------------------------------------------------------------
    if opts.use_judge and not opts.judge_cache_only:
        try:
            be = backend or arb.make_backend(opts.arbiter_cfg)
        except arb.JudgeUnavailable as exc:
            be = None
            judge_info["unavailable"] = str(exc)
            say(f"[juez] NO disponible ({exc}); se sigue en modo --no-judge")
        if be is not None:
            batches = arb.plan_batches(q, pt, max_per_prompt=int(opts.arbiter_cfg["max_per_prompt"]))
            verdicts, st = arb.run_arbiter(
                batches, be, cfg=opts.arbiter_cfg, budget_s=opts.judge_budget_minutes * 60.0,
                max_pairs=opts.judge_max_pairs, vision_share=opts.vision_share if opts.vision else 0.0,
                progress=say,
            )
            ch = bd.apply_verdicts(d, verdicts)
            judge_info["live"] = st.as_dict()
            judge_info["live_changes"] = dict(ch)
            judge_info["live_by_class"] = {
                c: dict(__import__("collections").Counter(
                    ("accept" if d.band[k] == bd.ACCEPT else "reject" if d.band[k] == bd.REJECT else "gray")
                    for k in verdicts if q.prio[k] == c))
                for c in ("a", "b")
            }
            say(f"[juez] {st.n_text_pairs} pares texto + {st.n_vision} visión en {st.elapsed_s:.0f} s "
                f"(parada: {st.stopped}/{st.vision_stopped}); cambios {dict(ch)}")
    mark("judge")

    # 6) final clustering ----------------------------------------------------------------------
    part = cluster_products(cat, pt, d, g, opts.cluster_cfg)
    verified = bool(opts.use_judge)
    pc = describe_clusters(cat, pt, d, part, g, verified=verified)
    say(f"[clúster] {len(pc):,} clústeres PRODUCT; {mark('cluster')} s")

    # 7) families -------------------------------------------------------------------------------
    fam = FamilyResult(np.full(len(pc), -1, dtype=np.int64), [], {"skipped": True})
    if opts.families:
        rep_pids = cat.pids[pc.rep_node]
        concept_of = data.load_concepts(cat.pids)
        rep_ids, rep_mat = data.load_bge(rep_pids)
        members_pids = [cat.pids[m].tolist() for m in pc.members]
        fam = build_families(members_pids, rep_pids.tolist(), concept_of, rep_ids, rep_mat, opts.family_cfg)
        fam.stats["n_products_with_concept"] = len(concept_of)
        del rep_mat
        say(f"[familia] {fam.stats['n_families']:,} familias {fam.stats['families_by_source']}; "
            f"{mark('families')} s")

    bands1 = bd.band_counts(d)
    summary = {
        "build_version": opts.build_version,
        "pairs_build": opts.pairs_build or "all",
        "options": {
            "use_judge": opts.use_judge, "judge_budget_minutes": opts.judge_budget_minutes,
            "judge_max_pairs": opts.judge_max_pairs, "judge_cache_only": opts.judge_cache_only,
            "vision": opts.vision, "vision_share": opts.vision_share, "limit_products": opts.limit_products,
        },
        "config": {"bands": opts.bands_cfg, "cluster": opts.cluster_cfg, "family": opts.family_cfg,
                   "arbiter": opts.arbiter_cfg},
        "universe": {"n_products": len(cat), "n_with_visual": int(cat.has_visual.sum()), **pinfo,
                     "n_pairs": len(pt), "n_human_labels": len(labels_h)},
        "bands_initial": bands0,
        "bands_final": bands1,
        "first_pass": first,
        "judge": judge_info,
        "clusters": cluster_summary(pc, cat, part),
        "families": fam.stats,
        "timings_s": marks,
    }
    summary["timings_s"]["total"] = round(time.perf_counter() - t0, 2)
    return BuildResult(opts, cat, pt, d, pc, fam, summary, partition=part, first_pass=first)
