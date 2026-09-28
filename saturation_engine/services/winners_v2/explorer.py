"""Saturation explorer ``sat-v1``: P(S ≤ m) for m = 1…4 suppliers, one view per m, and the value gate on every
cluster with k ≤ 4 (proposal of the agente-ui-filtros, D-420…D-429; ``docs/winners-v2.md`` §14).

The owner's rule is "winner ⇔ S ≤ 2" but "few suppliers" is relative: some dropshippers accept 2, others 3 or 4. The
generative model of winners v2 (``stats``) already gives the whole posterior ``P(S | data)`` of every PRODUCT cluster;
the explorer reads it at ``m`` = 1, 2, 3, 4 instead of only at 2. Nothing of v1 changes: ``p_low_saturation``,
``is_candidate``, ``rank``, ``winner_score``, ``verification_status`` and the ranking-v2 columns stay as written.

Per cluster (pure, :func:`select_views`):

* ``p_le[m] = P(S ≤ m | data)`` (``stats.p_le``; ``p_le[2] == p_low_saturation``) and the 90 % equal-tailed
  credible interval of ``S`` (``stats.s_credible_interval``).
* **Eligible for m**: the v1 eligibility (≥ 1 sellable supplier, ``min_listings``, a sale price ≥ 1,000 COP) with the
  threshold ``m`` instead of 2: ``k ≤ m`` and not *rejected for m* (confirmed duplicates push it past ``m``:
  ``k + judged_same ≥ m + 1``; for m = 2 this is the v1 ``REJECTED``).
* **Selected for m**: the same Bayesian FDR as v1 (``stats.bayes_fdr_select``, α and the local cap ``lfdr ≤ 2α``) over
  the eligible clusters with ``p = p_le[m]``. For m = 2 the selection **is** the v1 one (``is_candidate``): the tester's
  list is the m = 2 view by construction.
* **View m** = clusters selected for some ``j ≤ m`` (``view_m`` = the smallest such ``j``): the views are nested, so
  "≤ 3 suppliers" always contains every product of "≤ 1" and "≤ 2". The expected share of false entries of the view
  under the "S ≤ m" hypothesis (mean ``1 − p_le[m]`` over the view) is reported (``view_fdr``).

Value (``ranking`` gate of the build's ranking version): every cluster with 1 ≤ k ≤ 4 gets ``gate_failed`` and the
values the gate looked at, so the margin / price filters and "no trinkets" work in every view; a candidate that the
ranking already evaluated keeps that evaluation (``ranking_breakdown``), so the m = 2 deliverables are the build's
``is_deliverable`` ones. ``value_score = margin_bucket/10 + established/100 + margin_fraction/10⁴`` is the
m-independent part of ``winner_score_v2``; the explorer order for m is ``band(p_le[m]) + value_score`` (§12.3).

Two ways to compute ``p_le``:

1. ``score_winners_v2 --explorer``: from the posterior of the scoring run itself (new builds; exact).
2. ``score_winners_v2 --explorer-only`` on a build already scored (no rescoring): the posterior is rebuilt from the
   persisted ``breakdown`` (k, ρ, λ, prior, π, support and the pending units ``(q, size)``), which reproduces the
   scoring snapshot. ``breakdown.pending.units`` keeps at most 10 units; for a cluster with more, the stored units give
   an **upper bound** of ``P(S ≤ m)`` (the missing units can only add suppliers). A truncated cluster whose bound could
   still enter a view is **re-scored** with the evidence of today and the build's pinned parameters (prior, λ, q tiers,
   π, recalibration); the others keep the bound (flagged ``p_source = upper_bound``: they are in no view).
"""

from __future__ import annotations

import math
import statistics
from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field

from django.db import connection, transaction

from saturation_engine.services.saturation_metrics import ELIGIBLE_LISTING_KINDS

from . import ranking as rk
from . import stats as st

EXPLORER_VERSION = "sat-v1"
#: Maximum numbers of suppliers the explorer offers (the owner: "some say 2, others 3, others 4").
M_VALUES: tuple[int, ...] = (1, 2, 3, 4)
K_MAX = max(M_VALUES)
#: Gate used when the build was never ranked (the ranking of ``cv2.7``, D-332).
DEFAULT_GATE = rk.RANKING_V2M

SRC_POSTERIOR = "posterior"        # the scoring run's posterior
SRC_BREAKDOWN = "breakdown"        # rebuilt from the persisted breakdown (every pending unit stored): exact
SRC_RELOADED = "reloaded"          # truncated units, re-scored with today's evidence and the build's parameters
SRC_UPPER_BOUND = "upper_bound"    # truncated units, bound only (the cluster cannot enter any view)

EXPLORER_FIELDS = ["p_le1", "p_le2", "p_le3", "p_le4", "sat_view_m", "gate_passed", "value_sale_price",
                   "value_margin_abs", "value_margin_rel", "value_score", "demand_users", "demand_units",
                   "explorer_version", "explorer_breakdown"]


# ── per-cluster input / output ────────────────────────────────────────────────
@dataclass
class ExplorerRow:
    cluster_id: int
    k: int
    p_le: dict[int, float | None]
    s_ci90: tuple[int, int] | None = None
    n_judged_same: int = 0
    base_reason: str | None = None  # not eligible for any m (v1 reasons except "k > 2" and REJECTED)
    is_candidate: bool = False  # the v1 selection = the m = 2 selection
    p_source: str = SRC_POSTERIOR
    extra: dict = field(default_factory=dict)  # provenance of p (stored p_low, drift of a reloaded cluster…)
    # outputs of select_views
    eligible: dict[int, str | None] = field(default_factory=dict)  # m -> None (eligible) or the reason
    selected: list[int] = field(default_factory=list)
    view_m: int | None = None
    # value (attach_value)
    gate_failed: list[str] | None = None
    gate_source: str | None = None
    values: dict | None = None
    order: dict | None = None
    value_score: float | None = None
    # demand hint (attach_demand, D-425): dropshippers with the product in a private inventory and the units that left
    # those inventories; an indication, not sales (semantics inferred, H-414)
    demand_users: int | None = None
    demand_units: float | None = None
    demand_entries: int | None = None
    title: str | None = None  # canonical title (reports only; not persisted)

    @property
    def gate_passed(self) -> bool | None:
        return None if self.gate_failed is None else not self.gate_failed

    def score_m(self, m: int, lfdr_edges: Sequence[float]) -> float | None:
        """Explorer order key for view ``m``: risk band of ``1 − P(S ≤ m)`` + ``value_score`` (winner_score_v2 form)."""
        p = self.p_le.get(m)
        if p is None:
            return None
        return round(rk.lfdr_band(p, lfdr_edges) + (self.value_score or 0.0), 9)


def eligibility(row: ExplorerRow, m: int, *, allow_bound: bool = False) -> str | None:
    """``None`` when ``row`` is eligible for the view "≤ m suppliers", else the reason (Spanish, as v1).

    ``allow_bound``: ignore that ``p_le`` is only an upper bound (to decide which truncated clusters to re-score)."""
    if row.base_reason:
        return row.base_reason
    if row.k < 1:
        return "sin listados vendibles activos"
    if row.k > m:
        return f"{row.k} proveedores (> {m})"
    if row.k + row.n_judged_same >= m + 1:
        return f"duplicados confirmados: {row.k + row.n_judged_same} proveedores (> {m})"
    if row.p_le.get(m) is None:
        return "sin P(S ≤ m)"
    if row.p_source == SRC_UPPER_BOUND and m != 2 and not allow_bound:
        # only a bound (stored pending units truncated, not re-scored): it cannot be selected on it. m = 2 keeps the
        # build's exact P(S ≤ 2) and the v1 selection (anchor)
        return "P(S ≤ m) solo acotada (unidades pendientes truncadas)"
    return None


def select_views(rows: Sequence[ExplorerRow], *, alpha: float, lfdr_max: float,
                 anchor_m2: bool = True) -> dict:
    """Selection per ``m`` (Bayesian FDR, as v1) and nested views. Mutates ``rows``; returns the summary per m.

    ``anchor_m2``: the m = 2 selection is the stored v1 one (``is_candidate``) instead of a recomputation, so the
    tester's list and the m = 2 view are the same set even when ``p_le[2]`` was rebuilt (rounding of the stored q).
    """
    info: dict = {"alpha": alpha, "lfdr_max": lfdr_max, "anchor_m2": anchor_m2, "by_m": {}}
    for r in rows:
        r.eligible = {m: eligibility(r, m) for m in M_VALUES}
        r.selected = []
    for m in M_VALUES:
        elig = [r for r in rows if r.eligible[m] is None]
        if m == 2 and anchor_m2:
            chosen = [r for r in rows if r.is_candidate]
            ps = [r.p_le[2] for r in chosen if r.p_le.get(2) is not None]
            sel_info = {"n_eligible": len(elig), "n_selected": len(chosen), "anchored_to": "is_candidate",
                        "set_fdr": round(statistics.fmean(1.0 - p for p in ps), 6) if ps else 0.0,
                        "p_cutoff": round(min(ps), 6) if ps else None,
                        "selected_not_eligible": sum(1 for r in chosen if r.eligible[2] is not None)}
        else:
            fdr = st.bayes_fdr_select([r.p_le[m] for r in elig], alpha=alpha, lfdr_max=lfdr_max)
            chosen = [r for r, s in zip(elig, fdr.selected) if s]
            sel_info = {"n_eligible": len(elig), "n_selected": fdr.n_selected, "set_fdr": round(fdr.fdr, 6),
                        "p_cutoff": None if fdr.p_cutoff is None else round(fdr.p_cutoff, 6)}
        for r in chosen:
            r.selected.append(m)
        info["by_m"][m] = sel_info
    for r in rows:
        r.view_m = min(r.selected) if r.selected else None
    for m in M_VALUES:
        view = [r for r in rows if r.view_m is not None and r.view_m <= m]
        ps = [r.p_le[m] for r in view if r.p_le.get(m) is not None]
        by_k = Counter(r.k for r in view)
        info["by_m"][m].update({
            "view": len(view),
            "view_fdr": round(statistics.fmean(1.0 - p for p in ps), 6) if ps else 0.0,
            "view_min_p": round(min(ps), 6) if ps else None,
            "view_by_k": {int(k): n for k, n in sorted(by_k.items())},
            "added_by_nesting": sum(1 for r in view if m not in r.selected),
        })
    return info


# ── value gate on every cluster with k ≤ 4 ────────────────────────────────────
def _value_score(order: Mapping | None) -> float | None:
    """The m-independent part of ``winner_score_v2``: value bucket/10 + established/100 + value fraction/10⁴. The
    value term is the margin (ranking-v2…v3) or the price position (ranking-v4, ``value_bucket``/``value_fraction``;
    D-472 (a))."""
    if not order:
        return None
    if "value_bucket" in order:
        bucket, frac = order.get("value_bucket"), order.get("value_fraction")
    else:
        bucket, frac = order.get("margin_bucket"), order.get("margin_fraction")
    return round(float(bucket or 0) / 10.0 + float(order.get("established") or 0) / 100.0
                 + float(frac or 0.0) / 10**4, 9)


#: ranking-v4 order parts (D-472 (a)); only copied when present, so older gates keep their exact breakdown
_ORDER_KEYS_V4 = ("value", "value_bucket", "value_fraction", "price_position", "position_known", "position_bucket",
                  "n_peers", "peer_cost_median", "price_ratio")


def _order_parts(order: Mapping) -> dict:
    keep = ("margin_bounded", "margin_bucket", "margin_fraction", "established", "signals")
    out = {k: order.get(k) for k in keep}
    out.update({k: order[k] for k in _ORDER_KEYS_V4 if k in order})
    return out


GATE_VALUE_KEYS = ("sale_price", "suggested_price", "margin_rel", "margin_abs", "markup", "stock_total",
                   "photo_status", "n_listings", "max_variations", "max_photos", "supplier_verified", "image_url")
#: ranking-v4 gate values (price peers, D-502); only copied when present (``ranking.gate_values`` omits them for
#: the other rankings and omits ``price_position`` without enough peers)
GATE_VALUE_KEYS_V4 = ("n_peers", "peer_cost_median", "peer_cost_p25", "peer_cost_p75", "price_position",
                      "price_ratio")


def _gate_value_subset(vals: Mapping) -> dict:
    out = {k: vals.get(k) for k in GATE_VALUE_KEYS}
    out.update({k: vals[k] for k in GATE_VALUE_KEYS_V4 if k in vals})
    return out


def attach_value(rows: Sequence[ExplorerRow], ranking_cfg: Mapping, *,
                 stored: Mapping[int, Mapping] | None = None,
                 features_loader: Callable[[list[int]], Mapping[int, rk.ValueFeatures]] | None = None,
                 chunk: int = 5000, progress: Callable[[str], None] | None = None) -> dict:
    """Gate + value order parts for every row with ``1 ≤ k ≤ K_MAX``. Mutates ``rows``.

    ``stored`` = ``{cluster_id: ranking_breakdown}`` of the build: a candidate whose ranking already evaluated the gate
    keeps it (same values the ranking used, so the m = 2 deliverables are the build's ``is_deliverable``). The other
    clusters are evaluated now with ``features_loader`` (``ranking.load_value_features``, in chunks)."""
    say = progress or (lambda msg: None)
    todo: list[int] = []
    by_id = {r.cluster_id: r for r in rows}
    reused = 0
    for r in rows:
        if not 1 <= r.k <= K_MAX:
            continue
        rb = (stored or {}).get(r.cluster_id) or {}
        gate, order = rb.get("gate") or {}, rb.get("order") or {}
        if rb.get("candidate") and "failed" in gate and gate.get("values") is not None and order:
            r.gate_failed = list(gate["failed"])
            r.values = _gate_value_subset(gate["values"])
            r.order = _order_parts(order)
            r.value_score = _value_score(order)
            r.gate_source = f"ranking_breakdown:{rb.get('version')}"
            reused += 1
        else:
            todo.append(r.cluster_id)
    computed = missing = 0
    if todo and features_loader is not None:
        for i in range(0, len(todo), chunk):
            ids = todo[i: i + chunk]
            feats = features_loader(ids)
            for cid in ids:
                r = by_id[cid]
                f = feats.get(cid)
                if f is None:
                    r.gate_failed, r.gate_source = [rk.REASON_KIND], "computed:no_members"
                    missing += 1
                    continue
                r.gate_failed = rk.value_gate(f, ranking_cfg)
                _score, parts = rk.order_key(None, f, ranking_cfg)
                r.values = _gate_value_subset(rk.gate_values(f))
                r.order = _order_parts(parts)
                r.value_score = _value_score(parts)
                r.gate_source = f"computed:{ranking_cfg['version']}"
                computed += 1
            say(f"value gate: {min(i + chunk, len(todo)):,}/{len(todo):,} clusters evaluated")
    return {"reused_from_ranking": reused, "computed": computed, "no_members": missing,
            "not_evaluated": len(todo) - computed - missing, "ranking_version": ranking_cfg["version"]}


def attach_demand(rows: Sequence[ExplorerRow], build: str) -> dict:
    """Private-inventory demand hint per cluster (D-425): over the sellable listings of each cluster with
    ``1 ≤ k ≤ K_MAX``, distinct Dropi users (other than the listing's supplier) holding the product in a private
    inventory and the units that left those inventories (``tester_export.summarize_private_inventory``: ``rotation`` =
    Σ max(last_quantity_separed − stock, 0)). Only counts are kept; users never leave the database. Read-only.

    Many users with a private inventory is also more competition **between dropshippers** (not suppliers): the UI
    says so."""
    from . import tester_export as te

    by_id = {r.cluster_id: r for r in rows if 1 <= r.k <= K_MAX}
    for r in by_id.values():
        r.demand_users, r.demand_units, r.demand_entries = 0, 0.0, 0
    if not by_id:
        return {"clusters_with_demand": 0}
    acc: dict[int, "te.PrivateInventory"] = {}
    import json

    for cid, sup, entries in _rows(
        """SELECT m.cluster_id, p.supplier_id, p.raw_data->'private_product_inventories'
           FROM cluster_membership_v2 m
           JOIN clusters_v2 c ON c.cluster_id = m.cluster_id
           JOIN products p ON p.product_id = m.product_id
           WHERE c.build_version = %s AND c.level = 'PRODUCT' AND m.level = 'PRODUCT'
             AND p.is_active AND p.listing_kind = ANY(%s) AND p.supplier_id IS NOT NULL
             AND jsonb_typeof(p.raw_data->'private_product_inventories') = 'array'
             AND jsonb_array_length(p.raw_data->'private_product_inventories') > 0""",
        [build, list(ELIGIBLE_LISTING_KINDS)],
    ):
        cid = int(cid)
        if cid not in by_id:
            continue
        if isinstance(entries, (str, bytes, bytearray)):
            entries = json.loads(entries)
        inv = te.summarize_private_inventory(entries, None if sup is None else int(sup))
        acc[cid] = acc.get(cid, te.EMPTY_PRIVATE) + inv
    for cid, inv in acc.items():
        r = by_id[cid]
        r.demand_users, r.demand_units, r.demand_entries = inv.n_users, float(inv.rotation), inv.entries
    with_users = [r for r in by_id.values() if r.demand_users]
    return {"clusters_with_demand": len(with_users),
            "clusters_with_rotation": sum(1 for r in with_users if (r.demand_units or 0) > 0)}


# ── summary / report ─────────────────────────────────────────────────────────
def summarize(rows: Sequence[ExplorerRow], views: Mapping, lfdr_edges: Sequence[float], *, top: int = 10) -> dict:
    """Counts per m (view, deliverable = view ∧ gate, by k) and the top of each view / of what each m adds."""
    out = {"version": EXPLORER_VERSION, "views": views, "by_m": {},
           "p_source": dict(Counter(r.p_source for r in rows if 1 <= r.k <= K_MAX))}
    for m in M_VALUES:
        view = [r for r in rows if r.view_m is not None and r.view_m <= m]
        deliv = [r for r in view if r.gate_passed]
        new = [r for r in deliv if r.view_m == m]
        key = (lambda r: (-(r.score_m(m, lfdr_edges) or 0.0), -(r.p_le.get(m) or 0.0), r.cluster_id))
        out["by_m"][m] = {
            "view": len(view), "deliverable": len(deliv),
            "deliverable_with_demand": sum(1 for r in deliv if r.demand_users),
            "deliverable_by_k": {int(k): n for k, n in sorted(Counter(r.k for r in deliv).items())},
            "deliverable_new_at_m": len(new),
            "gate_failed": dict(sorted(Counter(x for r in view for x in (r.gate_failed or [])).items())),
            "top": [_brief(r, m, lfdr_edges) for r in sorted(deliv, key=key)[:top]],
            "top_new_at_m": [_brief(r, m, lfdr_edges) for r in sorted(new, key=key)[:top]],
        }
    return out


def _brief(r: ExplorerRow, m: int, lfdr_edges: Sequence[float]) -> dict:
    v = r.values or {}
    return {"cluster_id": r.cluster_id, "title": r.title, "k": r.k, "s_ci90": list(r.s_ci90) if r.s_ci90 else None,
            "p_le_m": None if r.p_le.get(m) is None else round(r.p_le[m], 4), "view_m": r.view_m,
            "score_m": r.score_m(m, lfdr_edges), "sale_price": v.get("sale_price"),
            "suggested_price": v.get("suggested_price"), "margin_abs": v.get("margin_abs"),
            "margin_rel": v.get("margin_rel"), "stock": v.get("stock_total"), "demand_users": r.demand_users,
            "price_position": v.get("price_position"), "peer_cost_median": v.get("peer_cost_median"),
            "demand_units": r.demand_units, "p_source": r.p_source}


def registry_summary(explorer_summary: Mapping) -> dict:
    """Compact explorer figures for ``build_registry.summary["explorer"]`` (no top lists)."""
    by_m = explorer_summary.get("by_m") or {}
    views = (explorer_summary.get("views") or {}).get("by_m") or {}
    return {
        "version": explorer_summary.get("version"),
        "by_m": {str(m): {"view": (by_m.get(m) or {}).get("view"), "deliverable": (by_m.get(m) or {}).get("deliverable"),
                          "selected": (views.get(m) or {}).get("n_selected"),
                          "view_fdr": (views.get(m) or {}).get("view_fdr")} for m in M_VALUES},
        "p_source": explorer_summary.get("p_source"),
        "gate": {k: v for k, v in (explorer_summary.get("gate") or {}).items() if k != "timing_s"},
        "demand": explorer_summary.get("demand"),
    }


# ── posterior from a persisted breakdown (``--explorer-only``) ────────────────
@dataclass(frozen=True)
class StoredModel:
    """The build-level parameters of a persisted scoring run (``breakdown.params``)."""

    prior: st.Prior
    pi: float
    smax: int
    error_model: str
    params: dict

    @classmethod
    def from_params(cls, params: Mapping) -> "StoredModel":
        pr = params["prior"]
        if pr.get("form", "").startswith("explicit") or pr.get("r") is None:
            prior = st.Prior.from_pmf(pr["pmf"])
        else:
            prior = st.Prior(r=float(pr["r"]), mu=float(pr["mu"]), method=pr.get("method", "stored"))
        return cls(prior=prior, pi=float(params["pi"]), smax=int(params["smax"]),
                   error_model=str(params.get("error_model") or "explicit"), params=dict(params))


def posterior_from_breakdown(bd: Mapping, model: StoredModel) -> tuple[st.Posterior | None, bool]:
    """``(posterior, complete)`` rebuilt from a winner's ``breakdown`` (``None`` for k < 1).

    ``complete`` is False when ``pending.units`` was truncated (at most 10 are stored): the posterior then omits units
    that can only add suppliers, so every ``P(S ≤ m)`` it gives is an upper bound."""
    k = int(bd.get("n_suppliers") or 0)
    if k < 1 or bd.get("rho") is None:
        return None, True
    pending = bd.get("pending") or {}
    units = pending.get("units") or []
    if model.error_model == "explicit":
        q = [float(u["q"]) for u in units if u.get("q") is not None]
        size = [int(u.get("new_suppliers") or 1) for u in units if u.get("q") is not None]
        complete = int(pending.get("pending_units") or 0) <= len(q)
    else:  # "rho" shortcut: no pending units, rho already adjusted
        q, size, complete = [], [], True
    post = st.posterior_s(k, model.prior, float(bd["rho"]), float(bd.get("lam") or 0.0), model.pi,
                          pending_q=q, pending_size=size, smax=model.smax)
    return post, complete


def row_from_stored(cluster_id: int, bd: Mapping, *, is_candidate: bool, p_low_stored: float | None,
                    model: StoredModel, cfg: Mapping, price_ok: bool | None = None) -> ExplorerRow:
    """An :class:`ExplorerRow` from a persisted winner (``--explorer-only``)."""
    k = int(bd.get("n_suppliers") or 0)
    pending = bd.get("pending") or {}
    row = ExplorerRow(cluster_id=cluster_id, k=k, p_le={m: None for m in M_VALUES},
                      n_judged_same=int(pending.get("judged_same_suppliers") or 0), is_candidate=bool(is_candidate),
                      base_reason=base_reason_from_breakdown(bd, cfg, price_ok))
    post, complete = posterior_from_breakdown(bd, model)
    if post is None:
        return row
    row.p_le = st.p_le(post, M_VALUES)
    row.s_ci90 = st.s_credible_interval(post, 0.90)
    row.p_source = SRC_BREAKDOWN if complete else SRC_UPPER_BOUND
    row.extra = {"p_low_stored": p_low_stored}
    if p_low_stored is not None:
        row.extra["p_le2_rebuilt"] = round(row.p_le[2], 6)
        if complete:
            # the stored p_low is exact (the rebuilt one differs by the rounding of the stored q): it is P(S ≤ 2)
            row.p_le[2] = float(p_low_stored)
        else:
            row.p_le[2] = min(row.p_le[2], float(p_low_stored))
    monotone(row)
    return row


def monotone(row: ExplorerRow) -> None:
    """Keep ``p_le`` non-decreasing in m (rounding of the stored q can break it by < 1e-4)."""
    prev = 0.0
    for m in M_VALUES:
        p = row.p_le.get(m)
        if p is None:
            continue
        row.p_le[m] = max(p, prev)
        prev = row.p_le[m]
    # the anchor p_le[2] is exact: an upper bound for m = 1 can never exceed it
    if row.p_le.get(1) is not None and row.p_le.get(2) is not None:
        row.p_le[1] = min(row.p_le[1], row.p_le[2])


def base_reason_from_breakdown(bd: Mapping, cfg: Mapping, price_ok: bool | None = None) -> str | None:
    """The v1 reasons that do not depend on the threshold (k < 1, min listings, implausible price).

    v1 records only the **first** reason; for k > 2 (or REJECTED) it is "k proveedores (> 2)", which hides the price
    check: ``price_ok`` (some sellable member sells at ≥ ``price_min_cop`` today, ``load_stored``) fills it."""
    if int(bd.get("n_suppliers") or 0) < 1:
        return "sin listados vendibles activos"
    if int(bd.get("n_listings_eligible") or 0) < int(cfg.get("min_listings", 1)):
        return f"menos de {cfg.get('min_listings', 1)} listados vendibles"
    reason = bd.get("ineligible_reason") or ""
    if reason.startswith("precio de venta no plausible"):
        return reason
    if price_ok is False:
        return f"precio de venta no plausible (< {float(cfg.get('price_min_cop', 1000.0)):,.0f} COP)"
    return None


# ── SQL ──────────────────────────────────────────────────────────────────────
def _rows(sql: str, params: list | None = None) -> list[tuple]:
    with connection.cursor() as cur:
        cur.execute(sql, params or [])
        return cur.fetchall()


def load_stored(build: str, *, k_max: int = K_MAX, price_min_cop: float = 1000.0,
                progress: Callable[[str], None] | None = None) -> dict:
    """The compact fields of the persisted winners of ``build`` that the explorer needs (no rescoring).

    Returns ``{"params": ..., "rows": [(cluster_id, breakdown_subset, is_candidate, p_low, ranking_breakdown,
    title, price_ok)], "params_distinct": n}``; only clusters with ``1 ≤ k ≤ k_max``. ``price_ok`` = some sellable
    member sells at ≥ ``price_min_cop`` (today's listings, like the value gate). The JSON is sliced in SQL
    so the 3.7 KB breakdowns of a 116k-cluster build are never loaded whole."""
    say = progress or (lambda msg: None)
    params = _rows(
        """SELECT w.breakdown->'params' FROM winners_v2 w JOIN clusters_v2 c ON c.cluster_id = w.cluster_id
           WHERE c.build_version = %s AND c.level = 'PRODUCT' AND w.breakdown ? 'params' LIMIT 1""", [build])
    if not params:
        raise ValueError(f"build {build!r} has no scored winners with breakdown.params")
    n_params = _rows(
        """SELECT COUNT(DISTINCT md5((w.breakdown->'params')::text)) FROM winners_v2 w
           JOIN clusters_v2 c ON c.cluster_id = w.cluster_id WHERE c.build_version = %s AND c.level = 'PRODUCT'""",
        [build])[0][0]
    rows = _rows(
        """SELECT w.cluster_id,
                  jsonb_build_object(
                      'n_suppliers', w.breakdown->'n_suppliers', 'rho', w.breakdown->'rho', 'lam', w.breakdown->'lam',
                      'n_listings_eligible', w.breakdown->'n_listings_eligible',
                      'ineligible_reason', w.breakdown->'ineligible_reason',
                      'pending', jsonb_build_object(
                          'units', w.breakdown->'pending'->'units',
                          'pending_units', w.breakdown->'pending'->'pending_units',
                          'judged_same_suppliers', w.breakdown->'pending'->'judged_same_suppliers')),
                  w.is_candidate, w.p_low_saturation,
                  CASE WHEN w.is_candidate THEN w.ranking_breakdown END,
                  c.canonical_title,
                  EXISTS (SELECT 1 FROM cluster_membership_v2 m JOIN products p ON p.product_id = m.product_id
                          WHERE m.cluster_id = w.cluster_id AND m.level = 'PRODUCT' AND p.is_active
                            AND p.listing_kind = ANY(%s) AND p.supplier_id IS NOT NULL AND p.sale_price >= %s)
           FROM winners_v2 w JOIN clusters_v2 c ON c.cluster_id = w.cluster_id
           WHERE c.build_version = %s AND c.level = 'PRODUCT' AND w.n_suppliers BETWEEN 1 AND %s
           ORDER BY w.cluster_id""",
        [list(ELIGIBLE_LISTING_KINDS), float(price_min_cop), build, int(k_max)])
    say(f"{len(rows):,} scored clusters with 1 ≤ k ≤ {k_max} read from winners_v2")
    import json

    def js(x):
        return json.loads(x) if isinstance(x, (str, bytes, bytearray)) else x

    return {"params": js(params[0][0]), "params_distinct": int(n_params),
            "rows": [(int(c), js(bd), bool(ic), p, js(rb), t, bool(ok)) for c, bd, ic, p, rb, t, ok in rows]}


def stored_ranking_version(build: str) -> str | None:
    r = _rows("SELECT ranking_version FROM winners_v2 WHERE build_version = %s AND ranking_version IS NOT NULL "
              "LIMIT 1", [build])
    return r[0][0] if r else None


# ── persistence (only the explorer columns) ──────────────────────────────────
def breakdown_for(r: ExplorerRow, views: Mapping | None = None) -> dict:
    out = {
        "version": EXPLORER_VERSION, "k": r.k, "s_ci90": list(r.s_ci90) if r.s_ci90 else None,
        "p_source": r.p_source, "selected": list(r.selected), "view_m": r.view_m,
        "not_eligible": {str(m): why for m, why in r.eligible.items() if why},
    }
    if r.extra:
        out["p"] = {k: (round(v, 6) if isinstance(v, float) else v) for k, v in r.extra.items()}
    if r.gate_failed is not None:
        out["gate"] = {"source": r.gate_source, "failed": list(r.gate_failed), "values": r.values or {}}
        out["order"] = r.order or {}
    if r.demand_entries:
        out["demand"] = {"users": r.demand_users, "entries": r.demand_entries, "units_out": r.demand_units}
    return out


def _round(x, n=6):
    return None if x is None or (isinstance(x, float) and math.isnan(x)) else round(float(x), n)


def persist_explorer(build: str, rows: Sequence[ExplorerRow], *, batch_size: int = 2000) -> dict:
    """Write ``EXPLORER_FIELDS`` of the build's ``WinnerV2`` rows; nothing else (not even ``updated_at``).

    Rows of the build not in ``rows`` (k = 0 or k > ``K_MAX``) get the columns NULL: a stale value from an earlier run
    must not survive a rescore."""
    from saturation_engine.models import WinnerV2

    by_cluster = {r.cluster_id: r for r in rows}
    written = cleared = 0
    with transaction.atomic():
        objs = list(WinnerV2.objects.filter(cluster__build_version=build).only("id", "cluster_id", *EXPLORER_FIELDS))
        for w in objs:
            r = by_cluster.get(w.cluster_id)
            if r is None:
                if w.explorer_version is not None:
                    for f in EXPLORER_FIELDS:
                        setattr(w, f, None)
                    cleared += 1
                continue
            v = r.values or {}
            w.p_le1, w.p_le2, w.p_le3, w.p_le4 = (_round(r.p_le.get(m)) for m in M_VALUES)
            w.sat_view_m = r.view_m
            w.gate_passed = r.gate_passed
            w.value_sale_price = _round(v.get("sale_price"), 2)
            w.value_margin_abs = _round(v.get("margin_abs"), 2)
            w.value_margin_rel = _round(v.get("margin_rel"), 4)
            w.value_score = _round(r.value_score, 9)
            w.demand_users = r.demand_users
            w.demand_units = _round(r.demand_units, 2)
            w.explorer_version = EXPLORER_VERSION
            w.explorer_breakdown = breakdown_for(r)
            written += 1
        WinnerV2.objects.bulk_update(objs, EXPLORER_FIELDS, batch_size=batch_size)
    return {"written": written, "cleared": cleared, "missing_rows": len(by_cluster) - written}


def clear_explorer(build: str) -> int:
    """NULL the explorer columns of a build (a rescore without ``--explorer`` invalidates them)."""
    from saturation_engine.models import WinnerV2

    return WinnerV2.objects.filter(build_version=build).exclude(explorer_version=None).update(
        **{f: None for f in EXPLORER_FIELDS})


def rows_from_scores(score_rows: Iterable, *, k_max: int = K_MAX) -> list[ExplorerRow]:
    """:class:`ExplorerRow` s from the ``ClusterScore`` rows of a scoring run (``scoring.score_build``)."""
    out = []
    for r in score_rows:
        if not 1 <= r.k <= k_max:
            continue
        reason = r.ineligible_reason
        # v1 reasons that depend on the threshold 2 are re-evaluated per m (eligibility())
        if reason and (reason.endswith("(> 2)") or reason.startswith("el juez confirmó")):
            reason = None
        if reason is None and getattr(r, "price_ok", True) is False:
            reason = "precio de venta no plausible (< 1,000 COP)"
        out.append(ExplorerRow(
            cluster_id=r.cluster_id, k=r.k, p_le=dict(r.p_le or {m: None for m in M_VALUES}),
            s_ci90=r.s_ci90, n_judged_same=len(r.evidence.judged_same_suppliers), base_reason=reason,
            is_candidate=bool(r.is_candidate), p_source=SRC_POSTERIOR, title=r.canonical_title))
    return out
