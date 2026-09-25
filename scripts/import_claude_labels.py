"""Carga las etiquetas del anotador Claude en ``pair_labels`` con ``source='CLAUDE'`` (D-190…D-194).

    py scripts/import_claude_labels.py docs/evidencia/etiquetas-claude/batches/b01/labels.csv \
        --batch-dir docs/evidencia/etiquetas-claude/batches/b01
    py scripts/import_claude_labels.py labels.csv --dry-run          # valida y cuenta, no escribe

CSV con cabecera ``pair_id,pid_a,pid_b,label,confidence,reason`` (``origin`` opcional):

* ``label`` ∈ SAME / VARIANT / DIFFERENT / UNSURE; ``confidence`` ∈ alta / media / baja; ``reason`` texto corto.
* Cada fila hace ``update_or_create`` de (par, ``CLAUDE``, ``--labeled-by``) con
  ``notes = "[conf=<confianza>] <razón>"`` y ``origin`` = columna ``origin`` o la cola del par en el
  ``pairs.json`` de ``--batch-dir`` (se puede repetir). Idempotente: una fila igual a la guardada no se
  reescribe. Valida que los productos existan y que ``pid_a != pid_b``.

Imprime creadas / actualizadas / sin cambios / rechazadas y los conteos por etiqueta, confianza y origen.
Código de salida 1 si hubo rechazos (las filas válidas se cargan igual, salvo con ``--strict``).
"""

from __future__ import annotations

import argparse
import os
import sys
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


def parse_args(argv=None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("csv", type=Path, help="CSV de etiquetas")
    ap.add_argument("--batch-dir", type=Path, action="append", default=[],
                    help="carpeta de un lote (con pairs.json) para leer el origen de cada par; se puede repetir")
    ap.add_argument("--labeled-by", default=lc.CLAUDE_LABELER, help=f"anotador (defecto {lc.CLAUDE_LABELER})")
    ap.add_argument("--dry-run", action="store_true", help="valida y cuenta sin escribir")
    ap.add_argument("--strict", action="store_true", help="si hay algún rechazo no se escribe nada")
    args = ap.parse_args(argv)
    if not args.labeled_by.strip() or len(args.labeled_by) > 128:
        ap.error("--labeled-by debe tener entre 1 y 128 caracteres")
    return args


def main(argv=None) -> int:
    args = parse_args(argv)
    if not args.csv.is_file():
        print(f"No existe el CSV {args.csv}", file=sys.stderr)
        return 2
    rows, rejects = cl.parse_labels_csv(args.csv.read_text(encoding="utf-8-sig"))
    origins = cl.batch_origins(args.batch_dir) if args.batch_dir else {}
    who = args.labeled_by.strip()
    dry = args.dry_run
    if args.strict and not dry:
        # --strict: primero una simulación; con cualquier rechazo (formato o BD) no se escribe nada
        pre = cl.import_labels(rows, origins=origins, labeled_by=who, dry_run=True)
        dry = bool(rejects or pre["rechazos"])
    summary = cl.import_labels(rows, origins=origins, labeled_by=who, dry_run=dry)
    all_rejects = sorted(rejects + summary["rechazos"])
    print(f"BD {settings.DATABASES['default']['NAME']} · fuente CLAUDE · labeled_by={summary['labeled_by']}"
          f"{' · SIMULACIÓN (no se escribió nada)' if dry else ''}")
    print(f"filas leídas {len(rows) + len(rejects)}: aceptadas {summary['aceptadas']}, rechazadas {len(all_rejects)} "
          f"(formato {len(rejects)}, productos {len(summary['rechazos'])}); duplicadas en el CSV "
          f"{summary['duplicadas']} (gana la última)")
    verb = "se crearían" if dry else "creadas"
    print(f"{verb} {summary['creadas']} · {'se actualizarían' if dry else 'actualizadas'} {summary['actualizadas']} · "
          f"sin cambios {summary['sin_cambios']} · sin origen {summary['sin_origen']}")
    print(f"por etiqueta: {summary['por_etiqueta']}")
    print(f"por confianza: {summary['por_confianza']}")
    print(f"por origen: {summary['por_origen']}")
    for line, why in all_rejects[:100]:
        print(f"  rechazada línea {line}: {why}")
    if len(all_rejects) > 100:
        print(f"  … {len(all_rejects) - 100} rechazos más")
    return 1 if all_rejects else 0


if __name__ == "__main__":
    sys.exit(main())
