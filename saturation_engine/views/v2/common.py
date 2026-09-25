"""Shared helpers for the v2 read API (`/api/v2/`).

* **Build selection.** Every v2 table carries a ``build_version``. The API shows
  one build at a time: ``?build=`` if given, otherwise (D-125, D-170, replaces the
  "most recent" rule of D-111) the **published** build of ``build_registry``; without
  one, the most recent ``ready`` (or unregistered) build with winners, then the most
  recent one without winners, then the demo seed. A ``building`` or ``failed`` build
  is never the default (:func:`select_default_build`).
* **Optional tables.** ``candidate_pairs``, ``pair_judgments``, ``product_concepts``
  and ``concepts`` are produced by other branches. They are read only with raw SQL
  after checking ``to_regclass`` and ``information_schema.columns``, so a missing
  table or column degrades to ``None`` instead of a 500 (D-112). Since migration
  0008 ``candidate_pairs`` always exists; the review queue treats an *empty*
  table like a missing one (:meth:`OptionalTables.has_rows`).
* **Products.** Product summaries (title, price, supplier, main image, gallery)
  are fetched in bulk with one SQL round-trip per concern.
"""

from __future__ import annotations

import json
import unicodedata
from collections.abc import Iterable

from django.db import connection, transaction
from django.db.models import Count, Max

from saturation_engine.models import ClusterMembershipV2, ClusterV2, WinnerV2
from saturation_engine.services import build_registry
from saturation_engine.services.image_urls import resolve_image_url
from saturation_engine.services.saturation_metrics import (
    COMPETITION_TIER_CUTPOINTS,
    NO_COMPETITION_TIER,
    SATURATED_TIER,
    competition_tier,
)

DEMO_BUILD = "demo"

#: Tier codes in ascending order of competition.
TIER_ORDER: tuple[str, ...] = (
    NO_COMPETITION_TIER,
    *sorted(COMPETITION_TIER_CUTPOINTS, key=COMPETITION_TIER_CUTPOINTS.get),
    SATURATED_TIER,
)

#: Signal columns exposed from ``candidate_pairs`` (fixed whitelist → safe to interpolate).
SIGNAL_COLUMNS: tuple[str, ...] = (
    "visual_cos",
    "visual_max_img",
    "title_cos_minilm",
    "title_cos_bge",
    "title_core_equal",
    "token_jaccard",
    "price_ratio",
    "phash_min_hamming",
    "same_supplier",
    "lanes",
    "mutual_visual",
    "mutual_title",
)
#: Similarity columns used to rank "how strong is this candidate pair".
STRENGTH_COLUMNS: tuple[str, ...] = ("visual_cos", "visual_max_img", "title_cos_minilm", "title_cos_bge")

#: Display name of a supplier. ~29 % of ``suppliers.store_name`` hold the literal
#: string 'null' (H-113), so fall back to ``name`` for empty / 'null' / 'none'.
SUPPLIER_NAME_SQL = (
    "COALESCE(NULLIF(CASE WHEN lower(trim(s.store_name)) IN ('null', 'none') THEN '' ELSE s.store_name END, ''), "
    "NULLIF(CASE WHEN lower(trim(s.name)) IN ('null', 'none') THEN '' ELSE s.name END, ''))"
)

JUDGMENT_COLUMNS: tuple[str, ...] = (
    "mode",
    "model",
    "same_product",
    "confidence",
    "relation",
    "reasoning",
    "created_at",
)


# ──────────────────────────────────────────────────────────────────────────────
# Small utilities
# ──────────────────────────────────────────────────────────────────────────────
def fold(text: str | None) -> str:
    """Lowercase + strip accents (same folding as ``products.title_core``)."""
    if not text:
        return ""
    norm = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in norm if not unicodedata.combining(ch)).lower().strip()


#: At most this many words of ``?q=`` are ANDed (a pasted paragraph must not build a huge query).
MAX_SEARCH_WORDS = 8


def search_words(q: str | None) -> list[str]:
    """Words of a search box, in order, without duplicates (H-154: the order must not matter)."""
    out: list[str] = []
    for w in (q or "").split():
        if w and w.lower() not in (x.lower() for x in out):
            out.append(w)
    return out[:MAX_SEARCH_WORDS]


def to_float(value) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def jsonish(value):
    """Django returns jsonb from raw cursors as ``str``; decode it."""
    if isinstance(value, (str, bytes, bytearray)):
        try:
            return json.loads(value)
        except ValueError:
            return value
    return value


def split_param(raw: str | None, *, upper: bool = False) -> list[str]:
    if not raw:
        return []
    items = [x.strip() for x in raw.split(",") if x.strip()]
    return [x.upper() for x in items] if upper else items


def pair_key(a: int, b: int) -> tuple[int, int]:
    a, b = int(a), int(b)
    return (a, b) if a <= b else (b, a)


def fetch_dicts(sql: str, params: Iterable | None = None, *, jit: bool = True) -> list[dict]:
    """Rows of a raw query as dicts.

    ``jit=False`` runs it with ``SET LOCAL jit = off`` inside a transaction: PostgreSQL's
    JIT compiles any plan above ``jit_above_cost`` and, for the review queues (a few
    hundred ms of real work over 10k+ rows), the compilation alone cost ~0.8 s (H-150).
    """
    if jit:
        with connection.cursor() as cur:
            cur.execute(sql, list(params or []))
            cols = [c[0] for c in cur.description]
            return [dict(zip(cols, row)) for row in cur.fetchall()]
    with transaction.atomic(), connection.cursor() as cur:
        cur.execute("SET LOCAL jit = off")
        cur.execute(sql, list(params or []))
        cols = [c[0] for c in cur.description]
        return [dict(zip(cols, row)) for row in cur.fetchall()]


def fetch_scalar(sql: str, params: Iterable | None = None):
    with connection.cursor() as cur:
        cur.execute(sql, list(params or []))
        row = cur.fetchone()
    return row[0] if row else None


# ──────────────────────────────────────────────────────────────────────────────
# Optional tables (other branches) — never assume they exist
# ──────────────────────────────────────────────────────────────────────────────
class OptionalTables:
    """Per-request memo of which optional tables/columns exist.

    Not cached across requests on purpose: the tables appear while the server
    runs (other agents fill them tonight).
    """

    def __init__(self) -> None:
        self._cols: dict[str, frozenset[str]] = {}
        self._rows: dict[str, bool] = {}

    def columns(self, table: str) -> frozenset[str]:
        if table not in self._cols:
            exists = fetch_scalar("SELECT to_regclass(%s) IS NOT NULL", [table])
            if not exists:
                self._cols[table] = frozenset()
            else:
                rows = fetch_dicts(
                    """
                    SELECT column_name FROM information_schema.columns
                    WHERE table_schema = current_schema() AND table_name = %s
                    """,
                    [table],
                )
                self._cols[table] = frozenset(r["column_name"] for r in rows)
        return self._cols[table]

    def has(self, table: str, *columns: str) -> bool:
        cols = self.columns(table)
        return bool(cols) and all(c in cols for c in columns)

    def has_rows(self, table: str) -> bool:
        """The table exists and holds at least one row.

        A migrated but still empty table (e.g. ``candidate_pairs`` before
        ``build_candidate_pairs`` runs) must degrade like a missing one wherever
        a fallback exists.
        """
        if table not in self._rows:
            self._rows[table] = bool(self.columns(table)) and bool(
                fetch_scalar(f"SELECT EXISTS (SELECT 1 FROM {connection.ops.quote_name(table)})")
            )
        return self._rows[table]

    # -- SQL fragments built from whitelisted column names only --------------
    def signal_select(self, alias: str = "cp") -> str:
        cols = self.columns("candidate_pairs")
        return ", ".join(f"{alias}.{c}" if c in cols else f"NULL AS {c}" for c in SIGNAL_COLUMNS)

    def strength_expr(self, alias: str = "cp") -> str:
        cols = self.columns("candidate_pairs")
        parts = [f"COALESCE({alias}.{c}, 0)" for c in STRENGTH_COLUMNS if c in cols]
        if not parts:
            return "0"
        return parts[0] if len(parts) == 1 else "GREATEST(" + ", ".join(parts) + ")"

    def judgment_select(self, alias: str = "j") -> str:
        cols = self.columns("pair_judgments")
        return ", ".join(f"{alias}.{c}" if c in cols else f"NULL AS {c}" for c in JUDGMENT_COLUMNS)


def clean_signals(row: dict) -> dict:
    out = {c: row.get(c) for c in SIGNAL_COLUMNS}
    out["lanes"] = jsonish(out["lanes"]) if out["lanes"] is not None else None
    return out


def concept_names(ot: OptionalTables, keys: Iterable[str | None]) -> dict[str, str]:
    """``{concept_key: nombre_canonico}`` from the optional ``concepts`` table."""
    wanted = sorted({k for k in keys if k})
    if not wanted or not ot.has("concepts", "concept_key", "nombre_canonico"):
        return {}
    rows = fetch_dicts(
        "SELECT concept_key, nombre_canonico FROM concepts WHERE concept_key = ANY(%s)", [wanted]
    )
    return {r["concept_key"]: r["nombre_canonico"] for r in rows if r["nombre_canonico"]}


def concept_keys_matching(ot: OptionalTables, q: str) -> list[str]:
    if not q or not ot.has("concepts", "concept_key", "nombre_canonico"):
        return []
    # '%' and '_' typed in the search box are literal characters, not LIKE wildcards: '_' used
    # to match every concept and OR 500 unrelated keys into the results (review 2, H-186)
    rows = fetch_dicts(
        "SELECT concept_key FROM concepts WHERE nombre_canonico ILIKE %s LIMIT 500",
        [f"%{connection.ops.prep_for_like_query(q)}%"],
    )
    return [r["concept_key"] for r in rows]


# ──────────────────────────────────────────────────────────────────────────────
# Builds
# ──────────────────────────────────────────────────────────────────────────────
def list_builds() -> list[dict]:
    rows = (
        ClusterV2.objects.values("build_version")
        .annotate(n_clusters=Count("cluster_id"), last_created_at=Max("created_at"))
        .order_by("-last_created_at")
    )
    return list(rows)


STATUS_PUBLISHED = "published"
HIDDEN_STATUSES = ("building", "failed")


def _builds_with_winners(names: list[str]) -> set[str]:
    """Which of ``names`` have at least one ``WinnerV2`` row (one index probe per build)."""
    if not names:
        return set()
    rows = fetch_dicts(
        "SELECT b AS build_version FROM unnest(%s::text[]) AS b "
        "WHERE EXISTS (SELECT 1 FROM winners_v2 w WHERE w.build_version = b)",
        [names],
    )
    return {r["build_version"] for r in rows}


def build_catalog() -> list[dict]:
    """Every ``clusters_v2`` build, newest first, with its registry status and whether it has winners.

    ``status`` is ``None`` for a build with no ``build_registry`` row (written before migration
    0022, by older code, or the demo seed): it is treated like ``ready``.
    """
    builds = list_builds()
    reg = build_registry.registry_map()
    with_w = _builds_with_winners([b["build_version"] for b in builds])
    out = []
    for b in builds:
        r = reg.get(b["build_version"]) or {}
        out.append({
            **b,
            "status": r.get("status"),
            "has_winners": b["build_version"] in with_w,
            "started_at": r.get("started_at"),
            "finished_at": r.get("finished_at"),
            "published_at": r.get("published_at"),
            "winners_scored_at": ((r.get("summary") or {}).get("winners") or {}).get("scored_at"),
            "is_demo": b["build_version"] == DEMO_BUILD,
        })
    return out


def select_default_build(catalog: list[dict]) -> tuple[str | None, str]:
    """``(build_version, why)``: published > latest ready with winners > latest ready > demo. Pure.

    ``why`` is ``published``, ``latest_ready_with_winners``, ``latest_ready``, ``demo`` or ``none``.
    A ``building``/``failed`` build is never chosen (H-135): the API must not show a build that is
    being written or that crashed, and a rebuild must not switch the UI silently (H-149).
    """
    visible = [b for b in catalog if b.get("status") not in HIDDEN_STATUSES]
    for b in visible:
        if b.get("status") == STATUS_PUBLISHED:
            return b["build_version"], "published"
    real = [b for b in visible if b["build_version"] != DEMO_BUILD]
    for b in real:
        if b.get("has_winners"):
            return b["build_version"], "latest_ready_with_winners"
    if real:
        return real[0]["build_version"], "latest_ready"
    if any(b["build_version"] == DEMO_BUILD for b in visible):
        return DEMO_BUILD, "demo"
    return None, "none"


def latest_build() -> str | None:
    """The default build of the API (name kept for the callers; see :func:`select_default_build`)."""
    return select_default_build(build_catalog())[0]


def resolve_build_info(request) -> dict:
    """The build a request reads plus its status: ``{build_version, selection, status, ..., catalog}``."""
    catalog = build_catalog()
    requested = (request.query_params.get("build") or "").strip()
    if requested:
        build, why = requested, "requested"
    else:
        build, why = select_default_build(catalog)
    entry = next((b for b in catalog if b["build_version"] == build), {})
    published = next((b["build_version"] for b in catalog if b.get("status") == STATUS_PUBLISHED), None)
    return {
        "build_version": build,
        "selection": why,
        "status": entry.get("status"),
        "has_winners": entry.get("has_winners"),
        "published_at": entry.get("published_at"),
        "finished_at": entry.get("finished_at"),
        "winners_scored_at": entry.get("winners_scored_at"),
        "published_build": published,
        "catalog": catalog,
    }


def resolve_build(request) -> str | None:
    requested = (request.query_params.get("build") or "").strip()
    return requested or latest_build()


# ──────────────────────────────────────────────────────────────────────────────
# Tiers
# ──────────────────────────────────────────────────────────────────────────────
def tier_for(cluster: ClusterV2) -> str | None:
    if cluster.level != ClusterV2.LEVEL_PRODUCT:
        return cluster.competition_tier
    return cluster.competition_tier or competition_tier(cluster.n_suppliers)


def tier_supplier_range(tier: str) -> tuple[int | None, int | None]:
    """Inclusive ``(min, max)`` of distinct suppliers for a tier code."""
    tier = tier.upper()
    if tier == NO_COMPETITION_TIER:
        return (None, 0)
    ordered = sorted(COMPETITION_TIER_CUTPOINTS.items(), key=lambda kv: kv[1])
    lower = 1
    for code, upper in ordered:
        if code == tier:
            return (lower, upper)
        lower = upper + 1
    if tier == SATURATED_TIER:
        return (lower, None)
    raise ValueError(tier)


# ──────────────────────────────────────────────────────────────────────────────
# Products
# ──────────────────────────────────────────────────────────────────────────────
def resolve_image(url_image_s3: str | None, gallery_json=None) -> str | None:
    """Main image URL: ``url_image_s3`` or ``raw_data.gallery[0].urlS3`` on the CDN.

    Every image URL of the API goes through :func:`image_urls.resolve_image_url` (H-216): relative paths and
    the loader's placeholder domain ``cdn.example.com`` get ``IMAGE_CDN_BASE``; the encoding is kept (H-220).
    """
    raw = (url_image_s3 or "").strip()
    if not raw:
        gallery = jsonish(gallery_json)
        if isinstance(gallery, list):
            for g in gallery:
                if isinstance(g, dict) and (g.get("urlS3") or g.get("url")):
                    raw = str(g.get("urlS3") or g.get("url")).strip()
                    break
    return resolve_image_url(raw)


def _gallery_urls(pids: list[int], per_product: int) -> dict[int, list[str]]:
    if not pids:
        return {}
    rows = fetch_dicts(
        """
        SELECT product_id, url FROM (
            SELECT product_id, url,
                   row_number() OVER (PARTITION BY product_id ORDER BY is_main DESC, position) AS rn
            FROM product_images WHERE product_id = ANY(%s)
        ) t WHERE rn <= %s ORDER BY product_id, rn
        """,
        [pids, per_product],
    )
    out: dict[int, list[str]] = {}
    for r in rows:
        url = resolve_image(r["url"])
        if url:
            out.setdefault(int(r["product_id"]), []).append(url)
    return out


def product_briefs(pids: Iterable[int], *, gallery: int = 0) -> dict[int, dict]:
    """``{product_id: brief}`` with supplier name, main image and up to ``gallery`` extra images.

    ``group_id`` = the supplier identity of the listing's account (``supplier_groups``, D-221): two listings with
    the same ``group_id`` are the same supplier even with different ``supplier_id``; an account without a row
    (loaded after ``build_supplier_groups``) is its own identity.
    """
    ids = sorted({int(p) for p in pids})
    if not ids:
        return {}
    rows = fetch_dicts(
        f"""
        SELECT p.product_id, p.title, p.title_core, p.sale_price, p.suggested_price,
               p.supplier_id, {SUPPLIER_NAME_SQL} AS supplier_name,
               COALESCE(g.group_id, p.supplier_id) AS group_id,
               p.url_image_s3,
               CASE WHEN jsonb_typeof(p.raw_data -> 'gallery') = 'array'
                    THEN p.raw_data -> 'gallery' END AS raw_gallery,
               p.listing_kind, p.is_active
        FROM products p LEFT JOIN suppliers s ON s.supplier_id = p.supplier_id
        LEFT JOIN supplier_groups g ON g.supplier_id = p.supplier_id  -- migration 0023 (D-221)
        WHERE p.product_id = ANY(%s)
        """,
        [ids],
    )
    extra = _gallery_urls(ids, gallery + 1) if gallery > 0 else {}
    out: dict[int, dict] = {}
    for r in rows:
        pid = int(r["product_id"])
        main = resolve_image(r["url_image_s3"], r["raw_gallery"])
        urls = extra.get(pid, [])
        if not main and urls:
            main = urls[0]
        more = [u for u in urls if u != main][:gallery] if gallery > 0 else []
        if gallery > 0 and not more:
            raw_g = jsonish(r["raw_gallery"])
            if isinstance(raw_g, list):
                more = [
                    u
                    for u in (resolve_image(None, [g]) for g in raw_g if isinstance(g, dict))
                    if u and u != main
                ][:gallery]
        supplier_id = r["supplier_id"]
        out[pid] = {
            "id": pid,
            "title": r["title"] or "",
            "title_core": r["title_core"],
            "price": to_float(r["sale_price"]),
            "suggested_price": to_float(r["suggested_price"]),
            "supplier_id": supplier_id,
            "group_id": r["group_id"],
            "supplier": r["supplier_name"] or (f"Proveedor {supplier_id}" if supplier_id else "Desconocido"),
            "image": main,
            "gallery": more,
            "listing_kind": r["listing_kind"],
            "is_active": bool(r["is_active"]),
        }
    return out


def cluster_suppliers(cluster_ids: Iterable[int]) -> dict[int, dict]:
    """Per cluster: ordered distinct supplier names and a fallback image from its members."""
    ids = sorted({int(c) for c in cluster_ids})
    if not ids:
        return {}
    rows = fetch_dicts(
        f"""
        SELECT m.cluster_id, p.supplier_id,
               {SUPPLIER_NAME_SQL} AS supplier_name,
               p.url_image_s3
        FROM cluster_membership_v2 m
        JOIN products p ON p.product_id = m.product_id
        LEFT JOIN suppliers s ON s.supplier_id = p.supplier_id
        WHERE m.cluster_id = ANY(%s)
        ORDER BY m.cluster_id, m.join_confidence DESC NULLS LAST, p.product_id
        """,
        [ids],
    )
    out: dict[int, dict] = {cid: {"names": [], "supplier_ids": set(), "image": None} for cid in ids}
    for r in rows:
        entry = out[int(r["cluster_id"])]
        sid = r["supplier_id"]
        if sid is not None and sid not in entry["supplier_ids"]:
            entry["supplier_ids"].add(sid)
            entry["names"].append(r["supplier_name"] or f"Proveedor {sid}")
        if not entry["image"] and r["url_image_s3"]:
            entry["image"] = resolve_image(r["url_image_s3"])
    return out


def winners_by_cluster(cluster_ids: Iterable[int]) -> dict[int, WinnerV2]:
    ids = sorted({int(c) for c in cluster_ids})
    if not ids:
        return {}
    return {w.cluster_id: w for w in WinnerV2.objects.filter(cluster_id__in=ids)}


def product_clusters_for(pids: Iterable[int], build: str | None) -> dict[int, dict]:
    """``{product_id: {cluster_id, canonical_title}}`` at PRODUCT level in ``build``."""
    ids = sorted({int(p) for p in pids})
    if not ids or not build:
        return {}
    rows = ClusterMembershipV2.objects.filter(
        product_id__in=ids, level=ClusterV2.LEVEL_PRODUCT, build_version=build
    ).values("product_id", "cluster_id", "cluster__canonical_title")
    return {
        r["product_id"]: {"cluster_id": r["cluster_id"], "canonical_title": r["cluster__canonical_title"]}
        for r in rows
    }
