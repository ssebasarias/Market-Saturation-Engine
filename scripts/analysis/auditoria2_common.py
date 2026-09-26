"""Piezas comunes de los scripts de la auditoría 2 del pipeline (agente-arquitectura, 2026-09-25).

Solo lectura de ``mse_dev``: la sesión se pone en ``READ ONLY`` antes de la primera consulta, así que cualquier
escritura accidental falla en PostgreSQL. Las salidas van a ``docs/evidencia/auditoria-pipeline-2/``.
"""

from __future__ import annotations

import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from saturation_engine.console import utf8_stdio  # noqa: E402

utf8_stdio()
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

from django.db import connection  # noqa: E402

OUT_DIR = ROOT / "docs" / "evidencia" / "auditoria-pipeline-2"
BUILD = "cv2.5"
CUTOFF = "2026-09-25T15:00:00-05:00"  # --created-before de cv2.5 (D-240, D-243)
IDENTITY_VERSION = "sg-v1"

_READ_ONLY = [False]


def _ensure_read_only() -> None:
    if not _READ_ONLY[0]:
        with connection.cursor() as cur:
            cur.execute("SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY")
            cur.execute("SET statement_timeout = '1800s'")
            cur.execute("SET work_mem = '256MB'")
        _READ_ONLY[0] = True


def q(sql: str, params=None) -> list[tuple]:
    """Filas de una consulta (sesión de solo lectura)."""
    _ensure_read_only()
    with connection.cursor() as cur:
        cur.execute(sql, params or [])
        return cur.fetchall() if cur.description else []


def qd(sql: str, params=None) -> list[dict]:
    _ensure_read_only()
    with connection.cursor() as cur:
        cur.execute(sql, params or [])
        cols = [c[0] for c in cur.description]
        return [dict(zip(cols, r)) for r in cur.fetchall()]


def q1(sql: str, params=None):
    rows = q(sql, params)
    return rows[0][0] if rows else None


class Report:
    """Acumula líneas markdown y un dict JSON; los escribe al final."""

    def __init__(self, name: str, title: str, command: str):
        self.name = name
        self.lines: list[str] = []
        self.data: dict = {}
        self.t0 = time.perf_counter()
        now = datetime.now().astimezone()
        self.lines += [
            f"# {title}",
            "",
            f"- Generado por `{command}` el {now:%Y-%m-%d %H:%M} (hora local, UTC{now:%z}).",
            f"- BD `mse_dev` (solo lectura: sesión `READ ONLY`), build de clústeres `{BUILD}`"
            f" (foto con corte `{CUTOFF}`), identidad `{IDENTITY_VERSION}`.",
            "- Tablas generadas por script; nada se copió a mano.",
            "",
        ]

    def w(self, line: str = "") -> None:
        self.lines.append(line)

    def table(self, header: list[str], rows: list[list]) -> None:
        self.lines.append("| " + " | ".join(header) + " |")
        self.lines.append("|" + "|".join("---" if i == 0 else "---:" for i in range(len(header))) + "|")
        for r in rows:
            self.lines.append("| " + " | ".join(cell(x) for x in r) + " |")
        self.lines.append("")

    def sql(self, text: str) -> None:
        self.lines += ["```sql", text.strip(), "```", ""]

    def save(self) -> tuple[Path, Path]:
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        self.lines.append(f"_Tiempo de generación: {time.perf_counter() - self.t0:.0f} s._")
        md = OUT_DIR / f"{self.name}.md"
        js = OUT_DIR / f"{self.name}.json"
        md.write_text("\n".join(self.lines) + "\n", encoding="utf-8")
        js.write_text(json.dumps(self.data, ensure_ascii=False, indent=1, default=_json_default), encoding="utf-8")
        return md, js


def _json_default(x):
    try:
        import numpy as np

        if isinstance(x, np.integer):
            return int(x)
        if isinstance(x, np.floating):
            return float(x)
    except ImportError:  # pragma: no cover
        pass
    return str(x)


def cell(x) -> str:
    import math

    if x is None:
        return "—"
    if isinstance(x, float):
        if math.isnan(x):
            return "—"
        return f"{x:,.3f}" if abs(x) < 1000 else f"{x:,.0f}"
    if isinstance(x, bool):
        return "sí" if x else "no"
    if isinstance(x, int):
        return f"{x:,}"
    try:
        import numpy as np

        if isinstance(x, np.integer):
            return f"{int(x):,}"
        if isinstance(x, np.floating):
            return cell(float(x))
    except ImportError:  # pragma: no cover
        pass
    return str(x).replace("|", "/").replace("\n", " ")


def pct(k: int, n: int) -> str:
    return "—" if not n else f"{100.0 * k / n:.1f} %"


def prop(k: int, n: int) -> str:
    """``k/n = x %  [Wilson 95 %]``."""
    from saturation_engine.services.label_calibration import fmt_prop

    return fmt_prop(int(k), int(n))
