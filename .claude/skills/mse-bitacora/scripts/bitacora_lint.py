"""Revisión mecánica de la bitácora (lo que el revisor-bitacora mira primero, antes de leer):

1. IDs duplicados: dos encabezados `## H-NNN` o `## D-NNN` iguales (ya pasó con H-003, H-146).
2. Filas idénticas repetidas en `cronologia.md` (`merge=union` conserva ambas copias, H-146).
3. IDs citados que no tienen encabezado propio (los extremos de un rango reservado no cuentan como cita).
4. Enlaces relativos rotos en los .md revisados (archivo inexistente; las anclas no se comprueban).
5. Decisiones cuyo último «Estado» es «propuesta» y que ninguna decisión vigente cita (candidatas a que el
   orquestador las adopte o las descarte; así adoptó D-181 a D-190…D-194).

Uso (desde la raíz del checkout):
    py .claude/skills/mse-bitacora/scripts/bitacora_lint.py
    py .claude/skills/mse-bitacora/scripts/bitacora_lint.py --extra docs/runbook-v2.md docs/architecture-v2.md
Solo lee. Código de salida 1 si hay IDs duplicados o enlaces rotos.
"""
from __future__ import annotations

import argparse
import collections
import re
import sys
from pathlib import Path

HEAD = re.compile(r"^## ([HD]-\d{3})\b")
CITE = re.compile(r"\b([HD]-\d{3})\b")
# Rangos («H-240…H-249», «D-001…019», «H-300…», «H-290 en adelante»): sus extremos no son citas.
RANGE = re.compile(r"\b[HD]-\d{3}\s*(?:…|\.\.\.?)\s*(?:[HD]-)?(?:\d{3})?|\b[HD]-\d{3} en adelante")
RANGE_FULL = re.compile(r"\b([HD])-(\d{3})\s*(?:…|\.\.\.?)\s*(?:[HD]-)?(\d{3})\b")
LINK = re.compile(r"\]\(([^)\s]+)\)")


def headings(path: Path) -> dict:
    found = collections.defaultdict(list)
    for i, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        m = HEAD.match(line)
        if m:
            found[m.group(1)].append(i)
    return found


def cited_ids(text: str) -> set:
    return set(CITE.findall(RANGE.sub(" ", text)))


def mentioned(text: str) -> set:
    """IDs citados en un texto, expandiendo los rangos cortos («D-190…D-194»)."""
    out = set(CITE.findall(text))
    for kind, a, b in RANGE_FULL.findall(text):
        if int(a) <= int(b) and int(b) - int(a) < 50:
            out.update(f"{kind}-{n:03d}" for n in range(int(a), int(b) + 1))
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="Revisión mecánica de la bitácora")
    ap.add_argument("--root", default=".", help="raíz del checkout")
    ap.add_argument("--extra", nargs="*", default=[], help="otros .md cuyos enlaces revisar")
    args = ap.parse_args()
    root = Path(args.root).resolve()
    bit = root / "docs" / "bitacora"
    bad = 0

    defined: dict = {}
    for name in ("hallazgos.md", "decisiones.md"):
        for hid, lines in headings(bit / name).items():
            defined.setdefault(hid, []).extend((name, ln) for ln in lines)
    dups = {k: v for k, v in defined.items() if len(v) > 1}
    print(f"== 1. IDs duplicados: {len(dups)}")
    for k, v in sorted(dups.items()):
        print(f"   {k}: " + ", ".join(f"{n}:{ln}" for n, ln in v))
    bad += len(dups)

    crono = (bit / "cronologia.md").read_text(encoding="utf-8").splitlines()
    counts = collections.Counter(l for l in crono if l.startswith("| 20"))
    rep = [(l, c) for l, c in counts.items() if c > 1]
    print(f"== 2. Filas repetidas en cronologia.md: {len(rep)}")
    for l, c in rep:
        print(f"   x{c}: {l[:140]}")

    cited = set()
    for p in bit.glob("*.md"):
        cited |= cited_ids(p.read_text(encoding="utf-8"))
    missing = sorted(i for i in cited if i not in defined)
    print(f"== 3. IDs citados sin encabezado propio: {len(missing)}")
    if missing:
        print("   " + ", ".join(missing))

    md_files = sorted(bit.glob("*.md")) + sorted((root / ".claude").rglob("*.md")) + [root / e for e in args.extra]
    broken = []
    for f in md_files:
        if not f.exists():
            continue
        in_code = False
        for i, line in enumerate(f.read_text(encoding="utf-8").splitlines(), start=1):
            if line.strip().startswith("```"):
                in_code = not in_code
            if in_code:
                continue
            for target in LINK.findall(re.sub(r"`[^`]*`", "", line)):  # sin código en línea
                if re.match(r"^[a-z]+:", target) or target.startswith("#"):
                    continue
                t = target.split("#", 1)[0]
                if t and not (f.parent / t).resolve().exists():
                    broken.append(f"{f.relative_to(root).as_posix()}:{i} -> {target}")
    print(f"== 4. Enlaces relativos rotos: {len(broken)}")
    for b in broken:
        print("   " + b)
    bad += len(broken)

    dec = (bit / "decisiones.md").read_text(encoding="utf-8")
    blocks = {b[:5]: b for b in re.split(r"^## (?=D-\d{3})", dec, flags=re.M)[1:]}
    state = {}
    for did, b in blocks.items():
        estados = re.findall(r"\*\*Estado:\*\*([^\n]*)", b)
        state[did] = estados[-1].lower() if estados else ""
    props = [d for d, st in state.items() if "propuesta" in st]
    adopted: set = set()
    for did, b in blocks.items():
        if "vigente" in state[did] and "propuesta" not in state[did]:
            adopted |= mentioned(b) - {did}
    pending = [d for d in props if d not in adopted]
    print(f"== 5. Propuestas que ninguna decisión vigente cita: {len(pending)} (de {len(props)} en «propuesta»)")
    if pending:
        print("   " + ", ".join(pending))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
