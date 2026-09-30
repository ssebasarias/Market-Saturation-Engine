"""Exporta un lote de pares de las colas de revisión para el anotador Claude (D-190…D-194).

    py scripts/export_review_pairs.py --batch-id b01 --queues winners,random,gray --per-queue 100
    py scripts/export_review_pairs.py --batch-id smoke --per-queue 3            # prueba rápida
    py scripts/export_review_pairs.py --batch-id b04 --queues verif --build cv2.5 --top 100   # cabeza (D-282)
    py scripts/export_review_pairs.py --batch-id b06 --build cv2.7 --per-queue 100 \
        --queues rule:PRICE_GAP,rule:VISUAL_TITLE,rule:LOW_SIGNAL --rule-visual-min 0.68 --rule-title-min 0.85

Colas ``rule:<MOTIVO>`` (``views/v2/rule_queue``, D-314): muestra aleatoria con semilla (``--seed``, defecto ``d314``)
de los pares que esa regla de bandas decidió en el build (``pair_decisions.reason``), un estrato por regla, con su
población en el manifiesto. ``LOW_SIGNAL`` admite ``--rule-visual-min`` y ``--rule-title-min`` (MiniLM);
``PRICE_GAP`` toma solo la misma foto (``--rule-price-gap-visual-min`` 0.93 o ``--rule-price-gap-phash-max`` 2,
D-283 / D-330). ``origin`` = ``rule:<motivo>`` en minúsculas.

Cola ``verif`` (``views/v2/verif_queue``): para los ``--top`` entregables por ``rank_v2``, sus pares pendientes con otra
identidad en cualquier banda (``verif:top``; los REJECT solo con visual o título ≥ ``--verif-strong-cos``) y hasta
``--verif-text-k`` vecinos de título sin par visual (``verif:text``); ``--verif-per-candidate`` (12) y ``--verif-total``
(1,600) son los topes (``--per-queue`` no se aplica a esta cola).

Cola ``verif`` más estrecha (H-412, H-475…H-479, D-455, propuesta; ver el docstring de ``verif_queue``): tres opciones
nuevas, **todas sin efecto por defecto** (mismo comportamiento que antes de D-455). Con las etiquetas de ``b05``+``b08``
(938 pares de la verificación de ``cv2.7``), los valores recomendados son ``--verif-max-per-identity 2``
``--verif-min-title 0.65`` ``--verif-min-visual 0.28``: quitan 118/897 DIFFERENT (13.2 %) sin perder ningún
SAME/VARIANT/UNSURE medido. Evidencia: ``docs/evidencia/2026-09-27-verif-queue-2.md``.
* ``--verif-max-per-identity`` (0 = sin tope) — tope de pares ``verif:top`` por (candidato, identidad rival).
* ``--verif-min-title`` / ``--verif-min-visual`` (0.0 = sin piso) — título (el mayor de MiniLM/bge, o el coseno del
  kNN en ``verif:text``) y visual mínimos para conservar un par; un visual desconocido siempre pasa.

Sub-cola ``verif:nbr`` (D-475, H-495…H-499, agente-verif-3; propuesta): para cada miembro vendible de los ``--top``
entregables, hasta ``--verif-nbr-visual``/``--verif-nbr-title`` (K, recomendado 3 cada uno) vecinos por **foto**
(SigLIP) y por **título bge** de otra identidad, del catálogo activo vendible con foto, **sin piso de coseno**
(D-455 no le aplica). Reproduce el hallazgo de la auditoría de recobrado (H-480: la copia de otro proveedor suele
ser uno de los 3 primeros vecinos del ganador). Desactivada por defecto (``0``, ``0`` = sin cambio de comportamiento);
se activa con ``--verif-nbr-visual``/``--verif-nbr-title`` > 0, o con el atajo ``--verif-nbr`` (ambos a 3):

    py scripts/export_review_pairs.py --batch-id b09 --queues verif --build cv2.8 --top 100 --verif-nbr
    py scripts/export_review_pairs.py --batch-id b09 --queues verif --build cv2.8 --top 100 \
        --verif-nbr-visual 3 --verif-nbr-title 3 --verif-per-candidate 18  # sube el tope: (c) reserva sus huecos

Evidencia: ``docs/evidencia/2026-09-28-verif-nbr.md``.

Cola ``dropi`` (``views/v2/csv_queue``, D-585, agente-cola-dropi; propuesta): los pares vienen de un CSV
``pid_a,pid_b,origin`` (``--pairs-csv``, obligatorio con esta cola) que se construye fuera, p. ej. con
``scripts/exp/dropi_probe_pairs.py`` a partir de las sondas del buscador de Dropi. Se respeta el orden del CSV y se
toman todas sus filas (``--per-queue`` no se aplica); fuera los pares con etiqueta, los de otros lotes, los que tienen
un lado ausente o no vendible y los de la misma cuenta, con sus conteos en el manifiesto:

    py scripts/export_review_pairs.py --batch-id b10 --queues dropi --build cv2.8 \
        --pairs-csv docs/evidencia/cola-dropi/pares-b10.csv \
        --cache-dir C:/Users/guerr/Documents/market-saturation-engine/raw_data/label_cache

Evidencia: ``docs/evidencia/2026-09-30-cola-dropi.md``.

Toma los pares con el mismo SQL que la UI (``views/v2/review.queue_pairs`` + ``enrich_pairs``), del build
publicado por defecto (``build_registry``) o de ``--build``. Por defecto **excluye** los pares que ya tienen
etiqueta HUMAN o CLAUDE (``--exclude-labeled``) y los pares de los otros lotes de ``--out-dir``
(``--no-skip-exported`` lo desactiva). Escribe:

* ``<out-dir>/<batch-id>/pairs.json`` — lista de pares (``pair_id``, ``origin``, ``queue``, ``pid_a``,
  ``pid_b``, ``a``/``b`` con título, precio, proveedor, categorías, descripción ≤ 400 caracteres,
  ``image_paths`` locales; ``signals`` y ``context``). Sin veredictos del juez ni ``p_same`` (D-193).
* ``<out-dir>/<batch-id>/manifest.md`` — conteos por cola y origen, imágenes fallidas.

Las fotos (principal + hasta 2 de galería) se bajan a ``--cache-dir/<pid>/main.jpg, g1.jpg, g2.jpg``
(por defecto ``raw_data/label_cache/``, fuera de git), reducidas a ``--image-max`` px, JPEG calidad 80,
con 3 reintentos, 20 s de timeout y ≤ 4 hilos; lo que ya existe no se vuelve a bajar. Solo lee la BD.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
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

from saturation_engine.services import claude_labels as cl  # noqa: E402
from saturation_engine.services import labels_common as lc  # noqa: E402
from saturation_engine.views.v2.common import OptionalTables, latest_build  # noqa: E402
from saturation_engine.views.v2 import csv_queue as cq  # noqa: E402
from saturation_engine.views.v2 import rule_queue as rq  # noqa: E402
from saturation_engine.views.v2.review import DEFAULT_BAND, STRATEGIES, enrich_pairs, queue_pairs  # noqa: E402
from saturation_engine.views.v2.verif_queue import TEXT_MODELS, VerifOptions  # noqa: E402

DEFAULT_OUT = ROOT / "docs" / "evidencia" / "etiquetas-claude" / "batches"
DEFAULT_CACHE = ROOT / "raw_data" / "label_cache"


def parse_args(argv=None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--build", help="build de clústeres (por defecto el publicado en build_registry)")
    ap.add_argument("--queues", default="winners,random,gray",
                    help="colas en orden: winners,random,gray,verif, rule:<MOTIVO> (p. ej. rule:VISUAL_HIGH) o "
                         "dropi (pares de --pairs-csv)")
    ap.add_argument("--pairs-csv", type=Path, default=None,
                    help="cola dropi: CSV con pid_a,pid_b[,origin]; se toman todas sus filas en su orden")
    ap.add_argument("--per-queue", type=int, default=50, help="pares por cola (defecto 50)")
    ap.add_argument("--out-dir", type=Path, default=DEFAULT_OUT, help=f"carpeta de lotes (defecto {DEFAULT_OUT})")
    ap.add_argument("--batch-id", required=True, help="nombre del lote: [A-Za-z0-9_.-]")
    ap.add_argument("--image-max", type=int, default=cl.IMAGE_MAX_SIDE, help="lado máximo de las fotos en px")
    ap.add_argument("--cache-dir", type=Path, default=DEFAULT_CACHE, help=f"caché de fotos (defecto {DEFAULT_CACHE})")
    ap.add_argument("--exclude-labeled", default=",".join(lc.TRUSTED_LABEL_SOURCES),
                    help="fuentes cuyas etiquetas sacan el par del lote (defecto HUMAN,CLAUDE; 'none' = ninguna)")
    ap.add_argument("--no-skip-exported", action="store_true", help="no excluir pares de otros lotes de --out-dir")
    ap.add_argument("--include-judged", action="store_true",
                    help="cola winners: incluir pares con veredicto del juez de confianza >= 0.8 (como la UI)")
    ap.add_argument("--vmin", type=float, default=DEFAULT_BAND[0], help="cola gray: visual_cos mínimo")
    ap.add_argument("--vmax", type=float, default=DEFAULT_BAND[1], help="cola gray: visual_cos máximo (excluido)")
    ap.add_argument("--seed", type=int, default=None,
                    help="semilla de las colas random y rule:* (repetible con los mismos datos; rule: defecto d314)")
    ap.add_argument("--rule-visual-min", type=float, default=None, help="rule:LOW_SIGNAL: visual_cos mínimo")
    ap.add_argument("--rule-title-min", type=float, default=None, help="rule:LOW_SIGNAL: title_cos_minilm mínimo")
    ap.add_argument("--rule-price-gap-visual-min", type=float, default=rq.RuleOptions.price_gap_visual_min,
                    help="rule:PRICE_GAP: misma foto si visual_cos ≥ esto (defecto 0.93) ...")
    ap.add_argument("--rule-price-gap-phash-max", type=int, default=rq.RuleOptions.price_gap_phash_max,
                    help="... o si phash_min_hamming ≤ esto (defecto 2)")
    ap.add_argument("--threads", type=int, default=cl.MAX_THREADS, help="hilos de descarga (máximo 4)")
    ap.add_argument("--no-images", action="store_true", help="no descargar fotos (image_paths vacío)")
    d = VerifOptions()
    ap.add_argument("--top", type=int, default=d.top, help=f"cola verif: entregables de la cabeza (defecto {d.top})")
    ap.add_argument("--verif-per-candidate", type=int, default=d.per_candidate,
                    help=f"cola verif: pares por candidato (defecto {d.per_candidate})")
    ap.add_argument("--verif-total", type=int, default=d.total, help=f"cola verif: pares en total (defecto {d.total})")
    ap.add_argument("--verif-text-k", type=int, default=d.text_k,
                    help=f"cola verif: vecinos de texto por candidato (defecto {d.text_k}; 0 = sin kNN)")
    ap.add_argument("--verif-text-min", type=float, default=d.text_min,
                    help=f"cola verif: coseno mínimo de título del kNN (defecto {d.text_min})")
    ap.add_argument("--verif-text-model", choices=sorted(TEXT_MODELS), default=d.text_model,
                    help=f"cola verif: embedding de título del kNN (defecto {d.text_model})")
    ap.add_argument("--verif-strong-cos", type=float, default=d.strong_cos,
                    help=f"cola verif: umbral de visual/título de los REJECT y del «par visual» (defecto {d.strong_cos})")
    ap.add_argument("--verif-identity", default=d.identity,
                    help="cola verif: identidad de proveedor (build = la que contó el build; auto, none o una versión)")
    ap.add_argument("--verif-max-per-identity", type=int, default=d.max_per_identity,
                    help="cola verif: tope de pares verif:top por (candidato, identidad rival); 0 = sin tope "
                         f"(defecto {d.max_per_identity}; recomendado 2, D-455)")
    ap.add_argument("--verif-min-title", type=float, default=d.min_title,
                    help="cola verif: piso de título (máx. MiniLM/bge en verif:top, coseno del kNN en verif:text); "
                         f"0.0 = sin piso (defecto {d.min_title}; recomendado 0.65, D-455)")
    ap.add_argument("--verif-min-visual", type=float, default=d.min_visual,
                    help="cola verif: piso de visual_cos (solo si se conoce); 0.0 = sin piso "
                         f"(defecto {d.min_visual}; recomendado 0.28, D-455)")
    ap.add_argument("--verif-nbr-visual", type=int, default=None,
                    help="cola verif: activa la sub-cola verif:nbr, K vecinos por foto de otra identidad, sin piso "
                         f"de coseno (defecto {d.nbr_visual} = desactivado; recomendado 3, D-475)")
    ap.add_argument("--verif-nbr-title", type=int, default=None,
                    help="cola verif: activa verif:nbr, K vecinos por título bge de otra identidad, sin piso "
                         f"(defecto {d.nbr_title} = desactivado; recomendado 3, D-475)")
    ap.add_argument("--verif-nbr", type=int, nargs="?", const=3, default=None,
                    help="cola verif: atajo que activa --verif-nbr-visual y --verif-nbr-title al mismo K (sin "
                         "valor = 3, D-475); una de las dos opciones de arriba, si se pasa, tiene prioridad")
    args = ap.parse_args(argv)
    if not args.batch_id or any(c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_.-"
                                for c in args.batch_id):
        ap.error("--batch-id solo admite letras, dígitos, '_', '.' y '-'")
    args.queue_list = []
    for q in (q.strip() for q in args.queues.split(",") if q.strip()):
        try:
            args.queue_list.append(rq.normalize(q) if rq.is_rule_queue(q) else q.lower())
        except ValueError as exc:
            ap.error(str(exc))
    bad = [q for q in args.queue_list if q not in STRATEGIES and not rq.is_rule_queue(q) and not cq.is_csv_queue(q)]
    if bad or not args.queue_list:
        ap.error(f"colas desconocidas {bad}; use {list(STRATEGIES)}, rule:<MOTIVO> o {list(cq.CSV_QUEUES)}")
    csv_queues = [q for q in args.queue_list if cq.is_csv_queue(q)]
    if csv_queues and args.pairs_csv is None:
        ap.error(f"la cola {csv_queues[0]} necesita --pairs-csv")
    if args.pairs_csv is not None and not csv_queues:
        ap.error(f"--pairs-csv solo sirve con una cola {list(cq.CSV_QUEUES)}")
    if len(csv_queues) > 1:
        ap.error("una sola cola de CSV por lote")
    if args.pairs_csv is not None and not args.pairs_csv.is_file():
        ap.error(f"no existe el CSV {args.pairs_csv}")
    args.rule = rq.RuleOptions(seed=str(args.seed) if args.seed is not None else rq.RuleOptions.seed,
                               low_signal_visual_min=args.rule_visual_min, low_signal_title_min=args.rule_title_min,
                               price_gap_visual_min=args.rule_price_gap_visual_min,
                               price_gap_phash_max=args.rule_price_gap_phash_max)
    try:
        args.rule.validate()
    except ValueError as exc:
        ap.error(f"colas rule: {exc}")
    if not 1 <= args.per_queue <= 2000:
        ap.error("--per-queue debe estar entre 1 y 2000")
    if not 64 <= args.image_max <= 2048:
        ap.error("--image-max debe estar entre 64 y 2048")
    if not 0.0 <= args.vmin < args.vmax <= 1.0:
        ap.error("se requiere 0 <= vmin < vmax <= 1")
    nbr_visual = args.verif_nbr_visual if args.verif_nbr_visual is not None else (
        args.verif_nbr if args.verif_nbr is not None else d.nbr_visual)
    nbr_title = args.verif_nbr_title if args.verif_nbr_title is not None else (
        args.verif_nbr if args.verif_nbr is not None else d.nbr_title)
    args.verif = VerifOptions(top=args.top, per_candidate=args.verif_per_candidate, total=args.verif_total,
                              text_k=args.verif_text_k, text_min=args.verif_text_min,
                              strong_cos=args.verif_strong_cos, text_model=args.verif_text_model,
                              identity=args.verif_identity, chunk=max(1, args.top),
                              max_per_identity=args.verif_max_per_identity, min_title=args.verif_min_title,
                              min_visual=args.verif_min_visual, nbr_visual=nbr_visual, nbr_title=nbr_title)
    try:
        args.verif.validate()
    except ValueError as exc:
        ap.error(f"cola verif: {exc}")
    raw = args.exclude_labeled.strip()
    args.excluded = () if raw.lower() in ("", "none", "ninguna") else tuple(
        s.strip().upper() for s in raw.split(",") if s.strip())
    try:
        lc.check_sources(args.excluded)
    except ValueError as exc:
        ap.error(str(exc))
    return args


def main(argv=None) -> int:
    args = parse_args(argv)
    t0 = time.perf_counter()

    def say(msg: str) -> None:
        print(f"[{time.perf_counter() - t0:6.1f}s] {msg}", flush=True)

    build = args.build or latest_build()
    if not build:
        print("No hay ningún build de clústeres: nada que exportar.", file=sys.stderr)
        return 2
    out_dir = args.out_dir if args.out_dir.is_absolute() else (Path.cwd() / args.out_dir)
    batch_dir = out_dir / args.batch_id
    cache_dir = (args.cache_dir if args.cache_dir.is_absolute() else Path.cwd() / args.cache_dir).resolve()
    skip_exported = set() if args.no_skip_exported else cl.exported_pair_keys(out_dir, exclude_batch=args.batch_id)
    nbr_note = (f", nbr foto {args.verif.nbr_visual} + título {args.verif.nbr_title}"
               if (args.verif.nbr_visual or args.verif.nbr_title) else "")
    verif_note = (f" (verif: top {args.verif.top}, ≤ {args.verif.per_candidate} por candidato, "
                  f"≤ {args.verif.total}{nbr_note})" if "verif" in args.queue_list else "")
    say(f"build {build}; colas {args.queue_list} × {args.per_queue}{verif_note}; excluye etiquetas "
        f"{list(args.excluded)}; pares de otros lotes excluidos: {len(skip_exported)}")

    ot = OptionalTables()
    skip = sorted(skip_exported)
    enriched: list[tuple[str, dict]] = []
    queue_info: dict[str, dict] = {}
    for q in args.queue_list:
        if cq.is_csv_queue(q):
            raw, source, csv_info = cq.csv_pairs(args.pairs_csv, q, 0, skip, label_sources=args.excluded)
            res = {"raw": raw, "source": source, "fallback": False, "note": None, "winners": None, "csv": csv_info}
            n_want = len(raw)
        else:
            n_want = args.verif.total if q == "verif" else args.per_queue
            res = queue_pairs(ot, q, build, n_want, skip, band=(args.vmin, args.vmax),
                              include_judged=args.include_judged, label_sources=args.excluded, seed=args.seed,
                              verif=args.verif, progress=say, rule=args.rule)
        pairs = enrich_pairs(ot, res["raw"], build)[:n_want]
        queue_info[q] = {"source": res["source"], "fallback": res["fallback"], "note": res["note"],
                         "winners": res["winners"], "n": len(pairs), "requested": n_want}
        if res.get("csv") is not None:
            queue_info[q]["csv"] = {**res["csv"], "dropped_without_brief": len(res["raw"]) - len(pairs)}
        if res.get("rule") is not None:
            queue_info[q]["rule"] = res["rule"]
        if res.get("verif") is not None:
            queue_info[q]["verif"] = res["verif"]
            if len(pairs) < len(res["raw"]):
                queue_info[q]["verif"]["dropped_without_brief"] = len(res["raw"]) - len(pairs)
        say(f"cola {q}: {len(pairs)} pares (fuente {res['source']}{', respaldo' if res['fallback'] else ''})")
        for p in pairs:
            enriched.append((q, p))
            skip.append((p["pid_a"], p["pid_b"]))  # una cola posterior no repite el par

    pids = {int(x) for _, p in enriched for x in (p["pid_a"], p["pid_b"])}
    extras = cl.load_product_extras(pids)
    briefs = {int(p[s]["id"]): p[s] for _, p in enriched for s in ("a", "b")}  # imagen + galería ≤ 3
    images: list[cl.ImageResult] = []
    if not args.no_images:
        jobs = cl.image_jobs(briefs)
        say(f"fotos: {len(jobs)} para {len(briefs)} productos → {cache_dir}")
        images = cl.download_images(jobs, cache_dir, threads=args.threads, max_side=args.image_max,
                                    quality=cl.JPEG_QUALITY, progress=say)
    paths: dict[int, list[str]] = {}
    for im in images:
        if im.ok:
            paths.setdefault(im.pid, []).append(str(im.path.resolve()))
    for pid in paths:  # main, g1, g2
        paths[pid].sort(key=lambda s: (not s.endswith("main.jpg"), s))

    records = [cl.pair_record(p, q, extras, paths) for q, p in enriched]
    batch_dir.mkdir(parents=True, exist_ok=True)
    (batch_dir / "pairs.json").write_text(json.dumps(records, ensure_ascii=False, indent=1, default=str),
                                          encoding="utf-8")
    meta = {
        "batch_id": args.batch_id,
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "database": settings.DATABASES["default"]["NAME"],
        "build": build,
        "command": "py scripts/export_review_pairs.py " + " ".join(sys.argv[1:] if argv is None else argv),
        "excluded_sources": list(args.excluded),
        "skip_exported": not args.no_skip_exported,
        "n_skipped_exported": len(skip_exported),
        "queues": args.queue_list,
        "per_queue": args.per_queue,
        "queue_info": queue_info,
    }
    (batch_dir / "manifest.md").write_text(cl.manifest_markdown(meta, records, images), encoding="utf-8")
    failed = sum(1 for i in images if not i.ok)
    say(f"lote {args.batch_id}: {len(records)} pares; fotos ok {len(images) - failed}, fallidas {failed} "
        f"→ {batch_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
