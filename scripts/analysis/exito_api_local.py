"""Pide ``/api/v2/winners/`` dentro de Django, sin servidor, con la sesión sin consultas paralelas (agente-exito).

El 2026-10-05 por la tarde PostgreSQL (docker) devolvía «could not resize shared memory segment … No space left on
device» en las consultas paralelas de la lista: ``SET max_parallel_workers_per_gather = 0`` en la sesión evita los
segmentos de memoria compartida dinámica. Solo lectura. Uso:

    py scripts/analysis/exito_api_local.py "scope=todos&exclude_catalog=1&page_size=20&orden=exito" out.json
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

from django.contrib.auth import get_user_model  # noqa: E402
from django.db import connection  # noqa: E402
from rest_framework.test import APIRequestFactory, force_authenticate  # noqa: E402

from saturation_engine.views.v2.winners import WinnersV2View  # noqa: E402


def get(query: str) -> dict:
    with connection.cursor() as cur:
        cur.execute("SET max_parallel_workers_per_gather = 0")
    req = APIRequestFactory().get(f"/api/v2/winners/?{query}")
    user = get_user_model()(username="lector", is_staff=True, is_superuser=True)
    force_authenticate(req, user=user)
    resp = WinnersV2View.as_view()(req)
    resp.render()
    return json.loads(resp.content.decode("utf-8"))


if __name__ == "__main__":
    data = get(sys.argv[1])
    Path(sys.argv[2]).write_text(json.dumps(data, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    print(data.get("count"), data.get("ordering"), data.get("exito_version"))
