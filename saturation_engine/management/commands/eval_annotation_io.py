"""
eval_annotation_io.py — Management command para exportar/importar anotaciones del eval set.

Dos modos mutuamente excluyentes:

  EXPORT:
    python manage.py eval_annotation_io --export --out /tmp/eval.jsonl
    python manage.py eval_annotation_io --export --out /tmp/eval.jsonl --status pending --limit 500 --offset 0

  APPLY:
    python manage.py eval_annotation_io --apply --in /tmp/labels.jsonl --annotator vision-agent-v1
    python manage.py eval_annotation_io --apply --in /tmp/labels.jsonl --annotator vision-agent-v1 --dry-run

Formato de cada línea exportada:
  {
    "pair_id": <id>,
    "difficulty_tier": "...",
    "candidate_source": "...",
    "a": {"pid": <pid_a>, "title": "...", "weight": <float|null>, "sale_price": <float|null>,
          "suggested_price": <float|null>, "supplier_id": <int|null>,
          "main_image": "<url>", "gallery": ["<url1>", ...]},
    "b": { idem pid_b }
  }

Formato de cada línea de entrada para apply:
  {"pair_id": <id>, "label": "MATCH|NO_MATCH|AMBIGUOUS", "notes": "...", "confidence": <float>}
  (notes y confidence son opcionales)
"""
from __future__ import annotations

import json
import logging
from collections import defaultdict
from typing import Any, Dict, List, Optional, Tuple

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from saturation_engine.services.image_urls import resolve_image_url

logger = logging.getLogger(__name__)

VALID_LABELS = {"MATCH", "NO_MATCH", "AMBIGUOUS"}


# ---------------------------------------------------------------------------
# Funciones puras — testeables sin BD
# ---------------------------------------------------------------------------


def _float_or_none(value) -> Optional[float]:
    """Convierte Decimal/float/None a float Python o None."""
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _int_or_none(value) -> Optional[int]:
    """Convierte a int o None."""
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _build_product_dict(
    product,
    gallery_urls: List[str],
) -> Dict[str, Any]:
    """
    Serializa un Product a dict para el JSONL de export.

    product: instancia de Product (o cualquier objeto con los campos relevantes).
    gallery_urls: lista de URLs del gallery EXCLUYENDO main_image, ya ordenadas,
                  max 2 elementos.
    """
    main_image = resolve_image_url(product.url_image_s3)  # H-216: base del CDN correcta
    return {
        "pid": product.product_id,
        "title": product.title or "",
        "weight": _float_or_none(product.weight),
        "sale_price": _float_or_none(product.sale_price),
        "suggested_price": _float_or_none(product.suggested_price),
        "supplier_id": _int_or_none(product.supplier_id),
        "main_image": main_image,
        "gallery": gallery_urls,
    }


def _serialize_pair(
    pair,
    prod_a,
    prod_b,
    gallery_a: List[str],
    gallery_b: List[str],
) -> Dict[str, Any]:
    """
    Serializa un WinnerProductsEvalPair a dict JSONL.

    Puro: no accede a BD, no tiene efectos colaterales.
    pair: objeto con campos id, difficulty_tier, candidate_source.
    prod_a, prod_b: instancias de Product.
    gallery_a, gallery_b: listas de hasta 2 URLs de galería (ya sin main_image).
    """
    return {
        "pair_id": pair.id,
        "difficulty_tier": pair.difficulty_tier,
        "candidate_source": pair.candidate_source,
        "a": _build_product_dict(prod_a, gallery_a),
        "b": _build_product_dict(prod_b, gallery_b),
    }


def _parse_apply_line(line: str) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """
    Parsea y valida una línea JSONL de entrada para el modo apply.

    Retorna (payload_dict, None) si la línea es válida.
    Retorna (None, error_message) si la línea es inválida.

    payload_dict contiene: pair_id (int), label (str), notes (str|None),
    confidence (float|None).
    """
    line = line.strip()
    if not line:
        return None, "línea vacía"

    try:
        data = json.loads(line)
    except json.JSONDecodeError as exc:
        return None, f"JSON inválido: {exc}"

    if "pair_id" not in data:
        return None, "falta pair_id"

    try:
        pair_id = int(data["pair_id"])
    except (TypeError, ValueError):
        return None, f"pair_id no es entero: {data.get('pair_id')!r}"

    if "label" not in data:
        return None, "falta label"

    label = str(data["label"]).strip().upper()
    if label not in VALID_LABELS:
        return None, f"label inválido: {data['label']!r} (válidos: {sorted(VALID_LABELS)})"

    notes = data.get("notes") or None
    if notes is not None:
        notes = str(notes).strip() or None

    confidence = None
    if "confidence" in data:
        try:
            confidence = float(data["confidence"])
        except (TypeError, ValueError):
            confidence = None

    return {
        "pair_id": pair_id,
        "label": label,
        "notes": notes,
        "confidence": confidence,
    }, None


def _merge_notes_with_confidence(notes: Optional[str], confidence: Optional[float]) -> Optional[str]:
    """
    Combina notes y confidence en un string final.

    Si confidence es None → retorna notes tal cual.
    Si confidence viene → anexa "conf=X.XX" al final de notes.
    """
    if confidence is None:
        return notes
    conf_str = f"conf={confidence:.2f}"
    if notes:
        return f"{notes} | {conf_str}"
    return conf_str


# ---------------------------------------------------------------------------
# Helpers de carga en bulk (acceden a BD)
# ---------------------------------------------------------------------------


def _load_pairs_for_export(status: str, limit: Optional[int], offset: int):
    """
    Carga pares de WinnerProductsEvalPair según filtros.
    Devuelve QuerySet ordenado por id ASC.
    """
    from saturation_engine.models.eval import WinnerProductsEvalPair

    qs = WinnerProductsEvalPair.objects.order_by("id")

    if status == "pending":
        qs = qs.filter(label__isnull=True)
    # status == "all" → sin filtro de label

    if offset:
        qs = qs[offset:]
    if limit is not None:
        qs = qs[:limit]

    return list(qs)


def _load_products_for_pids(pids):
    """
    Carga en un solo query todos los Products de la lista de pids.
    Devuelve dict {product_id: Product}.
    """
    from saturation_engine.models.product import Product

    qs = Product.objects.filter(product_id__in=pids).only(
        "product_id",
        "title",
        "weight",
        "sale_price",
        "suggested_price",
        "supplier_id",
        "url_image_s3",
    )
    return {p.product_id: p for p in qs}


def _load_gallery_for_pids(pids) -> Dict[int, List[str]]:
    """
    Carga ProductImage para los pids dados.

    Devuelve dict {product_id: [url, ...]} donde:
    - Ordenadas por (-is_main, position) en Python (evita complejidad de SQL).
    - Se incluyen hasta 2 URLs POR PRODUCTO, excluyendo la que sea igual a
      url_image_s3 del producto (la exclusión se hace en _build_gallery).
    """
    from saturation_engine.models.product import ProductImage

    rows = (
        ProductImage.objects
        .filter(product_id__in=pids)
        .only("product_id", "url", "position", "is_main")
        .order_by("-is_main", "position")
    )

    gallery: Dict[int, List[Tuple]] = defaultdict(list)
    for img in rows:
        gallery[img.product_id].append((img.is_main, img.position, img.url))

    # Ordena de mayor a menor is_main, luego position ASC (ya viene ordenado, pero aseguramos)
    result = {}
    for pid, imgs in gallery.items():
        sorted_imgs = sorted(imgs, key=lambda x: (not x[0], x[1]))
        # H-216: product_images.url puede traer el dominio de relleno → IMAGE_CDN_BASE
        result[pid] = [u for u in (resolve_image_url(url) for _is_main, _pos, url in sorted_imgs) if u]

    return result


def _build_gallery(all_urls: List[str], main_image: Optional[str], max_n: int = 2) -> List[str]:
    """
    Filtra la lista de URLs del gallery excluyendo main_image y retorna hasta max_n.

    Puro: no accede a BD.
    """
    result = []
    for url in all_urls:
        if main_image and url == main_image:
            continue
        result.append(url)
        if len(result) >= max_n:
            break
    return result


# ---------------------------------------------------------------------------
# Implementación del modo export
# ---------------------------------------------------------------------------


def _run_export(stdout, out_path: str, status: str, limit: Optional[int], offset: int):
    """Ejecuta el modo export completo."""
    stdout.write(f"[export] status={status} limit={limit} offset={offset} -> {out_path}")

    # 1. Cargar pares
    pairs = _load_pairs_for_export(status, limit, offset)
    stdout.write(f"[export] pares cargados: {len(pairs)}")
    if not pairs:
        stdout.write("[export] Nada que exportar.")
        return

    # 2. Recolectar todos los pids únicos
    all_pids = set()
    for pair in pairs:
        all_pids.add(pair.pid_a_id)
        all_pids.add(pair.pid_b_id)

    # 3. Cargar productos en un solo query
    products_map = _load_products_for_pids(all_pids)
    stdout.write(f"[export] productos cargados: {len(products_map)}")

    # 4. Cargar gallery en un solo query
    gallery_map = _load_gallery_for_pids(all_pids)
    stdout.write(f"[export] productos con galería: {len(gallery_map)}")

    # 5. Escribir JSONL
    written = 0
    skipped = 0

    with open(out_path, "w", encoding="utf-8") as fh:
        for pair in pairs:
            prod_a = products_map.get(pair.pid_a_id)
            prod_b = products_map.get(pair.pid_b_id)
            if prod_a is None or prod_b is None:
                skipped += 1
                logger.warning(
                    "Par %s: producto no encontrado (pid_a=%s, pid_b=%s) — saltado",
                    pair.id, pair.pid_a_id, pair.pid_b_id,
                )
                continue

            raw_gallery_a = gallery_map.get(pair.pid_a_id, [])
            raw_gallery_b = gallery_map.get(pair.pid_b_id, [])

            gallery_a = _build_gallery(raw_gallery_a, resolve_image_url(prod_a.url_image_s3))
            gallery_b = _build_gallery(raw_gallery_b, resolve_image_url(prod_b.url_image_s3))

            row = _serialize_pair(pair, prod_a, prod_b, gallery_a, gallery_b)
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
            written += 1

    stdout.write(
        f"[export] DONE — escritas={written} saltadas={skipped} -> {out_path}"
    )


# ---------------------------------------------------------------------------
# Implementación del modo apply
# ---------------------------------------------------------------------------


def _run_apply(stdout, in_path: str, annotator: str, dry_run: bool):
    """Ejecuta el modo apply completo."""
    stdout.write(f"[apply] in={in_path} annotator={annotator!r} dry_run={dry_run}")

    from saturation_engine.models.eval import WinnerProductsEvalPair

    # 1. Parsear el JSONL de entrada
    valid_rows: List[Dict] = []
    errors: List[str] = []

    with open(in_path, "r", encoding="utf-8") as fh:
        for line_no, line in enumerate(fh, start=1):
            payload, err = _parse_apply_line(line)
            if err:
                errors.append(f"línea {line_no}: {err}")
            else:
                valid_rows.append(payload)

    stdout.write(f"[apply] líneas válidas={len(valid_rows)} errores_parseo={len(errors)}")
    for err_msg in errors:
        stdout.write(f"  PARSE_ERROR: {err_msg}")

    if not valid_rows:
        stdout.write("[apply] Nada que aplicar.")
        return

    # 2. Verificar qué pair_ids existen en BD
    pair_ids_requested = {row["pair_id"] for row in valid_rows}
    existing_pairs = {
        p.id: p
        for p in WinnerProductsEvalPair.objects.filter(id__in=pair_ids_requested)
    }
    stdout.write(f"[apply] pair_ids solicitados={len(pair_ids_requested)} encontrados_en_bd={len(existing_pairs)}")

    # 3. Clasificar cada fila como aplicable o con error
    to_update: List[WinnerProductsEvalPair] = []
    not_found_ids = []
    now = timezone.now()

    for row in valid_rows:
        pid = row["pair_id"]
        pair_obj = existing_pairs.get(pid)
        if pair_obj is None:
            not_found_ids.append(pid)
            continue

        final_notes = _merge_notes_with_confidence(row["notes"], row["confidence"])

        pair_obj.label = row["label"]
        pair_obj.annotator = annotator
        pair_obj.annotated_at = now

        # Si viene confidence, también la almacenamos en features_json['annotation']
        if row["confidence"] is not None:
            annotation_meta = pair_obj.features_json or {}
            annotation_meta["annotation"] = {
                "confidence": row["confidence"],
                "annotator": annotator,
            }
            pair_obj.features_json = annotation_meta

        pair_obj.notes = final_notes
        to_update.append(pair_obj)

    # 4. Reportar errores de not_found
    for bad_id in not_found_ids:
        stdout.write(f"  NOT_FOUND: pair_id={bad_id}")

    total_skipped = len(errors) + len(not_found_ids)
    stdout.write(
        f"[apply] aplicables={len(to_update)} saltados={total_skipped} "
        f"(parse_errors={len(errors)} not_found={len(not_found_ids)})"
    )

    if dry_run:
        # Mostrar distribución de labels que se aplicarían
        label_dist: Dict[str, int] = defaultdict(int)
        for obj in to_update:
            label_dist[obj.label] += 1
        stdout.write(
            f"[apply] --dry-run: distribución de labels que se aplicarían: "
            + " ".join(f"{k}={v}" for k, v in sorted(label_dist.items()))
        )
        stdout.write("[apply] --dry-run: NO se escribió nada en BD.")
        return

    if not to_update:
        stdout.write("[apply] Nada para escribir en BD.")
        return

    # 5. Bulk update en transacción
    with transaction.atomic():
        WinnerProductsEvalPair.objects.bulk_update(
            to_update,
            fields=["label", "annotator", "annotated_at", "notes", "features_json"],
        )

    # 6. Distribución final de labels resultante (lo que acabamos de escribir)
    label_dist_final: Dict[str, int] = defaultdict(int)
    for obj in to_update:
        label_dist_final[obj.label] += 1

    stdout.write(
        f"[apply] DONE — aplicados={len(to_update)} saltados={total_skipped} | "
        "distribución: "
        + " ".join(f"{k}={v}" for k, v in sorted(label_dist_final.items()))
    )


# ---------------------------------------------------------------------------
# Management Command
# ---------------------------------------------------------------------------


class Command(BaseCommand):
    help = (
        "I/O de anotaciones del eval set del Decider. "
        "Modo --export: genera JSONL con URLs de imagen para agentes de visión. "
        "Modo --apply: aplica etiquetas de vuelta a la BD."
    )

    def add_arguments(self, parser):
        mode = parser.add_mutually_exclusive_group(required=True)
        mode.add_argument(
            "--export",
            action="store_true",
            help="Exportar pares pendientes a JSONL.",
        )
        mode.add_argument(
            "--apply",
            action="store_true",
            help="Aplicar etiquetas desde JSONL a la BD.",
        )

        # Export options
        parser.add_argument(
            "--out",
            type=str,
            help="[export] Ruta del archivo JSONL de salida.",
        )
        parser.add_argument(
            "--status",
            type=str,
            choices=["pending", "all"],
            default="pending",
            help="[export] 'pending' (label IS NULL) o 'all'. Default: pending.",
        )
        parser.add_argument(
            "--limit",
            type=int,
            default=None,
            help="[export] Máximo de pares a exportar.",
        )
        parser.add_argument(
            "--offset",
            type=int,
            default=0,
            help="[export] Desplazamiento (para batching). Default: 0.",
        )

        # Apply options
        parser.add_argument(
            "--in",
            dest="in_path",
            type=str,
            help="[apply] Ruta del archivo JSONL de entrada con etiquetas.",
        )
        parser.add_argument(
            "--annotator",
            type=str,
            help="[apply] Nombre del anotador (ej. 'vision-agent-v1').",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            default=False,
            help="[apply] Reporta qué haría sin escribir nada en BD.",
        )

    def handle(self, *args, **options):
        if options["export"]:
            if not options.get("out"):
                self.stderr.write(self.style.ERROR("--export requiere --out <path>"))
                return
            _run_export(
                stdout=self.stdout,
                out_path=options["out"],
                status=options["status"],
                limit=options["limit"],
                offset=options["offset"],
            )

        elif options["apply"]:
            if not options.get("in_path"):
                self.stderr.write(self.style.ERROR("--apply requiere --in <path>"))
                return
            if not options.get("annotator"):
                self.stderr.write(self.style.ERROR("--apply requiere --annotator <nombre>"))
                return
            _run_apply(
                stdout=self.stdout,
                in_path=options["in_path"],
                annotator=options["annotator"],
                dry_run=options["dry_run"],
            )
