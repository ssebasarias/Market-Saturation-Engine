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


def test_manage_py_flushes_each_line_when_stdout_is_redirected():
    """Review 2: a command run in the background (stdout to a file or a pipe) must show its
    progress while it runs. A redirected stdout is block-buffered, so ``self.stdout.write``
    lines of a long run (extract_concepts, build_clusters_v2, train_pair_scorer) only reached
    the log file when the buffer filled or the process exited."""
    import threading

    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONUNBUFFERED", "PYTHONIOENCODING", "PYTHONUTF8")}
    code = "import sys; print('ready'); sys.stdin.readline(); print('done')"
    proc = subprocess.Popen(
        [sys.executable, "manage.py", "shell", "-c", code],
        cwd=ROOT, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
    )
    seen: list[bytes] = []

    def read_until_ready():
        for line in iter(proc.stdout.readline, b""):
            seen.append(line)
            if line.strip() == b"ready":
                return

    reader = threading.Thread(target=read_until_ready, daemon=True)
    reader.start()
    reader.join(timeout=60)  # the command is still blocked on stdin: only a flushed line can arrive
    try:
        assert seen and seen[-1].strip() == b"ready", f"no output before exit: {seen!r}"
    finally:
        proc.stdin.write(b"\n")
        proc.stdin.close()
        proc.wait(timeout=60)
        proc.stdout.close()
    assert proc.returncode == 0
