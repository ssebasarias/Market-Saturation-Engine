"""End-to-end clustering v2 build: load -> bands -> judge -> scorer -> average-linkage -> families -> persist."""

from __future__ import annotations

import logging
import time
from collections import Counter
from dataclasses import dataclass, field
from typing import Callable

import numpy as np

from . import arbiter as arb
from . import bands as bd
from . import data
from .config import ARBITER_V1, BANDS_V1, CLUSTER_V1, FAMILY_V1, SCORER_V1, merged
from .families import FamilyResult, build_families
from .products import Graph, cluster_products, cluster_summary, describe_clusters

log = logging.getLogger(__name__)


@dataclass
class BuildOptions:
    build_version: str
    use_judge: bool = True
    judge_budget_minutes: float = 45.0
    judge_max_pairs: int | None = None
    judge_cache_only: bool = False
    vision: bool = False
    vision_share: float = 0.35
    cut: float | None = None
    limit_products: int | None = None
    # catalogue snapshot (H-270, D-240): only listings with products.created_at <= this aware datetime
    created_before: object = None
    pairs_build: str | None = None
    text_model: str | None = None
    vision_model: str | None = None
    families: bool = True
    # trusted labels (HUMAN > CLAUDE) decide their pairs; False = a build from the signals only, to measure
    # the rules / scorer against the labels without circularity (H-221, D-213)
    use_labels: bool = True
    # supplier identity (D-221): "auto" = sg-v1 when supplier_groups has rows of it, "none" = count accounts,
    # or an explicit version (must have rows). n_suppliers / the judge priority count identities.
    supplier_identity: str | None = "auto"
    bands_cfg: dict = field(default_factory=lambda: dict(BANDS_V1))
    cluster_cfg: dict = field(default_factory=lambda: dict(CLUSTER_V1))
    family_cfg: dict = field(default_factory=lambda: dict(FAMILY_V1))
    arbiter_cfg: dict = field(default_factory=lambda: dict(ARBITER_V1))
    scorer_cfg: dict = field(default_factory=lambda: dict(SCORER_V1))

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
    cat = data.load_catalog(limit=opts.limit_products, created_before=opts.created_before)
    say(f"[carga] universo: {len(cat):,} listings activos vendibles "
        f"({int(cat.has_visual.sum()):,} con visual)"
        + (f", cargados hasta {opts.created_before.isoformat()}" if opts.created_before is not None else "")
        + f"; {mark('load_catalog')} s")
    from saturation_engine.services import supplier_identity as si

    id_version = si.resolve_version(opts.supplier_identity)
    identity_info = {**data.apply_supplier_identity(cat, id_version), **si.snapshot_info(id_version)}
    say(f"[carga] identidad de proveedor: "
        + (f"{id_version} ({identity_info['accounts_in_universe']:,} cuentas -> "
           f"{identity_info['identities_in_universe']:,} identidades en el universo; supplier_groups construida "
           f"{identity_info.get('built_at')})" if id_version else "ninguna (se cuentan cuentas)"))
    pt, pinfo = data.load_pair_table(cat, build_version=opts.pairs_build)
    say(f"[carga] candidate_pairs: {pinfo['n_loaded']:,} leídos, {pinfo['n_in_universe']:,} dentro del universo; "
        f"{mark('load_pairs')} s")
    # trusted labels: HUMAN > CLAUDE (D-190, D-191); the source only feeds band_source
    labels_src = data.load_trusted_labels() if opts.use_labels else {}
    labels_h = {k: lab for k, (lab, _src) in labels_src.items()}
    sup_of = {int(p): int(s) for p, s in zip(cat.pids.tolist(), cat.suppliers.tolist())}
    if labels_h:
        in_uni = {k: v for k, v in labels_h.items() if k[0] in sup_of and k[1] in sup_of}
        pt = bd.add_label_only_pairs(pt, in_uni, sup_of)
        labels_h = in_uni
    label_src = {k: labels_src[k][1] for k in labels_h}
    labels_by_source = dict(sorted(Counter(label_src.values()).items()))
    say(f"[carga] etiquetas de confianza: {len(labels_h)} {labels_by_source}"
        + ("" if opts.use_labels else " (--no-labels: no se usan)"))

    # 2) bands -------------------------------------------------------------------------------
    na, nb = cat.node_of(pt.pid_a), cat.node_of(pt.pid_b)
    pa = np.where(na >= 0, cat.price[np.clip(na, 0, None)], np.nan) if len(cat) else np.full(len(pt), np.nan)
    pb = np.where(nb >= 0, cat.price[np.clip(nb, 0, None)], np.nan) if len(cat) else np.full(len(pt), np.nan)
    with np.errstate(invalid="ignore"):
        pt.price_lo = np.fmin(pa, pb)
    placeholder_info = None
    if bd.needs_placeholders(opts.bands_cfg):  # bands-v3: main photos that are placeholders (D-331)
        placeholder_info = data.attach_placeholder_images(cat)
        say(f"[bandas] fotos marcador ({opts.bands_cfg.get('version')}): {placeholder_info['placeholder_images']:,} "
            f"listados con foto principal marcador {placeholder_info['by_reason']}; {mark('placeholders')} s")
    if bd.needs_context(opts.bands_cfg):  # bands-v2: title_core frequency, image URLs, model codes (D-210)
        bd.attach_catalog_context(pt, cat)
        say(f"[bandas] contexto de catálogo ({opts.bands_cfg.get('version')}): "
            f"{int((pt.title_core_freq > int(opts.bands_cfg.get('title_exact_max_core_freq') or 10**9)).sum()):,} "
            f"pares con title_core genérico, {int(pt.model_conflict.sum()):,} con códigos de modelo distintos, "
            f"{int((pt.both_have_image == 1).sum()):,} con foto en los dos lados; {mark('context')} s")
    d = bd.classify_pairs(pt, opts.bands_cfg, human_labels=labels_h or None, label_sources=label_src)
    bands0 = bd.band_counts(d)
    say(f"[bandas] {bands0['cross_supplier_band']} (entre proveedores); {mark('bands')} s")

    judge_info: dict = {"enabled": bool(opts.use_judge), "cache_only": bool(opts.judge_cache_only)}
    # 3) first pass (ACCEPT-only: auto rules + human labels) -> priority classes ---------------
    g = Graph.build(cat, pt)
    part1 = cluster_products(cat, pt, d, g, opts.cluster_cfg)
    gain_first = bool(opts.arbiter_cfg.get("gain_first", False))
    # priority classes count supplier identities (a cluster of 3 accounts / 2 identities is class "a", D-221)
    q = arb.prioritize_gray(d, pt, cat.node_of, part1.labels, cat.identities, cat.sellable, gain_first=gain_first)
    d.judge_priority[:] = q.prio
    nsup1 = arb.cluster_supplier_table(part1.labels, cat.identities, cat.sellable)[0]
    first = {
        "n_clusters": int(len(nsup1)),
        "clusters_le2": int((nsup1 <= 2).sum()),
        "gray_queue": q.counts,
        "partition": part1.diag,
    }
    say(f"[1.a pasada] {first['n_clusters']:,} clústeres, {first['clusters_le2']:,} con <=2 proveedores; "
        f"cola gris {q.counts}; {mark('first_pass')} s")

    # 4) cached verdicts (judge runs only; the --no-judge baseline stays pure). Every trusted
    #    verdict is recorded; only the decisive ones (policy) change the band. The rest stay
    #    GRAY and, in a live run, are re-asked (the judge answers them from its own cache).
    if opts.use_judge:
        rows = data.load_judgment_rows()
        acfg = opts.arbiter_cfg
        trusted = list(acfg.get("trusted_models") or [acfg["text_model"]])
        if acfg.get("vision") and acfg["vision_model"] not in trusted:
            trusted.append(acfg["vision_model"])
        idx = pt.index()
        # only verdicts on pairs of this build are checked; a verdict given on other listing text
        # (input_hash, H-193 / D-171) never decides a pair, another fresh row of the pair still can
        in_build = [r for r in rows if (int(r["pid_a"]), int(r["pid_b"])) in idx]
        fresh, hinfo = data.fresh_judgment_rows(in_build)
        judge_info["cache_input_hash"] = hinfo
        if hinfo["n_stale"] or hinfo["n_no_hash"] or hinfo["n_product_missing"]:
            say(f"[juez] caché: {hinfo['n_stale']} veredictos obsoletos (el listado cambió), "
                f"{hinfo['n_no_hash']} sin input_hash y {hinfo['n_product_missing']} sin producto: no se aplican "
                f"(de {hinfo['n_checked']} sobre pares del build)")
        best = arb.best_cached(fresh, trusted_models=trusted, allow_vision=bool(acfg.get("vision")),
                               trusted_prompts=acfg.get("trusted_prompt_versions"))
        cached = {}
        for key, out in best.items():
            k = idx.get(key)
            if k is not None and d.band[k] == bd.GRAY and not d.same_supplier[k]:
                cached[k] = out
        ch = bd.apply_verdicts(d, cached, policy=acfg)
        judge_info["cache_rows"] = len(rows)
        judge_info["cache_trusted_models"] = trusted
        judge_info["cache_trusted_prompts"] = acfg.get("trusted_prompt_versions")
        judge_info["cache_applied"] = dict(ch)
        say(f"[juez] caché pair_judgments: {len(rows)} filas, {len(cached)} veredictos de confianza sobre pares "
            f"grises {dict(ch)}")
        if cached:
            q = arb.prioritize_gray(d, pt, cat.node_of, part1.labels, cat.identities, cat.sellable,
                                    gain_first=gain_first)

    # 5) live judge ----------------------------------------------------------------------------
    if opts.use_judge and not opts.judge_cache_only:
        try:
            be = backend or arb.make_backend(opts.arbiter_cfg)
        except arb.JudgeUnavailable as exc:
            be = None
            judge_info["unavailable"] = str(exc)
            say(f"[juez] NO disponible ({exc}); se sigue en modo --no-judge")
        if be is not None:
            judge_info["prompt_version"] = getattr(be, "prompt_version", None)
            judge_info["listwise_prompt_version"] = getattr(be, "listwise_prompt_version", None)
            judge_info["listwise"] = bool(getattr(be, "supports_listwise", True))
            judge_info["text_model"] = be.text_model
            say(f"[juez] modelo {be.text_model}, prompt {judge_info['prompt_version']} / "
                f"lista {judge_info['listwise_prompt_version']} (listwise={judge_info['listwise']}), "
                f"visión={'sí' if opts.vision else 'no'}, clases {opts.arbiter_cfg.get('judge_classes')}")
            batches = arb.plan_batches(q, pt, max_per_prompt=int(opts.arbiter_cfg["max_per_prompt"]),
                                       classes=opts.arbiter_cfg.get("judge_classes"))
            def signals_of(k: int) -> dict:
                # pj-v2 receives the signals already in candidate_pairs (title Jaccard: computed by the judge)
                v, h = pt.visual_cos[k], pt.phash_min_hamming[k]
                return {"visual_cos": None if np.isnan(v) else round(float(v), 4),
                        "phash_min": None if np.isnan(h) else int(h)}

            verdicts, st = arb.run_arbiter(
                batches, be, cfg=opts.arbiter_cfg, budget_s=opts.judge_budget_minutes * 60.0,
                max_pairs=opts.judge_max_pairs, vision_share=opts.vision_share if opts.vision else 0.0,
                progress=say, signals_of=signals_of,
            )
            ch = bd.apply_verdicts(d, verdicts, policy=opts.arbiter_cfg)
            judge_info["live"] = st.as_dict()
            judge_info["live_changes"] = dict(ch)
            judge_info["live_by_class"] = {
                c: dict(Counter(
                    ("accept" if d.band[k] == bd.ACCEPT else "reject" if d.band[k] == bd.REJECT else "gray")
                    for k in verdicts if q.prio[k] == c))
                for c in ("a", "b")
            }
            say(f"[juez] {st.n_text_pairs} pares texto + {st.n_vision} visión en {st.elapsed_s:.0f} s "
                f"(parada: {st.stopped}/{st.vision_stopped}); cambios {dict(ch)}")
    mark("judge")

    # 5b) calibrated pair scorer on what is still GRAY (D-145 / D-147): rules, human labels and
    #     judge verdicts keep precedence; p >= accept -> ACCEPT (SCORER), p < reject -> REJECT
    #     (no veto). p_same is recorded for every scored pair (pair_decisions.p_same).
    scfg = opts.scorer_cfg or {}
    scorer_info: dict = {"enabled": bool(scfg.get("enabled")), "model_version": scfg.get("model_version"),
                         "accept": scfg.get("accept"), "reject": scfg.get("reject")}
    if scorer_info["enabled"]:
        p_same, sinfo = data.load_pair_scores(pt, scfg["model_version"], scfg.get("features_version"),
                                              pairs_build=opts.pairs_build)
        scorer_info.update(sinfo)
        from saturation_engine.services.pair_scorer.provenance import warning_text

        prov_warn = warning_text(sinfo, scfg["model_version"])
        if prov_warn:  # D-164: scores of another candidate_pairs build are used, but never silently
            log.warning(prov_warn)
            say(f"[scorer] AVISO: {prov_warn}")
        if sinfo["n_rows_other_features"]:
            say(f"[scorer] AVISO: {sinfo['n_rows_other_features']:,} filas de pair_scores {scfg['model_version']} "
                f"con features_version distinta de {scfg.get('features_version')!r}: ignoradas")
        if sinfo["n_matched"]:
            ch = bd.apply_scorer(d, p_same, scfg)
            scorer_info["applied"] = dict(ch)
            say(f"[scorer] {scfg['model_version']}: {sinfo['n_matched']:,} pares con p_same; grises "
                f"{ch['gray_before']:,} -> ACCEPT {ch['accept']:,}, REJECT {ch['reject']:,}, siguen GRAY "
                f"{ch['gray_after']:,} ({ch['gray_without_score']:,} sin puntuación)")
        else:
            scorer_info["applied"] = None
            say(f"[scorer] sin filas de pair_scores para {scfg['model_version']!r} "
                f"({'tabla ausente' if not sinfo['available'] else 'versión vacía'}); se sigue sin scorer")
    else:
        say("[scorer] desactivado (--no-scorer)")
    mark("scorer")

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
            "created_before": opts.created_before.isoformat() if opts.created_before is not None else None,
            "scorer": scorer_info["enabled"], "scorer_version": scfg.get("model_version"),
            "bands_version": opts.bands_cfg.get("version"), "use_labels": opts.use_labels,
            "cluster_version": opts.cluster_cfg.get("version"),
            "supplier_identity": id_version,
        },
        "supplier_identity": identity_info,
        "config": {"bands": opts.bands_cfg, "cluster": opts.cluster_cfg, "family": opts.family_cfg,
                   "arbiter": opts.arbiter_cfg, "scorer": scfg},
        "universe": {"n_products": len(cat), "n_with_visual": int(cat.has_visual.sum()), **pinfo,
                     "n_pairs": len(pt), "n_human_labels": len(labels_h),
                     "labels_by_source": labels_by_source},
        "bands_initial": bands0,
        "bands_final": bands1,
        # bands-v3 (D-330, D-331): listings with a placeholder main photo and pairs the new rules touched
        "bands_v3": None if placeholder_info is None and not opts.bands_cfg.get("price_gap_pack_aware") else {
            "placeholders": placeholder_info,
            "pairs_placeholder_photo": int((pt.placeholder_photo == 1).sum()),
            "pairs_pack_signal": int(pt.pack_signal.sum()),
        },
        # bands-v4 (D-380): pairs VISUAL_TITLE would have accepted and same-photo PRICE_GAP pairs sent to GRAY
        "bands_v4": None if not opts.bands_cfg.get("price_gap_same_photo_needs_text") else {
            "pairs_combo_signal": int(pt.combo_signal.sum()),
            "pairs_replica_signal": int(pt.replica_signal.sum()),
            # reasons right after the rules and the labels (bands_initial), before the judge and the scorer
            "initial_gray_visual_title": int(bands0["reason"].get(bd.R_GRAY_VISUAL_TITLE, 0)),
            "initial_gray_same_photo_price": int(bands0["reason"].get(bd.R_GRAY_SAME_PHOTO_PRICE, 0)),
        },
        "first_pass": first,
        "judge": judge_info,
        "scorer": scorer_info,
        "clusters": cluster_summary(pc, cat, part),
        "families": fam.stats,
        "timings_s": marks,
    }
    summary["timings_s"]["total"] = round(time.perf_counter() - t0, 2)
    return BuildResult(opts, cat, pt, d, pc, fam, summary, partition=part, first_pass=first)
