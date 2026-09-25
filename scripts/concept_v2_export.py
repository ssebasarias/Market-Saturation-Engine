"""Export product_concepts rows (optionally for an ids file) to the extract_concepts CSV layout.

Usage:  py scripts/concept_v2_export.py --out run.csv [--ids-file ids.txt]
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

from saturation_engine.management.commands.extract_concepts import CSV_COLUMNS, read_ids_file  # noqa: E402
from saturation_engine.models import ProductConcept  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    parser.add_argument("--ids-file")
    args = parser.parse_args()
    qs = ProductConcept.objects.select_related("product").order_by("product_id")
    if args.ids_file:
        qs = qs.filter(product_id__in=read_ids_file(args.ids_file))
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        for card in qs:
            meta = (card.raw_json or {}).get("_meta") or {}
            stats = meta.get("stats") or {}
            writer.writerow({
                "product_id": card.product_id,
                "title": card.product.title,
                "source": card.source,
                "representative_id": (card.raw_json or {}).get("propagated_from", card.product_id),
                "ok": card.dominio_uso != "no_clasificado",
                "error": meta.get("error") or "",
                "dominio_uso": card.dominio_uso,
                "concepto": card.concepto,
                "tipo_objeto": card.tipo_objeto,
                "funcion_principal": card.funcion_principal,
                "usuario_objetivo": card.usuario_objetivo,
                "atributos_variante": json.dumps(card.atributos_variante, ensure_ascii=False),
                "marca_modelo": card.marca_modelo or "",
                "es_combo": card.es_combo,
                "es_producto_vendible": card.es_producto_vendible,
                "motivo_no_vendible": card.motivo_no_vendible or "",
                "model": card.model,
                "prompt_version": card.prompt_version,
                "eval_count": stats.get("eval_count", ""),
                "prompt_eval_count": stats.get("prompt_eval_count", ""),
                "total_duration_s": stats.get("total_duration_s", ""),
                "load_duration_s": stats.get("load_duration_s", ""),
                "compute_s": round(float(stats.get("eval_duration_s") or 0) + float(stats.get("prompt_eval_duration_s") or 0), 3),
                "batch_size": stats.get("batch_size", ""),
                "batch_fallback": stats.get("batch_fallback", ""),
            })
    print(f"{qs.count()} fichas -> {out}")


if __name__ == "__main__":
    main()
