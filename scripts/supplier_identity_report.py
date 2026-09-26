"""Efecto de contar identidades de proveedor (``supplier_groups``) en vez de cuentas sobre los ganadores de un build
(D-221). Solo lectura: puntúa el build dos veces en memoria (``--supplier-identity none`` y la versión) y compara;
no escribe ``winners_v2``.

    py scripts/supplier_identity_report.py --build cv2.3 --version sg-v1 \
        --out docs/evidencia/supplier-identity/winners-cv2.3-identidad.md

Las cuentas y las identidades se cuentan con los listados activos de hoy (como ``score_winners_v2``).

El ``q`` de los pares grises sale de ``pair_scores`` del scorer **con el que se puntuaron los ganadores del
build** (``build_registry``: ``summary.winners.pair_scores.model_version``, p. ej. ``ps2`` en ``cv2.5``; H-278).
``--pair-scores-version`` lo fuerza; un build sin registro usa el defecto de ``WINNERS_V1`` (``ps1``) y el
informe lo dice.
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from collections import Counter
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from saturation_engine.console import utf8_stdio  # noqa: E402

utf8_stdio()
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

from django.conf import settings  # noqa: E402
from django.db import connection  # noqa: E402

from saturation_engine.services import build_scorer  # noqa: E402
from saturation_engine.services import supplier_identity as si  # noqa: E402
from saturation_engine.services.winners_v2 import config as wconfig  # noqa: E402
from saturation_engine.services.winners_v2.pair_scores import attach_pair_scores  # noqa: E402
from saturation_engine.services.winners_v2.scoring import load_build, score_build  # noqa: E402


def cell(x) -> str:
    if x is None:
        return "—"
    if isinstance(x, bool):
        return "sí" if x else "no"
    if isinstance(x, int):
        return f"{x:,}"
    if isinstance(x, float):
        return f"{x:.3f}"
    return str(x).replace("|", "/")


def table(header, rows, left=1) -> list[str]:
    out = ["| " + " | ".join(header) + " |",
           "|" + "|".join("---" if i < left else "---:" for i in range(len(header))) + "|"]
    return out + ["| " + " | ".join(cell(x) for x in r) + " |" for r in rows] + [""]


def winners_config(build: str, pair_scores_version: str | None = None) -> tuple[dict, build_scorer.BuildScorer]:
    """Config de ``score_winners_v2`` con el scorer de pares del build (H-278) y de dónde salió."""
    scorer = build_scorer.resolve(build, prefer=build_scorer.PREFER_WINNERS, version=pair_scores_version,
                                  default_version=wconfig.WINNERS_V1["pair_scores_version"])
    return wconfig.merged(pair_scores_version=scorer.version), scorer


def score(build: str, identity: str, say, cfg: dict | None = None):
    """(puntuación, segundos, resumen de ``attach_pair_scores``)."""
    cfg = cfg or wconfig.merged()
    t0 = time.perf_counter()
    data = load_build(build, cfg=cfg, supplier_identity=identity, progress=say)
    ps_info = attach_pair_scores(data, cfg)
    res = score_build(data, cfg)
    return res, round(time.perf_counter() - t0, 1), ps_info


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--build", default="cv2.3")
    ap.add_argument("--version", default=si.DEFAULT_IDENTITY_VERSION)
    ap.add_argument("--examples", type=int, default=15)
    ap.add_argument("--pair-scores-version", default=None,
                    help="versión de pair_scores para q (defecto: la de los ganadores del build en build_registry)")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    say = lambda m: print(f"  {m}", file=sys.stderr)  # noqa: E731

    with connection.cursor() as cur:
        cur.execute("SELECT count(*), max(created_at) FROM supplier_groups WHERE version = %s", [args.version])
        n_rows, built = cur.fetchone()
        cur.execute("SELECT count(*) FROM suppliers")
        (n_sup,) = cur.fetchone()
    cfg, scorer = winners_config(args.build, args.pair_scores_version)
    say(f"q de pair_scores: {scorer.version} ({scorer.source})")
    acc, t_acc, _ = score(args.build, "none", say, cfg)
    idn, t_idn, ps_info = score(args.build, args.version, say, cfg)
    A = {r.cluster_id: r for r in acc.rows}
    B = {r.cluster_id: r for r in idn.rows}
    meta = {c.cluster_id: c for c in idn.data.clusters}

    out: list[str] = []
    w = out.append
    w(f"# Ganadores de `{args.build}` contando identidades `{args.version}` frente a cuentas")
    w("")
    w(f"- Generado: {datetime.now():%Y-%m-%d %H:%M} · BD `{settings.DATABASES['default']['NAME']}` · "
      f"`supplier_groups` {args.version}: {n_rows:,} filas (construida {built:%Y-%m-%d %H:%M} UTC); "
      f"`suppliers` hoy: {n_sup:,}")
    w(f"- Comando: `py scripts/supplier_identity_report.py --build {args.build} --version {args.version}"
      + (f" --pair-scores-version {args.pair_scores_version}" if args.pair_scores_version else "")
      + (f" --out {Path(args.out).as_posix()}" if args.out else "") + "`")
    w("- Solo lectura: dos puntuaciones en memoria con la config de `score_winners_v2` (`WINNERS_V1`), una con "
      "`--supplier-identity none` y otra con la versión. No escribe `winners_v2`. "
      f"Tiempo: {t_acc} s + {t_idn} s.")
    w(f"- q desde `pair_scores` `{scorer.version}` ({scorer.source}); "
      f"{ps_info.get('n_with_score', 0):,} pares de evidencia con puntuación, builds de pares vigentes "
      f"{ps_info.get('pairs_builds_current') or '—'}.")
    if ps_info.get("provenance_warning"):
        w(f"- **Aviso de procedencia:** {ps_info['provenance_warning']}")
    w("")
    w("## 1. Resumen")
    w("")
    sa, sb = acc.summary(), idn.summary()
    rows = []
    for key, lab in (("naive_winners", "clústeres con ≤ 2 proveedores"), ("eligible", "elegibles"),
                     ("candidates", "candidatos (FDR bayesiana α 0.10)")):
        rows.append([lab, sa[key], sb[key], sb[key] - sa[key]])
    for st in ("VERIFIED", "PENDING", "UNVERIFIED", "REJECTED"):
        a, b = sa["status"].get(st, 0), sb["status"].get(st, 0)
        rows.append([f"estado {st}", a, b, b - a])
    rows.append(["FDR del conjunto", sa["fdr"], sb["fdr"], None])
    rows.append(["clústeres con menos identidades que cuentas", sa["clusters_fewer_identities"],
                 sb["clusters_fewer_identities"], None])
    out += table(["medida", "cuentas", f"identidades {args.version}", "diferencia"], rows)

    w("## 2. Clústeres cuyo conteo cambia (cuentas → identidades)")
    w("")
    trans = Counter()
    cand = Counter()
    for cid, b in B.items():
        a = A[cid]
        if b.k != a.k:
            key = (a.k, b.k)
            trans[key] += 1
            cand[(key, "before")] += a.is_candidate
            cand[(key, "after")] += b.is_candidate
    out += table(["cuentas", "identidades", "clústeres", "candidatos antes", "candidatos después"],
                 [[k[0], k[1], n, cand[(k, "before")], cand[(k, "after")]] for k, n in sorted(trans.items())], left=0)
    # pending units that pointed to another account of the same identity disappear
    pa = sum(len(r.evidence.units) for r in acc.rows)
    pb = sum(len(r.evidence.units) for r in idn.rows)
    ga = sum(r.evidence.n_gray_pending for r in acc.rows)
    gb = sum(r.evidence.n_gray_pending for r in idn.rows)
    w(f"Unidades pendientes (otros clústeres o cuentas que podrían ser el mismo producto): {pa:,} → {pb:,}; pares "
      f"grises pendientes que podrían añadir un proveedor: {ga:,} → {gb:,} (un par hacia otra cuenta de la misma "
      "identidad ya no añade proveedor).")
    w("")

    moved_in = sorted((B[c] for c in B if B[c].is_candidate and not A[c].is_candidate), key=lambda r: r.rank)
    moved_out = sorted((A[c] for c in A if A[c].is_candidate and not B[c].is_candidate), key=lambda r: r.rank)
    w(f"## 3. Entran {len(moved_in):,} candidatos y salen {len(moved_out):,}")
    w("")
    reasons_in = Counter("k baja" if B[r.cluster_id].k < A[r.cluster_id].k else "p_low sube sin cambiar k"
                         for r in moved_in)
    reasons_out = Counter("k baja" if B[r.cluster_id].k < A[r.cluster_id].k else "corte FDR / p_low"
                          for r in moved_out)
    w("Entran: " + (", ".join(f"{k} {v:,}" for k, v in reasons_in.items()) or "—")
      + ". Salen: " + (", ".join(f"{k} {v:,}" for k, v in reasons_out.items()) or "—") + ".")
    w("")
    ex = [r for r in moved_in if B[r.cluster_id].k < A[r.cluster_id].k][:args.examples]
    if ex:
        w("Ejemplos de los que entran porque sus cuentas son menos identidades:")
        w("")
        out += table(["cluster_id", "título", "cuentas → identidades", "P(S ≤ 2) antes → después",
                      "rank después"],
                     [[str(r.cluster_id), (r.canonical_title or "")[:48],
                       f"{A[r.cluster_id].k} → {r.k}", f"{A[r.cluster_id].p_low:.3f} → {r.p_low:.3f}", r.rank]
                      for r in ex], left=2)
    w("## 4. Candidatos de 2 cuentas que son un solo proveedor")
    w("")
    two_one = sorted((B[c] for c in B if A[c].k == 2 and B[c].k == 1 and A[c].is_candidate),
                     key=lambda r: A[r.cluster_id].rank)
    w(f"{len(two_one):,} candidatos de `{args.build}` con 2 cuentas pasan a 1 identidad; siguen siendo candidatos "
      f"{sum(1 for r in two_one if r.is_candidate):,}. P(S ≤ 2) media {sum(A[r.cluster_id].p_low for r in two_one) / max(1, len(two_one)):.3f} → "
      f"{sum(r.p_low for r in two_one) / max(1, len(two_one)):.3f}.")
    w("")
    out += table(["cluster_id", "título", "cuentas (una identidad)", "rank antes → después"],
                 [[str(r.cluster_id), (r.canonical_title or "")[:44],
                   " · ".join(str(m.supplier_id) for m in sorted({m.supplier_id: m for m in
                                                                   meta[r.cluster_id].eligible_members}.values(),
                                                                  key=lambda m: m.supplier_id)),
                   f"{A[r.cluster_id].rank} → {r.rank}"] for r in two_one[:args.examples]], left=2)

    text = "\n".join(out).rstrip() + "\n"
    if args.out:
        p = Path(args.out)
        p = p if p.is_absolute() else ROOT / p
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
        print(f"informe -> {p}")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
