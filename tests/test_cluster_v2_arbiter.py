"""Pure tests for the gray-zone arbiter: priorities, listwise batches, budget, escalation."""

from __future__ import annotations

import numpy as np
import pytest

from saturation_engine.services.clustering_v2 import arbiter as ar
from saturation_engine.services.clustering_v2 import bands as b
from saturation_engine.services.clustering_v2.config import ARBITER_V1, merged


def _table(rows):
    return b.PairTable.from_records(rows)


def _gray(pa, pb, sa, sb, vis=0.90, ttl=0.5):
    return {"pid_a": pa, "pid_b": pb, "supplier_a": sa, "supplier_b": sb, "visual_cos": vis, "title_cos_minilm": ttl}


def _node_map(pids):
    pids = np.array(sorted(pids), dtype=np.int64)

    def node_of(x):
        x = np.asarray(x, dtype=np.int64)
        pos = np.searchsorted(pids, x)
        return np.where(pids[np.clip(pos, 0, len(pids) - 1)] == x, pos, -1)

    return pids, node_of


class FakeBackend:
    text_model = "fake-text"
    vision_model = "fake-vision"

    def __init__(self, text=None, vision=None, fail=False, tick=None):
        self.text = text or {}
        self.vision = vision or {}
        self.fail = fail
        self.calls = []
        self.tick = tick

    def _o(self, rel, mode, conf=0.9, **kw):
        return b.JudgeOutcome(rel, conf, self.vision_model if mode == "vision" else self.text_model, mode, **kw)

    def listwise(self, target, candidates):
        if self.fail:
            raise ar.JudgeUnavailable("down")
        self.calls.append(("listwise", target, tuple(candidates)))
        if self.tick:
            self.tick()
        return [self._lookup(self.text, (target, c), "listwise") for c in candidates]

    def pair(self, a, bb, mode):
        if self.fail:
            raise ar.JudgeUnavailable("down")
        self.calls.append((mode, a, bb))
        if self.tick:
            self.tick()
        table = self.vision if mode == "vision" else self.text
        return self._lookup(table, (a, bb), mode)

    def _lookup(self, table, key, mode):
        spec = table.get(key, ("DIFFERENT",))
        return self._o(spec[0], mode, spec[1] if len(spec) > 1 else 0.9)


def test_cluster_supplier_table():
    labels = np.array([0, 0, 1, 2, 2, 2])
    sups = np.array([1, 2, 3, 4, 5, 6])
    nsup, s1, s2 = ar.cluster_supplier_table(labels, sups)
    assert nsup.tolist() == [2, 1, 3]
    assert s1[1] == 3 and s2[1] == -1


def test_prioritize_classes_and_order():
    # products 1..6. Cluster {1,2} (sup 10, 20) and big cluster {3,4,5} (sup 30,40,50); 6 singleton (sup 10)
    pids, node_of = _node_map([1, 2, 3, 4, 5, 6])
    labels = np.array([0, 0, 1, 1, 1, 2])
    node_sup = np.array([10, 20, 30, 40, 50, 10])
    pt = _table([
        _gray(3, 4, 30, 40, vis=0.93),  # inside the big cluster -> same_cluster, class b
        _gray(1, 3, 10, 30, vis=0.85),  # low cluster vs big: class a, gain
        _gray(2, 6, 20, 10, vis=0.92),  # sup 10 already in {1,2}, but singleton 6 would gain sup 20: a, gain
        _gray(4, 6, 40, 10, vis=0.91),  # singleton 6 (low) vs big: a, gain
    ])
    d = b.classify_pairs(pt)
    q = ar.prioritize_gray(d, pt, node_of, labels, node_sup)
    assert q.prio.tolist() == ["b", "a", "a", "a"]
    assert q.gain.tolist() == [False, True, True, True]
    # class a (all with gain here) by fused desc, then class b
    assert q.order.tolist() == [2, 3, 1, 0]
    assert q.counts["a"] == 3 and q.counts["same_cluster"] == 1
    # the target is the side in the low-supplier cluster
    assert q.target_side[1] == 0 and q.target_side[3] == 1


def test_plan_batches_groups_by_target():
    # target 1 (singleton) has 3 gray candidates; 9 is a separate pair
    pids, node_of = _node_map([1, 2, 3, 4, 8, 9])
    labels = np.array([0, 1, 2, 2, 3, 4])  # 3,4 in a 2-supplier cluster
    node_sup = np.array([1, 2, 3, 4, 8, 9])
    pt = _table([
        _gray(1, 2, 1, 2, vis=0.95 - 0.001),
        _gray(1, 3, 1, 3, vis=0.90),
        _gray(1, 4, 1, 4, vis=0.88),
        _gray(8, 9, 8, 9, vis=0.80, ttl=0.5),
    ])
    d = b.classify_pairs(pt)
    q = ar.prioritize_gray(d, pt, node_of, labels, node_sup)
    batches = list(ar.plan_batches(q, pt, max_per_prompt=8))
    assert len(batches) == 2
    assert batches[0].target == 1
    assert [c for _, c in batches[0].items] == [2, 3, 4]
    assert {batches[1].target} <= {8, 9}
    # max_per_prompt splits
    batches = list(ar.plan_batches(q, pt, max_per_prompt=2))
    assert [len(x.items) for x in batches] == [2, 1, 1]


def _setup_simple():
    pids, node_of = _node_map([1, 2, 3, 4])
    labels = np.array([0, 1, 2, 3])
    node_sup = np.array([1, 2, 3, 4])
    pt = _table([_gray(1, 2, 1, 2, vis=0.93), _gray(1, 3, 1, 3, vis=0.92), _gray(3, 4, 3, 4, vis=0.90)])
    d = b.classify_pairs(pt)
    q = ar.prioritize_gray(d, pt, node_of, labels, node_sup)
    return pt, d, q


def test_run_arbiter_listwise_and_escalation():
    pt, d, q = _setup_simple()
    backend = FakeBackend(
        text={(1, 2): ("SAME", 0.9), (1, 3): ("DIFFERENT_MODEL", 0.6, ), (3, 4): ("UNSURE", 0.4)},
        vision={(1, 3): ("VARIANT", 0.8), (3, 4): ("DIFFERENT", 0.9)},
    )
    # (1,3): DIFFERENT_MODEL downgraded by the guard -> escalate
    backend.text[(1, 3)] = ("DIFFERENT_MODEL", 0.6)
    orig = backend._o

    def _o(rel, mode, conf=0.9, **kw):
        out = orig(rel, mode, conf, **kw)
        if mode == "listwise" and rel == "DIFFERENT_MODEL":
            out.relation_raw, out.guard = "SAME", "comparación: mismo_modelo"
        return out

    backend._o = _o
    batches = ar.plan_batches(q, pt, max_per_prompt=8)
    verdicts, st = ar.run_arbiter(batches, backend, budget_s=100.0, cfg=merged(ARBITER_V1, vision=True))
    assert verdicts[0].relation == "SAME"
    assert verdicts[1].relation == "VARIANT" and verdicts[1].mode == "vision"
    assert verdicts[2].relation == "DIFFERENT" and verdicts[2].mode == "vision"
    assert st.n_text_pairs == 3 and st.n_vision == 2 and st.n_escalation_queued == 2
    # text calls happen before any vision call (one model swap)
    modes = [c[0] for c in backend.calls]
    assert modes.index("vision") > max(i for i, m in enumerate(modes) if m in ("listwise", "text"))
    changes = b.apply_verdicts(d, verdicts)
    # D-015: a plain DIFFERENT (even confident) does not reject -> stays GRAY
    assert changes["accept"] == 2 and changes["reject"] == 0 and changes["weak_different"] == 1
    assert d.join_method[1] == "JUDGE_VISION"
    assert d.band[2] == "GRAY" and d.reason[2] == "JUDGE_WEAK_DIFFERENT"


def test_run_arbiter_respects_budget():
    pt, d, q = _setup_simple()
    t = [0.0]

    def clock():
        return t[0]

    def tick():
        t[0] += 50.0

    backend = FakeBackend(tick=tick)
    verdicts, st = ar.run_arbiter(ar.plan_batches(q, pt, max_per_prompt=1), backend, budget_s=60.0,
                                  clock=clock, vision_share=0.0)
    assert st.stopped == "budget"
    assert st.n_batches == 2  # 0 -> 50 -> 100 (>= 60 stops before the third)


def test_run_arbiter_max_pairs():
    pt, d, q = _setup_simple()
    verdicts, st = ar.run_arbiter(ar.plan_batches(q, pt, max_per_prompt=8), FakeBackend(), budget_s=100.0,
                                  max_pairs=2)
    assert st.n_text_pairs == 2
    assert len([k for k, v in verdicts.items() if v.mode != "vision"]) == 2


def test_run_arbiter_stops_when_unavailable():
    pt, d, q = _setup_simple()
    verdicts, st = ar.run_arbiter(ar.plan_batches(q, pt, max_per_prompt=1), FakeBackend(fail=True),
                                  budget_s=100.0)
    assert verdicts == {}
    assert st.stopped == "unavailable"


def test_best_cached_prefers_vision_then_recent():
    rows = [
        {"pid_a": 1, "pid_b": 2, "relation": "DIFFERENT", "confidence": 0.9, "model": "m1", "mode": "text",
         "created_ts": 10.0},
        {"pid_a": 1, "pid_b": 2, "relation": "SAME", "confidence": 0.8, "model": "vl", "mode": "vision",
         "created_ts": 5.0},
        {"pid_a": 3, "pid_b": 4, "relation": "SAME", "confidence": 0.8, "model": "m1", "mode": "text",
         "created_ts": 1.0},
        {"pid_a": 3, "pid_b": 4, "relation": "UNSURE", "confidence": 0.4, "model": "m2", "mode": "text",
         "created_ts": 2.0},
    ]
    best = ar.best_cached(rows)
    assert best[(1, 2)].relation == "SAME" and best[(1, 2)].cached
    assert best[(3, 4)].relation == "UNSURE"
    assert not ar.usable_cached(best[(3, 4)])
    assert ar.usable_cached(best[(1, 2)])


def test_guarded_cached_is_not_usable():
    out = b.JudgeOutcome("DIFFERENT_MODEL", 0.6, "gemma3:4b", "text", relation_raw="SAME",
                         guard="comparación: mismo_modelo")
    assert out.guarded and not ar.usable_cached(out)


def test_backend_unavailable_without_pair_judge(monkeypatch):
    import builtins

    real_import = builtins.__import__

    def fake_import(name, *args, **kwargs):
        if name.endswith("pair_judge") or (args and args[2] and "pair_judge" in (args[2] or ())):
            raise ImportError("no pair_judge")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", fake_import)
    with pytest.raises(ar.JudgeUnavailable):
        ar.make_backend()


def test_no_gain_pairs_come_after_gain_pairs():
    # {1,2} has suppliers 10,20; 3 is a singleton of supplier 10; 4 a singleton of supplier 30
    pids, node_of = _node_map([1, 2, 3, 4])
    labels = np.array([0, 0, 1, 2])
    node_sup = np.array([10, 20, 10, 30])
    pt = _table([
        _gray(1, 3, 10, 10, vis=0.95 - 0.001),  # same supplier -> not gray at all
        _gray(2, 3, 20, 10, vis=0.94),  # 3 gains 20 -> gain
        _gray(1, 4, 10, 30, vis=0.84),  # 4 gains; {1,2} gains 30 -> gain
    ])
    d = b.classify_pairs(pt)
    q = ar.prioritize_gray(d, pt, node_of, labels, node_sup)
    assert q.prio[0] is None
    assert q.order.tolist() == [1, 2]


def test_default_config_has_no_vision_and_no_gemma():
    assert ARBITER_V1["vision"] is False
    assert ARBITER_V1["text_model"] == "qwen3:8b"
    assert "gemma3:4b" not in ARBITER_V1["trusted_models"]


def test_default_run_does_not_escalate():
    pt, d, q = _setup_simple()
    backend = FakeBackend(text={(1, 2): ("UNSURE", 0.3)})
    verdicts, st = ar.run_arbiter(ar.plan_batches(q, pt), backend, budget_s=100.0)
    assert st.n_vision == 0 and all(c[0] != "vision" for c in backend.calls)


def test_plan_batches_class_filter():
    pids, node_of = _node_map([1, 2, 3, 4, 5, 6])
    labels = np.array([0, 0, 0, 1, 1, 1])  # two 3-supplier clusters -> all pairs class b
    node_sup = np.array([1, 2, 3, 4, 5, 6])
    pt = _table([_gray(1, 4, 1, 4), _gray(2, 5, 2, 5)])
    d = b.classify_pairs(pt)
    q = ar.prioritize_gray(d, pt, node_of, labels, node_sup)
    assert list(ar.plan_batches(q, pt, classes=["a"])) == []
    assert len(list(ar.plan_batches(q, pt, classes=["a", "b"]))) == 2


def test_pair_by_pair_when_listwise_unsupported():
    pt, d, q = _setup_simple()
    backend = FakeBackend()
    backend.supports_listwise = False
    verdicts, st = ar.run_arbiter(ar.plan_batches(q, pt), backend, budget_s=100.0)
    assert all(c[0] == "text" for c in backend.calls)
    assert st.n_text_single == 3 and len(verdicts) == 3


def test_best_cached_filters_untrusted_models():
    rows = [{"pid_a": 1, "pid_b": 2, "relation": "SAME", "confidence": 0.9, "model": "gemma3:4b",
             "mode": "text", "created_ts": 1.0, "prompt_version": "pj-v1"}]
    assert ar.best_cached(rows, trusted_models=["qwen3:8b"]) == {}
    got = ar.best_cached(rows, trusted_models=["gemma3:4b"])
    assert got[(1, 2)].prompt_version == "pj-v1"


def test_backend_passes_listwise_token_budget(monkeypatch):
    from saturation_engine.services import pair_judge

    seen = {}

    class V:
        def __init__(self, c):
            self.relation, self.confidence, self.model, self.mode = "SAME", 0.9, "qwen3:8b", "listwise"
            self.relation_raw, self.guard, self.cached, self.latency_s = "SAME", None, False, 1.0
            self.error, self.json_ok, self.prompt_version = None, True, "pjl-v1"

    def fake_listwise(target, candidates, model=None, **kw):
        seen.update(kw, model=model)
        return [V(c) for c in candidates]

    monkeypatch.setattr(pair_judge, "judge_listwise", fake_listwise)
    be = ar.make_backend(merged(ARBITER_V1, prompt_version="pj-v1"))
    outs = be.listwise(1, [2, 3, 4])
    assert [o.relation for o in outs] == ["SAME"] * 3
    assert seen["model"] == "qwen3:8b"
    assert seen["num_predict"] == 300 + 230 * 3
    assert be.supports_listwise  # pj-v1 / pjl-v1


def test_backend_pj_v2_is_pairwise_with_signals(monkeypatch):
    from saturation_engine.services import pair_judge

    seen = {}

    class V:
        relation, confidence, model, mode = "DIFFERENT_MODEL", 0.9, "qwen3:8b", "text"
        relation_raw, guard, cached, latency_s, error, json_ok = "DIFFERENT_MODEL", None, False, 1.0, None, True
        prompt_version, conflict = "pj-v2", ""

    def fake_pair(a, b, mode="text", model=None, **kw):
        seen.update(kw, model=model)
        return V()

    monkeypatch.setattr(pair_judge, "judge_pair", fake_pair)
    be = ar.make_backend(ARBITER_V1)  # default: pj-v2 (D-017)
    assert not be.supports_listwise  # pjl-v1 is another generation
    out = be.pair(1, 2, "text", signals={"visual_cos": 0.91, "phash_min": 3})
    assert seen["prompt_version"] == "pj-v2" and seen["signals"]["phash_min"] == 3
    # DIFFERENT_MODEL 0.9 without a concrete conflict does not reject
    assert out.conflict == "" and b.verdict_band(out, ARBITER_V1) == ("GRAY", "JUDGE_WEAK_DIFFERENT")
    V.conflict = "otra capacidad: 1 L frente a 5 L"
    out = be.pair(1, 2, "text")
    assert b.verdict_band(out, ARBITER_V1) == ("REJECT", "JUDGE_DIFFERENT")
