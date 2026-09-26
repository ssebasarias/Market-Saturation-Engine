"""Cross-supplier duplicate photos from perceptual hashes (``image_hashes``).

Two products whose images share a pHash (Hamming ≤ ``max_hamming``) and that
belong to *different* suppliers are almost certainly the same item re-listed:
free positive labels for calibration (research 01 §6) and a retrieval channel
for plan v2 (fase 2). Same-supplier pairs are returned only on request, for
diagnostics (variants / re-publications).

Algorithm
---------
* **Exact** matches: SQL self-join on ``phash`` (index-backed).
* **Near** matches: pigeonhole multi-index search in numpy. The 64 bits are
  split into ``max_hamming + 1`` contiguous segments; two hashes within
  distance ``k`` must agree exactly on at least one segment, so bucketing by
  each segment and comparing only inside buckets is *exact* (no misses), unlike
  blocking on a single 16-bit prefix.
* **Placeholders** (the same picture in more than ``placeholder_max_products``
  products — "sin imagen", shipping banners, size charts) are excluded; list
  them with :func:`find_placeholder_hashes`.
* **Flat-background pictures** (``low_information``: unbalanced aHash — black,
  white, a slender object on white) and **generic images** (a photo whose
  near-duplicates span >= ``GENERIC_MIN_PRODUCTS`` products with unrelated
  titles: "PRODUCTO PRIVADO", brand banners, promo templates) can be excluded
  with ``exclude_low_information`` / ``exclude_generic``; both are on in
  :func:`free_positive_pairs` (see H-083 / D-046).
"""

from __future__ import annotations

import random
import re
import unicodedata
from dataclasses import dataclass
from typing import Iterable, Mapping, Sequence

import numpy as np

from saturation_engine.services.image_hashing import hamming, hex_to_int64
from saturation_engine.services.image_urls import resolve_image_url

DEFAULT_MAX_HAMMING = 4
DEFAULT_PLACEHOLDER_MAX_PRODUCTS = 50
# An aHash with |ones - 32| >= 13 means ≥ 70 % of the thumbnail is brighter
# (or darker) than the mean: a small or slender object on a flat background.
# pHash collides easily between such pictures (see H-083 / D-046).
LOW_INFO_AHASH_IMBALANCE = 13
# A photo whose near-duplicates (<= max_hamming) cover at least this many
# products, whose titles mostly share no word, is a banner/placeholder.
GENERIC_MIN_PRODUCTS = 6
GENERIC_MAX_TITLE_COHERENCE = 0.5
_BLOCK = 512
_WORD = re.compile(r"[a-z0-9]+")
_STOPWORDS = frozenset(
    "de la el en y para con por los las un una x del al a o sin tu su mas the and for with".split()
)


@dataclass(frozen=True)
class HashRow:
    image_id: int
    product_id: int
    supplier_id: int | None
    phash_int: int
    dhash: str | None = None
    ahash: str | None = None


@dataclass(frozen=True)
class PairHit:
    product_a: int  # always product_a < product_b
    product_b: int
    supplier_a: int | None
    supplier_b: int | None
    image_a: int  # image of product_a in the closest image pair
    image_b: int
    hamming: int  # min pHash distance over all image pairs
    dhash_hamming: int | None  # dHash distance of that closest pair
    n_image_pairs: int  # image pairs within the threshold
    same_supplier: bool
    ahash_imbalance: int | None = None  # max |ones-32| of the aHash of both images

    @property
    def low_information(self) -> bool:
        """Closest pair involves a flat-background picture (pHash-collision prone)."""
        return self.ahash_imbalance is not None and self.ahash_imbalance >= LOW_INFO_AHASH_IMBALANCE


@dataclass(frozen=True)
class GenericImage:
    image_id: int
    n_products: int  # distinct products with this photo (<= max_hamming), own included
    n_suppliers: int
    title_coherence: float  # share of product pairs whose titles share a word


@dataclass(frozen=True)
class PlaceholderHash:
    phash: str
    n_products: int
    n_suppliers: int
    n_images: int
    sample_image_id: int
    sample_url: str


# ───────────────────────────── pure pass ─────────────────────────────


def _segments(max_hamming: int) -> list[tuple[int, int]]:
    """(shift, width) of ``max_hamming + 1`` contiguous segments of 64 bits."""
    m = max_hamming + 1
    widths = [64 // m + (1 if i < 64 % m else 0) for i in range(m)]
    out, shift = [], 0
    for w in widths:
        out.append((shift, w))
        shift += w
    return out


def _as_uint64(values: Iterable[int]) -> np.ndarray:
    return np.array([v & 0xFFFFFFFFFFFFFFFF for v in values], dtype=np.uint64)


def _candidate_image_pairs(h: np.ndarray, max_hamming: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """All index pairs (i < j) with popcount(h[i] ^ h[j]) ≤ max_hamming."""
    n = len(h)
    empty = (np.empty(0, np.int64), np.empty(0, np.int64), np.empty(0, np.uint8))
    if n < 2:
        return empty
    parts_i, parts_j, parts_d = [], [], []
    for shift, width in _segments(max_hamming):
        key = (h >> np.uint64(shift)) & np.uint64((1 << width) - 1)
        order = np.argsort(key, kind="stable")
        ks = key[order]
        cuts = np.flatnonzero(ks[1:] != ks[:-1]) + 1
        starts = np.concatenate(([0], cuts))
        ends = np.concatenate((cuts, [n]))
        multi = (ends - starts) > 1
        for s, e in zip(starts[multi], ends[multi]):
            idx = order[s:e]
            hv = h[idx]
            for b0 in range(0, len(idx), _BLOCK):
                blk = idx[b0 : b0 + _BLOCK]
                d = np.bitwise_count(hv[b0 : b0 + _BLOCK, None] ^ hv[None, :])
                ii, jj = np.nonzero(d <= max_hamming)
                a, b = blk[ii], idx[jj]
                keep = a < b
                if keep.any():
                    parts_i.append(a[keep])
                    parts_j.append(b[keep])
                    parts_d.append(d[ii, jj][keep])
    if not parts_i:
        return empty
    i = np.concatenate(parts_i).astype(np.int64)
    j = np.concatenate(parts_j).astype(np.int64)
    d = np.concatenate(parts_d)
    _, first = np.unique(i * n + j, return_index=True)
    return i[first], j[first], d[first]


def ahash_imbalance(ahash_hex: str | None) -> int | None:
    """|popcount - bits/2| of an aHash: 0 = balanced, large = flat background."""
    if not ahash_hex:
        return None
    return abs(int(ahash_hex, 16).bit_count() - len(ahash_hex) * 2)


def title_tokens(title: str | None) -> set[str]:
    """Lower-case, accent-free content words of a title (for coherence checks)."""
    t = unicodedata.normalize("NFKD", (title or "").lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return {w for w in _WORD.findall(t) if len(w) > 1 and w not in _STOPWORDS}


def title_coherence(titles: Sequence[str], *, max_pairs: int = 500, seed: int = 0) -> float:
    """Share of title pairs with at least one word in common (sampled if many)."""
    toks = [title_tokens(t) for t in titles]
    n = len(toks)
    if n < 2:
        return 1.0
    pairs = [(a, b) for a in range(n) for b in range(a + 1, n)]
    if len(pairs) > max_pairs:
        pairs = random.Random(seed).sample(pairs, max_pairs)
    return sum(bool(toks[a] & toks[b]) for a, b in pairs) / len(pairs)


def find_generic_images(
    rows: Sequence[HashRow],
    titles: Mapping[int, str],
    *,
    max_hamming: int = DEFAULT_MAX_HAMMING,
    min_products: int = GENERIC_MIN_PRODUCTS,
    max_title_coherence: float = GENERIC_MAX_TITLE_COHERENCE,
) -> dict[int, GenericImage]:
    """Images reused across many unrelated products (banners, placeholders).

    For every image, its *family* is the set of products having a photo within
    ``max_hamming`` (plus its own product). A family of ``min_products`` or more
    whose titles are incoherent (share of title pairs with a common word below
    ``max_title_coherence``) marks the image as generic. Coherent big families
    (a viral item sold by many suppliers with the same photo) are kept.
    """
    rows = [r for r in rows if r.phash_int is not None]
    h = _as_uint64(r.phash_int for r in rows)
    i, j, _ = _candidate_image_pairs(h, max_hamming)
    family: dict[int, set[int]] = {}
    for a, b in zip(i.tolist(), j.tolist()):
        pa, pb = rows[a].product_id, rows[b].product_id
        if pa == pb:
            continue
        family.setdefault(a, {pa}).add(pb)
        family.setdefault(b, {pb}).add(pa)
    supplier = {r.product_id: r.supplier_id for r in rows}
    cache: dict[frozenset, float] = {}
    out: dict[int, GenericImage] = {}
    for idx, prods in family.items():
        if len(prods) < min_products:
            continue
        key = frozenset(prods)
        if key not in cache:
            cache[key] = title_coherence([titles.get(p, "") for p in sorted(prods)])
        coh = cache[key]
        if coh < max_title_coherence:
            img = rows[idx].image_id
            out[img] = GenericImage(img, len(prods), len({supplier[p] for p in prods}), round(coh, 3))
    return out


def _classify(sa, sb) -> bool | None:
    """True = same supplier, False = different, None = unknown supplier."""
    if sa is None or sb is None:
        return None
    return sa == sb


def _aggregate(
    candidates: Iterable[tuple[HashRow, HashRow, int]],
    include_same_supplier: bool,
) -> list[PairHit]:
    """Image pairs → one PairHit per product pair (closest image pair wins)."""
    best: dict[tuple[int, int], tuple] = {}
    counts: dict[tuple[int, int], int] = {}
    for ra, rb, d in candidates:
        if ra.product_id == rb.product_id:
            continue
        same = _classify(ra.supplier_id, rb.supplier_id)
        if same is None or (same and not include_same_supplier):
            continue
        if ra.product_id > rb.product_id:
            ra, rb = rb, ra
        key = (ra.product_id, rb.product_id)
        dd = hamming(ra.dhash, rb.dhash) if ra.dhash and rb.dhash and len(ra.dhash) == len(rb.dhash) else None
        rank = (int(d), 99 if dd is None else dd, ra.image_id, rb.image_id)
        counts[key] = counts.get(key, 0) + 1
        if key not in best or rank < best[key][0]:
            best[key] = (rank, ra, rb, dd, same)
    hits = [
        PairHit(
            product_a=ra.product_id,
            product_b=rb.product_id,
            supplier_a=ra.supplier_id,
            supplier_b=rb.supplier_id,
            image_a=ra.image_id,
            image_b=rb.image_id,
            hamming=rank[0],
            dhash_hamming=dd,
            n_image_pairs=counts[key],
            same_supplier=bool(same),
            ahash_imbalance=_pair_imbalance(ra, rb),
        )
        for key, (rank, ra, rb, dd, same) in best.items()
    ]
    hits.sort(key=lambda h: (h.hamming, h.product_a, h.product_b))
    return hits


def _pair_imbalance(ra: HashRow, rb: HashRow) -> int | None:
    vals = [v for v in (ahash_imbalance(ra.ahash), ahash_imbalance(rb.ahash)) if v is not None]
    return max(vals) if vals else None


def near_duplicate_pairs(
    rows: Sequence[HashRow],
    *,
    max_hamming: int = DEFAULT_MAX_HAMMING,
    exclude_phash_ints: Iterable[int] = (),
    include_same_supplier: bool = False,
) -> list[PairHit]:
    """Product pairs with some image pair at pHash distance ≤ ``max_hamming``."""
    excluded = set(exclude_phash_ints)
    rows = [r for r in rows if r.phash_int is not None and r.phash_int not in excluded]
    h = _as_uint64(r.phash_int for r in rows)
    i, j, d = _candidate_image_pairs(h, max_hamming)
    return _aggregate(
        ((rows[a], rows[b], dist) for a, b, dist in zip(i.tolist(), j.tolist(), d.tolist())),
        include_same_supplier,
    )


def nearest_cross_supplier_hamming(
    rows: Sequence[HashRow],
    *,
    exclude_phash_ints: Iterable[int] = (),
    block: int = 128,
    same_supplier: bool = False,
) -> dict[int, int]:
    """product_id → pHash distance to its nearest image of another supplier.

    Brute force in numpy (n² popcounts in blocks); ~1 min for 60k images.
    With ``same_supplier=True`` the neighbour must be another product of the
    *same* supplier instead (null distribution for calibration).
    Products without any eligible neighbour are omitted.
    """
    excluded = set(exclude_phash_ints)
    rows = [r for r in rows if r.phash_int is not None and r.phash_int not in excluded and r.supplier_id is not None]
    if not rows:
        return {}
    h = _as_uint64(r.phash_int for r in rows)
    sup = np.array([r.supplier_id for r in rows], dtype=np.int64)
    prod = np.array([r.product_id for r in rows], dtype=np.int64)
    img_nn = np.full(len(rows), 255, dtype=np.int16)
    for b0 in range(0, len(rows), block):
        sl = slice(b0, b0 + block)
        d = np.bitwise_count(h[sl, None] ^ h[None, :]).astype(np.int16)
        same_sup = sup[sl, None] == sup[None, :]
        invalid = (~same_sup) if same_supplier else same_sup
        invalid |= prod[sl, None] == prod[None, :]
        d[invalid] = 255
        img_nn[sl] = d.min(axis=1)
    out: dict[int, int] = {}
    for p, v in zip(prod.tolist(), img_nn.tolist()):
        if v <= 64 and v < out.get(p, 255):
            out[p] = v
    return out


# ───────────────────────────── SQL helpers ─────────────────────────────

_ROWS_SQL = """
    SELECT ih.image_id, ih.product_id, p.supplier_id, ih.phash_int, ih.dhash, ih.ahash
    FROM image_hashes ih
    JOIN products p ON p.product_id = ih.product_id
    WHERE ih.status = 'OK' AND ih.phash_int IS NOT NULL {active}
"""


def load_titles(product_ids: Iterable[int] | None = None) -> dict[int, str]:
    from django.db import connection

    with connection.cursor() as cur:
        if product_ids is None:
            cur.execute("SELECT product_id, title FROM products")
        else:
            cur.execute(
                "SELECT product_id, title FROM products WHERE product_id = ANY(%s)", [list(product_ids)]
            )
        return dict(cur.fetchall())


def load_hash_rows(*, active_only: bool = False) -> list[HashRow]:
    from django.db import connection

    with connection.cursor() as cur:
        cur.execute(_ROWS_SQL.format(active="AND p.is_active" if active_only else ""))
        return [HashRow(*r) for r in cur.fetchall()]


def find_placeholder_hashes(
    max_products: int = DEFAULT_PLACEHOLDER_MAX_PRODUCTS,
) -> list[PlaceholderHash]:
    """pHashes shared by more than ``max_products`` distinct products."""
    from django.db import connection

    sql = """
        SELECT ih.phash,
               count(DISTINCT ih.product_id) AS n_products,
               count(DISTINCT p.supplier_id) AS n_suppliers,
               count(*) AS n_images,
               min(ih.image_id) AS sample_image_id
        FROM image_hashes ih
        JOIN products p ON p.product_id = ih.product_id
        WHERE ih.status = 'OK' AND ih.phash IS NOT NULL
        GROUP BY ih.phash
        HAVING count(DISTINCT ih.product_id) > %s
        ORDER BY n_products DESC, ih.phash
    """
    with connection.cursor() as cur:
        cur.execute(sql, [max_products])
        rows = cur.fetchall()
        urls: dict[int, str] = {}
        if rows:
            cur.execute(
                "SELECT id, url FROM product_images WHERE id = ANY(%s)", [[r[4] for r in rows]]
            )
            urls = dict(cur.fetchall())
    return [PlaceholderHash(r[0], r[1], r[2], r[3], r[4], resolve_image_url(urls.get(r[4])) or "") for r in rows]


def exact_phash_pairs(
    *,
    max_products_per_hash: int | None = DEFAULT_PLACEHOLDER_MAX_PRODUCTS,
    include_same_supplier: bool = False,
    active_only: bool = False,
    exclude_image_ids: Iterable[int] = (),
) -> list[PairHit]:
    """Product pairs sharing an identical pHash (SQL self-join on ``phash``).

    Hashes present in more than ``max_products_per_hash`` products are treated
    as placeholders and skipped (``None`` disables the filter).
    """
    from django.db import connection

    active = "AND p.is_active" if active_only else ""
    having = "HAVING count(DISTINCT product_id) BETWEEN 2 AND %(maxp)s" if max_products_per_hash else "HAVING count(DISTINCT product_id) >= 2"
    same = "" if include_same_supplier else "AND a.supplier_id <> b.supplier_id"
    sql = f"""
        WITH h AS (
            SELECT ih.image_id, ih.product_id, p.supplier_id, ih.phash, ih.phash_int, ih.dhash, ih.ahash
            FROM image_hashes ih
            JOIN products p ON p.product_id = ih.product_id
            WHERE ih.status = 'OK' AND ih.phash IS NOT NULL
              AND p.supplier_id IS NOT NULL {active}
        ), shared AS (
            SELECT phash FROM h GROUP BY phash {having}
        )
        SELECT a.image_id, a.product_id, a.supplier_id, a.phash_int, a.dhash, a.ahash,
               b.image_id, b.product_id, b.supplier_id, b.phash_int, b.dhash, b.ahash
        FROM shared s
        JOIN h a ON a.phash = s.phash
        JOIN h b ON b.phash = s.phash AND a.product_id < b.product_id {same}
    """
    with connection.cursor() as cur:
        cur.execute(sql, {"maxp": max_products_per_hash})
        pairs = [(HashRow(*r[:6]), HashRow(*r[6:]), 0) for r in cur.fetchall()]
    skip = set(exclude_image_ids)
    if skip:
        pairs = [p for p in pairs if p[0].image_id not in skip and p[1].image_id not in skip]
    return _aggregate(pairs, include_same_supplier)


def find_cross_supplier_duplicates(
    max_hamming: int = DEFAULT_MAX_HAMMING,
    *,
    include_same_supplier: bool = False,
    placeholder_max_products: int | None = DEFAULT_PLACEHOLDER_MAX_PRODUCTS,
    active_only: bool = False,
    exclude_low_information: bool = False,
    exclude_generic: bool = False,
) -> list[PairHit]:
    """Product pairs from different suppliers whose photos match.

    ``hamming`` is the minimal pHash distance over any image pair. Exact
    matches come from SQL; ``max_hamming > 0`` adds the multi-index pass.
    ``include_same_supplier=True`` also returns same-supplier pairs
    (``same_supplier=True``) for diagnostics. ``exclude_low_information`` and
    ``exclude_generic`` drop flat-background and banner/placeholder images
    before matching (a product pair can still match through other photos).
    """
    rows: list[HashRow] = []
    skip: set[int] = set()
    if exclude_low_information or exclude_generic or max_hamming > 0:
        rows = load_hash_rows(active_only=active_only)
    if exclude_low_information:
        skip |= {
            r.image_id for r in rows if (ahash_imbalance(r.ahash) or 0) >= LOW_INFO_AHASH_IMBALANCE
        }
    if exclude_generic:
        skip |= set(find_generic_images(rows, load_titles(), max_hamming=max(max_hamming, 4)))
    merged: dict[tuple[int, int], PairHit] = {
        (h.product_a, h.product_b): h
        for h in exact_phash_pairs(
            max_products_per_hash=placeholder_max_products,
            include_same_supplier=include_same_supplier,
            active_only=active_only,
            exclude_image_ids=skip,
        )
    }
    if max_hamming > 0:
        excluded: set[int] = set()
        if placeholder_max_products:
            excluded = {hex_to_int64(p.phash) for p in find_placeholder_hashes(placeholder_max_products)}
        near = near_duplicate_pairs(
            [r for r in rows if r.image_id not in skip],
            max_hamming=max_hamming,
            exclude_phash_ints=excluded,
            include_same_supplier=include_same_supplier,
        )
        for h in near:
            key = (h.product_a, h.product_b)
            if key not in merged or h.hamming < merged[key].hamming:
                merged[key] = h
    return sorted(merged.values(), key=lambda h: (h.hamming, h.product_a, h.product_b))


def free_positive_pairs(max_hamming: int = DEFAULT_MAX_HAMMING, **kwargs) -> list[PairHit]:
    """Cross-supplier photo matches usable as positive labels.

    Same as :func:`find_cross_supplier_duplicates` with flat-background and
    generic images excluded (visual check in
    docs/evidencia/2026-09-24-image-hashes.md §7).
    """
    kwargs.setdefault("exclude_low_information", True)
    kwargs.setdefault("exclude_generic", True)
    return find_cross_supplier_duplicates(max_hamming, **kwargs)


# ─────────────────── placeholder main images (review queue H-152, bands-v3 / ranking D-331…D-333) ───────────────────

#: Dropi's "private listing" banner is uploaded as ``…PRIVADO.png`` (H-152).
PLACEHOLDER_URL_SUFFIX = "privado.png"
#: Placeholder files by the words of the uploaded file name (H-317, D-331). Dropi keeps the name the supplier uploaded
#: ("…/1756841433PRIVADO.png", "…/1759852000Imagen-no-disponible.png", "…/1702941612Shopify-Logo.png"). The words are
#: matched on the file name only (not the host), lower case, without accents, with every non-alphanumeric run turned
#: into a space ("senal_privado_en" and "img privado (2)" match; "catalogo", "disponibles" do not).
#:
#: * **strong** words name a placeholder on their own: "privado/a" (the banner of a private listing; 374 main photos
#:   of the active catalogue of 2026-09-25), "no disponible", "sin imagen", "no image", "placeholder";
#: * **weak** words — "logo…", "shopify" — also name Canva templates and shop exports used for real product photos
#:   ("Copia de … Minimalist Modern Initial Font Logo.png" on a supplement jar, "product_2048_shopify.png" on a blouse:
#:   9 of 32 "logo" names of a random sample were real photos, docs/evidencia/2026-09-26-bands-v3.md §2). A weak name
#:   counts only when it says nothing else ("logo.jpg", "LOGO (2).png", "Shopify-Logo.png") or when the same picture
#:   (exact pHash) is the main photo of ``WEAK_NAME_MIN_PRODUCTS`` or more listings — a shop logo is reused, a
#:   product photo is not. "con logo" / "sin logo" never count (a product that carries a logo).
PLACEHOLDER_STRONG_RE = re.compile(
    r"\b(?:privad[oa]s?|no ?disponible|sin ?imagen|no ?image|placeholder|image not found)\b")
PLACEHOLDER_WEAK_RE = re.compile(r"\b(?:(?<!con )(?<!sin )logo\w*|shopify)\b")
#: words that do not make a weak name informative ("logo copia copia", "logo 2 png", "shopify logo")
_FILLER_WORDS = frozenset("""
logo logos logotipo logotipos shopify copia de del img image imagen foto final nuevo nueva new oficial png jpg jpeg
webp gif
""".split())
#: a weak-named picture that is the main photo of at least this many listings is a reused logo
WEAK_NAME_MIN_PRODUCTS = 2
#: pHash (hex, ``image_hashes.phash``) of known placeholder pictures on main photos (H-317, D-331), checked by eye:
#: the "PRODUCTO PRIVADO · Mercado Corato" banners (two files, 4 + 2 listings, fewer than ``GENERIC_MIN_PRODUCTS``
#: and with coherent titles, so the shared-hash rule misses them) and the red "IMAGEN NO DISPONIBLE" circle (9
#: listings, also uploaded as "no disponible.png").
KNOWN_PLACEHOLDER_PHASHES: frozenset[str] = frozenset({
    "bb06c1ec1c1b4df1",  # PRODUCTO PRIVADO · Mercado Corato (candado), 1914424, 1875112, 2147293…
    "bac7c1cc3c1acf30",  # PRODUCTO PRIVADO · Mercado Corato (escudo), 1763028…
    "ae98fd673091c21e",  # IMAGEN NO DISPONIBLE (círculo rojo), 1817367, 2093755…
})
#: A main image under 3 KB is an icon or a blank frame, not a product photo — for the review queue (H-152). bands-v3
#: and ranking-v2m do **not** use this rule (``small_files=False``): 8 of 10 main photos under 3 KB of a random sample
#: of ``cv2.5`` were real product thumbnails (docs/evidencia/2026-09-26-bands-v3.md §2); they use the flat-hash rule.
PLACEHOLDER_MAX_BYTES = 3000
#: A pHash with at most this many bits set (or at least 64 minus it) is a flat, blank picture: the DCT pHash sets
#: about half of the 64 bits of any real photo (the coefficients above their median).
PLACEHOLDER_FLAT_MAX_BITS = 8
#: The title coherence of a very large pHash family is computed on a deterministic sample of this many products
#: (``title_coherence`` enumerates every title pair: a hub shared by thousands of listings would not fit in memory).
PLACEHOLDER_COHERENCE_SAMPLE = 200

#: Why a main image is a placeholder (value of :func:`placeholder_main_images`).
PH_URL = "url"  # file name of a placeholder (PRIVADO.png, Imagen-no-disponible, "logo.jpg"…)
PH_LOGO_SHARED = "logo_reutilizado"  # a "logo"/"shopify" file name on the main photo of >= 2 listings
PH_SMALL = "archivo_pequeno"  # file under PLACEHOLDER_MAX_BYTES (review queue only)
PH_FLAT = "hash_plano"  # a blank / flat picture (pHash with <= PLACEHOLDER_FLAT_MAX_BITS bits set, or >= 64 - that)
PH_KNOWN_HASH = "hash_conocido"  # pHash in KNOWN_PLACEHOLDER_PHASHES
PH_SHARED = "hash_compartido"  # exact pHash shared by >= min_products products with incoherent titles

#: filename_kind() values
NAME_STRONG, NAME_WEAK_ONLY, NAME_WEAK = "strong", "weak_only", "weak"


def placeholder_filename(url: str | None) -> str:
    """The words of the file name of an image URL: URL-decoded, lower case, no accents, the numeric upload prefix
    of Dropi dropped and every non-alphanumeric run turned into a space ("…/1756841433Producto%20privado.png" ->
    "producto privado png"). Pure."""
    from urllib.parse import unquote

    name = unquote((url or "").strip().rsplit("/", 1)[-1].split("?", 1)[0]).lower()
    name = unicodedata.normalize("NFKD", name)
    name = "".join(c for c in name if not unicodedata.combining(c))
    name = re.sub(r"^\d+", "", name)
    return re.sub(r"[^a-z0-9]+", " ", name).strip()


def filename_kind(url: str | None) -> str | None:
    """What the file name says (``PLACEHOLDER_STRONG_RE`` / ``PLACEHOLDER_WEAK_RE``): ``"strong"`` (a placeholder by
    itself), ``"weak_only"`` (a weak word and nothing informative: "logo.jpg", "Shopify-Logo.png"), ``"weak"`` (a
    weak word among other words: needs the reuse check) or None. Pure."""
    if (url or "").strip().lower().endswith(PLACEHOLDER_URL_SUFFIX):  # the H-152 rule, kept as is
        return NAME_STRONG
    name = placeholder_filename(url)
    if not name:
        return None
    if PLACEHOLDER_STRONG_RE.search(name):
        return NAME_STRONG
    if PLACEHOLDER_WEAK_RE.search(name):
        rest = [w for w in name.split() if w not in _FILLER_WORDS and not w.isdigit() and not w.startswith("logo")]
        return NAME_WEAK_ONLY if not rest else NAME_WEAK
    return None


def is_placeholder_filename(url: str | None) -> bool:
    """The file name alone says it is not a product photo (strong word, or a weak word and nothing else). Pure."""
    return filename_kind(url) in (NAME_STRONG, NAME_WEAK_ONLY)


def is_flat_phash(phash: str | None, max_bits: int = PLACEHOLDER_FLAT_MAX_BITS) -> bool:
    """The hex pHash of a blank / flat picture (few or almost all bits set). Pure."""
    try:
        bits = int(str(phash), 16).bit_count()
    except (TypeError, ValueError):
        return False
    return bits <= max_bits or bits >= 64 - max_bits


def _family_coherence(titles: Mapping[int, str], sample: int = PLACEHOLDER_COHERENCE_SAMPLE) -> float:
    pids = sorted(titles)
    if len(pids) > sample:
        pids = sorted(random.Random(0).sample(pids, sample))
    return title_coherence([titles[p] or "" for p in pids])


def classify_main_images(
    mains: Iterable[tuple],
    shared_titles: Mapping[str, Mapping[int, str]],
    *,
    hash_products: Mapping[str, int] | None = None,
    min_products: int = GENERIC_MIN_PRODUCTS,
    max_title_coherence: float = GENERIC_MAX_TITLE_COHERENCE,
    max_bytes: int = PLACEHOLDER_MAX_BYTES,
    known_hashes: Iterable[str] = KNOWN_PLACEHOLDER_PHASHES,
    small_files: bool = True,
    weak_min_products: int = WEAK_NAME_MIN_PRODUCTS,
) -> dict[int, str]:
    """``{product_id: reason}`` of the products whose main image is a placeholder. Pure (the SQL is in
    :func:`placeholder_main_images`).

    ``mains``: ``(product_id, url_image_s3, main_image_url, phash_hex, nbytes)`` per product (the main image is the
    first ``product_images`` row by ``is_main DESC, position``; any of the last three may be None).
    ``shared_titles``: ``{phash: {product_id: title}}`` for the pHashes of those main images; a pHash counts as a
    placeholder when it has ``min_products`` or more products whose titles are incoherent (``title_coherence`` below
    ``max_title_coherence``), the rule of :func:`find_generic_images` on exact matches. ``hash_products``:
    ``{phash: number of products}`` for the weak-named main images (reused logo check). Reasons are checked in the
    order file name, reused logo, flat pHash, small file (only with ``small_files``, the review queue), known pHash,
    shared pHash (the first one wins).
    """
    known = {str(h).lower() for h in known_hashes}
    counts = hash_products or {}
    generic_hash: dict[str, bool] = {}
    out: dict[int, str] = {}
    for pid, url_s3, url, phash, nbytes in mains:
        pid = int(pid)
        kinds = {filename_kind(url_s3), filename_kind(url)}
        if kinds & {NAME_STRONG, NAME_WEAK_ONLY}:
            out[pid] = PH_URL
        elif NAME_WEAK in kinds and phash and int(counts.get(phash, 0)) >= weak_min_products:
            out[pid] = PH_LOGO_SHARED
        elif phash and is_flat_phash(phash):
            out[pid] = PH_FLAT
        elif small_files and nbytes is not None and int(nbytes) < max_bytes:
            out[pid] = PH_SMALL
        elif phash and str(phash).lower() in known:
            out[pid] = PH_KNOWN_HASH
        elif phash:
            if phash not in generic_hash:
                titles = shared_titles.get(phash) or {}
                generic_hash[phash] = (len(titles) >= min_products
                                       and _family_coherence(titles) < max_title_coherence)
            if generic_hash[phash]:
                out[pid] = PH_SHARED
    return out


def placeholder_main_images(
    product_ids: Iterable[int],
    *,
    min_products: int = GENERIC_MIN_PRODUCTS,
    max_title_coherence: float = GENERIC_MAX_TITLE_COHERENCE,
    max_bytes: int = PLACEHOLDER_MAX_BYTES,
    small_files: bool = True,
    chunk: int = 20000,
) -> dict[int, str]:
    """``{product_id: reason}`` for the subset of ``product_ids`` whose **main** photo is a placeholder (reasons
    ``PH_*``; rule in :func:`classify_main_images`). Read-only; works for a request (a few ids) and for the whole
    catalogue (bands-v3, ranking gate): four queries per ``chunk`` of ids, index-backed, only *exact* pHash matches
    (Hamming 0), which is how Dropi's banners and shop logos are reused (the same file uploaded again).

    ``small_files=False`` (bands-v3, ranking-v2m) drops the under-3-KB rule, which marks real thumbnails. The hash
    rules skip a main image whose URL carries different pHashes in the product's gallery (a stale hash, H-365).
    Returns an empty dict when ``image_hashes`` / ``product_images`` are missing.
    """
    from django.db import connection

    ids = sorted({int(p) for p in product_ids})
    if not ids:
        return {}
    out: dict[int, str] = {}
    with connection.cursor() as cur:
        cur.execute("SELECT to_regclass('image_hashes') IS NOT NULL AND to_regclass('product_images') IS NOT NULL")
        if not cur.fetchone()[0]:
            return {}
        for k in range(0, len(ids), chunk):
            part = ids[k:k + chunk]
            # the hash of the main image is not trusted when the same URL carries different pHashes in the
            # product's gallery: the loader re-upserts product_images.url by position and the old hash stays (H-365;
            # 4,043 products of the catalogue on 2026-09-25, e.g. a size chart hashed under a canvas photo)
            cur.execute(
                """
                SELECT p.product_id, p.url_image_s3, mi.url,
                       CASE WHEN mi.n_hash > 1 THEN NULL ELSE mi.phash END,
                       CASE WHEN mi.n_hash > 1 THEN NULL ELSE mi.bytes END
                FROM products p
                LEFT JOIN LATERAL (
                    SELECT pi.url, ih.phash, ih.bytes,
                           (SELECT COUNT(DISTINCT ih2.phash) FROM product_images pi2
                              JOIN image_hashes ih2 ON ih2.image_id = pi2.id AND ih2.status = 'OK'
                             WHERE pi2.product_id = pi.product_id AND pi2.url = pi.url) AS n_hash
                    FROM product_images pi
                    LEFT JOIN image_hashes ih ON ih.image_id = pi.id AND ih.status = 'OK'
                    WHERE pi.product_id = p.product_id
                    ORDER BY pi.is_main DESC, pi.position
                    LIMIT 1
                ) mi ON TRUE
                WHERE p.product_id = ANY(%s)
                """,
                [part],
            )
            mains = cur.fetchall()
            hashes = sorted({r[3] for r in mains if r[3]})
            weak = sorted({r[3] for r in mains if r[3] and NAME_WEAK in {filename_kind(r[1]), filename_kind(r[2])}})
            shared: dict[str, dict[int, str]] = {}
            counts: dict[str, int] = {}
            if weak:
                cur.execute(
                    """
                    SELECT ih.phash, COUNT(DISTINCT ih.product_id)
                    FROM image_hashes ih JOIN product_images pi ON pi.id = ih.image_id
                    WHERE ih.status = 'OK' AND ih.phash = ANY(%s) AND pi.is_main
                    GROUP BY ih.phash
                    """,
                    [weak],
                )
                counts = {r[0]: int(r[1]) for r in cur.fetchall()}
            if hashes:
                # only the pHashes with enough products need their titles
                cur.execute(
                    """
                    SELECT phash FROM image_hashes
                    WHERE status = 'OK' AND phash = ANY(%s)
                    GROUP BY phash HAVING COUNT(DISTINCT product_id) >= %s
                    """,
                    [hashes, int(min_products)],
                )
                big = sorted(r[0] for r in cur.fetchall())
                if big:
                    cur.execute(
                        """
                        SELECT ih.phash, ih.product_id, p.title
                        FROM image_hashes ih JOIN products p ON p.product_id = ih.product_id
                        WHERE ih.status = 'OK' AND ih.phash = ANY(%s)
                        """,
                        [big],
                    )
                    for phash, pid, title in cur.fetchall():
                        shared.setdefault(phash, {})[int(pid)] = title or ""
            out.update(classify_main_images(mains, shared, hash_products=counts, min_products=min_products,
                                            max_title_coherence=max_title_coherence, max_bytes=max_bytes,
                                            small_files=small_files))
    return out


def generic_main_image_products(
    product_ids: Iterable[int],
    *,
    min_products: int = GENERIC_MIN_PRODUCTS,
    max_title_coherence: float = GENERIC_MAX_TITLE_COHERENCE,
    max_bytes: int = PLACEHOLDER_MAX_BYTES,
) -> set[int]:
    """The subset of ``product_ids`` whose **main** photo is generic or a placeholder (review queue, H-152).

    A main image counts as generic when (:func:`classify_main_images`)

    * its file name says it is not a product photo (``…PRIVADO.png``, "Imagen-no-disponible", "logo.jpg":
      :func:`filename_kind`), or it is a "logo"/"shopify" file reused as the main photo of >= 2 listings;
    * its pHash is flat (a blank picture, :func:`is_flat_phash`);
    * the file is smaller than ``max_bytes``;
    * its pHash is a known placeholder (``KNOWN_PLACEHOLDER_PHASHES``); or
    * its pHash is shared by ``min_products`` or more products whose titles are incoherent
      (:func:`title_coherence` below ``max_title_coherence``), the same rule as :func:`find_generic_images`.

    The main photo is ``product_images`` ordered by ``is_main DESC, position``.
    Returns an empty set when ``image_hashes`` / ``product_images`` are missing.
    """
    return set(placeholder_main_images(product_ids, min_products=min_products,
                                       max_title_coherence=max_title_coherence, max_bytes=max_bytes))
