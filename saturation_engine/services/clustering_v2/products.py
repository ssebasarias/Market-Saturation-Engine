"""PRODUCT level: partition + per-cluster attributes (plan-v2 phase 3, steps 3–4)."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Mapping

import numpy as np

from saturation_engine.services.saturation_metrics import competition_tier

from .agglomerative import (attach_accepted_clusters, attach_same_supplier_variants, average_linkage,
                            component_sizes, merge_must_links)
from .bands import ACCEPT, GRAY, SAME_SUPPLIER, Decisions, PairTable
from .config import CLUSTER_V1
from .data import Catalog

J_SINGLETON = "SINGLETON"
J_SAME_SUPPLIER = "SAME_SUPPLIER"  # joined only through a same-supplier near-duplicate (D-063)
_METHOD_RANK = {"HUMAN": 0, "JUDGE_VISION": 1, "JUDGE_TEXT": 2, "TITLE_EXACT": 3, "PHASH": 4, "AUTO_ACCEPT": 5,
                "SCORER": 6}
_TOKEN_RE = re.compile(r"\w+", re.UNICODE)


@dataclass
class Graph:
    """Node ids (catalog rows) of each pair; -1 when an end is outside the universe."""

    na: np.ndarray
    nb: np.ndarray

    @property
    def valid(self) -> np.ndarray:
        return (self.na >= 0) & (self.nb >= 0)

    @classmethod
    def build(cls, cat: Catalog, pt: PairTable) -> "Graph":
        return cls(cat.node_of(pt.pid_a), cat.node_of(pt.pid_b))


@dataclass
class Partition:
    labels: np.ndarray
    variant_info: dict = field(default_factory=dict)
    diag: dict = field(default_factory=dict)
    merges: list = field(default_factory=list)
    #: bands-v5 (D-511): {source label: (target label, strong edges, best weight)} of the accepted attach step
    attach_info: dict = field(default_factory=dict)


def attach_config(cluster_cfg: Mapping, bands_cfg: Mapping | None) -> dict | None:
    """The ``attach_accepted`` settings of a build (cluster config first, then the bands config; None = off)."""
    att = cluster_cfg.get("attach_accepted") if cluster_cfg else None
    if att is None and bands_cfg:
        att = bands_cfg.get("attach_accepted")
    return dict(att) if att else None


def must_link_mask(d: Decisions, ok: np.ndarray, ml: Mapping) -> np.ndarray:
    """Pairs that are must-links (D-526): trusted labels SAME/VARIANT (``HUMAN_SAME`` for HUMAN and CLAUDE,
    ``HUMAN_VARIANT`` between two listings of one supplier) and judge SAME verdicts (``JUDGE_SAME``)."""
    return ok & np.isin(d.band, [ACCEPT, SAME_SUPPLIER]) & np.isin(d.reason.astype(str), list(ml["reasons"]))


def cluster_products(cat: Catalog, pt: PairTable, d: Decisions, g: Graph | None = None,
                     cfg: Mapping = CLUSTER_V1) -> Partition:
    """Average-linkage over ACCEPT + SAME_SUPPLIER edges with vetoes, then variants.

    Options (all off in ``CLUSTER_V1``; D-525…D-529): ``must_link`` — the two ends of every trusted SAME label and
    judge SAME verdict end in one cluster (``mode`` ``"pre"``: they are the groups the linkage starts from; ``"post"``:
    their clusters are merged after the linkage), respecting vetoes and ``max_size``; ``linkage.denominator`` —
    ``"observed"`` averages over the observed pairs (edges + pairs of ``linkage.observed_bands``, weight 0) instead of
    all ``|A|·|B|`` pairs, with ``linkage.min_coverage``.
    """
    g = g or Graph.build(cat, pt)
    ok = g.valid
    edge = ok & np.isin(d.band, [ACCEPT, SAME_SUPPLIER]) & (d.weight > 0)
    veto = ok & d.veto
    ml = cfg.get("must_link")
    ml_mode = (ml or {}).get("mode", "post")
    if ml_mode not in ("pre", "post"):
        raise ValueError(f"must_link.mode must be 'pre' or 'post', got {ml_mode!r}")
    mlm = must_link_mask(d, ok, ml) if ml else np.zeros(len(d), dtype=bool)
    if ml and ml.get("exclude_from_linkage"):
        # D-526: a label edge weighs 0.95 (judge 0.90), above most automatic edges, so the average linkage merges its
        # two listings first and may pull them out of their own clusters; left out of the linkage, the must-link
        # merges the two clusters the other edges built
        edge = edge & ~mlm
    ml_info: dict = {}
    init = None
    if ml and ml_mode == "pre":
        init, ml_info = merge_must_links(np.arange(len(cat), dtype=np.int64), g.na[mlm], g.nb[mlm], d.weight[mlm],
                                         veto_i=g.na[veto], veto_j=g.nb[veto], max_size=cfg.get("max_size"))
    lk = cfg.get("linkage") or {}
    link_kw: dict = {}
    if lk.get("denominator", "all") != "all":
        om = ok & ~edge & np.isin(d.band, list(lk.get("observed_bands", ["REJECT", "GRAY"])))
        link_kw = {"denominator": lk["denominator"], "obs_i": g.na[om], "obs_j": g.nb[om],
                   "min_coverage": float(lk.get("min_coverage", 0.0))}
    res = average_linkage(
        len(cat), g.na[edge], g.nb[edge], d.weight[edge], float(cfg["cut"]),
        veto_i=g.na[veto], veto_j=g.nb[veto], max_size=cfg.get("max_size"),
        tighten_step=cfg.get("tighten_step", 0.01),
        init_labels=init, tighten_keeps_init=init is not None, **link_kw,
    )
    labels = res.labels
    if ml and ml_mode == "post":
        labels, ml_info = merge_must_links(labels, g.na[mlm], g.nb[mlm], d.weight[mlm],
                                           veto_i=g.na[veto], veto_j=g.nb[veto], max_size=cfg.get("max_size"))
    info: dict = {}
    if cfg.get("variant_attach", True):
        # weight 0 = not a variant link (bands-v2 SAME_SUPPLIER_MODEL_CODE; in bands-v1 fused >= 0.92 implies w > 0)
        ss = ok & (d.band == SAME_SUPPLIER) & (d.weight > 0)
        labels, info = attach_same_supplier_variants(
            labels, cat.suppliers, g.na[ss], g.nb[ss], d.fused[ss], min_fused=float(cfg["variant_min_fused"]),
            veto_i=g.na[veto], veto_j=g.nb[veto], max_size=cfg.get("max_size"),
        )
    attach_info: dict = {}
    att = attach_config(cfg, d.cfg)
    if att:
        # bands-v5 (D-511): a small cluster whose strong ACCEPT edges point to one cluster joins it (the average
        # linkage leaves it out whenever the target has more members than accepted edges to it)
        strong = ok & (d.band == ACCEPT) & ~d.same_supplier & np.isin(d.reason.astype(str), list(att["reasons"]))
        labels, attach_info = attach_accepted_clusters(
            labels, g.na[strong], g.nb[strong], d.weight[strong],
            max_source_size=int(att.get("max_source_size", 1)),
            min_member_share=float(att.get("min_member_share", 0.5)),
            veto_i=g.na[veto], veto_j=g.nb[veto], max_size=cfg.get("max_size"),
        )
    acc = ok & (d.band == ACCEPT)
    comp = component_sizes(len(cat), g.na[acc], g.nb[acc])
    diag = {
        "n_edges_accept": int(acc.sum()),
        "n_edges_same_supplier": int((ok & (d.band == SAME_SUPPLIER) & (d.weight > 0)).sum()),
        "n_veto_pairs": int(veto.sum()),
        "n_merges": len(res.merges),
        "n_veto_blocked": res.n_veto_blocked,
        "tightened": res.tightened,
        "n_variant_attached": sum(1 for v in info.values() if v[0] == "attach"),
        "n_variant_grouped": sum(1 for v in info.values() if v[0] == "group"),
        "n_attached_accepted": len(attach_info),
        # D-526 / D-527: must-links (pairs, merged, already together, blocked by a veto or the size cap) and linkage
        "must_link": ({"mode": ml_mode, "reasons": list(ml["reasons"]),
                       "exclude_from_linkage": bool(ml.get("exclude_from_linkage")), **ml_info} if ml else None),
        "linkage": {"denominator": lk.get("denominator", "all"), "observed_bands": lk.get("observed_bands"),
                    "min_coverage": lk.get("min_coverage")} if lk else {"denominator": "all"},
        "accept_graph_max_component": int(comp.max()) if len(comp) else 0,
        "accept_graph_components_over_alarm": int((comp > cfg.get("component_alarm", 50)).sum()),
    }
    return Partition(labels=labels, variant_info=info, diag=diag, merges=res.merges, attach_info=attach_info)


# =============================================================================
# Cluster attributes
# =============================================================================
@dataclass
class ProductClusters:
    labels: np.ndarray  # cluster label per node
    members: list  # node arrays per cluster label
    join_method: np.ndarray  # object per node
    join_conf: np.ndarray  # float per node (NaN = none)
    n_suppliers: np.ndarray  # distinct supplier identities (= accounts when the catalog has no identity map)
    tier: list
    rep_node: np.ndarray
    canonical_title: list
    price_min: np.ndarray
    price_median: np.ndarray
    price_max: np.ndarray
    coherence_mean: np.ndarray
    coherence_min: np.ndarray
    pending_gray: np.ndarray  # cross-supplier GRAY pairs that could add a supplier
    judged_pairs: np.ndarray  # cross-supplier pairs with a judge verdict touching the cluster
    n_verified: list  # n_suppliers when verified by the judge, else None
    n_accounts: np.ndarray | None = None  # distinct supplier accounts (supplier_id), D-221

    def __len__(self) -> int:
        return len(self.members)


def _title_tokens(s: str) -> int:
    return len(_TOKEN_RE.findall(s or ""))


def describe_clusters(cat: Catalog, pt: PairTable, d: Decisions, part: Partition, g: Graph | None = None,
                      verified: bool = False) -> ProductClusters:
    g = g or Graph.build(cat, pt)
    labels = part.labels
    n = len(cat)
    k = int(labels.max()) + 1 if n else 0
    order = np.argsort(labels, kind="stable")
    bounds = np.searchsorted(labels[order], np.arange(k + 1))
    members = [order[bounds[c]:bounds[c + 1]] for c in range(k)]
    size = np.diff(bounds)

    ok = g.valid
    la = np.where(ok, labels[np.clip(g.na, 0, None)], -1)
    lb = np.where(ok, labels[np.clip(g.nb, 0, None)], -2)
    intra = ok & (la == lb)

    # ---- join method / confidence per node
    join = np.full(n, J_SINGLETON, dtype=object)
    conf = np.full(n, np.nan)
    wsum = np.zeros(n)
    ew = intra & (d.weight > 0)
    np.add.at(wsum, g.na[ew], d.weight[ew])
    np.add.at(wsum, g.nb[ew], d.weight[ew])
    multi = size[labels] > 1
    conf[multi] = wsum[multi] / (size[labels][multi] - 1)
    best: dict[int, tuple] = {}
    acc = intra & (d.band == ACCEPT)
    for a, b, w, jm in zip(g.na[acc].tolist(), g.nb[acc].tolist(), d.weight[acc].tolist(),
                           d.join_method[acc].tolist()):
        key = (w, -_METHOD_RANK.get(jm, 9))
        for node in (a, b):
            if node not in best or key > best[node][0]:
                best[node] = (key, jm)
    for node in np.flatnonzero(multi).tolist():
        if node in best:
            join[node] = best[node][1]
        elif node in part.variant_info:
            join[node] = J_SAME_SUPPLIER
            conf[node] = part.variant_info[node][1]
        else:
            # member of a multi-member cluster without its own accepted edge: it came in
            # through the cluster average (e.g. only same-supplier edges) -> weakest method
            join[node] = J_SAME_SUPPLIER
    # ---- suppliers per cluster (active sellable listings): identities (supplier_groups, D-221) and accounts
    idents = cat.identities if cat.identities is not None else cat.suppliers
    sup_ok = (cat.suppliers >= 0) & cat.sellable
    lab_sup = np.unique(labels[sup_ok] * np.int64(10**9) + idents[sup_ok])
    n_sup = np.bincount((lab_sup // np.int64(10**9)).astype(np.int64), minlength=k)
    lab_acc = np.unique(labels[sup_ok] * np.int64(10**9) + cat.suppliers[sup_ok])
    n_acc = np.bincount((lab_acc // np.int64(10**9)).astype(np.int64), minlength=k)
    tiers = [competition_tier(int(x)) for x in n_sup.tolist()]
    # ---- coherence: fused over intra-cluster cross-supplier pairs
    coh_m = np.full(k, np.nan)
    coh_min = np.full(k, np.nan)
    cm = intra & ~d.same_supplier & ~np.isnan(d.fused)
    if cm.any():
        cl = la[cm]
        f = d.fused[cm]
        cnt = np.bincount(cl, minlength=k)
        s = np.bincount(cl, weights=f, minlength=k)
        has = cnt > 0
        coh_m[has] = s[has] / cnt[has]
        mins = np.full(k, np.inf)
        np.minimum.at(mins, cl, f)
        coh_min[has] = mins[has]
    # ---- pairs the judge looked at, per cluster (either side)
    judged_m = ok & ~d.same_supplier & np.array([r is not None for r in d.judge_relation], dtype=bool)
    judged = np.zeros(k, dtype=np.int64)
    if judged_m.any():
        other = judged_m & (la != lb)
        judged += np.bincount(la[judged_m], minlength=k) + np.bincount(lb[other], minlength=k)
    # ---- pending gray pairs that could add a supplier (identity) to each cluster
    gray = ok & (d.band == GRAY) & ~d.same_supplier & (la != lb)
    pending = np.zeros(k, dtype=np.int64)
    if gray.any():
        enc = set(lab_sup.tolist())
        id_a = np.where(pt.supplier_a[gray] >= 0, idents[g.na[gray]], -1)
        id_b = np.where(pt.supplier_b[gray] >= 0, idents[g.nb[gray]], -1)
        for lab, osup in ((la[gray], id_b), (lb[gray], id_a)):
            key = lab * np.int64(10**9) + osup
            new = ~np.isin(key, np.fromiter(enc, dtype=np.int64, count=len(enc))) & (osup >= 0)
            pending += np.bincount(lab[new], minlength=k)
    # ---- representative, titles, prices
    has_img = cat.has_visual * 2.0 + cat.has_image_url * 1.0 + np.minimum(cat.n_images, 5) / 5 * 0.5
    tok = np.array([min(_title_tokens(t), 10) / 10 for t in cat.title_clean.tolist()])
    rep_score = has_img + tok + np.nan_to_num(conf, nan=0.0)
    rep = np.zeros(k, dtype=np.int64)
    titles, pmin, pmed, pmax = [], np.full(k, np.nan), np.full(k, np.nan), np.full(k, np.nan)
    n_verified = []
    for c, mem in enumerate(members):
        sc = rep_score[mem]
        best_i = mem[np.lexsort((cat.pids[mem], -sc))[0]]
        rep[c] = best_i
        titles.append((cat.title_clean[best_i] or cat.title[best_i] or "").strip() or None)
        pr = cat.price[mem]
        pr = pr[~np.isnan(pr)]
        if len(pr):
            pmin[c], pmed[c], pmax[c] = pr.min(), float(np.median(pr)), pr.max()
        # D-067: verified = the judge looked at >= 1 of its doubtful pairs and none is pending
        n_verified.append(int(n_sup[c]) if verified and judged[c] > 0 and pending[c] == 0 else None)
    return ProductClusters(
        labels=labels, members=members, join_method=join, join_conf=conf, n_suppliers=n_sup, tier=tiers,
        rep_node=rep, canonical_title=titles, price_min=pmin, price_median=pmed, price_max=pmax,
        coherence_mean=coh_m, coherence_min=coh_min, pending_gray=pending, judged_pairs=judged,
        n_verified=n_verified, n_accounts=n_acc,
    )


def cluster_summary(pc: ProductClusters, cat: Catalog, part: Partition) -> dict:
    """Size / supplier / tier distributions, purity and diagnostics of a PRODUCT partition."""
    sizes = np.array([len(m) for m in pc.members])
    nsup = pc.n_suppliers
    multi = sizes > 1

    def hist(values, edges, labels_):
        out = {}
        for lab, (lo, hi) in zip(labels_, edges):
            out[lab] = int(((values >= lo) & (values <= hi)).sum())
        return out

    size_edges = [(1, 1), (2, 2), (3, 3), (4, 5), (6, 10), (11, 20), (21, 50), (51, 100), (101, 200), (201, 10**9)]
    size_labels = ["1", "2", "3", "4-5", "6-10", "11-20", "21-50", "51-100", "101-200", ">200"]
    sup_edges = [(0, 0), (1, 1), (2, 2), (3, 5), (6, 10), (11, 20), (21, 10**9)]
    sup_labels = ["0", "1", "2", "3-5", "6-10", "11-20", ">20"]
    # purity: multi-member clusters in which no supplier repeats; listings per supplier
    pure = 0
    lps = []
    for c in np.flatnonzero(multi).tolist():
        s = cat.suppliers[pc.members[c]]
        s = s[s >= 0]
        if len(s) == len(np.unique(s)):
            pure += 1
        if nsup[c]:
            lps.append(len(pc.members[c]) / nsup[c])
    tiers = {}
    tiers_products = {}
    for c, t in enumerate(pc.tier):
        tiers[t] = tiers.get(t, 0) + 1
        tiers_products[t] = tiers_products.get(t, 0) + int(sizes[c])
    methods = {}
    for m in pc.join_method.tolist():
        methods[m] = methods.get(m, 0) + 1
    return {
        "n_products": int(len(cat)),
        "n_clusters": int(len(sizes)),
        "n_singletons": int((sizes == 1).sum()),
        "n_multi_member": int(multi.sum()),
        "n_multi_supplier": int((nsup >= 2).sum()),
        "products_in_multi_supplier": int(sizes[nsup >= 2].sum()),
        "max_size": int(sizes.max()) if len(sizes) else 0,
        "p99_size_multi": float(np.percentile(sizes[multi], 99)) if multi.any() else 0.0,
        "max_suppliers": int(nsup.max()) if len(nsup) else 0,
        "size_hist": hist(sizes, size_edges, size_labels),
        "suppliers_hist": hist(nsup, sup_edges, sup_labels),
        "tier_clusters": tiers,
        "tier_products": tiers_products,
        "purity_multi": round(pure / max(1, int(multi.sum())), 4),
        "listings_per_supplier_multi": round(float(np.mean(lps)), 3) if lps else None,
        "join_methods_nodes": methods,
        "coherence_mean_median": float(np.nanmedian(pc.coherence_mean)) if np.isfinite(pc.coherence_mean).any() else None,
        "coherence_min_p10": float(np.nanpercentile(pc.coherence_min, 10)) if np.isfinite(pc.coherence_min).any() else None,
        "clusters_le2_suppliers": int((nsup <= 2).sum()),
        # supplier identities (D-221): clusters whose accounts are fewer identities, and those that reach <= 2
        "supplier_identity_version": cat.identity_version,
        "clusters_fewer_identities_than_accounts": int((pc.n_accounts > nsup).sum()) if pc.n_accounts is not None else 0,
        "clusters_le2_only_by_identity": int(((pc.n_accounts > 2) & (nsup <= 2)).sum()) if pc.n_accounts is not None else 0,
        "clusters_le2_with_pending_gray": int(((nsup <= 2) & (pc.pending_gray > 0)).sum()),
        "n_verified": int(sum(v is not None for v in pc.n_verified)),
        "clusters_with_judged_pairs": int((pc.judged_pairs > 0).sum()),
        "clusters_without_pending_gray": int((pc.pending_gray == 0).sum()),
        "partition": part.diag,
    }
