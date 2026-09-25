"""Shared pytest configuration.

* Pure-function tests (text/physical/listing normalizers, tier cutpoints) never
  touch the database.
* Tests marked ``@pytest.mark.django_db`` need PostgreSQL + pgvector. If the
  configured server is unreachable they are skipped instead of erroring, so the
  pure suite still runs on a laptop without docker.
"""

from __future__ import annotations

import pytest

_DB_STATUS: dict[str, object] = {}


def _db_reachable() -> tuple[bool, str]:
    if "ok" in _DB_STATUS:
        return bool(_DB_STATUS["ok"]), str(_DB_STATUS["why"])
    try:
        import psycopg2
        from django.conf import settings

        cfg = settings.DATABASES["default"]
        if "postgresql" not in cfg["ENGINE"]:
            ok, why = False, "DB tests require PostgreSQL (pgvector)"
        else:
            conn = psycopg2.connect(
                dbname=cfg["NAME"],
                user=cfg["USER"],
                password=cfg["PASSWORD"],
                host=cfg["HOST"],
                port=cfg["PORT"],
                connect_timeout=3,
            )
            conn.close()
            ok, why = True, ""
    except Exception as exc:  # pragma: no cover - depends on the environment
        ok, why = False, f"PostgreSQL unreachable: {exc.__class__.__name__}: {exc}"
    _DB_STATUS.update(ok=ok, why=why)
    return ok, why


def pytest_collection_modifyitems(config, items):
    db_items = [item for item in items if item.get_closest_marker("django_db")]
    if not db_items:
        return
    ok, why = _db_reachable()
    if ok:
        return
    skip = pytest.mark.skip(reason=why)
    for item in db_items:
        item.add_marker(skip)
