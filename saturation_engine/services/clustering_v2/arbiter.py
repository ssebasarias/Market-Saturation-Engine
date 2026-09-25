"""Prioritised LLM/VLM judge for the gray zone (plan-v2 phase 3, step 2; D-014 adjustment 2).

The gray zone has ~140k cross-supplier pairs; a local 4B model judges a few per
second at best, so the order is everything:

* class **a** – the pair touches a PRODUCT cluster (after an ACCEPT-only pass) with
  <= 2 distinct suppliers: its verdict decides whether that cluster is a winner
  candidate. Inside class a, pairs whose acceptance would *add a supplier* to such
  a cluster go first, then by fused score (desc);
* class **b** – the rest, by fused score (desc).

Pairs are grouped per *target* listing (the side in the low-supplier cluster) and
judged listwise, up to 8 candidates per prompt (research 01 §1: select > match for
7–8B models), in text mode with ``gemma3:4b``. Class-a pairs whose text verdict is
UNSURE, has confidence < 0.6, failed, or was downgraded by the judge's
consistency guard are escalated to ``qwen2.5vl:7b`` with both photos. Text and
vision run in two phases so the GPU (shared with other agents) swaps models once.

The judge service (``saturation_engine.services.pair_judge``, branch
``feat/pair-judge``) is imported lazily: when it is missing the pipeline runs in
``--no-judge`` mode and gray pairs stay undecided.
"""

from __future__ import annotations

import logging
import time
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from typing import Callable, Iterator, Mapping, Protocol

import numpy as np

from .bands import GRAY, Decisions, JudgeOutcome, PairTable, SAME_RELATIONS, verdict_band
from .config import ARBITER_V1

log = logging.getLogger(__name__)


class JudgeUnavailable(RuntimeError):
    """The judge backend cannot be used (import failed, Ollama down, model missing)."""


# =============================================================================
# Priorities
# =============================================================================
@dataclass
class GrayQueue:
    order: np.ndarray  # pair indices, highest priority first
    prio: np.ndarray  # per pair index (len = n pairs): None | "a" | "b"
    gain: np.ndarray  # bool per pair index: accepting adds a supplier to a <=2 cluster
    target_side: np.ndarray  # int8 per pair index: 0 -> pid_a is the target, 1 -> pid_b
    counts: dict = field(default_factory=dict)


def cluster_supplier_table(labels: np.ndarray, suppliers: np.ndarray, sellable: np.ndarray | None = None):
    """Per cluster label: (n distinct suppliers, first supplier, second supplier) (-1 = none).

    Only listings in ``sellable`` count (the caller passes active PRODUCT listings).
    """
    labels = np.asarray(labels, dtype=np.int64)
    k = int(labels.max()) + 1 if len(labels) else 0
    nsup = np.zeros(k, dtype=np.int64)
    s1 = np.full(k, -1, dtype=np.int64)
    s2 = np.full(k, -1, dtype=np.int64)
    ok = suppliers >= 0
    if sellable is not None:
        ok &= sellable
    pairs = np.unique(np.stack([labels[ok], suppliers[ok]], axis=1), axis=0) if ok.any() else np.zeros((0, 2), int)
    for lab, sup in pairs.tolist():
        nsup[lab] += 1
        if s1[lab] < 0:
            s1[lab] = sup
        elif s2[lab] < 0:
            s2[lab] = sup
    return nsup, s1, s2


def prioritize_gray(d: Decisions, pt: PairTable, node_of_pid: Callable[[np.ndarray], np.ndarray],
                    labels: np.ndarray, node_suppliers: np.ndarray, sellable: np.ndarray | None = None,
                    low_max: int = 2, gain_first: bool = True) -> GrayQueue:
    """Order the cross-supplier GRAY pairs by impact on winner status."""
    n = len(pt)
    prio = np.full(n, None, dtype=object)
    gain = np.zeros(n, dtype=bool)
    side = np.zeros(n, dtype=np.int8)
    gray = np.flatnonzero((d.band == GRAY) & ~d.same_supplier)
    if len(gray) == 0:
        return GrayQueue(np.zeros(0, dtype=np.int64), prio, gain, side, {"a": 0, "b": 0})
    na_node, nb_node = node_of_pid(pt.pid_a[gray]), node_of_pid(pt.pid_b[gray])
    valid = (na_node >= 0) & (nb_node >= 0)
    gray, na_node, nb_node = gray[valid], na_node[valid], nb_node[valid]
    nsup, s1, s2 = cluster_supplier_table(labels, node_suppliers, sellable)
    la, lb = labels[na_node], labels[nb_node]
    na, nb = nsup[la], nsup[lb]
    same_cluster = la == lb

    def adds(n_other, t1, t2, own1, own2):
        # does the other cluster bring a supplier that this (<= 2 suppliers) cluster lacks?
        big = n_other > low_max
        t1_new = (t1 >= 0) & (t1 != own1) & (t1 != own2)
        t2_new = (t2 >= 0) & (t2 != own1) & (t2 != own2)
        return big | t1_new | t2_new

    low_a, low_b = na <= low_max, nb <= low_max
    gain_a = low_a & adds(nb, s1[lb], s2[lb], s1[la], s2[la])
    gain_b = low_b & adds(na, s1[la], s2[la], s1[lb], s2[lb])
    is_a = (low_a | low_b) & ~same_cluster
    g = (gain_a | gain_b) & ~same_cluster
    # target = side in the low-supplier cluster (fewest suppliers); ties -> pid_a
    tside = np.where(low_a & ~low_b, 0, np.where(low_b & ~low_a, 1, np.where(nb < na, 1, 0))).astype(np.int8)
    prio[gray] = np.where(is_a, "a", "b")
    gain[gray] = g
    side[gray] = tside
    fused = np.nan_to_num(d.fused[gray], nan=0.0)
    key_class = np.where(is_a, 0, 1)
    key_gain = np.where(g, 0, 1) if gain_first else np.zeros(len(gray), dtype=np.int64)
    order = gray[np.lexsort((gray, -fused, key_gain, key_class))]
    counts = {"a": int(is_a.sum()), "b": int((~is_a).sum()), "a_gain": int((is_a & g).sum()),
              "same_cluster": int(same_cluster.sum())}
    return GrayQueue(order, prio, gain, side, counts)


# =============================================================================
# Batches (listwise)
# =============================================================================
@dataclass
class Batch:
    target: int  # product id
    items: list  # [(pair index, candidate product id)]
    prio: str


def plan_batches(q: GrayQueue, pt: PairTable, max_per_prompt: int = 8,
                 skip: set | None = None, classes: tuple | list | None = None) -> Iterator[Batch]:
    """Group the queue into (target, <= max_per_prompt candidates) batches, lazily.

    ``classes`` restricts the queue (D-015: only class "a").
    """
    skip = set(skip or ())
    allowed = set(classes) if classes else None
    incident: dict[int, list[int]] = defaultdict(list)
    order = [k for k in q.order.tolist() if allowed is None or q.prio[k] in allowed]
    for k in order:  # already in priority order
        incident[int(pt.pid_a[k])].append(k)
        incident[int(pt.pid_b[k])].append(k)
    cursor: dict[int, int] = defaultdict(int)
    done = set(skip)
    for k in order:
        if k in done:
            continue
        pa, pb = int(pt.pid_a[k]), int(pt.pid_b[k])
        target = pa if q.target_side[k] == 0 else pb
        cls = q.prio[k]
        items = []
        lst = incident[target]
        c = cursor[target]
        while c < len(lst) and lst[c] in done:
            c += 1
        cursor[target] = c
        # the triggering pair first, then the target's next pending pairs of the same class
        batch_idx = [k]
        i = c
        while i < len(lst) and len(batch_idx) < max_per_prompt:
            kk = lst[i]
            i += 1
            if kk in done or kk == k or q.prio[kk] != cls:
                continue
            batch_idx.append(kk)
        for kk in batch_idx:
            done.add(kk)
            other = int(pt.pid_b[kk]) if int(pt.pid_a[kk]) == target else int(pt.pid_a[kk])
            items.append((kk, other))
        yield Batch(target, items, cls)


# =============================================================================
# Backends
# =============================================================================
class JudgeBackend(Protocol):
    text_model: str
    vision_model: str

    def listwise(self, target: int, candidates: list[int]) -> list[JudgeOutcome]: ...

    def pair(self, a: int, b: int, mode: str) -> JudgeOutcome: ...


def outcome_from_verdict(v) -> JudgeOutcome:
    return JudgeOutcome(
        relation=v.relation, confidence=float(v.confidence or 0.0), model=v.model, mode=v.mode,
        relation_raw=v.relation_raw, guard=v.guard, cached=bool(v.cached), latency_s=v.latency_s,
        error=v.error, json_ok=bool(v.json_ok), prompt_version=getattr(v, "prompt_version", None),
        conflict=_conflict_of(v),
    )


def _conflict_of(v) -> str | None:
    """pj-v2 verdicts carry ``conflict`` (possibly empty); pj-v1 ones never asked for it (None)."""
    pv = getattr(v, "prompt_version", None) or ""
    if not str(pv).startswith("pj-v2"):
        return None
    return str(getattr(v, "conflict", "") or "")


class PairJudgeBackend:
    """Adapter over ``saturation_engine.services.pair_judge`` (feat/pair-judge)."""

    def __init__(self, text_model: str, vision_model: str, listwise: str | bool = "auto",
                 listwise_tokens: tuple[int, int] = (300, 230), listwise_timeout: float = 420.0,
                 prompt_version: str | None = None):
        try:
            from saturation_engine.services import ollama_llm, pair_judge  # noqa: F401
        except Exception as exc:  # ImportError, or the model/migration is missing
            raise JudgeUnavailable(f"pair_judge no disponible: {exc.__class__.__name__}: {exc}") from exc
        self._pj = pair_judge
        self._errors = (ollama_llm.OllamaError,)
        self.text_model = text_model
        self.vision_model = vision_model
        # qwen3:8b writes ~180 tokens per candidate; pair_judge's default budget (200 + 130·k)
        # truncates the JSON of 5+ candidates -> every verdict of the batch fails (D-066)
        self.listwise_tokens = listwise_tokens
        self.listwise_timeout = listwise_timeout
        known = getattr(pair_judge, "PROMPT_VERSIONS", (getattr(pair_judge, "PROMPT_VERSION", None),))
        if prompt_version and prompt_version not in known:
            log.warning("prompt %s no existe en pair_judge %s; se usa %s", prompt_version, known,
                        getattr(pair_judge, "PROMPT_VERSION", None))
            prompt_version = None
        self.prompt_version = prompt_version or getattr(pair_judge, "PROMPT_VERSION", None)
        self._pass_version = prompt_version is not None
        self.listwise_prompt_version = getattr(pair_judge, "LISTWISE_PROMPT_VERSION", None)
        if listwise == "auto":
            # the listwise prompt must be of the same generation as the pair prompt
            # (pj-v1 / pjl-v1); if pj-v2 lands without a pjl-v2, judge pair by pair
            self.supports_listwise = _prompt_gen(self.prompt_version) == _prompt_gen(self.listwise_prompt_version)
        else:
            self.supports_listwise = bool(listwise)

    def listwise(self, target: int, candidates: list[int]) -> list[JudgeOutcome]:
        try:
            base, per = self.listwise_tokens
            vs = self._pj.judge_listwise(target, candidates, model=self.text_model,
                                         num_predict=base + per * len(candidates), timeout=self.listwise_timeout)
        except self._errors as exc:
            raise JudgeUnavailable(str(exc)) from exc
        return [outcome_from_verdict(v) for v in vs]

    def pair(self, a: int, b: int, mode: str, signals: dict | None = None) -> JudgeOutcome:
        model = self.vision_model if mode == "vision" else self.text_model
        kw = {}
        if self._pass_version:
            kw["prompt_version"] = self.prompt_version
            if signals is not None and str(self.prompt_version).startswith("pj-v2"):
                kw["signals"] = signals
        try:
            v = self._pj.judge_pair(a, b, mode=mode, model=model, **kw)
        except self._errors as exc:
            raise JudgeUnavailable(str(exc)) from exc
        return outcome_from_verdict(v)


def _prompt_gen(version: str | None) -> str:
    """'pj-v1' -> 'v1', 'pjl-v1' -> 'v1'."""
    return (version or "").rsplit("-", 1)[-1]


def make_backend(cfg: Mapping = ARBITER_V1) -> PairJudgeBackend:
    return PairJudgeBackend(cfg["text_model"], cfg["vision_model"], cfg.get("listwise", "auto"),
                            listwise_tokens=tuple(cfg.get("listwise_num_predict", (300, 230))),
                            prompt_version=cfg.get("prompt_version"))


# =============================================================================
# Cached verdicts (pair_judgments, any model / mode)
# =============================================================================
_MODE_RANK = {"vision": 0, "text": 1, "listwise": 2}


def best_cached(rows: list[dict], trusted_models: list | tuple | None = None,
                allow_vision: bool = True,
                trusted_prompts: list | tuple | None = None) -> dict[tuple[int, int], JudgeOutcome]:
    """One verdict per pair among trusted models / prompts: vision > text > listwise, then the most recent."""
    best: dict[tuple[int, int], tuple] = {}
    trusted = set(trusted_models) if trusted_models else None
    prompts = set(trusted_prompts) if trusted_prompts else None
    for r in rows:
        if trusted is not None and r["model"] not in trusted:
            continue
        if prompts is not None and r.get("prompt_version") not in prompts:
            continue
        if r["mode"] == "vision" and not allow_vision:
            continue
        key = (int(r["pid_a"]), int(r["pid_b"]))
        ev = r.get("evidence") or {}
        out = JudgeOutcome(
            relation=r["relation"], confidence=float(r["confidence"]), model=r["model"], mode=r["mode"],
            relation_raw=ev.get("relacion_modelo") or r["relation"], guard=ev.get("regla"), cached=True,
            latency_s=r.get("latency_s"), prompt_version=r.get("prompt_version"),
            conflict=(str(ev.get("conflicto") or "") if str(r.get("prompt_version") or "").startswith("pj-v2")
                      else None),
        )
        rank = (_MODE_RANK.get(r["mode"], 9), -(r.get("created_ts") or 0.0))
        if key not in best or rank < best[key][0]:
            best[key] = (rank, out)
    return {k: v[1] for k, v in best.items()}


def usable_cached(out: JudgeOutcome, cfg: Mapping = ARBITER_V1) -> bool:
    """A cached verdict is final only if the verdict policy maps it to ACCEPT or REJECT."""
    return verdict_band(out, cfg)[0] != GRAY


# =============================================================================
# Live loop
# =============================================================================
@dataclass
class ArbiterStats:
    n_batches: int = 0
    n_text_pairs: int = 0
    n_text_listwise: int = 0
    n_text_single: int = 0
    n_vision: int = 0
    n_escalation_queued: int = 0
    n_cached_hits: int = 0
    n_failures: int = 0
    text_call_s: list = field(default_factory=list)
    text_pair_s: list = field(default_factory=list)
    vision_call_s: list = field(default_factory=list)
    relations_text: Counter = field(default_factory=Counter)
    relations_vision: Counter = field(default_factory=Counter)
    relations_final: Counter = field(default_factory=Counter)
    json_errors: Counter = field(default_factory=Counter)
    by_class: Counter = field(default_factory=Counter)
    stopped: str = "exhausted"
    vision_stopped: str = "exhausted"
    elapsed_s: float = 0.0
    text_elapsed_s: float = 0.0
    vision_elapsed_s: float = 0.0
    errors: list = field(default_factory=list)

    def as_dict(self) -> dict:
        def pct(xs, q):
            return round(float(np.percentile(xs, q)), 2) if xs else None

        return {
            "n_batches": self.n_batches, "n_text_pairs": self.n_text_pairs,
            "n_text_listwise_pairs": self.n_text_listwise, "n_text_single_pairs": self.n_text_single,
            "n_vision": self.n_vision, "n_escalation_queued": self.n_escalation_queued,
            "n_cached_hits": self.n_cached_hits, "n_failures": self.n_failures,
            "text_call_s": {"n": len(self.text_call_s),
                            "mean": round(float(np.mean(self.text_call_s)), 2) if self.text_call_s else None,
                            "p50": pct(self.text_call_s, 50), "p90": pct(self.text_call_s, 90)},
            "text_s_per_pair": {"mean": round(float(np.mean(self.text_pair_s)), 2) if self.text_pair_s else None,
                                "p50": pct(self.text_pair_s, 50), "p90": pct(self.text_pair_s, 90)},
            "vision_call_s": {"n": len(self.vision_call_s),
                              "mean": round(float(np.mean(self.vision_call_s)), 2) if self.vision_call_s else None,
                              "p50": pct(self.vision_call_s, 50), "p90": pct(self.vision_call_s, 90)},
            "relations_text": dict(self.relations_text), "relations_vision": dict(self.relations_vision),
            "relations_final": dict(self.relations_final), "by_class": dict(self.by_class),
            "json_errors": dict(self.json_errors),
            "stopped": self.stopped, "vision_stopped": self.vision_stopped,
            "elapsed_s": round(self.elapsed_s, 1), "text_elapsed_s": round(self.text_elapsed_s, 1),
            "vision_elapsed_s": round(self.vision_elapsed_s, 1), "errors": self.errors[:10],
        }


def needs_escalation(out: JudgeOutcome, cfg: Mapping) -> bool:
    if not out.json_ok or out.relation == "UNSURE":
        return True
    if out.confidence < cfg["escalate_conf_below"]:
        return True
    return bool(cfg.get("escalate_on_guard")) and out.guarded


def run_arbiter(
    batches: Iterator[Batch],
    backend: JudgeBackend,
    *,
    cfg: Mapping = ARBITER_V1,
    budget_s: float,
    max_pairs: int | None = None,
    vision_share: float = 0.35,
    clock: Callable[[], float] = time.monotonic,
    progress: Callable[[str], None] | None = None,
    signals_of: Callable[[int], dict] | None = None,
) -> tuple[dict[int, JudgeOutcome], ArbiterStats]:
    """Judge batches until the budget / pair cap runs out. Returns {pair index: outcome}."""
    st = ArbiterStats()
    verdicts: dict[int, JudgeOutcome] = {}
    escalate: list[tuple[int, int, int]] = []  # (pair index, target, candidate) in priority order
    t0 = clock()
    use_vision = bool(cfg.get("vision", True))
    text_deadline = t0 + budget_s * ((1.0 - vision_share) if use_vision else 1.0)
    deadline = t0 + budget_s
    consecutive = 0
    say = progress or (lambda msg: log.info(msg))

    # ---------------------------------------------------------------- text phase
    for batch in batches:
        now = clock()
        if now >= text_deadline:
            st.stopped = "budget"
            break
        if max_pairs is not None and st.n_text_pairs >= max_pairs:
            st.stopped = "max_pairs"
            break
        items = batch.items
        if max_pairs is not None:
            items = items[: max(0, max_pairs - st.n_text_pairs)]
        cands = [c for _, c in items]
        listwise = getattr(backend, "supports_listwise", True) and len(cands) > 1
        t_call = clock()
        outs: list[JudgeOutcome] = []
        try:
            if listwise:
                outs = backend.listwise(batch.target, cands)
                st.n_text_listwise += len(cands)
            else:
                for (k_pair, c) in items:
                    if outs and clock() >= text_deadline:
                        break
                    t_one = clock()
                    sig = signals_of(k_pair) if signals_of is not None else None
                    o = backend.pair(batch.target, c, "text", **({"signals": sig} if sig is not None else {}))
                    if not o.cached:
                        st.text_call_s.append(clock() - t_one)
                        st.text_pair_s.append(clock() - t_one)
                    outs.append(o)
                    st.n_text_single += 1
            consecutive = 0
        except JudgeUnavailable as exc:
            consecutive += 1
            st.n_failures += 1
            st.errors.append(str(exc)[:200])
            if consecutive >= cfg.get("max_consecutive_failures", 3):
                st.stopped = "unavailable"
                break
            if not outs:
                continue
        items = items[: len(outs)]
        dt = clock() - t_call
        if listwise and any(not o.cached for o in outs):
            st.text_call_s.append(dt)
            st.text_pair_s.append(dt / len(outs))
        st.n_batches += 1
        for (k, cand), out in zip(items, outs):
            st.n_text_pairs += 1
            st.n_cached_hits += int(out.cached)
            st.relations_text[out.relation if out.json_ok else "FAILED"] += 1
            if not out.json_ok:
                st.json_errors[(out.error or "?").split(":")[0][:60]] += 1
            st.by_class[batch.prio] += 1
            verdicts[k] = out
            if use_vision and batch.prio == "a" and needs_escalation(out, cfg):
                escalate.append((k, batch.target, cand))
        if st.n_batches % 10 == 0:
            say(f"juez texto: {st.n_batches} lotes, {st.n_text_pairs} pares, "
                f"{clock() - t0:.0f}s, relaciones {dict(st.relations_text)}")
    st.text_elapsed_s = clock() - t0
    st.n_escalation_queued = len(escalate)

    # ---------------------------------------------------------------- vision phase
    t_v = clock()
    if use_vision and escalate:
        say(f"juez visión: {len(escalate)} pares clase a en cola")
        consecutive = 0
        for k, target, cand in escalate:
            if clock() >= deadline:
                st.vision_stopped = "budget"
                break
            t_call = clock()
            try:
                out = backend.pair(target, cand, "vision")
                consecutive = 0
            except JudgeUnavailable as exc:
                consecutive += 1
                st.n_failures += 1
                st.errors.append(str(exc)[:200])
                if consecutive >= cfg.get("max_consecutive_failures", 3):
                    st.vision_stopped = "unavailable"
                    break
                continue
            if not out.cached:
                st.vision_call_s.append(clock() - t_call)
            st.n_vision += 1
            st.relations_vision[out.relation if out.json_ok else "FAILED"] += 1
            if out.json_ok:
                verdicts[k] = out
            if st.n_vision % 10 == 0:
                say(f"juez visión: {st.n_vision}/{len(escalate)} pares, {clock() - t0:.0f}s")
    st.vision_elapsed_s = clock() - t_v
    st.elapsed_s = clock() - t0
    for out in verdicts.values():
        st.relations_final[out.relation if out.json_ok else "FAILED"] += 1
    return verdicts, st


def summarize_verdicts(verdicts: Mapping[int, JudgeOutcome]) -> dict:
    c = Counter()
    for v in verdicts.values():
        c["same" if v.json_ok and v.relation in SAME_RELATIONS else
          "different" if v.decisive else "undecided"] += 1
    return dict(c)
