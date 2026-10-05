"""Cabeza de la lista con el orden «éxito» frente al orden por defecto (agente-exito, 2026-10-05).

Pide a la API las dos listas tal como las pide la UI de ``/v2/ganadores`` (vista «todos», sin catálogo ni insumos)
y escribe una tabla Markdown con los N primeros de cada una, el «por qué» de cada fila del orden nuevo y un conteo
por grupo (suplementos y salud, belleza, hogar, ferretería y vehículos, variedades, resto). El grupo sale de la
categoría del clúster y, para «variedades», del sustantivo inicial del título (la lista del dueño en
``scripts/analysis/votos_muestra.py``); es automático, no una revisión a mano.

    py scripts/analysis/exito_cabeza.py --api http://localhost:8014 --n 20 --out docs/evidencia/exito/cabeza-cv2.9.md
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from saturation_engine.console import utf8_stdio  # noqa: E402
from saturation_engine.services.winners_v2 import exito as ex  # noqa: E402

utf8_stdio()

VARIEDADES_RE = re.compile(r"^(baldes?|cables?|control(es)? remotos?|repuestos?|cuadernos?|planeador(es)?)\b")
GRUPO = {"bienestar": "suplementos y salud", "salud": "suplementos y salud", "belleza": "belleza",
         "hogar": "hogar", "herramientas": "ferretería y vehículos", "vehiculos": "ferretería y vehículos",
         "mascotas": "mascotas", "tecnologia": "tecnología y juguetería", "jugueteria": "tecnología y juguetería",
         "moda": "moda y deportes", "deportes": "moda y deportes", "bebe": "bebé", "adulto": "adulto"}
BASE = {"scope": "todos", "exclude_catalog": 1, "page_size": 48}


def get(api: str, params: dict) -> dict:
    url = f"{api.rstrip('/')}/api/v2/winners/?{urllib.parse.urlencode(params)}"
    with urllib.request.urlopen(url, timeout=120) as r:
        return json.loads(r.read().decode("utf-8"))


def grupo(card: dict) -> str:
    title = ex.fold(card.get("canonical_title"))
    if VARIEDADES_RE.match(title):
        return "variedades"
    return GRUPO.get(ex.category_group(card.get("category_primary")), "resto")


def row(i: int, c: dict, with_why: bool) -> str:
    x = c.get("explorer") or {}
    s = c.get("sellability") or {}
    e = c.get("exito") or {}
    cost = x.get("sale_price")
    cells = [str(i), (c.get("canonical_title") or "")[:60].replace("|", "/"), c.get("category_primary") or "—",
             f"{cost:,.0f}" if cost else "—", str(c.get("n_suppliers")), c.get("nivel") or "—",
             f"{s['score']:.0f}" if s.get("score") is not None else "—",
             f"{e['score']:.0f}" if e.get("score") is not None else "—", grupo(c)]
    if with_why:
        cells.append((e.get("por_que") or "—").replace("|", "/"))
    return "| " + " | ".join(cells) + " |"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--api", default="http://localhost:8014")
    ap.add_argument("--n", type=int, default=20)
    ap.add_argument("--out", default=str(ROOT / "docs" / "evidencia" / "exito" / "cabeza-cv2.9.md"))
    args = ap.parse_args(argv)
    new = get(args.api, {**BASE, "orden": "exito"})
    old = get(args.api, BASE)
    head_new, head_old = new["results"][:args.n], old["results"][:args.n]
    hdr = "| # | título | categoría | costo | prov. | nivel | vend-v1 | éxito | grupo |"
    L = [f"# Cabeza de `{new['build_version']}`: orden «éxito» frente al orden por defecto", "",
         f"- Generado por `scripts/analysis/exito_cabeza.py` el {time.strftime('%Y-%m-%d %H:%M')} (hora local) "
         f"contra `{args.api}`.",
         f"- Parámetros de la UI: `{urllib.parse.urlencode(BASE)}`; orden nuevo con `orden=exito` "
         f"({new['count']:,} filas tras la restricción dura: {new.get('exito_filtros')}); orden por defecto "
         f"`{old['ordering']}` ({old['count']:,} filas).",
         "- «grupo»: automático (categoría del clúster; «variedades» = el título empieza por balde, cable, control "
         "remoto, repuesto, cuaderno o planeador).", "",
         f"## Orden «éxito» (los {args.n} primeros)", "", hdr + " por qué |", "|---" * 10 + "|"]
    L += [row(i + 1, c, True) for i, c in enumerate(head_new)]
    L += ["", f"## Orden por defecto (los {args.n} primeros)", "", hdr, "|---" * 9 + "|"]
    L += [row(i + 1, c, False) for i, c in enumerate(head_old)]
    cn, co = Counter(grupo(c) for c in head_new), Counter(grupo(c) for c in head_old)
    keys = ["suplementos y salud", "belleza", "hogar", "mascotas", "tecnología y juguetería", "moda y deportes",
            "bebé", "ferretería y vehículos", "variedades", "adulto", "resto"]
    L += ["", "## Composición por grupo", "", "| grupo | orden «éxito» | orden por defecto |", "|---|---|---|"]
    L += [f"| {k} | {cn.get(k, 0)} | {co.get(k, 0)} |" for k in keys]
    shared = {c["cluster_id"] for c in head_new} & {c["cluster_id"] for c in head_old}
    L += ["", f"En las dos cabezas: {len(shared)} clústeres."]
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text("\n".join(L) + "\n", encoding="utf-8")
    Path(args.out).with_suffix(".json").write_text(json.dumps(
        {"exito": head_new, "defecto": head_old, "meta_exito": {k: v for k, v in new.items() if k != "results"},
         "meta_defecto": {k: v for k, v in old.items() if k != "results"}}, ensure_ascii=False, indent=1,
        default=str), encoding="utf-8")
    print("\n".join(L))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
