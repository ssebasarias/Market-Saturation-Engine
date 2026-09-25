"""Score concept runs (CSV from extract_concepts / concept_v2_export) against the agent's gold labels.

Gold: docs/evidencia/concept-v2/gold_agente.csv (labelled by the concept agent, NOT
validated by the owner). Per run it prints domain accuracy (strict / acceptable),
the plush checks of the brief and the "sin identificar" usage.

Usage:  py scripts/concept_v2_score.py run1.csv [run2.csv ...] [--gold gold.csv]
"""

from __future__ import annotations

import argparse
import csv
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from saturation_engine.console import utf8_stdio  # noqa: E402

SENTINEL = "sin identificar"


def load(path: str) -> dict[str, dict]:
    with open(path, encoding="utf-8-sig", newline="") as fh:
        return {r["product_id"]: r for r in csv.DictReader(fh)}


def score(run: dict[str, dict], gold: dict[str, dict]) -> dict:
    ids = [pid for pid in gold if pid in run]
    strict = sum(run[p]["dominio_uso"] == gold[p]["dominio_estricto"] for p in ids)
    accept = sum(run[p]["dominio_uso"] in gold[p]["dominios_aceptables"].split("|") for p in ids)
    by_group: dict[str, list[str]] = defaultdict(list)
    for p in ids:
        by_group[gold[p]["grupo"]].append(p)
    toys = by_group.get("peluche-juguete", [])
    toy_concepts = Counter(run[p]["concepto"] for p in toys)
    modal, modal_n = toy_concepts.most_common(1)[0] if toy_concepts else ("", 0)
    checks = {
        "peluches_juguete_mismo_concepto": f"{modal_n}/{len(toys)} = '{modal}'",
        "peluches_juguete_en_juguetes": f"{sum(run[p]['dominio_uso'] == 'juguetes_juegos' for p in toys)}/{len(toys)}",
        "termicos_colicos_en_salud": "{}/{}".format(
            sum(run[p]["dominio_uso"] == "salud_bienestar" for p in by_group.get("termico-colicos", [])),
            len(by_group.get("termico-colicos", [])),
        ),
        "peluches_mascota_en_mascotas": "{}/{}".format(
            sum(run[p]["dominio_uso"] == "mascotas" for p in by_group.get("peluche-mascota", [])),
            len(by_group.get("peluche-mascota", [])),
        ),
        "peluches_bolso_en_bolsos": "{}/{}".format(
            sum(run[p]["dominio_uso"] == "bolsos_accesorios_moda" for p in by_group.get("peluche-bolso", [])),
            len(by_group.get("peluche-bolso", [])),
        ),
        "peluches_relajantes_en_salud": "{}/{}".format(
            sum(run[p]["dominio_uso"] == "salud_bienestar" for p in by_group.get("peluche-relajante", [])),
            len(by_group.get("peluche-relajante", [])),
        ),
        "no_producto_ok": "{}/{}".format(
            sum(run[p]["dominio_uso"] == "no_producto" for p in by_group.get("envio-prioritario", [])),
            len(by_group.get("envio-prioritario", [])),
        ),
    }
    sentinel = [p for p in ids if run[p]["concepto"] == SENTINEL]
    expected_sentinel = [p for p in ids if "sin identificar" in gold[p]["nota"]]
    return {
        "n": len(ids),
        "dominio_estricto": strict,
        "dominio_aceptable": accept,
        "checks": checks,
        "sin_identificar": [run[p]["title"] for p in sentinel],
        "sin_identificar_esperado_ok": sum(p in sentinel for p in expected_sentinel),
        "errores_aceptable": [
            (run[p]["title"], run[p]["dominio_uso"], gold[p]["dominio_estricto"])
            for p in ids
            if run[p]["dominio_uso"] not in gold[p]["dominios_aceptables"].split("|")
        ],
    }


def main() -> None:
    utf8_stdio()  # prints product titles (emojis): cp1252 when redirected (H-181)
    parser = argparse.ArgumentParser()
    parser.add_argument("runs", nargs="+")
    parser.add_argument("--gold", default=str(ROOT / "docs/evidencia/concept-v2/gold_agente.csv"))
    args = parser.parse_args()
    gold = load(args.gold)
    for path in args.runs:
        s = score(load(path), gold)
        n = s["n"]
        print(f"== {Path(path).name} (n={n})")
        print(f"   dominio estricto {s['dominio_estricto']}/{n} ({s['dominio_estricto'] / n:.0%})"
              f"  aceptable {s['dominio_aceptable']}/{n} ({s['dominio_aceptable'] / n:.0%})")
        for key, value in s["checks"].items():
            print(f"   {key}: {value}")
        print(f"   'sin identificar': {s['sin_identificar']} (esperado bien: {s['sin_identificar_esperado_ok']}/1)")
        for title, got, want in s["errores_aceptable"]:
            print(f"   ERROR dominio: '{title}' -> {got} (esperado {want})")


if __name__ == "__main__":
    main()
