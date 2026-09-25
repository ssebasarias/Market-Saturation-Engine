"""Comprueba que los enlaces relativos de los Markdown del repositorio resuelven.

Uso (desde la raíz del repositorio):
    py docs/evidencia/docs-v2/check_links.py            # todos los .md del repo
    py docs/evidencia/docs-v2/check_links.py README.md docs/runbook-v2.md

Para cada enlace ``[texto](destino)`` o imagen ``![alt](destino)`` fuera de bloques de código:
- ignora ``http(s)://``, ``mailto:`` y similares;
- comprueba que el archivo o carpeta destino existe (relativo al archivo que enlaza);
- si hay ``#ancla`` y el destino es Markdown, comprueba que el ancla existe con el algoritmo de
  GitHub (minúsculas, se quita la puntuación, cada espacio pasa a ``-``, sufijos ``-1``, ``-2`` para
  encabezados repetidos).
Sale con código 1 si hay enlaces rotos. Solo lee archivos.
"""
from __future__ import annotations

import pathlib
import re
import sys
import unicodedata

ROOT = pathlib.Path(__file__).resolve().parents[3]
SKIP_DIRS = {".git", "node_modules", "dist", "build", "__pycache__", ".venv", "venv", "cache"}
LINK_RE = re.compile(r"!?\[(?:[^\[\]]|\[[^\]]*\])*\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")
REF_RE = re.compile(r"^\s*\[[^\]]+\]:\s*(\S+)", re.M)
FENCE_RE = re.compile(r"^\s*(```|~~~)")
HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
EXTERNAL = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")


def strip_code(text: str) -> list[str]:
    """Líneas fuera de bloques de código (las de dentro quedan vacías) y sin código en línea."""
    out, in_fence = [], False
    for line in text.splitlines():
        if FENCE_RE.match(line):
            in_fence = not in_fence
            out.append("")
            continue
        out.append("" if in_fence else re.sub(r"`[^`]*`", "``", line))
    return out


def github_slug(heading: str) -> str:
    text = re.sub(r"<[^>]+>", "", heading)                  # etiquetas HTML
    text = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", text)  # enlaces → su texto
    text = text.strip().lower()
    kept = []
    for ch in text:
        cat = unicodedata.category(ch)
        if ch in "-_ " or cat[0] in ("L", "N") or cat == "Mn":
            kept.append(ch)
    return "".join(kept).replace(" ", "-")


def anchors_of(path: pathlib.Path, cache: dict) -> set[str]:
    if path not in cache:
        seen: dict[str, int] = {}
        found = set()
        in_fence = False
        for line in path.read_text(encoding="utf-8").splitlines():
            if FENCE_RE.match(line):
                in_fence = not in_fence
                continue
            if in_fence:
                continue
            m = HEADING_RE.match(line)
            if not m:
                continue
            slug = github_slug(m.group(2))
            n = seen.get(slug, 0)
            found.add(slug if n == 0 else f"{slug}-{n}")
            seen[slug] = n + 1
        for m in re.finditer(r"<a\s+(?:name|id)=\"([^\"]+)\"", path.read_text(encoding="utf-8")):
            found.add(m.group(1))
        cache[path] = found
    return cache[path]


def md_files(args: list[str]) -> list[pathlib.Path]:
    if args:
        return [(ROOT / a).resolve() for a in args]
    files = []
    for p in ROOT.rglob("*.md"):
        if any(part in SKIP_DIRS for part in p.relative_to(ROOT).parts):
            continue
        files.append(p)
    return sorted(files)


def main(argv: list[str]) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    cache: dict = {}
    broken, checked = [], 0
    files = md_files(argv)
    for f in files:
        lines = strip_code(f.read_text(encoding="utf-8"))
        text = "\n".join(lines)
        targets = [(m.group(1), text.count("\n", 0, m.start()) + 1) for m in LINK_RE.finditer(text)]
        targets += [(m.group(1), text.count("\n", 0, m.start()) + 1) for m in REF_RE.finditer(text)]
        for target, lineno in targets:
            if EXTERNAL.match(target):
                continue
            checked += 1
            path_part, _, anchor = target.partition("#")
            dest = f if not path_part else (f.parent / path_part).resolve()
            if not dest.exists():
                broken.append((f, lineno, target, "no existe"))
                continue
            if anchor and dest.suffix.lower() == ".md":
                if anchor.lower() not in anchors_of(dest, cache):
                    broken.append((f, lineno, target, "ancla inexistente"))
    for f, lineno, target, why in broken:
        print(f"ROTO  {f.relative_to(ROOT).as_posix()}:{lineno}  ({why})  {target}")
    print(f"{len(files)} archivos Markdown, {checked} enlaces relativos comprobados, {len(broken)} rotos")
    return 1 if broken else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
