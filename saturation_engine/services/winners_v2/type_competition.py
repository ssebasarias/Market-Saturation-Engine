"""Competencia del tipo de producto ``tipo-v1`` (D-472 (c), agente-competencia-tipo; ``docs/winners-v2.md`` §15).

The owner (28 Sep, 08:20), after seeing the first explorer candidates (a women's steel watch, a chronograph watch, a
watch + perfume combo, a smartwatch, a massage table, shilajit…): "too common and typical". Even when the **exact
model** has a single supplier, the **type** of product is sold by hundreds: the final customer compares with all of
them and the dropshipper competes anyway. MSE measured only the saturation of the exact product (PRODUCT cluster).

This module measures, for every PRODUCT cluster shown by the explorer, how many supplier identities sell products of
the same type:

* **Universe** = the sellable listings of the build (members of its PRODUCT clusters that are active, of a sellable
  ``listing_kind`` and with a supplier), as the explorer's demand hint.
* **Head noun** of a title (:func:`head_noun`): the first non-generic word of its ``title_core`` that opens the titles
  of ≥ 3 identities in the universe ("2 combo reloj + perfume" → reloj, "semi gaban formal" → gaban, "knot out cepillo
  desenredante" → cepillo). It is the word the customer searches for. The cluster's noun is the majority noun of its
  sellable members.
* **Type neighbourhood** of a cluster: the listings of the universe with **the same head noun and a bge-m3 title
  cosine ≥ ``tau_noun``** to the cluster's title centroid, **or a cosine ≥ ``tau_any``** whatever their noun (typos and
  brand-first titles). The cosine inside the noun separates its senses (car console vs video-game console, paper vs
  water dispenser) while keeping a clear type broad (every women's handbag, every Colombia cap).
* ``type_suppliers`` = distinct supplier **identities** (``supplier_groups`` of ``identity_version``; an ungrouped
  account is its own identity) with a listing in the neighbourhood, plus the cluster's own identities;
  ``type_listings`` = listings in the neighbourhood; ``type_level`` = ``low`` (≤ ``low_max``) / ``mid`` / ``high``
  (> ``mid_max``), or NULL ("sin determinar") when the title has no head noun (:func:`type_level_for`). The breakdown
  also keeps the identities of the whole noun ("393 proveedores venden algún reloj").

**Type groups (D-473, the owner at ≈ 09:00):** "watches of different models and suppliers are like green, red and
blue t-shirts: not the same product, but in essence the same; they are sold as a catalogue, not as a unique product".
Every PRODUCT cluster of the universe gets a **type group** (:func:`group_by_noun`: same head noun, average linkage on
the title centroids cut at ``group_cut``, which separates the senses of a noun: toy plush vs breathing plush, video-game
console vs car console) and each group is marked **«de catálogo»** (≥ ``catalog_min_models`` models whose suppliers sell
on average ≥ ``catalog_min_mpi`` of them: watches, t-shirts, perfumes, bags, caps) or **«héroe»** (:func:`catalog_kind`).
The explorer can collapse a catalogue group into one card (``?group_catalog=1``).

Why not the existing FAMILY level (``family-v1``) nor a plain embedding ball (H-525, H-527): the families link cluster
*representatives* at bge 0.80 and are small (median 2 PRODUCT clusters; the family of "reloj kairos dama pulso en acero"
has 1 supplier); a bge ball at one τ is ruled by noise words ("dispensador papel dropi cup" ≈ "tensiometro dropi cup"
at 0.76, while "reloj kairos dama" vs another women's watch sits at 0.62–0.70); SigLIP photo cosines of two watches
(0.5–0.7) overlap unrelated products.

Nothing of v1, ranking or ``sat-v1`` changes. Read-only on the catalogue; the command ``score_type_competition``
writes only the ``type_*`` columns of ``winners_v2`` (migration ``0026``).
"""

from __future__ import annotations

import math
import re
import time
import unicodedata
from collections import Counter
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field

import numpy as np

TYPE_VERSION = "tipo-v1"

LEVEL_LOW, LEVEL_MID, LEVEL_HIGH = "low", "mid", "high"
LEVELS = (LEVEL_LOW, LEVEL_MID, LEVEL_HIGH)
#: Spanish labels (UI, reports): "competencia del tipo: baja / media / alta".
LEVEL_LABELS = {LEVEL_LOW: "baja", LEVEL_MID: "media", LEVEL_HIGH: "alta"}

TYPE_V1: dict = {
    "version": TYPE_VERSION,
    # same head noun and bge-m3 cosine to the cluster's title centroid ≥ tau_noun, or cosine ≥ tau_any (H-527)
    "tau_noun": 0.62,
    "tau_any": 0.80,
    "tau_grid": (0.62, 0.66, 0.70),  # tau_noun sensitivity kept in the breakdown
    # identities of the type (the cluster's own included): low ≤ low_max < mid ≤ mid_max < high (H-526: the median and
    # ≈ p80 of the cv2.7 deliverables)
    "low_max": 10,
    "mid_max": 40,
    "vocab_min_identities": 3,  # a head noun opens the titles of ≥ 3 identities of the universe
    "max_scan": 4,  # non-generic words of a title looked at for its head noun
    "examples": 5,  # listings of other identities kept to show what the type is
    # type groups (D-473): same head noun, UPGMA on the title centroids of the clusters cut at group_cut; a group is
    # «de catálogo» with >= catalog_min_models models, >= catalog_min_identities suppliers and >= catalog_min_mpi models
    # per supplier identity (H-529)
    "group_cut": 0.60,
    "catalog_min_models": 10,
    "catalog_min_identities": 6,  # a brand line sold by a handful of suppliers (Chao Canas) is not a catalogue type…
    "catalog_models_any_identities": 30,  # … unless it has dozens of models (190 moto sliders, 85 caps of one shop)
    "catalog_min_mpi": 1.6,
    "query_chunk": 1024,
    "base_chunk": 8192,
}

#: Type group kinds (D-473): «de catálogo / variedad» vs «producto héroe».
KIND_CATALOG, KIND_HERO = "catalog", "hero"
KIND_LABELS = {KIND_CATALOG: "de catálogo", KIND_HERO: "héroe"}

TYPE_FIELDS = ["type_suppliers", "type_listings", "type_level", "type_version", "type_breakdown", "type_group",
               "type_kind"]


def get_config(**overrides) -> dict:
    cfg = dict(TYPE_V1)
    cfg.update({k: v for k, v in overrides.items() if v is not None})
    cfg["tau_grid"] = tuple(sorted({float(t) for t in (*cfg["tau_grid"], cfg["tau_noun"])}))
    if not 0.0 < float(cfg["tau_noun"]) <= float(cfg["tau_any"]) < 1.0:
        raise ValueError("need 0 < tau_noun <= tau_any < 1")
    if max(cfg["tau_grid"]) > float(cfg["tau_any"]):
        raise ValueError("tau_grid values must be <= tau_any")
    if int(cfg["low_max"]) >= int(cfg["mid_max"]):
        raise ValueError("low_max must be < mid_max")
    return cfg


def level_of(n_suppliers: int | None, cfg: Mapping = TYPE_V1) -> str | None:
    """``low`` / ``mid`` / ``high`` by the identities of the type (None when not measured)."""
    if n_suppliers is None:
        return None
    if n_suppliers <= int(cfg["low_max"]):
        return LEVEL_LOW
    if n_suppliers <= int(cfg["mid_max"]):
        return LEVEL_MID
    return LEVEL_HIGH


def type_level_for(n_suppliers: int | None, noun: str | None, cfg: Mapping = TYPE_V1) -> str | None:
    """The stored level: :func:`level_of` when the cluster's type was recognised (it has a head noun), else None
    ("sin determinar"). Without a noun only near-identical titles (cosine ≥ ``tau_any``) count, so the count is almost
    always low whatever the type ("9pm inspiracion 50ml", "parodontax encias", "homepod mini"): calling it «baja»
    would promote unknown types (H-528)."""
    return level_of(n_suppliers, cfg) if noun else None


# ── head noun of a title (the product type the customer names) ───────────────
#: Words that do not name the product type: "2 combo reloj + perfume" → reloj, "semi gaban formal" → gaban, "elegante
#: bolso de hombro" → bolso, "reebok dama" keeps reebok. Numbers and tokens with digits (models, codes) are skipped too.
GENERIC_WORDS = frozenset("""
a al aa aaa and con de del e el en la las lo los o para por sin su un una uno unos unas y the of for with
combo combos kit kits set sets pack packs paquete paquetes promo promocion oferta ofertas descuento lote lotes
duo trio par pares juego juegos surtido surtidos caja cajas und unid unidad unidades pcs pz pzs piezas pieza
nuevo nueva nuevos nuevas new original originales premium pro plus max ultra super mini maxi mega gran grande top hot
semi tipo estilo modelo edicion version serie linea marca generico generica
elegante elegantes hermoso hermosa hermosos hermosas lindo linda lindos lindas bonito bonita practico practica
exclusivo exclusiva increible innovador innovadora moderno moderna lujoso lujosa lujo fabuloso espectacular
black friday days sale dropi cup dropicup cyber navidad navideno navidena regalo obsequio gratis envio
mas mejor mejores calidad alta
dama damas hombre hombres mujer mujeres caballero caballeros nino nina ninos ninas unisex infantil adulto adultos
""".split())

_WORD_RE = re.compile(r"[a-zñ0-9]+")


def fold(text: str | None) -> str:
    """Lowercase and accent-folded (``ñ`` kept)."""
    text = (text or "").lower().replace("ñ", "\x00")
    text = "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))
    return text.replace("\x00", "ñ")


def words(title: str | None) -> list[str]:
    return _WORD_RE.findall(fold(title))


def singular(word: str, known: set[str] | frozenset[str]) -> str:
    """Spanish plural → singular when the singular is a word of the catalogue (``relojes`` → ``reloj``, ``bolsos`` →
    ``bolso``, ``cables`` → ``cable``, ``luces`` → ``luz``); otherwise the word itself. Pure."""
    if len(word) < 4 or not word.endswith("s"):
        return word
    for cand in (word[:-1], word[:-2] if word.endswith("es") else None,
                 word[:-3] + "z" if word.endswith("ces") else None):
        if cand and len(cand) >= 3 and cand in known:
            return cand
    return word


def candidate_words(title: str | None, known: set[str] | frozenset[str]) -> list[str]:
    """Non-generic words of a title, singularized, in order (numbers, codes and words of < 3 letters skipped)."""
    out = []
    for w in words(title):
        if len(w) < 3 or any(ch.isdigit() for ch in w) or w in GENERIC_WORDS:
            continue
        s = singular(w, known)
        if s not in GENERIC_WORDS:
            out.append(s)
    return out


@dataclass(frozen=True)
class Vocabulary:
    """Head nouns of a universe (words that open the titles of ≥ ``min_identities`` supplier identities) and the known
    words used to singularize."""

    nouns: frozenset[str]
    known: frozenset[str]
    identities: Mapping[str, int] = field(default_factory=dict)  # noun → identities that open a title with it


def build_vocabulary(titles: Sequence[str | None], identities: Sequence[int], *, min_identities: int = 3,
                     min_word_count: int = 2) -> Vocabulary:
    """Head-noun vocabulary: the first non-generic word of each title, kept when ≥ ``min_identities`` distinct
    identities open a title with it. Pure."""
    freq: Counter = Counter()
    for t in titles:
        freq.update(set(words(t)))
    known = frozenset(w for w, c in freq.items() if c >= min_word_count)
    firsts: dict[str, set] = {}
    for t, ident in zip(titles, identities):
        c = candidate_words(t, known)
        if c:
            firsts.setdefault(c[0], set()).add(int(ident))
    counts = {w: len(s) for w, s in firsts.items() if len(s) >= min_identities}
    return Vocabulary(nouns=frozenset(counts), known=known, identities=counts)


def head_noun(title: str | None, vocab: Vocabulary, *, max_scan: int = 4) -> str | None:
    """The product type a title names: the first of its first ``max_scan`` non-generic words that is a head noun of the
    universe ("knot out cepillo desenredante" → cepillo when "knot" and "out" open no titles). None when none is."""
    for w in candidate_words(title, vocab.known)[:max_scan]:
        if w in vocab.nouns:
            return w
    return None


def majority(values: Sequence[str | None]) -> str | None:
    """Most common non-empty value (ties: alphabetical)."""
    c = Counter(v for v in values if v)
    return sorted(c.items(), key=lambda kv: (-kv[1], kv[0]))[0][0] if c else None


# ── type groups: «de catálogo» vs «héroe» (D-473) ─────────────────────────────
def group_by_noun(nouns: Sequence[str | None], centroids: np.ndarray, cut: float) -> tuple[np.ndarray, dict]:
    """Type groups of PRODUCT clusters: the clusters with the same head noun, split by average linkage (UPGMA) on the
    cosine of their title centroids, cut at ``cut`` (the senses of a noun separate: car console / video-game console,
    wrist watch / smartwatch / wall clock). A cluster without noun or without vector is its own group. Group ids are
    deterministic (nouns in alphabetical order, groups by their first cluster). Returns ``(group per cluster,
    {group: noun})``. Pure (scipy)."""
    from scipy.cluster.hierarchy import fcluster, linkage

    n = len(nouns)
    cent = np.asarray(centroids)
    has = np.linalg.norm(cent.astype(np.float32), axis=1) > 0 if n else np.zeros(0, dtype=bool)
    group = np.full(n, -1, dtype=np.int64)
    label: dict[int, str | None] = {}
    by_noun: dict[str, list[int]] = {}
    for i, nn in enumerate(nouns):
        if nn and has[i]:
            by_noun.setdefault(nn, []).append(i)
    gid = 0
    for noun in sorted(by_noun):
        rows = by_noun[noun]
        if len(rows) == 1:
            labs = [1]
        else:
            z = linkage(cent[rows].astype(np.float64), method="average", metric="cosine")
            labs = fcluster(z, t=1.0 - float(cut), criterion="distance").tolist()
        first: dict[int, int] = {}
        for k, lab in enumerate(labs):
            if lab not in first:
                first[lab] = gid
                label[gid] = noun
                gid += 1
            group[rows[k]] = first[lab]
    for i in range(n):
        if group[i] < 0:
            group[i] = gid
            label[gid] = nouns[i] or None
            gid += 1
    return group, label


def group_stats(group_of: np.ndarray, identities: Sequence[set]) -> dict[int, dict]:
    """Per type group: ``models`` (PRODUCT clusters), ``identities`` (distinct supplier identities), ``mpi`` (models
    per identity: Σ over identities of the group's models it sells / identities), ``share2`` / ``share3`` (identities
    selling ≥ 2 / ≥ 3 of the group's models). Pure."""
    acc: dict[int, Counter] = {}
    models = Counter(int(g) for g in np.asarray(group_of).tolist())
    for g, ids in zip(np.asarray(group_of).tolist(), identities):
        acc.setdefault(int(g), Counter()).update(ids)
    out = {}
    for g, m in models.items():
        c = acc.get(g, Counter())
        ni = len(c)
        out[g] = {"models": int(m), "identities": ni,
                  "mpi": round(sum(c.values()) / ni, 3) if ni else 0.0,
                  "share2": round(sum(1 for v in c.values() if v >= 2) / ni, 3) if ni else 0.0,
                  "share3": round(sum(1 for v in c.values() if v >= 3) / ni, 3) if ni else 0.0}
    return out


# ── pure numerics ────────────────────────────────────────────────────────────
def l2_normalize(mat: np.ndarray) -> np.ndarray:
    mat = np.asarray(mat, dtype=np.float32)
    norms = np.linalg.norm(mat, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return mat / norms


def best_per_key(q: np.ndarray, ident: np.ndarray, sim: np.ndarray, pid: np.ndarray):
    """Keep, for every (query, identity), the most similar listing (ties: smallest product id). Pure."""
    if not len(q):
        return q, ident, sim, pid
    order = np.lexsort((pid, -sim, ident, q))
    q, ident, sim, pid = q[order], ident[order], sim[order], pid[order]
    first = np.ones(len(q), dtype=bool)
    first[1:] = (q[1:] != q[:-1]) | (ident[1:] != ident[:-1])
    return q[first], ident[first], sim[first], pid[first]


class NeighbourAccumulator:
    """Accumulates similarity blocks ``queries × universe chunk``.

    A listing is a neighbour of a query at ``tau`` (a value of ``taus``, all ≤ ``tau_any``) when it has the query's
    head noun and ``sim ≥ tau``, or ``sim ≥ tau_any`` whatever its noun. Keeps the listings per ``tau`` and the best
    neighbour per (query, identity) at the smallest ``tau``."""

    def __init__(self, n_queries: int, taus: Sequence[float], tau_any: float, compact_rows: int = 4_000_000):
        self.n = int(n_queries)
        self.taus = tuple(sorted(float(t) for t in taus))
        self.tau_min = self.taus[0]
        self.tau_any = float(tau_any)
        if self.taus[-1] > self.tau_any:
            raise ValueError("taus must be <= tau_any")
        self.listings = np.zeros((len(self.taus), self.n), dtype=np.int64)
        self._parts: list[tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]] = []
        self._rows = 0
        self.compact_rows = int(compact_rows)
        self.hits = 0

    def add(self, q_offset: int, sim: np.ndarray, base_ident: np.ndarray, base_pid: np.ndarray, *,
            q_noun: np.ndarray, b_noun: np.ndarray, valid: np.ndarray | None = None) -> None:
        """``sim``: (queries of the block, universe chunk) cosines; ``q_noun`` / ``b_noun``: noun ids (-1 = none) of the
        block's queries and of the chunk; ``valid``: queries of the block with a vector."""
        qn = np.asarray(q_noun, dtype=np.int64)[:, None]
        same = (qn >= 0) & (qn == np.asarray(b_noun, dtype=np.int64)[None, :])
        mask = (sim >= self.tau_any) | (same & (sim >= self.tau_min))
        if valid is not None:
            mask &= np.asarray(valid, dtype=bool)[:, None]
        qi, bj = np.nonzero(mask)
        if not len(qi):
            return
        s = sim[qi, bj].astype(np.float32)  # every kept hit qualifies at each tau ≤ its sim (tau ≤ tau_any)
        q = qi.astype(np.int64) + int(q_offset)
        self.hits += len(q)
        for t, tau in enumerate(self.taus):
            sel = s >= tau
            if sel.any():
                self.listings[t] += np.bincount(q[sel], minlength=self.n)
        part = best_per_key(q.astype(np.int32), np.asarray(base_ident)[bj].astype(np.int32), s,
                            np.asarray(base_pid)[bj].astype(np.int32))
        self._parts.append(part)
        self._rows += len(part[0])
        if self._rows > self.compact_rows:  # a (query, identity) seen in several chunks: keep the best only
            merged = best_per_key(*(np.concatenate(x) for x in zip(*self._parts)))
            self._parts, self._rows = [merged], len(merged[0])

    def finish(self) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        """(query, identity, best sim, its product id), one row per (query, identity), sorted by query then sim desc."""
        if not self._parts:
            z = np.zeros(0, dtype=np.int64)
            return z, z.copy(), np.zeros(0, dtype=np.float32), z.copy()
        q, ident, s, pid = (np.concatenate(x) for x in zip(*self._parts))
        self._parts, self._rows = [], 0
        q, ident, s, pid = best_per_key(q, ident, s, pid)
        order = np.lexsort((pid, -s, q))
        return (q[order].astype(np.int64), ident[order].astype(np.int64), s[order],
                pid[order].astype(np.int64))


@dataclass
class TypeCounts:
    """Result per query row: identities and listings per ``tau``, own identities, examples, nearest other identity."""

    taus: tuple[float, ...]
    identities: np.ndarray  # (len(taus), n) int64, own identities included
    listings: np.ndarray  # (len(taus), n) int64
    own: np.ndarray  # (n,) int64
    examples: list[list[tuple[int, float]]] = field(default_factory=list)  # per query: [(product_id, sim)]
    nearest_other: np.ndarray | None = None  # (n,) float32, NaN when no other identity is a neighbour

    def at(self, tau: float) -> tuple[np.ndarray, np.ndarray]:
        t = self.taus.index(float(tau))
        return self.identities[t], self.listings[t]


def count_identities(n: int, pairs: tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray], taus: Sequence[float],
                     listings: np.ndarray, own_q: np.ndarray, own_ident: np.ndarray, *, tau_examples: float,
                     n_examples: int = 5) -> TypeCounts:
    """Identities of the type per ``tau`` (neighbourhood ∪ own identities), the best listings of *other* identities at
    ``tau_examples`` and the similarity of the nearest other identity. ``pairs`` = :meth:`NeighbourAccumulator.finish`.
    Pure."""
    q, ident, s, pid = pairs
    taus = tuple(sorted(float(t) for t in taus))
    own_q = np.asarray(own_q, dtype=np.int64)
    own_ident = np.asarray(own_ident, dtype=np.int64)
    # (query, identity) → one int64 key; identities are ≥ 0 account / group ids
    base = int(max(int(ident.max()) if len(ident) else 0, int(own_ident.max()) if len(own_ident) else 0)) + 1
    own_keys = np.unique(own_q * base + own_ident)
    keys = q * base + ident
    is_own = np.isin(keys, own_keys)
    out = np.zeros((len(taus), n), dtype=np.int64)
    for t, tau in enumerate(taus):
        k = np.union1d(keys[s >= tau], own_keys)
        out[t] = np.bincount(k // base, minlength=n)[:n]
    own_count = np.bincount(own_keys // base, minlength=n)[:n] if len(own_keys) else np.zeros(n, dtype=np.int64)
    other = ~is_own
    nearest = np.full(n, np.nan, dtype=np.float32)
    examples: list[list[tuple[int, float]]] = [[] for _ in range(n)]
    oq, os_, opid = q[other], s[other], pid[other]
    if len(oq):
        # rows are sorted by query then sim desc: the first row of each query is its nearest other identity
        first = np.ones(len(oq), dtype=bool)
        first[1:] = oq[1:] != oq[:-1]
        nearest[oq[first]] = os_[first]
        sel = os_ >= float(tau_examples)
        starts = np.flatnonzero(first)
        for a, b in zip(starts.tolist(), [*starts[1:].tolist(), len(oq)]):
            examples[int(oq[a])] = [(int(opid[i]), round(float(os_[i]), 4)) for i in range(a, b) if sel[i]][:n_examples]
    return TypeCounts(taus=taus, identities=out, listings=np.asarray(listings, dtype=np.int64), own=own_count,
                      examples=examples, nearest_other=nearest)


def neighbourhood(queries: np.ndarray, valid: np.ndarray, q_noun: np.ndarray,
                  chunks: Iterator[tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]], taus: Sequence[float],
                  tau_any: float, *, query_chunk: int = 1024,
                  progress: Callable[[str], None] | None = None) -> NeighbourAccumulator:
    """Stream the universe (``chunks`` of (product ids, identities, noun ids, L2-normalised float32 vectors)) against
    the query centroids (float16 or float32, L2-normalised). Pure (no DB)."""
    say = progress or (lambda msg: None)
    acc = NeighbourAccumulator(len(queries), taus, tau_any)
    seen = 0
    for pids, idents, nouns, vecs in chunks:
        bt = np.ascontiguousarray(np.asarray(vecs, dtype=np.float32).T)
        for a in range(0, len(queries), query_chunk):
            qm = np.asarray(queries[a:a + query_chunk], dtype=np.float32)
            acc.add(a, qm @ bt, idents, pids, q_noun=q_noun[a:a + query_chunk], b_noun=nouns,
                    valid=valid[a:a + query_chunk])
        seen += len(pids)
        say(f"type neighbourhood: {seen:,} listings of the universe compared ({acc.hits:,} hits)")
    return acc


def noun_identities(nouns: Sequence[int], identities: Sequence[int]) -> dict[int, int]:
    """Distinct identities per noun id over the universe (-1 = no noun, skipped). Pure."""
    by: dict[int, set] = {}
    for nn, i in zip(nouns, identities):
        if nn >= 0:
            by.setdefault(int(nn), set()).add(int(i))
    return {k: len(v) for k, v in by.items()}


# ── DB ───────────────────────────────────────────────────────────────────────
def _rows(sql: str, params: list | None = None) -> list[tuple]:
    from django.db import connection

    with connection.cursor() as cur:
        cur.execute(sql, params or [])
        return cur.fetchall()


@dataclass
class Universe:
    pids: np.ndarray  # sorted
    clusters: np.ndarray
    identities: np.ndarray
    identity_version: str | None
    titles: list[str] = field(default_factory=list)  # title_core, aligned with pids
    group_info: dict = field(default_factory=dict)


def load_universe(build: str, identity_version: str | None) -> Universe:
    """Sellable members of the build's PRODUCT clusters (today's ``is_active`` / ``listing_kind``), their identity and
    ``title_core``."""
    from saturation_engine.services import supplier_identity as si
    from saturation_engine.services.clustering_v2.data import map_identities
    from saturation_engine.services.saturation_metrics import ELIGIBLE_LISTING_KINDS

    rows = _rows(
        """SELECT m.product_id, m.cluster_id, p.supplier_id, COALESCE(p.title_core, p.title, '')
           FROM cluster_membership_v2 m JOIN products p ON p.product_id = m.product_id
           WHERE m.build_version = %s AND m.level = 'PRODUCT'
             AND p.is_active AND p.listing_kind = ANY(%s) AND p.supplier_id IS NOT NULL
           ORDER BY m.product_id""", [build, list(ELIGIBLE_LISTING_KINDS)])
    arr = np.array([r[:3] for r in rows], dtype=np.int64).reshape(-1, 3)
    group_of = si.load_group_map(identity_version) if identity_version else {}
    idents = map_identities(arr[:, 2], group_of)
    info = {"version": identity_version, "accounts": int(len(np.unique(arr[:, 2]))),
            "identities": int(len(np.unique(idents))), "listings": int(len(arr))}
    return Universe(pids=arr[:, 0], clusters=arr[:, 1], identities=idents, identity_version=identity_version,
                    titles=[r[3] for r in rows], group_info=info)


def default_identity_version(build: str) -> str | None:
    """The build's identity version if ``supplier_groups`` still has it, else the most recent one there (``sg-v1``
    was replaced by ``sg-v2`` on 28 Sep: ``cv2.7`` is measured with ``sg-v2``)."""
    from saturation_engine.services import supplier_identity as si

    if not si.table_available():
        return None
    have = [v for (v,) in _rows("SELECT DISTINCT version FROM supplier_groups")]
    built = _rows("SELECT supplier_identity_version FROM clusters_v2 WHERE build_version = %s AND level = 'PRODUCT' "
                  "AND supplier_identity_version IS NOT NULL LIMIT 1", [build])
    if built and built[0][0] in have:
        return built[0][0]
    return max(have) if have else None


def query_clusters(build: str, scope: str = "views") -> list[int]:
    """Winners to measure: ``views`` = in some explorer view (``sat_view_m`` not null); ``explorer`` = every cluster
    the explorer scored (1 ≤ k ≤ 4); ``deliverable`` = in a view and through the value gate."""
    cond = {"views": "w.sat_view_m IS NOT NULL", "explorer": "w.explorer_version IS NOT NULL",
            "deliverable": "w.sat_view_m IS NOT NULL AND w.gate_passed"}[scope]
    return [int(c) for (c,) in _rows(
        f"SELECT w.cluster_id FROM winners_v2 w JOIN clusters_v2 c ON c.cluster_id = w.cluster_id "
        f"WHERE c.build_version = %s AND {cond} ORDER BY w.cluster_id", [build])]


def iter_bge(pids: np.ndarray, extra: Sequence[np.ndarray], chunk: int) -> Iterator[tuple]:
    """(product ids, *extra arrays aligned with them, L2-normalised bge vectors) in chunks of ``chunk`` product ids
    (``pids`` sorted; rows without a vector skipped). Each chunk is read and parsed on its own."""
    from saturation_engine.services.retrieval import fetch_vectors

    pids = np.asarray(pids, dtype=np.int64)
    for a in range(0, len(pids), chunk):
        want = pids[a:a + chunk]
        ids, mat = fetch_vectors(
            "SELECT product_id, emb_bge FROM product_title_embeddings WHERE emb_bge IS NOT NULL "
            "AND product_id = ANY(%s) ORDER BY product_id", [[int(x) for x in want]], 1024)
        if not len(ids):
            continue
        pos = np.searchsorted(want, ids)
        yield (ids, *(np.asarray(x[a:a + chunk])[pos] for x in extra), l2_normalize(mat))


@dataclass
class TypeRun:
    cluster_ids: list[int]
    counts: TypeCounts
    cfg: dict
    universe_info: dict
    n_members: np.ndarray
    has_vector: np.ndarray
    nouns: list[str | None]  # per query
    noun_suppliers: np.ndarray  # per query: identities of the whole noun (own included); 0 without noun
    timing: dict
    groups: list[dict | None] = field(default_factory=list)  # per query: its type group (D-473) or None


def catalog_kind(stats: Mapping, noun: str | None, cfg: Mapping = TYPE_V1) -> str:
    """``catalog`` («de catálogo / variedad»: many interchangeable models and suppliers that each sell several of them)
    or ``hero`` (a distinctive product): ``models >= catalog_min_models``, ``mpi >= catalog_min_mpi`` and either
    ``identities >= catalog_min_identities`` or ``models >= catalog_models_any_identities`` (H-529)."""
    models = int(stats.get("models") or 0)
    if (noun and models >= int(cfg["catalog_min_models"])
            and float(stats.get("mpi") or 0.0) >= float(cfg["catalog_min_mpi"])
            and (int(stats.get("identities") or 0) >= int(cfg.get("catalog_min_identities", 0))
                 or models >= int(cfg.get("catalog_models_any_identities", 10**9)))):
        return KIND_CATALOG
    return KIND_HERO


def measure(build: str, cfg: Mapping, *, clusters: Sequence[int] | None = None, scope: str = "views",
            identity_version: str | None = "auto", progress: Callable[[str], None] | None = None) -> TypeRun:
    """Type competition and type groups of the build's explorer clusters (read-only). Memory: the title centroids of
    every PRODUCT cluster of the universe in float16 (2 KB each), the query subset and one chunk of the universe."""
    say = progress or (lambda msg: None)
    t0 = time.monotonic()
    ver = default_identity_version(build) if identity_version == "auto" else identity_version
    uni = load_universe(build, ver)
    vocab = build_vocabulary(uni.titles, uni.identities, min_identities=int(cfg["vocab_min_identities"]))
    noun_names = sorted(vocab.nouns)
    noun_id = {w: i for i, w in enumerate(noun_names)}
    b_noun = np.array([noun_id.get(head_noun(t, vocab, max_scan=int(cfg["max_scan"])) or "", -1) for t in uni.titles],
                      dtype=np.int64)
    per_noun = noun_identities(b_noun.tolist(), uni.identities.tolist())
    say(f"universe: {uni.group_info['listings']:,} sellable listings, {uni.group_info['identities']:,} identities "
        f"({ver or 'accounts'}); {len(noun_names):,} head nouns, {int((b_noun >= 0).sum()):,} listings with one")
    # every PRODUCT cluster of the universe: noun (majority of its members), identities, title centroid
    all_cids, crow = np.unique(uni.clusters, return_inverse=True)
    crow = crow.reshape(-1)
    n_all = len(all_cids)
    c_votes: dict[int, list[str]] = {}
    c_idents: list[set] = [set() for _ in range(n_all)]
    for r, nn, ii in zip(crow.tolist(), b_noun.tolist(), uni.identities.tolist()):
        c_idents[r].add(int(ii))
        if nn >= 0:
            c_votes.setdefault(r, []).append(noun_names[nn])
    c_noun = [majority(c_votes.get(r, [])) for r in range(n_all)]
    c_noun_id = np.array([noun_id[x] if x else -1 for x in c_noun], dtype=np.int64)
    t1 = time.monotonic()
    cent = np.zeros((n_all, 1024), dtype=np.float16)
    c_has = np.zeros(n_all, dtype=bool)
    step = 16384  # centroids of 16,384 clusters at a time in float32 (64 MB)
    for a in range(0, n_all, step):
        sel = (crow >= a) & (crow < a + step)
        sums = np.zeros((min(step, n_all - a), 1024), dtype=np.float32)
        for ids, rr, vecs in iter_bge(uni.pids[sel], [crow[sel]], int(cfg["base_chunk"])):
            np.add.at(sums, rr - a, vecs)
            c_has[rr] = True
        cent[a:a + len(sums)] = l2_normalize(sums).astype(np.float16)
        del sums
    say(f"centroids: {int(c_has.sum()):,}/{n_all:,} PRODUCT clusters with a title vector "
        f"({time.monotonic() - t1:.0f} s)")
    # type groups over every cluster (D-473)
    t2 = time.monotonic()
    group_of, glabel = group_by_noun(c_noun, cent, float(cfg["group_cut"]))
    gstats = group_stats(group_of, c_idents)
    say(f"type groups: {len(gstats):,} ({time.monotonic() - t2:.0f} s)")
    # queries
    cids = list(clusters) if clusters is not None else query_clusters(build, scope)
    n = len(cids)
    if n > 200_000:
        raise ValueError("too many queries for one pass (> 200,000): pass a subset of clusters")
    q_arr = np.asarray(cids, dtype=np.int64)
    if n and n_all:
        pos = np.clip(np.searchsorted(all_cids, q_arr), 0, n_all - 1)
        present = all_cids[pos] == q_arr
    else:
        pos, present = np.zeros(n, dtype=np.int64), np.zeros(n, dtype=bool)
    q_rows = np.where(present, pos, -1)
    qidx_of_row = np.full(n_all, -1, dtype=np.int64)
    qidx_of_row[q_rows[present]] = np.flatnonzero(present)
    member = qidx_of_row[crow] if n_all else np.zeros(0, dtype=np.int64)
    is_member = member >= 0
    n_members = np.bincount(member[is_member], minlength=n)[:n]
    own_q, own_ident = member[is_member], uni.identities[is_member]
    safe_rows = np.maximum(q_rows, 0)
    has = present & (c_has[safe_rows] if n_all else np.zeros(n, dtype=bool))
    q_noun = np.where(present, c_noun_id[safe_rows] if n_all else -1, -1)
    qvec = np.zeros((n, 1024), dtype=np.float16)
    qvec[present] = cent[q_rows[present]]
    own_by_q: dict[int, set] = {}
    for qq, ii in zip(own_q.tolist(), own_ident.tolist()):
        own_by_q.setdefault(qq, set()).add(int(ii))
    by_noun_ident: dict[int, set] = {}
    wanted = set(q_noun[q_noun >= 0].tolist())
    for nn, ii in zip(b_noun.tolist(), uni.identities.tolist()):
        if nn in wanted:
            by_noun_ident.setdefault(nn, set()).add(int(ii))
    noun_sup = np.array([len(by_noun_ident.get(int(q_noun[i]), set()) | own_by_q.get(i, set())) if q_noun[i] >= 0
                         else 0 for i in range(n)], dtype=np.int64)
    # the groups of the queries: stats, kind and the medoid cluster (most central title) as the group's label
    q_groups: list[dict | None] = [None] * n
    wanted_g = {int(group_of[q_rows[i]]) for i in range(n) if has[i]}
    members_of: dict[int, list[int]] = {}
    for r, g in enumerate(group_of.tolist()):
        if g in wanted_g:
            members_of.setdefault(g, []).append(r)
    medoid: dict[int, int] = {}
    for g, rows in members_of.items():
        if len(rows) == 1:
            medoid[g] = rows[0]
            continue
        x = cent[rows].astype(np.float32)
        medoid[g] = rows[int(np.argmax(x @ x.mean(axis=0)))]
    med_titles = dict(_rows("SELECT cluster_id, canonical_title FROM clusters_v2 WHERE cluster_id = ANY(%s)",
                            [[int(all_cids[r]) for r in medoid.values()]])) if medoid else {}
    for i in range(n):
        if not has[i]:
            continue
        g = int(group_of[q_rows[i]])
        st = gstats[g]
        q_groups[i] = {"id": g, "noun": glabel.get(g), "label": med_titles.get(int(all_cids[medoid[g]])),
                       "medoid_cluster_id": int(all_cids[medoid[g]]), "models": st["models"],
                       "identities": st["identities"], "mpi": st["mpi"], "share3": st["share3"],
                       "kind": catalog_kind(st, glabel.get(g), cfg)}
    kinds = Counter(catalog_kind(st, glabel.get(g), cfg) for g, st in gstats.items())
    del cent
    t3 = time.monotonic()
    acc = neighbourhood(qvec, has, q_noun, iter_bge(uni.pids, [uni.identities, b_noun], int(cfg["base_chunk"])),
                        cfg["tau_grid"], float(cfg["tau_any"]), query_chunk=int(cfg["query_chunk"]), progress=say)
    pairs = acc.finish()
    counts = count_identities(n, pairs, acc.taus, acc.listings, own_q, own_ident,
                              tau_examples=float(cfg["tau_noun"]), n_examples=int(cfg["examples"]))
    t4 = time.monotonic()
    info = {**uni.group_info, "head_nouns": len(noun_names), "listings_with_noun": int((b_noun >= 0).sum()),
            "product_clusters": n_all, "type_groups": len(gstats), "type_groups_by_kind": dict(kinds),
            "queries": n, "queries_with_vector": int(has.sum()), "queries_with_noun": int((q_noun >= 0).sum()),
            "hits": acc.hits, "pairs": int(len(pairs[0])),
            "top_nouns": sorted(((noun_names[k], v) for k, v in per_noun.items()), key=lambda kv: -kv[1])[:30]}
    return TypeRun(cluster_ids=cids, counts=counts, cfg=dict(cfg), universe_info=info, n_members=n_members,
                   has_vector=has, nouns=[noun_names[x] if x >= 0 else None for x in q_noun.tolist()],
                   noun_suppliers=noun_sup, groups=q_groups,
                   timing={"load_s": round(t1 - t0, 1), "centroids_s": round(t2 - t1, 1),
                           "groups_s": round(t3 - t2, 1), "neighbourhood_s": round(t4 - t3, 1)})


def example_titles(pids: Sequence[int]) -> dict[int, str]:
    if not pids:
        return {}
    return {int(p): t for p, t in _rows("SELECT product_id, title FROM products WHERE product_id = ANY(%s)",
                                        [sorted({int(x) for x in pids})])}


def breakdown_for(run: TypeRun, i: int, titles: Mapping[int, str]) -> dict:
    c = run.counts
    near = None if c.nearest_other is None or math.isnan(float(c.nearest_other[i])) else round(
        float(c.nearest_other[i]), 4)
    return {
        "version": run.cfg["version"], "tau_noun": float(run.cfg["tau_noun"]), "tau_any": float(run.cfg["tau_any"]),
        "identity_version": run.universe_info.get("version"), "noun": run.nouns[i],
        "noun_suppliers": int(run.noun_suppliers[i]) if run.nouns[i] else None,
        "own_identities": int(c.own[i]), "members": int(run.n_members[i]),
        "grid": {f"{t:.2f}": [int(c.identities[j][i]), int(c.listings[j][i])] for j, t in enumerate(c.taus)},
        "nearest_other_sim": near,
        "examples": [{"product_id": p, "title": titles.get(p), "sim": s} for p, s in c.examples[i]],
        "group": run.groups[i] if run.groups else None,
    }


def _pct(x: np.ndarray) -> dict:
    if not len(x):
        return {}
    return {f"p{q}": int(np.percentile(x, q, method="lower")) for q in (10, 25, 50, 75, 80, 90, 95, 99)} | {
        "max": int(x.max()), "mean": round(float(x.mean()), 1)}


def summarize(run: TypeRun, *, view_m: Mapping[int, int | None] | None = None,
              deliverable: Mapping[int, bool] | None = None) -> dict:
    """Distribution of ``type_suppliers`` (percentiles, levels) over the measured clusters and, with ``view_m`` /
    ``deliverable``, over the deliverables of each view."""
    ident, lst = run.counts.at(float(run.cfg["tau_noun"]))
    has = run.has_vector

    nouned = np.array([bool(x) for x in run.nouns], dtype=bool)

    def levels(sel: np.ndarray) -> dict:
        out = {lv: int(sum(1 for v in ident[sel & nouned].tolist() if level_of(v, run.cfg) == lv)) for lv in LEVELS}
        out["unknown"] = int((sel & ~nouned).sum())
        return out

    def kinds(sel: np.ndarray) -> dict:
        c = Counter((run.groups[i] or {}).get("kind") or "none" for i in np.flatnonzero(sel).tolist()) \
            if run.groups else Counter()
        cat_groups = {(run.groups[i] or {}).get("id") for i in np.flatnonzero(sel).tolist()
                      if run.groups and (run.groups[i] or {}).get("kind") == KIND_CATALOG}
        return {**dict(c), "catalog_groups": len(cat_groups)}

    out = {"version": run.cfg["version"], "tau_noun": run.cfg["tau_noun"], "tau_any": run.cfg["tau_any"],
           "low_max": run.cfg["low_max"], "mid_max": run.cfg["mid_max"], "universe": run.universe_info,
           "timing_s": run.timing,
           "all": {"n": int(has.sum()), "type_suppliers": _pct(ident[has]), "type_listings": _pct(lst[has]),
                   "noun_suppliers": _pct(run.noun_suppliers[has]), "levels": levels(has), "kinds": kinds(has),
                   "grid": {f"{t:.2f}": _pct(run.counts.identities[j][has]) for j, t in enumerate(run.counts.taus)}}}
    if view_m is not None:
        by_m = {}
        for m in (1, 2, 3, 4):
            sel = np.array([view_m.get(c) is not None and view_m[c] <= m and (deliverable is None or
                                                                                bool(deliverable.get(c)))
                            for c in run.cluster_ids], dtype=bool) & has
            by_m[str(m)] = {"n": int(sel.sum()), "type_suppliers": _pct(ident[sel]), "levels": levels(sel),
                            "kinds": kinds(sel)}
        out["by_view"] = by_m
    return out


def persist(build: str, run: TypeRun, *, batch_size: int = 2000) -> dict:
    """Write ``TYPE_FIELDS`` of the measured winners (only those columns). Winners of the build not measured get them
    NULL (a stale value of an earlier run must not survive)."""
    from django.db import transaction

    from saturation_engine.models import WinnerV2

    ident, lst = run.counts.at(float(run.cfg["tau_noun"]))
    titles = example_titles([p for ex in run.counts.examples for p, _ in ex])
    row_of = {c: i for i, c in enumerate(run.cluster_ids)}
    written = cleared = 0
    with transaction.atomic():
        objs = list(WinnerV2.objects.filter(cluster__build_version=build).only("id", "cluster_id", *TYPE_FIELDS))
        dirty = []
        for w in objs:
            i = row_of.get(w.cluster_id)
            if i is None or not run.has_vector[i]:
                if w.type_version is not None:
                    for f in TYPE_FIELDS:
                        setattr(w, f, None)
                    dirty.append(w)
                    cleared += 1
                continue
            w.type_suppliers = int(ident[i])
            w.type_listings = int(lst[i])
            w.type_level = type_level_for(int(ident[i]), run.nouns[i], run.cfg)
            w.type_version = run.cfg["version"]
            w.type_breakdown = breakdown_for(run, i, titles)
            grp = run.groups[i] if run.groups else None
            w.type_group = None if grp is None else int(grp["id"])
            w.type_kind = None if grp is None else grp["kind"]
            dirty.append(w)
            written += 1
        WinnerV2.objects.bulk_update(dirty, TYPE_FIELDS, batch_size=batch_size)
    return {"written": written, "cleared": cleared}


def clear(build: str) -> int:
    from saturation_engine.models import WinnerV2

    return WinnerV2.objects.filter(build_version=build).exclude(type_version=None).update(
        **{f: None for f in TYPE_FIELDS})
