"""H-124: management commands must not die on non-cp1252 output when stdout is redirected.

On Windows a redirected/piped stdout uses the ANSI code page (cp1252): printing
'≥', '→', '⚠' (report symbols) or a product title with an emoji raised
UnicodeEncodeError halfway through a command. ``manage.py`` now re-encodes both
streams as UTF-8. On other platforms the test passes trivially.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEXT = "≥ → ⚠ \U0001f680 ñ"


def test_manage_py_writes_utf8_when_stdout_is_piped():
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONIOENCODING", "PYTHONUTF8")}
    proc = subprocess.run(
        [sys.executable, "manage.py", "shell", "-c", f"print({TEXT!r})"],
        cwd=ROOT, env=env, capture_output=True, timeout=180,
    )
    assert proc.returncode == 0, proc.stderr.decode("utf-8", "replace")[-2000:]
    assert proc.stdout.decode("utf-8").strip().splitlines()[-1] == TEXT  # shell may print an auto-import line first
