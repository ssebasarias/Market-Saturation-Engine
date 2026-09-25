"""Console setup shared by ``manage.py`` and the standalone scripts (no Django import).

Call :func:`utf8_stdio` before printing anything.
"""

import sys


def utf8_stdio() -> None:
    """Write stdout/stderr as UTF-8, one flushed line at a time, even when redirected.

    On Windows a redirected stream (``> log.txt``, a pipe, a background task)
    uses the ANSI code page (cp1252), so a command that prints a report symbol
    (≥ → ↔ ⚠) or a product title with an emoji died with UnicodeEncodeError
    halfway through its run (review H-124). Interactive consoles are UTF-8 already.

    A redirected stream is also block-buffered: the progress lines of a long
    command run in the background (``extract_concepts``, ``build_clusters_v2``,
    ``train_pair_scorer``) only reached the log when 8 KB piled up or the process
    exited, so a stalled run and a busy one looked the same (review 2, H-180).
    Non-interactive streams are switched to line buffering.
    """
    for stream in (sys.stdout, sys.stderr):
        if not hasattr(stream, "reconfigure"):
            continue
        options = {}
        encoding = (getattr(stream, "encoding", None) or "").lower().replace("-", "").replace("_", "")
        if encoding != "utf8":
            options.update(encoding="utf-8", errors="replace")
        try:
            interactive = stream.isatty()
        except (ValueError, OSError):  # pragma: no cover - closed or exotic streams
            interactive = False
        if not interactive and not getattr(stream, "line_buffering", True):
            options["line_buffering"] = True
        if options:
            try:
                stream.reconfigure(**options)
            except (ValueError, OSError):  # pragma: no cover - exotic streams
                pass
