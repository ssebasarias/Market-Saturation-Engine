#!/usr/bin/env python
"""Django management entry point for the market-saturation-engine."""
import os
import sys


def utf8_stdio() -> None:
    """Write stdout/stderr as UTF-8 even when they are redirected.

    On Windows a redirected stream (``> log.txt``, a pipe, a background task)
    uses the ANSI code page (cp1252), so a command that prints a report symbol
    (≥ → ↔ ⚠) or a product title with an emoji died with UnicodeEncodeError
    halfway through its run (review H-124). Interactive consoles are UTF-8 already.
    """
    for stream in (sys.stdout, sys.stderr):
        encoding = (getattr(stream, "encoding", None) or "").lower().replace("-", "").replace("_", "")
        if encoding != "utf8" and hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except (ValueError, OSError):  # pragma: no cover - exotic streams
                pass


def main():
    utf8_stdio()
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "Couldn't import Django. Are you sure it's installed and available on "
            "your PYTHONPATH? Did you forget to activate a virtual environment?"
        ) from exc
    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()
