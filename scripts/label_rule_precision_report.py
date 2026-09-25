"""Precisión de cada regla de ACCEPT / REJECT de las bandas frente a las etiquetas CLAUDE (agente-calibracion).

    py scripts/label_rule_precision_report.py --build cv2.3 --out docs/evidencia/calibracion/precision-reglas-cv2.3.md

Solo lee ``mse_dev``. Para cada par con etiqueta CLAUDE (la más reciente):

1. la regla que disparan sus señales (``band_initial`` / motivo), recalculada con ``BANDS_V1`` sobre
   ``candidate_pairs`` y comprobada contra la guardada en ``pair_decisions`` del build;
2. aciertos y errores por regla: ACCEPT (precisión = positivos / (positivos + DIFFERENT)) y REJECT
   (DIFFERENT / (DIFFERENT + positivos)), con intervalo de Wilson al 95 %, en total y por cola de origen;
3. la banda final del build por fuente (``band_source``: reglas, juez, scorer), con la precisión de
   ``SCORER_ACCEPT`` / ``SCORER_REJECT``;
4. el scorer (``p_same``) solo, con sus bandas ``psb-v1``, y su AUC;
5. estimación poblacional con las colas que son muestras de probabilidad (``random`` y ``gray``);
6. ejemplos: todos los errores de ACCEPT y REJECT con títulos y señales, y los positivos que quedaron GRAY.

UNSURE nunca cuenta como acierto ni como error (se muestra aparte).
"""

from __future__ import annotations

import argparse
import os
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from saturation_engine.console import utf8_stdio  # noqa: E402

utf8_stdio()
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from django.conf import settings  # noqa: E402

from saturation_engine.services import label_calibration as lcal  # noqa: E402
from saturation_engine.services.clustering_v2 import bands as bd  # noqa: E402
from saturation_engine.services.clustering_v2.config import BANDS_V1, SCORER_V1  # noqa: E402

ACCEPT_RULES = ["TITLE_EXACT", "PHASH", "VISUAL_HIGH", "VISUAL_TITLE", "VISUAL_JACCARD", "TEXT_ONLY"]
REJECT_RULES = ["PRICE_GAP", "LOW_SIGNAL", "NO_VISUAL_LOW_TITLE"]
GRAY_REASONS = ["GRAY_VISUAL", "GRAY_NO_VISUAL"]
ORIGINS = ["pair_decisions:winner_neighbor", "clusters_v2:intra", "candidate_pairs:gray", "candidate_pairs:random"]
OUT: list[str] = []


def w(line: str = "") -> None:
    OUT.append(line)


def lines(ls: list[str]) -> None:
    OUT.extend(ls)
    OUT.append("")


def q(sql: str, params=None):
    from django.db import connection

    with connection.cursor() as cur:
        cur.execute(sql, params or [])
        return cur.fetchall()


def label_counts(g: pd.DataFrame) -> list[int]:
    return [int((g["label"] == lab).sum()) for lab in lcal.LABEL_ORDER]


def rule_rows(df: pd.DataFrame, reason_col: str, reasons: list[str], kind: str, pop: dict | None = None) -> list[list]:
    rows = []
    for r in reasons:
        g = df[df[reason_col] == r]
        if not len(g) and not (pop and pop.get(r)):
            continue
        s, v, d, u = label_counts(g)
        if kind == "ACCEPT":
            ok, bad = s + v, d
            metric = lcal.fmt_prop(ok, ok + bad)
        elif kind == "REJECT":
            ok, bad = d, s + v
            metric = lcal.fmt_prop(ok, ok + bad)
        else:
            ok, bad = s + v, d
            metric = lcal.fmt_prop(ok, ok + bad, ci=False) + " positivos"
        row = [f"`{r}`", len(g), s, v, d, u, metric]
        if pop is not None:
            row.append(pop.get(r, 0))
        rows.append(row)
    return rows


def example_rows(g: pd.DataFrame, pcol: str) -> list[list]:
    rows = []
    for _, r in g.iterrows():
        rows.append([
            f"{r.pid_a}-{r.pid_b}", r.label, r.origin.split(":")[-1],
            f"{(r.title_a or '')[:42]} ‖ {(r.title_b or '')[:42]}",
            f"`{r.title_core_a}`" + ("" if r.title_core_a == r.title_core_b else f" ‖ `{r.title_core_b}`"),
            r.visual_cos, r.title_cos_minilm, r.title_cos_bge, r.token_jaccard,
            None if pd.isna(r.phash_min_hamming) else int(r.phash_min_hamming), r.price_ratio, r[pcol],
            f"{r.supplier_a}/{r.supplier_b}",
            (str(r.notes or "")[:90]),
        ])
    return rows


EX_HEADER = ["par", "etiqueta", "cola", "títulos A ‖ B", "title_core", "visual_cos", "title_cos_minilm",
             "title_cos_bge", "jaccard", "pHash", "price_ratio", "p_same", "proveedores", "razón del anotador"]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--build", default="cv2.3", help="build de pair_decisions (default cv2.3)")
    ap.add_argument("--scorer", default=SCORER_V1["model_version"], help="pair_scores.model_version (default ps1)")
    ap.add_argument("--accept", type=float, default=SCORER_V1["accept"])
    ap.add_argument("--reject", type=float, default=SCORER_V1["reject"])
    ap.add_argument("--batches-dir", default=str(ROOT / "docs" / "evidencia" / "etiquetas-claude" / "batches"))
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    pcol = f"p_{args.scorer}"
    df = lcal.load_full_frame(args.build, [args.scorer], batches_dir=Path(args.batches_dir))
    if not len(df):
        print("sin etiquetas CLAUDE: nada que medir")
        return 0
    band0, reason0 = lcal.rule_bands(df, BANDS_V1)
    df["rule_band"], df["rule_reason"] = band0, reason0
    has_dec = df["d_band"].notna()
    mism = int(((df["rule_band"] != df["d_band_initial"]) & has_dec).sum())

    db = settings.DATABASES["default"]["NAME"]
    w("# Precisión por regla de las bandas frente a las etiquetas CLAUDE")
    w()
    w(f"- Generado: {datetime.now():%Y-%m-%d %H:%M} · BD `{db}` · build `{args.build}` · scorer `{args.scorer}` "
      f"(ACCEPT p ≥ {args.accept}, REJECT p < {args.reject})")
    w(f"- Comando: `py scripts/label_rule_precision_report.py --build {args.build} --scorer {args.scorer}"
      + (f" --out {Path(args.out).as_posix()}" if args.out else "") + "`")
    w(f"- Etiquetas CLAUDE: {len(df)} pares ({', '.join(f'{k} {v}' for k, v in df['batch'].value_counts().sort_index().items())}); "
      f"en `candidate_pairs`: {int(df['in_candidates'].sum())}; con decisión en `{args.build}`: {int(has_dec.sum())}; "
      f"con `p_same` de `{args.scorer}`: {int(df[pcol].notna().sum())}.")
    w(f"- Regla recalculada con `BANDS_V1` sobre las señales de `candidate_pairs` (`label_calibration.rule_bands`); "
      f"diferencias con `band_initial` guardado: **{mism}**.")
    w("- Precisión de ACCEPT = (SAME + VARIANT) / (SAME + VARIANT + DIFFERENT); de REJECT = DIFFERENT / "
      "(DIFFERENT + SAME + VARIANT). Entre corchetes, Wilson 95 %. UNSURE fuera de las dos.")
    w("- Sesgo de colas: `winner_neighbor` e `intra` buscan pares difíciles alrededor de los candidatos a ganador; "
      "`gray` es una muestra (orden md5) de los pares con visual en [0.80, 0.95); `random`, de todos los pares "
      "candidatos entre proveedores. Solo las dos últimas estiman tasas (§5).")
    w()

    # population counts of each initial reason in the build (cross-supplier)
    pop = {}
    if has_dec.any():
        pop_rows = q("""SELECT CASE WHEN band_source IS NULL OR band_source IN ('RULES') THEN reason ELSE NULL END,
                               count(*) FROM pair_decisions WHERE build_version = %s AND NOT same_supplier GROUP BY 1""",
                     [args.build])
        pop = {r: n for r, n in pop_rows if r}
        pop_init = dict(q("""SELECT band_initial, count(*) FROM pair_decisions WHERE build_version = %s
                             AND NOT same_supplier GROUP BY 1""", [args.build]))
    else:
        pop_init = {}

    # 1) per rule, all queues -------------------------------------------------------------------
    w("## 1. Precisión por regla (motivo de las señales, todas las colas)")
    w()
    w(f"Última columna: pares entre proveedores del build `{args.build}` cuya banda final quedó con ese motivo "
      "(decididos por las reglas; los que después decidió el scorer cuentan en §3).")
    w()
    hdr = ["regla", "pares", "SAME", "VARIANT", "DIFFERENT", "UNSURE", "precisión", f"pares en {args.build}"]
    w("**ACCEPT**")
    w()
    lines(lcal.md_table(hdr, rule_rows(df, "rule_reason", ACCEPT_RULES, "ACCEPT", pop)))
    w("**REJECT**")
    w()
    lines(lcal.md_table(hdr, rule_rows(df, "rule_reason", REJECT_RULES, "REJECT", pop)))
    w("**GRAY** (de las señales; en el build los decide después el scorer o el juez)")
    w()
    lines(lcal.md_table(["motivo", "pares", "SAME", "VARIANT", "DIFFERENT", "UNSURE", "positivos"],
                        rule_rows(df, "rule_reason", GRAY_REASONS, "GRAY")))
    acc = df[df["rule_band"] == bd.ACCEPT]
    s, v, d, u = label_counts(acc)
    w(f"Todas las reglas de ACCEPT juntas: {lcal.fmt_prop(s + v, s + v + d)} (UNSURE {u}); falsos ACCEPT: **{d}**. "
      f"Positivos (SAME/VARIANT) que las señales dejan GRAY: **{int(((df['rule_band'] == bd.GRAY) & (df['y'] == 1)).sum())}**"
      f" de {int((df['y'] == 1).sum())}.")
    w()

    # 2) per origin -------------------------------------------------------------------------------
    w("## 2. Por cola de origen")
    w()
    for origin in ORIGINS + sorted(set(df["origin"]) - set(ORIGINS)):
        g = df[df["origin"] == origin]
        if not len(g):
            continue
        w(f"### `{origin}` ({len(g)} pares: {' / '.join(f'{lab} {n}' for lab, n in zip(lcal.LABEL_ORDER, label_counts(g)))})")
        w()
        rows = (rule_rows(g, "rule_reason", ACCEPT_RULES, "ACCEPT") + rule_rows(g, "rule_reason", REJECT_RULES, "REJECT")
                + rule_rows(g, "rule_reason", GRAY_REASONS, "GRAY"))
        lines(lcal.md_table(["regla", "pares", "SAME", "VARIANT", "DIFFERENT", "UNSURE", "precisión"], rows))

    # 3) final band by source ------------------------------------------------------------------------
    w(f"## 3. Banda final de `{args.build}` por fuente (`band_source`) y motivo")
    w()
    if has_dec.any():
        g = df[has_dec].copy()
        g["src"] = g["d_band_source"].fillna("GRAY (sin decidir)")
        rows = []
        for (src, band, reason), gg in g.groupby(["src", "d_band", "d_reason"]):
            s, v, d, u = label_counts(gg)
            if band == bd.ACCEPT:
                m = lcal.fmt_prop(s + v, s + v + d)
            elif band == bd.REJECT:
                m = lcal.fmt_prop(d, s + v + d)
            else:
                m = lcal.fmt_prop(s + v, s + v + d, ci=False) + " positivos"
            rows.append([src, band, f"`{reason}`", len(gg), s, v, d, u, m])
        lines(lcal.md_table(["fuente", "banda", "motivo", "pares", "SAME", "VARIANT", "DIFFERENT", "UNSURE",
                             "precisión"], rows))
        fb = lcal.outcome_row(g["label"], g["d_band"])
        w(f"Banda final decidida: ACCEPT {fb['accept']} (falsos {fb['accept_neg']}, precisión "
          f"{lcal.fmt_prop(fb['accept_pos'], fb['accept_pos'] + fb['accept_neg'])}); REJECT {fb['reject']} "
          f"(positivos rechazados {fb['reject_pos']}); GRAY {fb['gray']} (positivos {fb['gray_pos']}, DIFFERENT "
          f"{fb['gray_neg']}, UNSURE {fb['gray_uns']}).")
        w()
        sc = g[g["d_band_source"] == bd.SRC_SCORER]
        if len(sc):
            for band, name in ((bd.ACCEPT, "SCORER_ACCEPT"), (bd.REJECT, "SCORER_REJECT")):
                gg = sc[sc["d_band"] == band]
                s, v, d, u = label_counts(gg)
                ok, n = (s + v, s + v + d) if band == bd.ACCEPT else (d, s + v + d)
                w(f"- `{name}` ({args.scorer}): {len(gg)} pares; precisión {lcal.fmt_prop(ok, n)}; UNSURE {u}.")
            w()
    else:
        w(f"Sin filas de `pair_decisions` para `{args.build}`.")
        w()

    # 4) scorer alone -------------------------------------------------------------------------------
    w(f"## 4. El scorer `{args.scorer}` solo (bandas `psb-v1` sobre `p_same`, sin reglas)")
    w()
    p = df[pcol].to_numpy(dtype=np.float64)
    df["scorer_band"] = bd.scorer_band(p, args.accept, args.reject)
    rows = []
    for origin in ["(todas)"] + ORIGINS:
        g = df if origin == "(todas)" else df[df["origin"] == origin]
        if not len(g):
            continue
        o = lcal.outcome_row(g["label"], g["scorer_band"])
        rows.append([origin, o["n"], o["accept"], lcal.fmt_prop(o["accept_pos"], o["accept_pos"] + o["accept_neg"]),
                     o["reject"], lcal.fmt_prop(o["reject_pos"], o["pos"], ci=False), o["gray"],
                     lcal.fmt_prop(o["gray"], o["n"], ci=False),
                     lcal.auc(g["y"], g[pcol]),
                     float(np.nanmean(g.loc[g["y"] == 1, pcol])) if (g["y"] == 1).any() else float("nan"),
                     float(np.nanmean(g.loc[g["y"] == 0, pcol])) if (g["y"] == 0).any() else float("nan")])
    lines(lcal.md_table(["cola", "pares", "ACCEPT", "precisión ACCEPT", "REJECT", "FNR (positivos en REJECT)",
                         "GRAY", "fracción GRAY", "AUC", "p medio positivos", "p medio DIFFERENT"], rows))

    # 5) population estimate ------------------------------------------------------------------------
    w("## 5. Estimación poblacional (colas `random` y `gray`)")
    w()
    n_g = q("""SELECT count(*) FROM candidate_pairs cp JOIN products pa ON pa.product_id = cp.pid_a
               JOIN products pb ON pb.product_id = cp.pid_b
               WHERE cp.visual_cos >= %s AND cp.visual_cos < %s AND pa.supplier_id IS DISTINCT FROM pb.supplier_id
                 AND pa.listing_kind = 'PRODUCT' AND pa.is_active AND pb.listing_kind = 'PRODUCT' AND pb.is_active""",
            list(lcal.GRAY_BAND))[0][0]
    n_all = q("""SELECT count(*) FROM candidate_pairs cp JOIN products pa ON pa.product_id = cp.pid_a
                 JOIN products pb ON pb.product_id = cp.pid_b
                 WHERE pa.supplier_id IS DISTINCT FROM pb.supplier_id
                   AND pa.listing_kind = 'PRODUCT' AND pa.is_active AND pb.listing_kind = 'PRODUCT' AND pb.is_active""")[0][0]
    g_mask = lcal.in_gray_frame(df["visual_cos"])
    samp_g = ((df["origin"] == lcal.ORIGIN_GRAY) | (df["origin"] == lcal.ORIGIN_RANDOM)).to_numpy() & g_mask
    samp_r = (df["origin"] == lcal.ORIGIN_RANDOM).to_numpy() & ~g_mask
    w(f"Marco (hoy): {n_all:,} pares candidatos entre proveedores vendibles. Estrato **G** = visual en [0.80, 0.95) "
      f"({n_g:,} pares), muestreado por la cola `gray` (orden md5) y los pares `random` que caen en G "
      f"({int(samp_g.sum())} pares etiquetados); estrato **R** = el resto ({n_all - n_g:,}), solo con los pares "
      f"`random` fuera de G ({int(samp_r.sum())}). Intervalos: Wilson 95 % de la proporción de la muestra, "
      "multiplicada por el tamaño del estrato. Con tan pocos positivos en R, esas cifras son órdenes de magnitud.")
    w()
    rows = []
    for name, m, n_pop in (("G", samp_g, n_g), ("R", samp_r, n_all - n_g)):
        g = df[m]
        dec = g[g["y"] >= 0]
        k, n = int((dec["y"] == 1).sum()), len(dec)
        lo, hi = lcal.wilson(k, n)
        rate = k / n if n else float("nan")
        fin = dec[dec["d_band"] == bd.ACCEPT] if has_dec.any() else dec.iloc[0:0]
        kf = int((fin["y"] == 1).sum())
        rows.append([name, n_pop, n, k, lcal.fmt_prop(k, n), f"{rate * n_pop:,.0f} [{lo * n_pop:,.0f}–{hi * n_pop:,.0f}]",
                     lcal.fmt_prop(kf, k)])
    lines(lcal.md_table(["estrato", "pares en el universo", "muestra decisiva", "positivos", "tasa de positivos",
                         "positivos estimados [IC]", f"de esos, ACCEPT final en {args.build}"], rows))
    # ACCEPT rules inside G: build counts x precision in the G sample
    rule_g = dict(q("""SELECT d.reason, count(*) FROM pair_decisions d JOIN candidate_pairs c USING (pid_a, pid_b)
                       WHERE d.build_version = %s AND NOT d.same_supplier AND d.band_initial = 'ACCEPT'
                         AND c.visual_cos >= %s AND c.visual_cos < %s GROUP BY 1""",
                    [args.build, *lcal.GRAY_BAND])) if has_dec.any() else {}
    rows = []
    for r in ACCEPT_RULES:
        g = df[samp_g & (df["rule_reason"] == r).to_numpy()]
        dec = g[g["y"] >= 0]
        k, n = int((dec["y"] == 1).sum()), len(dec)
        npop = int(rule_g.get(r, 0))
        if not npop and not n:
            continue
        lo, hi = lcal.wilson(k, n)
        fp = f"{(1 - k / n) * npop:,.0f} [{(1 - hi) * npop:,.0f}–{(1 - lo) * npop:,.0f}]" if n else "—"
        rows.append([f"`{r}`", npop, n, lcal.fmt_prop(k, n), fp])
    w(f"Reglas de ACCEPT dentro de G (pares de `{args.build}` aceptados por esa regla con visual en [0.80, 0.95) × "
      "precisión en la muestra de G):")
    w()
    lines(lcal.md_table(["regla", f"pares en G ({args.build})", "muestra en G", "precisión en la muestra",
                         "falsos ACCEPT estimados [IC]"], rows))

    # 6) examples -----------------------------------------------------------------------------------
    w("## 6. Ejemplos")
    w()
    w("### 6.1 Falsos ACCEPT (DIFFERENT aceptado por una regla de las señales)")
    w()
    for r in ACCEPT_RULES:
        g = df[(df["rule_reason"] == r) & (df["label"] == "DIFFERENT")]
        if not len(g):
            continue
        w(f"**`{r}`** ({len(g)})")
        w()
        lines(lcal.md_table(EX_HEADER, example_rows(g, pcol)))
    w("### 6.2 Positivos rechazados (SAME/VARIANT en una regla de REJECT o en `SCORER_REJECT`)")
    w()
    g = df[((df["rule_band"] == bd.REJECT) | (df["d_band"] == bd.REJECT)) & (df["y"] == 1)].copy()
    if len(g):
        g["motivo"] = np.where(g["rule_band"] == bd.REJECT, g["rule_reason"], g["d_reason"])
        rows = [[f"`{m}`", *row] for m, row in zip(g["motivo"], example_rows(g, pcol))]
        lines(lcal.md_table(["motivo", *EX_HEADER], rows))
    else:
        w("Ninguno.")
        w()
    w(f"### 6.3 Positivos que `{args.build}` deja GRAY (sin fusionar)")
    w()
    g = df[(df["d_band"] == bd.GRAY) & (df["y"] == 1)]
    w(f"{len(g)} pares (motivo de las señales: "
      + ", ".join(f"`{k}` {v}" for k, v in g["rule_reason"].value_counts().items()) + f"). `p_same` de `{args.scorer}`: "
      f"mediana {np.nanmedian(g[pcol]):.3f}, ≥ 0.5 en {int((g[pcol] >= 0.5).sum())}, ≥ {args.accept} en "
      f"{int((g[pcol] >= args.accept).sum())}.")
    w()
    lines(lcal.md_table(EX_HEADER, example_rows(g.sort_values(pcol, ascending=False), pcol)))

    # 7) PHASH: template photos per supplier? ------------------------------------------------------
    w("## 7. `PHASH`: ¿fotos plantilla del proveedor?")
    w()
    g = df[df["rule_reason"] == "PHASH"]
    if len(g):
        from collections import defaultdict as _dd

        from saturation_engine.services import image_duplicates as idup

        hmax = int(BANDS_V1["phash_accept_max"])
        rows_h = [r for r in idup.load_hash_rows() if r.phash_int is not None]
        h = idup._as_uint64(r.phash_int for r in rows_h)
        ii, jj, _ = idup._candidate_image_pairs(h, hmax)
        fam = _dd(set)
        for a, b in zip(ii.tolist(), jj.tolist()):
            pa, pb = rows_h[a].product_id, rows_h[b].product_id
            if pa != pb:
                fam[pa].add(pb)
                fam[pb].add(pa)
        sup_of = {r.product_id: r.supplier_id for r in rows_h}
        rows = []
        for _, r in g.iterrows():
            cells = []
            for pid in (int(r.pid_a), int(r.pid_b)):
                others = fam.get(pid, set())
                same = sum(1 for o in others if sup_of.get(o) == sup_of.get(pid))
                cells.append(f"{len(others)} ({same} del mismo proveedor)")
            rows.append([f"{r.pid_a}-{r.pid_b}", r.label,
                         None if pd.isna(r.phash_min_hamming) else int(r.phash_min_hamming),
                         *cells, f"{(r.title_a or '')[:30]} ‖ {(r.title_b or '')[:30]}"])
        w(f"Para cada par etiquetado que aceptó `PHASH`: cuántos otros productos tienen una foto a Hamming ≤ {hmax} de "
          f"alguna foto de cada lado (`image_hashes`, {len(rows_h):,} fotos con pHash) y cuántos son del mismo "
          "proveedor. Una guarda «foto compartida por ≥ k productos del proveedor» no actuaría sobre estos pares.")
        w()
        lines(lcal.md_table(["par", "etiqueta", "pHash", "lado A: otros productos con la foto", "lado B", "títulos"],
                            rows))

    # 8) visual coverage ----------------------------------------------------------------------------
    w("## 8. Cobertura del visual (por qué hay tantos pares «sin visual»)")
    w()
    cov = q("""SELECT count(*), count(*) FILTER (WHERE COALESCE(p.url_image_s3, '') <> ''),
                      count(*) FILTER (WHERE e.embedding_visual IS NOT NULL),
                      count(*) FILTER (WHERE COALESCE(p.url_image_s3, '') <> '' AND e.embedding_visual IS NULL),
                      count(*) FILTER (WHERE COALESCE(p.url_image_s3, '') <> '' AND e.embedding_visual IS NULL
                                         AND p.created_at < CURRENT_DATE),
                      count(*) FILTER (WHERE COALESCE(p.url_image_s3, '') <> '' AND NOT EXISTS
                                         (SELECT 1 FROM product_images i WHERE i.product_id = p.product_id))
               FROM products p LEFT JOIN product_embeddings e ON e.product_id = p.product_id
               WHERE p.is_active AND p.listing_kind = 'PRODUCT'""")[0]
    nv = dict(q("""SELECT reason, count(*) FROM pair_decisions WHERE build_version = %s AND no_visual
                   AND reason IN ('TITLE_EXACT', 'TEXT_ONLY') GROUP BY 1""", [args.build])) if has_dec.any() else {}
    lines(lcal.md_table(["listados activos vendibles (hoy)", "con URL de foto", "con embedding visual",
                         "con foto y sin embedding", "… creados antes de hoy",
                         "con foto y sin filas en product_images"], [list(cov)]))
    w(f"En `{args.build}`, pares aceptados sin visual: `TITLE_EXACT` {nv.get('TITLE_EXACT', 0):,}, `TEXT_ONLY` "
      f"{nv.get('TEXT_ONLY', 0):,}.")
    w()

    text = "\n".join(OUT).rstrip() + "\n"
    if args.out:
        out = Path(args.out)
        if not out.is_absolute():
            out = ROOT / out
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
        print(f"informe -> {out} ({len(df)} pares; reglas recalculadas: {mism} diferencias)")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
