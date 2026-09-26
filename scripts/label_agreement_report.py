"""Informe de acuerdo de las etiquetas CLAUDE (y HUMAN) con el juez, el scorer, el build y entre sí (D-194).

    py scripts/label_agreement_report.py --out docs/evidencia/etiquetas-claude/acuerdo.md
    py scripts/label_agreement_report.py                       # a la salida estándar

Solo lee ``mse_dev``. Secciones:

1. distribución de etiquetas por cola (``pair_labels.origin``) y, para CLAUDE, por confianza;
2. acuerdo con el juez: último veredicto de ``pair_judgments`` con confianza ≥ 0.7 (SAME/VARIANT → positivo,
   DIFFERENT_MODEL/DIFFERENT → negativo), total y por modelo;
3. acuerdo con el scorer: ``pair_scores.p_same`` del scorer **del build** (``build_registry``: el que usó
   ``build_clusters_v2``, p. ej. ``ps2`` con ``psb-v2`` en ``cv2.5``; H-278) sobre el build de pares vigente;
   bandas REJECT (p < reject) / GRAY / ACCEPT (p ≥ accept) con los umbrales de ese scorer. ``--scorer-version``,
   ``--scorer-accept`` y ``--scorer-reject`` los fuerzan;
4. acuerdo con ``pair_decisions`` del build publicado (ACCEPT / REJECT / GRAY), apartando los pares que decidió
   la propia etiqueta (``band_source`` HUMAN/CLAUDE: sería circular) y, aparte, frente a ``band_initial``;
5. HUMAN frente a CLAUDE en los pares con las dos (κ de Cohen si hay ≥ 20 pares).

Cada etiqueta cuenta una vez por par: la más reciente de la fuente (en 5, la más reciente de cada anotador
humano). Si falta una tabla, el informe lo dice; no inventa cifras.
"""

from __future__ import annotations

import argparse
import os
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from saturation_engine.console import utf8_stdio  # noqa: E402

utf8_stdio()  # cp1252 al redirigir en Windows (H-124)
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

from django.conf import settings  # noqa: E402
from django.db import connection  # noqa: E402

from saturation_engine.services import build_scorer  # noqa: E402
from saturation_engine.services import claude_labels as cl  # noqa: E402
from saturation_engine.services import labels_common as lc  # noqa: E402

LABELS = list(cl.LABELS)
JUDGE_MIN_CONF = 0.7
KAPPA_MIN_N = 20
OUT: list[str] = []


def w(line: str = "") -> None:
    OUT.append(line)


def q(sql: str, params=None) -> list[tuple]:
    with connection.cursor() as cur:
        cur.execute(sql, params or [])
        return cur.fetchall()


def exists(table: str) -> bool:
    return bool(q("SELECT to_regclass(%s) IS NOT NULL", [table])[0][0])


def columns(table: str) -> set[str]:
    return {r[0] for r in q("SELECT column_name FROM information_schema.columns "
                            "WHERE table_schema = current_schema() AND table_name = %s", [table])}


def pct(a: int, n: int) -> str:
    return f"{100.0 * a / n:.1f} %" if n else "—"


def table(header: list[str], rows: list[list]) -> None:
    w("| " + " | ".join(header) + " |")
    w("|" + "|".join("---" if i == 0 else "---:" for i in range(len(header))) + "|")
    for r in rows:
        w("| " + " | ".join("—" if x is None else (f"{x:,}" if isinstance(x, int) else str(x)) for x in r) + " |")
    w()


def label_matrix(title_col: str, cols: list[str], cells: dict[tuple[str, str], int]) -> None:
    rows = []
    for lab in LABELS:
        vals = [cells.get((lab, c), 0) for c in cols]
        rows.append([lab, *vals, sum(vals)])
    totals = [sum(cells.get((lab, c), 0) for lab in LABELS) for c in cols]
    rows.append(["**total**", *totals, sum(totals)])
    table([title_col, *cols, "total"], rows)


def agreement_line(name: str, ag: cl.Agreement) -> None:
    if not ag.n:
        w(f"- {name}: 0 pares con los dos lados decididos.")
        return
    w(f"- {name}: **{ag.agree}/{ag.n} = {pct(ag.agree, ag.n)}** de acuerdo binario "
      f"(ambos positivos {ag.tp}, ambos negativos {ag.tn}; etiqueta positiva y el otro negativo {ag.fn}; "
      f"etiqueta negativa y el otro positivo {ag.fp}).")


# ── carga de etiquetas ────────────────────────────────────────────────────────
def load_labels() -> tuple[dict, dict, dict]:
    """``(latest[source][pair], per_labeler[source][labeled_by][pair], counts)`` (etiqueta más reciente)."""
    rows = q(
        f"""SELECT LEAST(pid_a, pid_b), GREATEST(pid_a, pid_b), source, labeled_by, upper(label), origin, notes
            FROM pair_labels WHERE source IN ({lc.sql_source_list(lc.TRUSTED_LABEL_SOURCES)}) AND pid_a <> pid_b
            ORDER BY COALESCE(updated_at, created_at), id"""
    )
    latest: dict[str, dict] = defaultdict(dict)
    per_labeler: dict[str, dict] = defaultdict(lambda: defaultdict(dict))
    for a, b, src, by, lab, origin, notes in rows:  # en orden cronológico: la última gana
        rec = {"label": lab, "origin": origin or cl_origin(notes), "notes": notes, "labeled_by": by}
        latest[src][(int(a), int(b))] = rec
        per_labeler[src][by or "(sin nombre)"][(int(a), int(b))] = rec
    counts = {"rows": len(rows), "by_source": Counter(r[2] for r in rows),
              "by_labeler": Counter((r[2], r[3]) for r in rows)}
    return latest, per_labeler, counts


def cl_origin(notes: str | None) -> str | None:
    from saturation_engine.views.v2.review import label_origin

    o = label_origin(None, notes)
    return None if o == "desconocido" else o


# ── secciones ─────────────────────────────────────────────────────────────────
def section_distribution(latest: dict) -> None:
    w("## 1. Distribución de etiquetas por cola")
    w()
    for src in lc.TRUSTED_LABEL_SOURCES:
        labs = latest.get(src, {})
        w(f"### {src} ({len(labs):,} pares)")
        w()
        if not labs:
            w(f"Sin etiquetas {src}.")
            w()
            continue
        cells = Counter((r["label"], r["origin"] or "desconocido") for r in labs.values())
        origins = sorted({o for _, o in cells})
        rows = [[f"`{o}`", *[cells.get((lab, o), 0) for lab in LABELS], sum(cells.get((lab, o), 0) for lab in LABELS)]
                for o in origins]
        rows.append(["**total**", *[sum(cells.get((lab, o), 0) for o in origins) for lab in LABELS], len(labs)])
        table(["origen", *LABELS, "total"], rows)
        if src == lc.SOURCE_CLAUDE:
            conf = Counter((r["label"], cl.confidence_of(r["notes"]) or "sin confianza") for r in labs.values())
            cols = [c for c in (*cl.CONFIDENCES, "sin confianza") if any(k[1] == c for k in conf)]
            w("Por confianza declarada (`[conf=…]` en `notes`):")
            w()
            label_matrix("etiqueta", cols, conf)
    w("Las colas `gray` y `winners` están sesgadas hacia pares difíciles; solo `candidate_pairs:random` estima "
      "tasas del universo de pares candidatos (D-115, D-123).")
    w()


def section_judge(latest: dict) -> None:
    w("## 2. Acuerdo con el juez (`pair_judgments`)")
    w()
    if not exists("pair_judgments"):
        w("La tabla `pair_judgments` no existe en esta BD: no se mide.")
        w()
        return
    keys = sorted({k for src in latest.values() for k in src})
    judged: dict[tuple[int, int], tuple] = {}
    if keys:
        for a, b, rel, conf, model, prompt in q(
            """SELECT DISTINCT ON (LEAST(j.pid_a, j.pid_b), GREATEST(j.pid_a, j.pid_b))
                      LEAST(j.pid_a, j.pid_b), GREATEST(j.pid_a, j.pid_b), upper(j.relation), j.confidence,
                      j.model, j.prompt_version
               FROM pair_judgments j
               JOIN unnest(%s::bigint[], %s::bigint[]) AS k(a, b)
                 ON LEAST(j.pid_a, j.pid_b) = k.a AND GREATEST(j.pid_a, j.pid_b) = k.b
               WHERE j.confidence >= %s
               ORDER BY LEAST(j.pid_a, j.pid_b), GREATEST(j.pid_a, j.pid_b), j.created_at DESC, j.id DESC""",
            [[k[0] for k in keys], [k[1] for k in keys], JUDGE_MIN_CONF],
        ):
            judged[(int(a), int(b))] = (rel, float(conf), model, prompt)
    w(f"Regla: el veredicto más reciente del par entre los de confianza ≥ {JUDGE_MIN_CONF} (cualquier modelo); "
      "SAME/VARIANT → positivo, DIFFERENT_MODEL/DIFFERENT → negativo.")
    w()
    for src in lc.TRUSTED_LABEL_SOURCES:
        labs = latest.get(src, {})
        both = {k: r for k, r in labs.items() if k in judged}
        w(f"### {src}: {len(both):,} de {len(labs):,} pares tienen veredicto ≥ {JUDGE_MIN_CONF}")
        w()
        if not both:
            continue
        rels = ["SAME", "VARIANT", "DIFFERENT_MODEL", "DIFFERENT"]
        label_matrix("etiqueta \\ juez", rels, Counter((r["label"], judged[k][0]) for k, r in both.items()))
        agreement_line("total", cl.binary_agreement((cl.binary_of(r["label"]), cl.binary_of(judged[k][0]))
                                                   for k, r in both.items()))
        by_model: dict[str, list] = defaultdict(list)
        for k, r in both.items():
            by_model[f"{judged[k][2]} ({judged[k][3]})"].append((cl.binary_of(r["label"]), cl.binary_of(judged[k][0])))
        for m, pairs in sorted(by_model.items()):
            agreement_line(f"`{m}`", cl.binary_agreement(pairs))
        w()


def section_scorer(latest: dict, scorer: build_scorer.BuildScorer) -> None:
    scorer_version, accept, reject = scorer.version, scorer.accept, scorer.reject
    bands_name = f"`{scorer.bands_version}`" if scorer.bands_version else "a mano"
    w(f"## 3. Acuerdo con el scorer (`pair_scores`, `{scorer_version}`)")
    w()
    w(f"- {scorer.describe()}.")
    w()
    if not exists("pair_scores"):
        w("La tabla `pair_scores` no existe en esta BD: no se mide.")
        w()
        return
    from saturation_engine.services.pair_scorer import provenance

    cols = columns("pair_scores")
    current = provenance.current_pairs_builds() if "pairs_build_version" in cols else []
    filt, params = "", []
    if current:
        filt, params = " AND s.pairs_build_version = ANY(%s)", [current]
        w(f"Filas de `{scorer_version}` calculadas sobre el build de pares vigente ({', '.join(current)}). "
          f"Bandas del scorer ({bands_name}): REJECT p < {reject:g}, ACCEPT p ≥ {accept:g}, el resto GRAY.")
    else:
        w(f"Sin procedencia de build de pares (columna o `candidate_pairs` ausentes): todas las filas de "
          f"`{scorer_version}`. Bandas ({bands_name}): REJECT p < {reject:g}, ACCEPT p ≥ {accept:g}.")
    w()
    keys = sorted({k for src in latest.values() for k in src})
    p_of: dict[tuple[int, int], float] = {}
    if keys:
        for a, b, p in q(
            f"""SELECT s.pid_a, s.pid_b, s.p_same FROM pair_scores s
                JOIN unnest(%s::bigint[], %s::bigint[]) AS k(a, b) ON s.pid_a = k.a AND s.pid_b = k.b
                WHERE s.model_version = %s{filt}""",
            [[k[0] for k in keys], [k[1] for k in keys], scorer_version, *params],
        ):
            p_of[(int(a), int(b))] = float(p)

    def band(p: float | None) -> str:
        if p is None:
            return "sin puntuación"
        return "REJECT" if p < reject else "ACCEPT" if p >= accept else "GRAY"

    bands = ["REJECT", "GRAY", "ACCEPT", "sin puntuación"]
    for src in lc.TRUSTED_LABEL_SOURCES:
        labs = latest.get(src, {})
        w(f"### {src}: {sum(1 for k in labs if k in p_of):,} de {len(labs):,} pares con puntuación")
        w()
        if not labs:
            continue
        label_matrix("etiqueta \\ banda", bands, Counter((r["label"], band(p_of.get(k))) for k, r in labs.items()))
        agreement_line("bandas decididas (ACCEPT = positivo, REJECT = negativo)", cl.binary_agreement(
            (cl.binary_of(r["label"]), {"ACCEPT": 1, "REJECT": 0}.get(band(p_of.get(k)))) for k, r in labs.items()))
        means = []
        for lab in LABELS:
            ps = [p_of[k] for k, r in labs.items() if r["label"] == lab and k in p_of]
            means.append(f"{lab} {sum(ps) / len(ps):.3f} (n={len(ps)})" if ps else f"{lab} — (n=0)")
        w("- `p_same` medio por etiqueta: " + "; ".join(means) + ".")
        w()


def section_decisions(latest: dict, build: str | None) -> None:
    w(f"## 4. Acuerdo con `pair_decisions` del build `{build or '—'}`")
    w()
    if not exists("pair_decisions"):
        w("La tabla `pair_decisions` no existe en esta BD: no se mide.")
        w()
        return
    if not build:
        w("No hay build publicado ni `--build`: no se mide.")
        w()
        return
    keys = sorted({k for src in latest.values() for k in src})
    dec: dict[tuple[int, int], tuple] = {}
    has_src = "band_source" in columns("pair_decisions")
    if keys:
        src_col = "d.band_source" if has_src else "NULL"
        for a, b, band, init, bsrc in q(
            f"""SELECT d.pid_a, d.pid_b, d.band, d.band_initial, {src_col} FROM pair_decisions d
                JOIN unnest(%s::bigint[], %s::bigint[]) AS k(a, b) ON d.pid_a = k.a AND d.pid_b = k.b
                WHERE d.build_version = %s""",
            [[k[0] for k in keys], [k[1] for k in keys], build],
        ):
            dec[(int(a), int(b))] = (band, init, bsrc)
    w("`band` = decisión final del build; `band_initial` = la de las señales (antes de etiquetas, juez y scorer). "
      "Un par decidido por la propia etiqueta (`band_source` HUMAN/CLAUDE) se aparta: compararlo sería circular.")
    w()
    cols = ["ACCEPT", "REJECT", "GRAY", "SAME_SUPPLIER", "sin decisión"]
    for src in lc.TRUSTED_LABEL_SOURCES:
        labs = latest.get(src, {})
        circular = {k for k in labs if k in dec and dec[k][2] in (lc.SOURCE_HUMAN, lc.SOURCE_CLAUDE)}
        rest = {k: r for k, r in labs.items() if k not in circular}
        w(f"### {src}: {len(labs):,} pares; {sum(1 for k in labs if k in dec):,} con decisión en el build; "
          f"{len(circular):,} decididos por una etiqueta (apartados)")
        w()
        if not labs:
            continue
        w("Banda final:")
        w()
        label_matrix("etiqueta \\ band", cols, Counter(
            (r["label"], dec[k][0] if k in dec else "sin decisión") for k, r in rest.items()))
        agreement_line("banda final decidida (ACCEPT = positivo, REJECT = negativo)", cl.binary_agreement(
            (cl.binary_of(r["label"]), {"ACCEPT": 1, "REJECT": 0}.get(dec[k][0] if k in dec else None))
            for k, r in rest.items()))
        w()
        w("Banda de las señales (`band_initial`, todos los pares con decisión):")
        w()
        label_matrix("etiqueta \\ band_initial", cols, Counter(
            (r["label"], dec[k][1] if k in dec else "sin decisión") for k, r in labs.items()))


def kappa_text(pairs: list[tuple[str, str]]) -> str:
    if len(pairs) < KAPPA_MIN_N:
        return f"κ no calculado (n = {len(pairs)} < {KAPPA_MIN_N})"
    k = cl.cohen_kappa(pairs)
    return f"κ = {k:.3f} (n = {len(pairs)})" if k is not None else f"κ indefinido (n = {len(pairs)}, una sola clase)"


def section_human_claude(latest: dict, per_labeler: dict) -> None:
    w("## 5. HUMAN frente a CLAUDE")
    w()
    claude = latest.get(lc.SOURCE_CLAUDE, {})
    humans = dict(per_labeler.get(lc.SOURCE_HUMAN, {}))
    groups = [(f"`{by}`", labs) for by, labs in sorted(humans.items())]
    if len(humans) > 1:
        groups.append(("cualquier humano (la más reciente)", latest.get(lc.SOURCE_HUMAN, {})))
    any_both = False
    for name, hlabs in groups:
        both = sorted(k for k in hlabs if k in claude)
        if not both:
            continue
        any_both = True
        w(f"### {name} vs CLAUDE: {len(both):,} pares con las dos")
        w()
        cells = Counter((hlabs[k]["label"], claude[k]["label"]) for k in both)
        label_matrix("humano \\ Claude", LABELS, cells)
        exact = sum(1 for k in both if hlabs[k]["label"] == claude[k]["label"])
        w(f"- Acuerdo exacto (4 etiquetas): {exact}/{len(both)} = {pct(exact, len(both))}; "
          + kappa_text([(hlabs[k]["label"], claude[k]["label"]) for k in both]) + ".")
        decisive = [(cl.binary_of(hlabs[k]["label"]), cl.binary_of(claude[k]["label"])) for k in both]
        agreement_line("binario (ambos decididos; A = humano, B = Claude)", cl.binary_agreement(decisive))
        dec = [(x, y) for x, y in decisive if x is not None and y is not None]
        w(f"- Binario: {kappa_text(dec)}.")
        w()
    if not any_both:
        w(f"Ningún par tiene a la vez etiqueta HUMAN y CLAUDE ({len(claude):,} CLAUDE, "
          f"{len(latest.get(lc.SOURCE_HUMAN, {})):,} HUMAN): no se mide.")
        w()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--out", type=Path, help="archivo markdown de salida (defecto: salida estándar)")
    ap.add_argument("--build", help="build de pair_decisions (defecto: el publicado)")
    ap.add_argument("--scorer-version", default=None,
                    help="model_version de pair_scores (defecto: el del build en build_registry, H-278; "
                         "sin registro, ps1)")
    ap.add_argument("--scorer-accept", type=float, default=None,
                    help="umbral ACCEPT (defecto: el del scorer del build, p. ej. psb-v2 0.50)")
    ap.add_argument("--scorer-reject", type=float, default=None,
                    help="umbral REJECT (defecto: el del scorer del build, p. ej. psb-v2 0.005)")
    args = ap.parse_args(argv)

    from saturation_engine.views.v2.common import latest_build

    build = args.build or latest_build()
    scorer = build_scorer.resolve(build, prefer=build_scorer.PREFER_CLUSTERS, version=args.scorer_version,
                                  accept=args.scorer_accept, reject=args.scorer_reject)
    latest, per_labeler, counts = load_labels()
    w("# Acuerdo de las etiquetas de confianza (CLAUDE / HUMAN)")
    w()
    w(f"- Generado: {datetime.now().strftime('%Y-%m-%d %H:%M')} · BD `{settings.DATABASES['default']['NAME']}` · "
      f"build `{build or '—'}` · scorer `{scorer.version}`")
    w(f"- {scorer.describe()}.")
    w(f"- Comando: `py scripts/label_agreement_report.py {' '.join(sys.argv[1:] if argv is None else argv)}`".replace(' `', '`'))
    by_src = ", ".join(f"{s} {counts['by_source'].get(s, 0):,}" for s in lc.TRUSTED_LABEL_SOURCES)
    w(f"- Filas de `pair_labels` de confianza: {counts['rows']:,} ({by_src}); pares distintos: "
      + ", ".join(f"{s} {len(latest.get(s, {})):,}" for s in lc.TRUSTED_LABEL_SOURCES))
    if counts["by_labeler"]:
        w("- Por anotador: " + "; ".join(f"{s}/`{by}` {n:,}" for (s, by), n in sorted(
            counts["by_labeler"].items(), key=lambda kv: (kv[0][0], str(kv[0][1])))))
    w("- Cada par cuenta una vez por fuente (su etiqueta más reciente). UNSURE nunca cuenta como acuerdo ni "
      "desacuerdo binario.")
    w()
    if not counts["rows"]:
        w("**No hay etiquetas HUMAN ni CLAUDE en `pair_labels`: no hay nada que medir.** Las secciones siguen "
          "vacías a propósito.")
        w()
    section_distribution(latest)
    section_judge(latest)
    section_scorer(latest, scorer)
    section_decisions(latest, build)
    section_human_claude(latest, per_labeler)

    text = "\n".join(OUT).rstrip() + "\n"
    if args.out:
        out = args.out if args.out.is_absolute() else Path.cwd() / args.out
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
        print(f"informe -> {out} ({counts['rows']} etiquetas de confianza)")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
