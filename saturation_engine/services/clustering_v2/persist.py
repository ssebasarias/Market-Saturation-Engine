"""Persist a clustering v2 build: ``clusters_v2``, ``cluster_membership_v2``, ``pair_decisions``.

Idempotent per ``build_version``: without ``rebuild`` it refuses to write a
build that already has rows; with ``rebuild`` it deletes ONLY the rows of that
build (never ``demo`` or other builds) inside the same transaction.
"""

from __future__ import annotations

import math
from decimal import Decimal

import numpy as np
from django.db import connection, transaction
from django.utils import timezone

from saturation_engine.models import ClusterMembershipV2, ClusterV2, PairDecision, WinnerV2
from saturation_engine.services.saturation_metrics import competition_tier

from .bands import Decisions, PairTable
from .data import Catalog
from .families import FamilyResult
from .products import ProductClusters


class BuildExists(RuntimeError):
    pass


def _dec(x) -> Decimal | None:
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return None
    return Decimal(str(round(float(x), 2)))


def _f(x) -> float | None:
    if x is None:
        return None
    x = float(x)
    return None if math.isnan(x) else round(x, 6)


def build_rows_exist(build_version: str) -> dict:
    return {
        "clusters": ClusterV2.objects.filter(build_version=build_version).count(),
        "memberships": ClusterMembershipV2.objects.filter(build_version=build_version).count(),
        "pair_decisions": PairDecision.objects.filter(build_version=build_version).count(),
        # WinnerV2.cluster cascades: a --rebuild deletes the build's scored winners too (H-194)
        "winners_v2": WinnerV2.objects.filter(cluster__build_version=build_version).count(),
    }


def delete_build(build_version: str) -> dict:
    if build_version == "demo":
        raise ValueError("refusing to delete the demo build")
    # the winners first and on their own: the cascade from clusters_v2 used to delete them silently
    # and delete()[0] counted them as "clusters" (review 2, H-194)
    n_w = WinnerV2.objects.filter(cluster__build_version=build_version).delete()[0]
    n_m = ClusterMembershipV2.objects.filter(build_version=build_version).delete()[0]
    ClusterV2.objects.filter(build_version=build_version).update(parent=None)
    n_c = ClusterV2.objects.filter(build_version=build_version).delete()[0]
    n_p = PairDecision.objects.filter(build_version=build_version).delete()[0]
    return {"memberships": n_m, "clusters": n_c, "pair_decisions": n_p, "winners_v2": n_w}


_PD_COLS = (
    "pid_a", "pid_b", "supplier_a", "supplier_b", "same_supplier", "band", "band_initial", "reason", "fused",
    "no_visual", "edge_weight", "join_method", "veto", "judge_priority", "judge_relation", "judge_relation_raw",
    "judge_confidence", "judge_model", "judge_mode", "judge_cached", "judge_prompt_version", "band_source",
    "p_same", "scorer_version", "build_version", "created_at",
)


def _iter_decisions(pt: PairTable, d: Decisions, build_version: str, now):
    cols = [pt.pid_a.tolist(), pt.pid_b.tolist(), pt.supplier_a.tolist(), pt.supplier_b.tolist(),
            d.same_supplier.tolist(), d.band.tolist(), d.band_initial.tolist(), d.reason.tolist(),
            d.fused.tolist(), d.no_visual.tolist(), d.weight.tolist(), d.join_method.tolist(), d.veto.tolist(),
            d.judge_priority.tolist(), d.judge_relation.tolist(), d.judge_relation_raw.tolist(),
            d.judge_confidence.tolist(), d.judge_model.tolist(), d.judge_mode.tolist(), d.judge_cached.tolist(),
            d.judge_prompt_version.tolist(), d.band_source.tolist(), d.p_same.tolist(), d.scorer_version.tolist()]
    for (pa, pb, sa, sb, same, band, band0, reason, fused, nov, w, jm, veto, prio, rel, rel_raw, jc, jmod,
         jmode, jcached, jpv, src, ps, sver) in zip(*cols):
        yield (
            pa, pb, None if sa < 0 else sa, None if sb < 0 else sb, bool(same), band, band0, reason,
            _f(fused), bool(nov), _f(w) if w > 0 else None, jm, bool(veto), prio, rel, rel_raw, _f(jc), jmod,
            jmode, jcached, jpv, src, _f(ps), sver, build_version, now,
        )


def _copy(table: str, columns, rows) -> int:
    connection.ensure_connection()
    raw = connection.connection
    n = 0
    with raw.cursor() as cur:
        with cur.copy(f"COPY {table} ({', '.join(columns)}) FROM STDIN") as cp:
            for row in rows:
                cp.write_row(row)
                n += 1
    return n


def persist_build(
    build_version: str,
    cat: Catalog,
    pt: PairTable,
    d: Decisions,
    pc: ProductClusters,
    fam: FamilyResult,
    *,
    rebuild: bool = False,
    progress=None,
) -> dict:
    """Write the whole build in one transaction. Returns row counts."""
    say = progress or (lambda msg: None)
    now = timezone.now()
    with transaction.atomic():
        existing = build_rows_exist(build_version)
        deleted = None
        if any(existing.values()):
            if not rebuild:
                raise BuildExists(f"build {build_version!r} already has rows {existing}; use --rebuild")
            deleted = delete_build(build_version)
            say(f"--rebuild: borradas filas del build {build_version}: {deleted}")
            if deleted.get("winners_v2"):
                say(f"AVISO: se borraron {deleted['winners_v2']:,} filas winners_v2 del build {build_version}; "
                    f"vuelva a correr score_winners_v2 --build {build_version}")

        # ---------------- FAMILY rows
        fam_objs = []
        fam_members: list[np.ndarray] = []
        for f in fam.families:
            nodes = np.concatenate([pc.members[c] for c in f["clusters"]])
            fam_members.append(nodes)
            biggest = max(f["clusters"], key=lambda c: (len(pc.members[c]), -c))
            sups = cat.suppliers[nodes]
            keep = (sups >= 0) & cat.sellable[nodes]
            n_acc = int(len(np.unique(sups[keep])))
            n_sup = int(len(np.unique(cat.identities[nodes][keep])))  # identities (D-221)
            pr = cat.price[nodes]
            pr = pr[~np.isnan(pr)]
            concept = f["concept"]
            coh = [pc.coherence_mean[c] for c in f["clusters"] if not math.isnan(pc.coherence_mean[c])]
            fam_objs.append(ClusterV2(
                level=ClusterV2.LEVEL_FAMILY,
                concept_key=getattr(concept, "real_key", None) if concept is not None else None,
                dominio_uso=getattr(concept, "dominio_uso", None) if concept is not None else None,
                canonical_title=(getattr(concept, "name", None) if concept is not None else None)
                or pc.canonical_title[biggest],
                representative_product_id=int(cat.pids[pc.rep_node[biggest]]),
                n_listings=int(len(nodes)), n_suppliers=n_sup, n_accounts=n_acc,
                supplier_identity_version=cat.identity_version,
                price_min=_dec(pr.min()) if len(pr) else None,
                price_median=_dec(float(np.median(pr))) if len(pr) else None,
                price_max=_dec(pr.max()) if len(pr) else None,
                coherence_mean=_f(np.mean(coh)) if coh else None,
                coherence_min=_f(np.min(coh)) if coh else None,
                competition_tier=competition_tier(n_sup),
                build_version=build_version,
            ))
        ClusterV2.objects.bulk_create(fam_objs, batch_size=2000)
        fam_ids = [o.cluster_id for o in fam_objs]
        say(f"FAMILY: {len(fam_ids)} filas")

        # ---------------- PRODUCT rows
        prod_objs = []
        for c, mem in enumerate(pc.members):
            fid = int(fam.family_of_cluster[c]) if len(fam.family_of_cluster) else -1
            prod_objs.append(ClusterV2(
                level=ClusterV2.LEVEL_PRODUCT,
                parent_id=fam_ids[fid] if fid >= 0 else None,
                canonical_title=pc.canonical_title[c],
                representative_product_id=int(cat.pids[pc.rep_node[c]]),
                n_listings=int(len(mem)), n_suppliers=int(pc.n_suppliers[c]),
                n_suppliers_verified=pc.n_verified[c],
                n_accounts=None if pc.n_accounts is None else int(pc.n_accounts[c]),
                supplier_identity_version=cat.identity_version,
                price_min=_dec(pc.price_min[c]), price_median=_dec(pc.price_median[c]),
                price_max=_dec(pc.price_max[c]),
                coherence_mean=_f(pc.coherence_mean[c]), coherence_min=_f(pc.coherence_min[c]),
                competition_tier=pc.tier[c], build_version=build_version,
            ))
        ClusterV2.objects.bulk_create(prod_objs, batch_size=2000)
        prod_ids = [o.cluster_id for o in prod_objs]
        say(f"PRODUCT: {len(prod_ids)} filas")

        # ---------------- memberships (COPY)
        def mem_rows():
            for c, mem in enumerate(pc.members):
                cid = prod_ids[c]
                for node in mem.tolist():
                    conf = pc.join_conf[node]
                    yield (int(cat.pids[node]), cid, ClusterV2.LEVEL_PRODUCT, pc.join_method[node],
                           None if math.isnan(conf) else round(float(conf), 6), build_version, now)
            for fid, nodes in enumerate(fam_members):
                cid = fam_ids[fid]
                for node in nodes.tolist():
                    yield (int(cat.pids[node]), cid, ClusterV2.LEVEL_FAMILY,
                           ClusterMembershipV2.JOIN_PROPAGATED, None, build_version, now)

        n_mem = _copy("cluster_membership_v2",
                      ("product_id", "cluster_id", "level", "join_method", "join_confidence", "build_version",
                       "created_at"), mem_rows())
        say(f"membresías: {n_mem}")
        n_pd = _copy("pair_decisions", _PD_COLS, _iter_decisions(pt, d, build_version, now))
        say(f"pair_decisions: {n_pd}")
    return {"families": len(fam_ids), "products": len(prod_ids), "memberships": n_mem, "pair_decisions": n_pd,
            "deleted": deleted}


def consistency_check(build_version: str, identity_version: str | None = None) -> dict:
    """Re-count distinct active PRODUCT suppliers in SQL (same rule as saturation_metrics).

    With ``identity_version`` the recount of ``n_suppliers`` is of identities (``supplier_groups``; an account
    without a row is its own identity) and ``n_accounts`` is checked too (D-221).
    """
    from saturation_engine.services.saturation_metrics import ELIGIBLE_LISTING_KINDS

    ident = "COALESCE(g.group_id, p.supplier_id)" if identity_version else "p.supplier_id"
    join_g = ("LEFT JOIN supplier_groups g ON g.supplier_id = p.supplier_id AND g.version = %s"
              if identity_version else "")
    # placeholders in text order: the two FILTERs, the JOIN (version), the WHERE (build)
    params = [list(ELIGIBLE_LISTING_KINDS)] * 2 + ([identity_version] if identity_version else []) + [build_version]
    with connection.cursor() as cur:
        cur.execute(
            f"""
            SELECT c.cluster_id, c.n_suppliers, c.n_accounts,
                   COUNT(DISTINCT {ident}) FILTER (
                       WHERE p.is_active AND p.listing_kind = ANY(%s) AND p.supplier_id IS NOT NULL),
                   COUNT(DISTINCT p.supplier_id) FILTER (
                       WHERE p.is_active AND p.listing_kind = ANY(%s) AND p.supplier_id IS NOT NULL)
            FROM clusters_v2 c
            JOIN cluster_membership_v2 m ON m.cluster_id = c.cluster_id
            JOIN products p ON p.product_id = m.product_id
            {join_g}
            WHERE c.build_version = %s AND c.level = 'PRODUCT'
            GROUP BY c.cluster_id, c.n_suppliers, c.n_accounts
            """,
            params,
        )
        rows = cur.fetchall()
        cur.execute(
            "SELECT COUNT(*), COUNT(DISTINCT product_id) FROM cluster_membership_v2 "
            "WHERE build_version = %s AND level = 'PRODUCT'", [build_version])
        n_mem, n_distinct = cur.fetchone()
    mismatches = [r for r in rows if int(r[1]) != int(r[3])]
    acc_mismatches = [r for r in rows if r[2] is not None and int(r[2]) != int(r[4])]
    return {"clusters_checked": len(rows), "n_suppliers_mismatches": len(mismatches),
            "n_accounts_mismatches": len(acc_mismatches), "supplier_identity_version": identity_version,
            "clusters_fewer_identities": sum(1 for r in rows if int(r[3]) < int(r[4])),
            "product_memberships": int(n_mem), "distinct_products": int(n_distinct)}
