"""Seed a small, realistic v2 demo build (``build_version='demo'``) from REAL products.

    py manage.py seed_v2_demo            # (re)create the demo build
    py manage.py seed_v2_demo --clear    # delete the demo build and exit

What it writes (only rows tagged ``build_version='demo'``; other builds are never touched):

* ≈6 FAMILY clusters (concept level) and ≈15 PRODUCT clusters. Each PRODUCT
  cluster is one exact ``title_core`` group of real sellable listings across
  suppliers (``products.title_core``, hygiene h1) — the conservative lower bound
  of duplication (D-039), so the demo never invents a merge.
* PRODUCT memberships (≈40) whose ``join_method`` is derived from the real
  signals when the optional tables exist: ``PHASH`` (pHash distance ≤ 4),
  ``AUTO_ACCEPT`` (visual cosine ≥ 0.95), ``JUDGE_TEXT`` (the LLM judge said
  same product), otherwise ``TITLE_EXACT``; one-listing clusters are
  ``SINGLETON``. FAMILY memberships are ``PROPAGATED``.
* 8 WinnerV2 rows with mixed verification statuses. P(S≤2), the 90 % upper
  bound and the verification log are *illustrative* (clearly marked
  ``"demo": true``); the log cites real neighbouring listings from
  ``candidate_pairs`` when available.

The real clusterizer v2 writes its own build; the API prefers any non-demo
build over the demo (D-111), so the demo can stay in the database.
"""

from __future__ import annotations

import statistics
from datetime import timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import connection, transaction
from django.utils import timezone

from saturation_engine.models import ClusterMembershipV2, ClusterV2, Product, WinnerV2
from saturation_engine.services.saturation_metrics import competition_tier

DEMO_BUILD = "demo"
MAX_MEMBERS = 6
TARGET_PRODUCT_CLUSTERS = 15
N_WINNERS = 8

#: Families: (title, dominio_uso, concept_key, [title_core of each PRODUCT cluster]).
#: dominio codes follow the concept-v2 taxonomy (feat/concept-v2, concept_taxonomy.DOMINIOS).
FAMILIES: list[tuple[str, str, str, list[str]]] = [
    ("Proyectores y luces decorativas", "iluminacion", "iluminacion/luz_decorativa",
     ["proyector astronauta con bluetooth", "lampara efecto atardecer", "cinta led"]),
    ("Accesorios para mascotas", "mascotas", "mascotas/aseo_y_paseo",
     ["cepillo vapor mascotas", "fuente de agua para mascotas", "correa retractil para mascotas"]),
    ("Cuidado del cabello", "belleza_cuidado_personal", "belleza_cuidado_personal/cabello",
     ["cepillo masajeador capilar crecimiento", "cepillo secador one step"]),
    ("Cocina práctica", "hogar_cocina", "hogar_cocina/preparar_alimentos",
     ["picador de ajo", "picadora de carne multifuncional", "lonchera electrica"]),
    ("Alivio muscular y ortopedia", "salud_bienestar", "salud_bienestar/alivio_dolor",
     ["masajeador de cuello", "rodillera termica"]),
    ("Audífonos inalámbricos", "audio_video", "audio_video/audifonos",
     ["audifonos m25", "audifonos f9"]),
]

#: Winner title_core → verification status (mixed on purpose: 3 verified, 2 unverified, 2 pending, 1 rejected).
WINNERS: list[tuple[str, str]] = [
    ("proyector astronauta con bluetooth", WinnerV2.STATUS_VERIFIED),
    ("lampara efecto atardecer", WinnerV2.STATUS_UNVERIFIED),
    ("cepillo vapor mascotas", WinnerV2.STATUS_PENDING),
    ("fuente de agua para mascotas", WinnerV2.STATUS_REJECTED),
    ("cepillo masajeador capilar crecimiento", WinnerV2.STATUS_VERIFIED),
    ("picador de ajo", WinnerV2.STATUS_UNVERIFIED),
    ("picadora de carne multifuncional", WinnerV2.STATUS_VERIFIED),
    ("masajeador de cuello", WinnerV2.STATUS_PENDING),
]
STATUS_CYCLE = [WinnerV2.STATUS_VERIFIED, WinnerV2.STATUS_UNVERIFIED, WinnerV2.STATUS_PENDING,
                WinnerV2.STATUS_REJECTED]


def _table_has(table: str, *cols: str) -> bool:
    with connection.cursor() as cur:
        cur.execute("SELECT to_regclass(%s) IS NOT NULL", [table])
        if not cur.fetchone()[0]:
            return False
        cur.execute(
            "SELECT column_name FROM information_schema.columns "
            "WHERE table_schema = current_schema() AND table_name = %s",
            [table],
        )
        have = {r[0] for r in cur.fetchall()}
    return all(c in have for c in cols)


def _rows(sql: str, params: list) -> list[dict]:
    with connection.cursor() as cur:
        cur.execute(sql, params)
        cols = [c[0] for c in cur.description]
        return [dict(zip(cols, r)) for r in cur.fetchall()]


def clear_demo() -> dict[str, int]:
    """Delete demo rows only. Returns deleted counts per table."""
    with transaction.atomic():
        w = WinnerV2.objects.filter(cluster__build_version=DEMO_BUILD).delete()[0]
        w += WinnerV2.objects.filter(build_version=DEMO_BUILD).delete()[0]
        m = ClusterMembershipV2.objects.filter(build_version=DEMO_BUILD).delete()[0]
        ClusterV2.objects.filter(build_version=DEMO_BUILD, level=ClusterV2.LEVEL_PRODUCT).update(parent=None)
        c = ClusterV2.objects.filter(build_version=DEMO_BUILD).delete()[0]
    return {"winners": w, "memberships": m, "clusters": c}


class Command(BaseCommand):
    help = "Create (or --clear) the v2 demo build (build_version='demo') from real products."

    def add_arguments(self, parser):
        parser.add_argument("--clear", action="store_true", help="Delete the demo build and exit.")

    # ── selection ────────────────────────────────────────────────────────────
    def _members(self, title_core: str, used: set[int]) -> list[Product]:
        qs = (
            Product.objects.filter(title_core=title_core, listing_kind="PRODUCT", is_active=True)
            .exclude(supplier_id=None)
            .exclude(product_id__in=used)
            .select_related("supplier")
            .only("product_id", "title", "title_core", "sale_price", "suggested_price",
                  "supplier_id", "url_image_s3", "supplier__store_name", "supplier__name")
            .order_by("supplier_id", "product_id")
        )
        # Prefer one listing per supplier, then extra listings (variants), capped.
        firsts, extras, seen = [], [], set()
        for p in qs:
            (extras if p.supplier_id in seen else firsts).append(p)
            seen.add(p.supplier_id)
        firsts.sort(key=lambda p: (p.url_image_s3 is None, p.product_id))
        return (firsts + extras)[:MAX_MEMBERS]

    def _auto_groups(self, exclude: set[str], k: int) -> list[str]:
        rows = _rows(
            """
            SELECT title_core, COUNT(DISTINCT supplier_id) AS ns
            FROM products
            WHERE listing_kind = 'PRODUCT' AND is_active AND supplier_id IS NOT NULL
              AND title_core IS NOT NULL AND title_core <> ''
            GROUP BY title_core
            ORDER BY (COUNT(DISTINCT supplier_id) BETWEEN 2 AND 4) DESC, COUNT(DISTINCT supplier_id) DESC, title_core
            LIMIT %s
            """,
            [k + len(exclude) + 5],
        )
        return [r["title_core"] for r in rows if r["title_core"] not in exclude][:k]

    # ── signals from optional tables ────────────────────────────────────────
    def _pair_signals(self, pids: list[int]) -> dict[tuple[int, int], dict]:
        if len(pids) < 2 or not _table_has("candidate_pairs", "pid_a", "pid_b", "visual_cos", "phash_min_hamming"):
            return {}
        rows = _rows(
            "SELECT pid_a, pid_b, visual_cos, phash_min_hamming FROM candidate_pairs "
            "WHERE pid_a = ANY(%s) AND pid_b = ANY(%s)",
            [pids, pids],
        )
        return {(min(r["pid_a"], r["pid_b"]), max(r["pid_a"], r["pid_b"])): r for r in rows}

    def _judged_same(self, pids: list[int]) -> dict[tuple[int, int], float]:
        if len(pids) < 2 or not _table_has("pair_judgments", "pid_a", "pid_b", "same_product", "confidence"):
            return {}
        rows = _rows(
            "SELECT pid_a, pid_b, confidence FROM pair_judgments "
            "WHERE same_product AND pid_a = ANY(%s) AND pid_b = ANY(%s)",
            [pids, pids],
        )
        return {(min(r["pid_a"], r["pid_b"]), max(r["pid_a"], r["pid_b"])): float(r["confidence"] or 0.8)
                for r in rows}

    def _outside_neighbors(self, member_ids: list[int], limit: int = 3) -> list[dict]:
        if not _table_has("candidate_pairs", "pid_a", "pid_b", "visual_cos", "title_cos_minilm"):
            return []
        return _rows(
            """
            SELECT CASE WHEN cp.pid_a = ANY(%s) THEN cp.pid_a ELSE cp.pid_b END AS member,
                   CASE WHEN cp.pid_a = ANY(%s) THEN cp.pid_b ELSE cp.pid_a END AS other,
                   CASE WHEN cp.pid_a = ANY(%s) THEN pb.supplier_id ELSE pa.supplier_id END AS other_supplier,
                   GREATEST(COALESCE(cp.visual_cos, 0), COALESCE(cp.title_cos_minilm, 0)) AS strength
            FROM candidate_pairs cp
            JOIN products pa ON pa.product_id = cp.pid_a
            JOIN products pb ON pb.product_id = cp.pid_b
            WHERE (cp.pid_a = ANY(%s) OR cp.pid_b = ANY(%s))
              AND NOT (cp.pid_a = ANY(%s) AND cp.pid_b = ANY(%s))
              AND pa.supplier_id IS DISTINCT FROM pb.supplier_id
            ORDER BY strength DESC LIMIT %s
            """,
            [member_ids] * 7 + [limit],
        )

    # ── writers ──────────────────────────────────────────────────────────────
    @staticmethod
    def _prices(members: list[Product]) -> tuple[Decimal | None, Decimal | None, Decimal | None]:
        prices = sorted(p.sale_price for p in members if p.sale_price is not None)
        if not prices:
            return None, None, None
        return prices[0], Decimal(str(statistics.median(prices))).quantize(Decimal("0.01")), prices[-1]

    def _product_cluster(self, title_core: str, members: list[Product], family: ClusterV2 | None,
                         dominio: str | None, concept_key: str | None) -> tuple[ClusterV2, list[dict]]:
        pids = [p.product_id for p in members]
        signals = self._pair_signals(pids)
        judged = self._judged_same(pids)
        rep = next((p for p in members if p.url_image_s3), members[0])
        n_suppliers = len({p.supplier_id for p in members})
        pmin, pmed, pmax = self._prices(members)
        vis = [s["visual_cos"] for s in signals.values() if s.get("visual_cos") is not None]
        cluster = ClusterV2.objects.create(
            level=ClusterV2.LEVEL_PRODUCT,
            parent=family,
            concept_key=concept_key,
            dominio_uso=dominio,
            canonical_title=(rep.title or title_core).strip(),
            representative_product=rep,
            n_listings=len(members),
            n_suppliers=n_suppliers,
            price_min=pmin,
            price_median=pmed,
            price_max=pmax,
            coherence_mean=round(sum(vis) / len(vis), 4) if vis else None,
            coherence_min=round(min(vis), 4) if vis else None,
            competition_tier=competition_tier(n_suppliers),
            build_version=DEMO_BUILD,
        )
        rows = []
        for p in members:
            if len(members) == 1:
                method, conf = ClusterMembershipV2.JOIN_SINGLETON, None
            elif p.product_id == rep.product_id:
                method, conf = ClusterMembershipV2.JOIN_TITLE_EXACT, 1.0
            else:
                key = (min(p.product_id, rep.product_id), max(p.product_id, rep.product_id))
                sig = signals.get(key) or {}
                if sig.get("phash_min_hamming") is not None and sig["phash_min_hamming"] <= 4:
                    method, conf = ClusterMembershipV2.JOIN_PHASH, 0.98
                elif sig.get("visual_cos") is not None and sig["visual_cos"] >= 0.95:
                    method, conf = ClusterMembershipV2.JOIN_AUTO_ACCEPT, round(float(sig["visual_cos"]), 4)
                elif key in judged:
                    method, conf = ClusterMembershipV2.JOIN_JUDGE_TEXT, judged[key]
                else:
                    method, conf = ClusterMembershipV2.JOIN_TITLE_EXACT, 0.9
            ClusterMembershipV2.objects.create(
                product=p, cluster=cluster, level=ClusterV2.LEVEL_PRODUCT,
                join_method=method, join_confidence=conf, build_version=DEMO_BUILD,
            )
            rows.append({"product": p, "method": method})
        return cluster, rows

    def _winner(self, cluster: ClusterV2, members: list[Product], status: str, now) -> WinnerV2:
        n = cluster.n_suppliers
        base = {1: 0.88, 2: 0.66, 3: 0.22}.get(n, 0.08)
        margins = [
            float((p.suggested_price - p.sale_price) / p.sale_price)
            for p in members
            if p.sale_price and p.suggested_price and p.sale_price > 0
        ]
        margin = round(statistics.median(margins), 3) if margins else None
        member_ids = [p.product_id for p in members]
        neighbors = self._outside_neighbors(member_ids)
        log: list[dict] = []
        n_verified = None
        if status != WinnerV2.STATUS_UNVERIFIED:
            log.append({"step": "retrieval", "at": (now - timedelta(minutes=30)).isoformat(), "demo": True,
                        "detail": f"{len(neighbors)} vecinos candidatos de otros proveedores revisados",
                        "n_candidates": len(neighbors)})
        found_suppliers: set[int] = set()
        for i, nb in enumerate(neighbors):
            if status == WinnerV2.STATUS_UNVERIFIED:
                break
            if status == WinnerV2.STATUS_PENDING:
                verdict = "QUEUED"
            elif status == WinnerV2.STATUS_REJECTED and i < 2:
                verdict = "SAME"
                if nb["other_supplier"] is not None:
                    found_suppliers.add(nb["other_supplier"])
            else:
                verdict = "DIFFERENT"
            log.append({"step": "judge", "at": (now - timedelta(minutes=20 - i)).isoformat(), "demo": True,
                        "pid_a": nb["member"], "pid_b": nb["other"], "model": "qwen2.5vl:7b",
                        "verdict": verdict, "confidence": None if verdict == "QUEUED" else 0.82,
                        "strength": round(float(nb["strength"] or 0), 4)})
        if status == WinnerV2.STATUS_VERIFIED:
            n_verified = n
            p = min(0.97, base + 0.07)
        elif status == WinnerV2.STATUS_REJECTED:
            n_verified = n + (len(found_suppliers) or 2)
            p = 0.05
        elif status == WinnerV2.STATUS_PENDING:
            p = base - 0.06
        else:
            p = base - 0.10
        if status in (WinnerV2.STATUS_VERIFIED, WinnerV2.STATUS_REJECTED):
            log.append({"step": "result", "at": (now - timedelta(minutes=5)).isoformat(), "demo": True,
                        "n_suppliers_verified": n_verified, "status": status})
            cluster.n_suppliers_verified = n_verified
            cluster.save(update_fields=["n_suppliers_verified", "updated_at"])
        s_upper = {WinnerV2.STATUS_VERIFIED: n + 0.6, WinnerV2.STATUS_PENDING: n + 1.4,
                   WinnerV2.STATUS_UNVERIFIED: n + 1.8}.get(status, (n_verified or n) + 1.0)
        m_term = min(max(margin or 0.0, 0.0), 1.0)
        score = round(0.65 * p + 0.35 * m_term, 4)
        return WinnerV2.objects.create(
            cluster=cluster,
            n_suppliers=n,
            p_low_saturation=round(p, 3),
            s_upper90=round(s_upper, 1),
            margin_est=margin,
            winner_score=score,
            breakdown={"p_low_saturation": round(p, 3), "margin_est": margin,
                       "weights": {"p_low_saturation": 0.65, "margin": 0.35},
                       "formula": "0.65·P(S≤2) + 0.35·margen", "demo": True},
            is_candidate=status != WinnerV2.STATUS_REJECTED,
            verification_status=status,
            verification_log=log,
            build_version=DEMO_BUILD,
        )

    # ── main ─────────────────────────────────────────────────────────────────
    def handle(self, *args, **opts):
        deleted = clear_demo()
        self.stdout.write(f"Demo previo eliminado: {deleted}")
        if opts["clear"]:
            return

        now = timezone.now()
        used: set[int] = set()
        plan: list[tuple[str, str | None, str | None, list[tuple[str, list[Product]]]]] = []
        for title, dominio, key, cores in FAMILIES:
            groups = []
            for core in cores:
                members = self._members(core, used)
                if members:
                    used.update(p.product_id for p in members)
                    groups.append((core, members))
            if groups:
                plan.append((title, dominio, key, groups))
        n_groups = sum(len(g) for *_, g in plan)
        if n_groups < TARGET_PRODUCT_CLUSTERS:
            taken = {core for *_, groups in plan for core, _ in groups}
            extra = []
            for core in self._auto_groups(taken, TARGET_PRODUCT_CLUSTERS - n_groups):
                members = self._members(core, used)
                if members:
                    used.update(p.product_id for p in members)
                    extra.append((core, members))
            if extra:
                plan.append(("Otros productos (selección automática)", None, None, extra))
        if not plan:
            self.stdout.write(self.style.WARNING("No hay productos vendibles con title_core: nada que sembrar."))
            return

        with transaction.atomic():
            product_clusters: dict[str, tuple[ClusterV2, list[Product]]] = {}
            n_members = n_family_members = 0
            for title, dominio, key, groups in plan:
                all_members = [p for _, ms in groups for p in ms]
                pmin, pmed, pmax = self._prices(all_members)
                family = ClusterV2.objects.create(
                    level=ClusterV2.LEVEL_FAMILY,
                    concept_key=key,
                    dominio_uso=dominio,
                    canonical_title=title,
                    representative_product=next((p for p in all_members if p.url_image_s3), all_members[0]),
                    n_listings=len(all_members),
                    n_suppliers=len({p.supplier_id for p in all_members}),
                    price_min=pmin,
                    price_median=pmed,
                    price_max=pmax,
                    build_version=DEMO_BUILD,
                )
                for core, members in groups:
                    cluster, rows = self._product_cluster(core, members, family, dominio, key)
                    product_clusters[core] = (cluster, members)
                    n_members += len(rows)
                for p in all_members:
                    ClusterMembershipV2.objects.create(
                        product=p, cluster=family, level=ClusterV2.LEVEL_FAMILY,
                        join_method=ClusterMembershipV2.JOIN_PROPAGATED, join_confidence=None,
                        build_version=DEMO_BUILD,
                    )
                    n_family_members += 1

            # Winners: the listed title_cores first, then the least-competed clusters.
            chosen: list[tuple[str, str]] = [(c, s) for c, s in WINNERS if c in product_clusters]
            if len(chosen) < N_WINNERS:
                rest = sorted(
                    (c for c in product_clusters if c not in {x for x, _ in chosen}),
                    key=lambda c: (product_clusters[c][0].n_suppliers, c),
                )
                for i, core in enumerate(rest[: N_WINNERS - len(chosen)]):
                    chosen.append((core, STATUS_CYCLE[i % len(STATUS_CYCLE)]))
            winners = [self._winner(*product_clusters[c], status=s, now=now) for c, s in chosen]
            ranked = sorted((w for w in winners if w.is_candidate), key=lambda w: -w.winner_score)
            for i, w in enumerate(ranked, start=1):
                w.rank = i
                w.save(update_fields=["rank", "updated_at"])

        n_fam = len(plan)
        self.stdout.write(self.style.SUCCESS(
            f"Demo v2 creado (build_version='{DEMO_BUILD}'): {n_fam} familias, "
            f"{len(product_clusters)} clústeres PRODUCT, {n_members} membresías PRODUCT + "
            f"{n_family_members} FAMILY (PROPAGATED), {len(winners)} ganadores."
        ))
        for c, s in chosen:
            cl, members = product_clusters[c]
            self.stdout.write(f"  #{cl.cluster_id:<6} {s:<10} n_sup={cl.n_suppliers} tier={cl.competition_tier:<7} {c}")
