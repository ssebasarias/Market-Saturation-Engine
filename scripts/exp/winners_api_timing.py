"""Tiempo de respuesta de ``/api/v2/winners/`` con el código del checkout contra ``mse_dev`` (agente-marca, D-561): la
vista «todos» con el piso de marca y el orden con la guarda de uso del concepto. Solo lectura (DEMO_OPEN_API=1 abre la
API solo dentro de este proceso).

Uso: py scripts/exp/winners_api_timing.py --build cv2.8 [--runs 3]
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
os.environ["DEMO_OPEN_API"] = "1"

QUERIES = [
    "scope=todos&exclude_catalog=1&page_size=48",  # the default list of the UI (D-530, D-534)
    "scope=todos&exclude_catalog=1&page_size=48&page=40",
    "scope=todos&exclude_catalog=1&deliverable=1&page_size=48",
    "max_suppliers=2&ordering=score_concept&exclude_catalog=1",
]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", default="cv2.8")
    ap.add_argument("--runs", type=int, default=3)
    a = ap.parse_args()

    import django

    django.setup()
    from django.test import Client

    c = Client()
    out = []
    for q in QUERIES:
        url = f"/api/v2/winners/?build={a.build}&{q}"
        times = []
        for _ in range(a.runs):
            t0 = time.perf_counter()
            r = c.get(url)
            times.append(round(time.perf_counter() - t0, 2))
        d = r.json() if r.status_code == 200 else {}
        res = d.get("results") or []
        out.append({"query": q, "status": r.status_code, "seconds": times, "count": d.get("count"),
                    "nivel_resumen": {x["nivel"]: x["n"] for x in d.get("nivel_resumen") or []} or None,
                    "brand_cards": sum(1 for x in res if x.get("brand_competition")),
                    "raised_on_page": sum(1 for x in res if (x.get("brand_competition") or {}).get("raises_level"))})
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
