"""Léxico de palabras corrientes para ``marca-v1`` (agente-marca, D-560): qué palabras de los títulos del catálogo son
español corriente (o cognados ingleses de una palabra española) y por tanto nunca una marca por sí solas.

Fuente: el diccionario hunspell ``es_CO`` de LibreOffice (RLA-ES, licencia GPL/LGPL/MPL; no se copia el diccionario:
solo las formas que aparecen en los títulos). Las formas se expanden con las reglas de sufijos y prefijos del ``.aff``
(un nivel de continuación), se pliegan (minúsculas, sin tildes, ``ñ`` conservada) y se cruzan con el vocabulario de
todos los títulos de ``products``. Los cognados salen de :func:`brand_search.cognate_forms` («collagen» → colageno).

Uso (solo lectura de la BD; escribe el JSON):
    py scripts/analysis/build_brand_lexicon.py
    py scripts/analysis/build_brand_lexicon.py --dic ".../es_CO.dic" --aff ".../es_CO.aff" --out lexico.json

Regenérelo cuando el catálogo crezca mucho: una palabra corriente nueva que no esté en el léxico se trata como posible
nombre (el filtro de coherencia y la guarda de uso siguen actuando).
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

LO = Path("C:/Program Files/LibreOffice/share/extensions/dict-es")


def parse_aff(path: Path) -> dict:
    rules: dict = {}
    lines = path.read_text(encoding="utf-8").splitlines()
    k = 0
    while k < len(lines):
        parts = lines[k].split()
        if len(parts) == 4 and parts[0] in ("SFX", "PFX") and parts[3].isdigit():
            kind, flag, cross, n = parts[0], parts[1], parts[2] == "Y", int(parts[3])
            lst = []
            for j in range(1, n + 1):
                rp = lines[k + j].split()
                strip = "" if rp[2] == "0" else rp[2]
                add, _, aflags = rp[3].partition("/")
                add = "" if add == "0" else add
                cond = rp[4] if len(rp) > 4 else "."
                lst.append((strip, add, aflags, re.compile(cond + "$" if kind == "SFX" else "^" + cond)))
            rules[flag] = (kind, cross, lst)
            k += n + 1
            continue
        k += 1
    return rules


def _apply(word: str, flag: str, rules: dict) -> list:
    kind, cross, lst = rules[flag]
    out = []
    for strip, add, aflags, cre in lst:
        if not cre.search(word):
            continue
        if kind == "SFX":
            if strip and not word.endswith(strip):
                continue
            out.append((word[: len(word) - len(strip)] + add, aflags, kind, cross))
        else:
            if strip and not word.startswith(strip):
                continue
            out.append((add + word[len(strip):], aflags, kind, cross))
    return out


def expand(dic: Path, aff: Path) -> set[str]:
    """Every surface form of a hunspell dictionary (one continuation level, prefixes crossed with suffixes)."""
    rules = parse_aff(aff)
    forms: set[str] = set()
    for line in dic.read_text(encoding="utf-8").splitlines()[1:]:
        if not line.strip():
            continue
        word, _, flags = line.partition("/")
        word = word.strip()
        flags = flags.split()[0] if flags else ""
        forms.add(word)
        sfx = []
        for f in flags:
            if f not in rules:
                continue
            for w2, af2, kind, cross in _apply(word, f, rules):
                forms.add(w2)
                if kind == "SFX":
                    sfx.append((w2, cross))
                for f2 in af2:
                    if f2 in rules:
                        forms.update(w3 for w3, *_ in _apply(w2, f2, rules))
        for f in flags:
            if f in rules and rules[f][0] == "PFX" and rules[f][1]:
                for w2, cross in sfx:
                    if cross:
                        forms.update(w3 for w3, *_ in _apply(w2, f, rules))
    return forms


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dic", default=str(LO / "es_CO.dic"))
    ap.add_argument("--aff", default=str(LO / "es_CO.aff"))
    ap.add_argument("--out", default=None)
    a = ap.parse_args()

    import django

    django.setup()
    from django.db import connection

    from saturation_engine.services.winners_v2 import brand_search as bs
    from saturation_engine.services.winners_v2.concept_search import fold, skeleton, words

    forms = {fold(f) for f in expand(Path(a.dic), Path(a.aff))}
    skels = {skeleton(f) for f in forms}
    vocab: set[str] = set()
    with connection.cursor() as cur:
        cur.execute("SET TRANSACTION READ ONLY")
        cur.execute("SELECT title FROM products WHERE title IS NOT NULL")
        for (t,) in cur.fetchall():
            vocab.update(w for w in words(t) if w.isalpha())
    spanish = sorted(vocab & forms)
    cognates = sorted(w for w in vocab - forms if len(w) >= bs.BRAND_V1["cognate_min_len"]
                      and bs.cognate_forms(w) & skels)
    # compounds of Spanish words («multivitaminico», «rotomartillo»); the whole dictionary is used for the parts
    compounds = sorted(w for w in vocab - forms - set(cognates) if len(w) >= 7
                       and bs.split_compound(w, forms.__contains__))
    data = {
        "version": "marca-lexico-es-v1",
        "source": f"hunspell {Path(a.dic).name} (LibreOffice dict-es, RLA-ES; GPL/LGPL/MPL): {len(forms):,} formas",
        "generated": dt.datetime.now().astimezone().isoformat(timespec="minutes"),
        "catalog_words": len(vocab),
        "n_spanish": len(spanish),
        "n_cognates": len(cognates),
        "n_compounds": len(compounds),
        "spanish": spanish,
        "cognates": cognates,
        "compounds": compounds,
    }
    out = Path(a.out) if a.out else bs.LEXICON_PATH
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, ensure_ascii=False, indent=0), encoding="utf-8")
    print(f"{len(forms):,} formas; vocabulario {len(vocab):,}; español {len(spanish):,}; cognados {len(cognates):,}; "
          f"compuestos {len(compounds):,} -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
