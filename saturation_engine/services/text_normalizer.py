"""Text hygiene for Dropi listings: HTML stripping and title normalization.

Pure functions (no Django, no DB) so they can be unit-tested in isolation and
reused by the loader, the vectorizer and the clusterizer.

Why this exists (see docs/hygiene.md and docs/evidencia/2026-09-24-auditoria-pipeline.md):

* Audit root cause #10: text embeddings were computed from ``title | raw HTML``;
  2,498 / 3,007 inputs in the seed contained markup. ``strip_html`` produces the
  plain-text description that should be embedded instead.
* Titles carry supplier noise that is *not* product identity: private prefixes
  ("DI ", "VX "), internal SKU codes ("DY-BW840", "Ref: BC2454BA"), emojis and
  shouting punctuation. ``normalize_title`` removes that noise but keeps model
  names ("F9", "W26", "T500") that *are* identity.
* Variants (size / colour / pack quantity) of one product must not look like
  different products. ``extract_title_signals`` extracts them as structured data
  and ``title_core`` removes them, yielding the string to compare / embed for
  product identity.

Public API
----------
strip_html(text) -> str
normalize_title(title, *, sku=None) -> str
extract_title_signals(title, *, sku=None) -> dict
title_core(title, *, sku=None) -> str
analyze_title(title, *, sku=None) -> TitleAnalysis   (all three in one pass)
"""

from __future__ import annotations

import html
import re
import unicodedata
from dataclasses import dataclass, field

__all__ = [
    "SUPPLIER_PREFIXES",
    "TitleAnalysis",
    "analyze_title",
    "extract_title_signals",
    "fold_accents",
    "normalize_title",
    "strip_html",
    "title_core",
]

# ════════════════════════════════ strip_html ═══════════════════════════════

_DROP_BLOCK_RE = re.compile(
    r"<(script|style|noscript|template|head)\b[^>]*>.*?</\1\s*>", re.IGNORECASE | re.DOTALL
)
_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)
# Inline tags are removed without a separator ("Pro<b>duct</b>" -> "Product");
# every other tag (p, div, li, br, td, h1…) becomes a space so words never glue.
_INLINE_TAG_RE = re.compile(
    r"</?(?:span|b|strong|i|em|u|a|font|small|sup|sub|mark|abbr|s|strike)\b[^>]*>",
    re.IGNORECASE,
)
_ANY_TAG_RE = re.compile(r"</?[a-zA-Z][^>]*>|<![^>]*>")
_ZERO_WIDTH_RE = re.compile("[​-‏⁠﻿­]")
_WS_RE = re.compile(r"\s+")


def strip_html(text: str | None) -> str:
    """Return plain text: tags, comments, scripts/styles and entities removed.

    Whitespace (including ``&nbsp;``) is collapsed to single spaces. Escaped
    markup (``&lt;p&gt;…``) is unescaped and stripped as well (max. 2 passes).
    """
    if not text:
        return ""
    s = str(text)
    for _ in range(2):
        s = _DROP_BLOCK_RE.sub(" ", s)
        s = _COMMENT_RE.sub(" ", s)
        s = _INLINE_TAG_RE.sub("", s)
        s = _ANY_TAG_RE.sub(" ", s)
        unescaped = html.unescape(s)
        if unescaped == s:
            break
        s = unescaped
    s = _ZERO_WIDTH_RE.sub("", s)
    return _WS_RE.sub(" ", s).strip()


# ═══════════════════════════════ normalize_title ═══════════════════════════

#: Private prefixes some suppliers put in front of every title. Measured on
#: mse_dev (2026-09-24): DI 50 titles / 2 suppliers, VA 41/2, VX 36/2, TE 21/2,
#: Z 17/1, DT 15/2, UN 6/2, DZ 4/2 — always an all-caps token followed by a
#: Title-case word ("DI Bolso…"). Suppliers 73779 and 215864 share DI/VA/VX/TE/DT.
#: A prefix is only removed when the next word is Title-case, so real words
#: such as "TE VERDE" (té), "LA POCION", "UN PISO" survive.
SUPPLIER_PREFIXES: tuple[str, ...] = ("DI", "DT", "DZ", "TE", "UN", "VA", "VX", "Z")

_PREFIX_RE = re.compile(
    r"^\s*(?:%s)\s+(?=[A-ZÁÉÍÓÚÑ][a-záéíóúñü])" % "|".join(SUPPLIER_PREFIXES)
)

# Units of measure (length / volume / mass).
_MEASURE_UNITS = (
    r"(?:cm|mm|mts|mt|metros|metro|m|ml|litros|litro|lts|lt|l|kg|kgs|gramos|gramo|grs|gr|g"
    r"|oz|onzas|onza|pulgadas|pulgada|pulg)"
)
# Units used for spec numbers that are identity, not codes ("1400w", "48v", "4k").
_SPEC_UNIT_TOKEN_RE = re.compile(
    r"x?\d+(?:[.,]\d+)?(?:mah|mh|ml|cm|mm|mts|mt|m|l|lts|lt|g|gr|grs|kg|kgs|w|kw|v|hz|khz|ghz"
    r"|gb|tb|mb|p|k|pcs|pzs|und|unds|uds|u|oz|pulg|mp|a|va|db|x|h|min|seg|mg|mcg|ui|cc|caps)"
)
_QTY_TOKEN_RE = re.compile(r"x\d+(?:pcs|pzs|pz|und|unds|uds|u|piezas|pares)?")
_DIMS_TOKEN_RE = re.compile(r"\d+(?:[.,]\d+)?(?:x\d+(?:[.,]\d+)?){1,2}[a-z]*")
_REF_CODE_RE = re.compile(
    r"\bref(?:erencia)?(?:\s*[.:#-]\s*|\s+|(?=\d))[a-z0-9]*\d[a-z0-9/-]*", re.IGNORECASE
)
_KEEP_PUNCT = set("+.,-/%")


def _is_mixed(tok: str) -> bool:
    return any(c.isalpha() for c in tok) and any(c.isdigit() for c in tok)


def _max_alpha_run(tok: str) -> int:
    runs = re.findall(r"[^\W\d_]+", tok)
    return max((len(r) for r in runs), default=0)


def _is_protected(tok: str) -> bool:
    """Spec numbers, pack quantities and dimensions are never treated as codes."""
    return bool(
        _SPEC_UNIT_TOKEN_RE.fullmatch(tok)
        or _QTY_TOKEN_RE.fullmatch(tok)
        or _DIMS_TOKEN_RE.fullmatch(tok)
    )


def _is_code_like(tok: str) -> bool:
    """Heuristic for internal SKU / reference codes (not model names).

    * hyphenated alphanumerics with a run of >= 3 digits: DY-BW840, HM-29060,
      NOWR-8864M, TB092-TB099 (but not QN-30, NY-86, 2-en-1);
    * compact alphanumerics of length >= 5 with a run of >= 3 digits and a
      letter run of at most 4: UTP114180, WL2605, BC2454BA, H5048, RF006
      (but not T800Ultra, iPhone15, 1400w, 30x45cm).
    """
    if _is_protected(tok):
        return False
    if "-" in tok:
        return any(c.isalpha() for c in tok) and bool(re.search(r"\d{3,}", tok))
    return bool(
        re.fullmatch(r"[a-z0-9]+", tok)
        and _is_mixed(tok)
        and len(tok) >= 5
        and re.search(r"\d{3,}", tok)
        and _max_alpha_run(tok) <= 4
    )


def _is_leading_code(tok: str) -> bool:
    """A reference code in first position: A003, A021, ETN27L, TGR01I, K4544.

    Short model names (T500, W26, F9, M10, X8) and glued words with a letter run
    longer than 3 (CoQ10, Vigor360) are kept.
    """
    if _is_protected(tok) or not re.fullmatch(r"[a-z0-9-]+", tok) or not _is_mixed(tok):
        return False
    if len(tok) < 4 or _max_alpha_run(tok) > 3:  # "coq10", "vigor360" are words
        return False
    return bool(
        re.search(r"\d{4,}", tok) or re.search(r"[a-z]0\d", tok) or re.search(r"\d[a-z]+$", tok)
    )


def _sku_token(sku: str | None) -> str | None:
    """The listing's own SKU, only if it is a single code-like token."""
    if not sku:
        return None
    tok = unicodedata.normalize("NFKC", str(sku)).strip().lower()
    if not tok or " " in tok or len(tok) < 4 or not _is_mixed(tok) or _is_protected(tok):
        return None
    return tok


_GLUED_BUNDLE_X_RE = re.compile(r"([a-záéíóúñ]{3,})x(\d{1,4}[a-z]*)")
_GLUED_LEADING_NUMBER_RE = re.compile(r"(\d{1,2})([a-záéíóúñ]{4,})")


def _split_glued(tok: str) -> list[str]:
    """Split glued pack notations: "combox2" -> "combo x2", "1perfume" -> "1 perfume"."""
    m = _GLUED_BUNDLE_X_RE.fullmatch(tok)
    if m:
        return [m.group(1), "x" + m.group(2)]
    m = _GLUED_LEADING_NUMBER_RE.fullmatch(tok)
    if m and not re.fullmatch(_MEASURE_UNITS, m.group(2)):
        return [m.group(1), m.group(2)]
    return [tok]


def _symbols_to_space(s: str) -> str:
    out = []
    for ch in s:
        cat = unicodedata.category(ch)
        if cat[0] in "LN" or cat == "Mn" or ch.isspace() or ch in _KEEP_PUNCT:
            out.append(ch)
        else:
            out.append(" ")
    return "".join(out)


def _clean_punctuation(s: str) -> str:
    s = re.sub(r"(?<!\d)[.,]|[.,](?!\d)", " ", s)  # keep 2.6 / 1,5
    s = re.sub(r"(?<![^\W_])-|-(?![^\W_])", " ", s)  # keep wi-fi / qn-30
    s = re.sub(r"(?<!\d)/|/(?!\d)", " ", s)  # keep 1/2
    s = re.sub(r"(?<!\d)%", " ", s)
    s = re.sub(r"\s*\++\s*", " + ", s)
    s = _WS_RE.sub(" ", s).strip()
    s = re.sub(r"^(?:\+\s*)+|(?:\s*\+)+$", "", s).strip()
    return s


def _base_text(title: str) -> str:
    """NFKC + supplier-prefix removal, original casing preserved."""
    s = unicodedata.normalize("NFKC", str(title)).replace("⁄", "/")
    s = _ZERO_WIDTH_RE.sub("", s)
    return _PREFIX_RE.sub("", s, count=1)


def normalize_title(title: str | None, *, sku: str | None = None) -> str:
    """Lowercase, NFKC, prefix/code/emoji/punctuation-free title (accents kept).

    ``sku`` (optional): the listing's own SKU; removed from the title only when
    it is a single code-like token (so SKUs such as "Shake" or "881" are kept).
    """
    if not title:
        return ""
    s = _base_text(title).lower()
    s = re.sub(r"(\d)\s*\*\s*(?=\d)", r"\1x", s)  # 30*30*30 -> 30x30x30
    s = _symbols_to_space(s)
    before_codes = s
    s = _REF_CODE_RE.sub(" ", s)

    tokens = [part for tok in s.split() for part in _split_glued(tok)]
    sku_tok = _sku_token(sku)
    kept: list[str] = []
    for i, raw_tok in enumerate(tokens):
        tok = raw_tok.strip(".,-/%")
        if tok and (
            tok == sku_tok
            or _is_code_like(tok)
            or (i == 0 and len(tokens) > 1 and _is_leading_code(tok))
        ):
            continue
        kept.append(raw_tok)
    cleaned = _clean_punctuation(" ".join(kept))
    if not cleaned:  # the title was only a code: keep it rather than lose it
        cleaned = _clean_punctuation(before_codes)
    return cleaned


# ══════════════════════════════ title signals ══════════════════════════════

_NOT_LETTER_AHEAD = r"(?![a-záéíóúñü])"

_DIMS_RE = re.compile(
    r"(?<![\w.,])(\d+(?:[.,]\d+)?)((?:\s*x\s*\d+(?:[.,]\d+)?){1,2})"
    r"(\s*(?:cm|mm|mts|mt|m))?" + _NOT_LETTER_AHEAD
)
_MEASURE_RE = re.compile(
    r"(?<![a-wyzñáéíóúü\d.,])(\d+(?:[.,]\d+)?)\s*(" + _MEASURE_UNITS + r")" + _NOT_LETTER_AHEAD
)
_MULTI_SIZE_RE = re.compile(r"(?<![\w.'&-])([2-6]xl|xxxl|xxl|xl|xs)(?![\w.'&-])")
_TALLA_RE = re.compile(
    r"\btallas?\s*:?\s*([2-6]xl|xxxl|xxl|xl|xs|s|m|l|[uú]nica|u|\d{1,2}(?:[.,]5)?)(?![\w])"
)
_SINGLE_SIZE_TOKENS = {"S", "M", "L"}

# ── colours ──
_COLOR_UNAMBIGUOUS = (
    r"negr[oa]s?|blanc[oa]s?|roj[oa]s?|azul(?:es)?|verdes?|amarill[oa]s?|morad[oa]s?"
    r"|violetas?|lilas?|gris(?:es)?|marr[oó]n(?:es)?|beige|dorad[oa]s?|platead[oa]s?"
    r"|fucsias?|turquesas?|celestes?|rosad[oa]s?|multicolor(?:es)?|transparentes?"
    r"|caqui|kaki|khaki|mostaza|terracota|black|white|pink|grey|gray|purple"
)
#: Words that are colours only in context ("color rosa") — otherwise they are
#: nouns: rosa (flower), vino (wine), crema (cream), café (coffee), oro/plata
#: (material), naranja (fruit), lavanda/menta (scent), coral (perfume name)…
_COLOR_AMBIGUOUS = (
    r"rosas?|oro|plata|vino|caf[eé]|naranjas?|cremas?|coral|menta|lavanda|champagne|champ[aá]n"
    r"|cobre|bronce|nude|chocolate|durazno|salm[oó]n|arena|hueso|perla|cereza|miel|marfil"
    r"|ocre|esmeralda|gold|silver|blue|red|green|tierra|camel|mora|uva"
)
_COLOR_MULTIWORD = (
    r"azul\s+(?:marino|oscuro|claro|cielo|rey|petr[oó]leo|turquesa|beb[eé])"
    r"|verde\s+(?:militar|oliva|menta|oscuro|claro|ne[oó]n|lim[oó]n|agua|esmeralda|botella)"
    r"|gris\s+(?:oscuro|claro|rat[oó]n)"
    r"|rosa\s+(?:palo|pastel|gold|claro|oscuro|chicle|viejo)"
    r"|palo\s+de\s+rosa|rose\s+gold|oro\s+rosa|vino\s+tinto|blanco\s+hueso|rojo\s+vino"
    r"|caf[eé]\s+(?:oscuro|claro)"
)
_COLOR_RE = re.compile(
    r"(?:\b(?:colou?r(?:es)?|tonos?)\s*:?\s*)?\b(?P<multi>" + _COLOR_MULTIWORD + r")\b"
    r"|\b(?:colou?r(?:es)?|tonos?)\s*:?\s*(?P<ctx>" + _COLOR_UNAMBIGUOUS + "|" + _COLOR_AMBIGUOUS + r")\b"
    r"|\b(?P<plain>" + _COLOR_UNAMBIGUOUS + r")\b"
)

# ── quantities ──
_COUNT_UNITS = r"(?:pcs|pzs|pz|piezas|pieza|und|unds|unid|unids|uds|ud|u|unidades|unidad|pares)"
_NO_MEASURE_AHEAD = r"(?!\s*" + _MEASURE_UNITS + _NOT_LETTER_AHEAD + r")"
_QTY_PROMO_RE = re.compile(r"(?<![\w.,])(\d{1,2})\s?x\s?(\d{1,2})(?![\w.,])")
_QTY_X_RE = re.compile(
    r"(?<![\w.,])x\s?(\d{1,4})(?![\d.,])" + _NO_MEASURE_AHEAD + r"(?:\s?" + _COUNT_UNITS + r"\b)?"
)
_BUNDLE_WORDS = r"(?:pack|paquete|set|kit|combo|juego|caja|blister|blíster|bolsa|lote|promo|oferta)"
_QTY_BUNDLE_RE = re.compile(
    r"\b" + _BUNDLE_WORDS + r"\s+((?:de\s+|x\s?|por\s+)?(\d{1,4}))(?![\d.,])"
    + _NO_MEASURE_AHEAD + r"(?!\s*en\b)(?:\s?" + _COUNT_UNITS + r"\b)?"
)
_QTY_UNITS_RE = re.compile(r"(?<![\w.,])(\d{1,4})\s*" + _COUNT_UNITS + r"\b")
_QTY_WORD_RE = re.compile(r"\b(du[oó]|tr[ií]o)\b")
_QTY_LEADING_RE = re.compile(r"^(\d{1,3})\s+(?!en\b|de\b|y\b|x\b)([a-záéíóúñü]+)")
#: Leading numbers followed by these nouns describe an attribute, not a pack.
_LEADING_NUMBER_ATTRIBUTES = {
    "niveles", "nivel", "pisos", "piso", "puertos", "puerto", "velocidades", "puestos",
    "cabezas", "funciones", "modos", "colores", "tonos", "capas", "cajones", "compartimentos",
    "divisiones", "años", "anos", "meses", "dias", "días", "horas", "grados", "pulgadas",
    "puntas", "cuerpos", "ruedas", "patas", "hojas", "servicios", "cavidades", "pasos",
    "posiciones", "boquillas", "cepillos", "velocidad", "canales", "lentes", "camaras", "cámaras",
}
_COMBO_WORD_RE = re.compile(r"\b(?:combo|kit|set|pack|paquete|du[oó]|tr[ií]o)\b")
_PLUS_BETWEEN_RE = re.compile(r"[^\W_]\s*\+\s*[^\W_]")


@dataclass
class TitleAnalysis:
    """Everything the hygiene pass needs from one title."""

    clean: str
    core: str
    signals: dict = field(default_factory=dict)


def fold_accents(s: str) -> str:
    """Remove diacritics (á->a, ñ->n, ü->u) — used for identity keys only."""
    decomposed = unicodedata.normalize("NFKD", s)
    return "".join(c for c in decomposed if unicodedata.category(c) != "Mn")


def _dedupe(seq: list[str]) -> list[str]:
    seen: set[str] = set()
    out = []
    for x in seq:
        if x not in seen:
            seen.add(x)
            out.append(x)
    return out


def _single_letter_sizes(base: str) -> list[str]:
    """Uppercase S/M/L as a clothing size (case-sensitive, original casing).

    Only when it is the last token, or followed by a colour word, and it is not
    preceded by a number ("2 L" is a volume) or part of "L-carnitina".
    """
    tokens = re.findall(r"[^\s]+", base)
    found = []
    for i, tok in enumerate(tokens):
        bare = tok.strip(".,;:()[]")
        if bare not in _SINGLE_SIZE_TOKENS or tok != bare:
            continue
        if i > 0 and re.fullmatch(r"\d+(?:[.,]\d+)?", tokens[i - 1]):
            continue
        is_last = i == len(tokens) - 1
        next_is_colour = (
            not is_last and re.fullmatch(_COLOR_UNAMBIGUOUS, tokens[i + 1].lower()) is not None
        )
        if is_last or next_is_colour:
            found.append(bare.lower())
    return found


def _find_quantity(norm: str) -> tuple[int | None, tuple[int, int] | None]:
    """Return (quantity, span to remove from the normalized title)."""
    for m in _QTY_PROMO_RE.finditer(norm):
        a, b = int(m.group(1)), int(m.group(2))
        if b < a <= 10:
            return a, m.span()
    m = _QTY_X_RE.search(norm)
    if m:
        return int(m.group(1)), m.span()
    m = _QTY_BUNDLE_RE.search(norm)
    if m:
        # keep the bundle word ("pack"), drop "de 4" / "x8pcs"
        return int(m.group(2)), (m.start(1), m.end())
    m = _QTY_UNITS_RE.search(norm)
    if m:
        return int(m.group(1)), m.span()
    m = _QTY_WORD_RE.search(norm)
    if m:
        return (2 if m.group(1).startswith("du") else 3), None
    m = _QTY_LEADING_RE.search(norm)
    if m:
        word = m.group(2)
        if word not in _LEADING_NUMBER_ATTRIBUTES and not re.fullmatch(_MEASURE_UNITS, word):
            return int(m.group(1)), m.span(1)
    return None, None


def _find_sizes(norm: str, base: str) -> tuple[list[str], list[tuple[int, int]], list[str]]:
    """Return (size tokens, spans in ``norm`` to remove, whole tokens to remove)."""
    tokens: list[tuple[int, str]] = []
    spans: list[tuple[int, int]] = []

    for m in _DIMS_RE.finditer(norm):
        first = float(m.group(1).replace(",", "."))
        rest = [float(x.replace(",", ".")) for x in re.findall(r"\d+(?:[.,]\d+)?", m.group(2))]
        has_unit = bool(m.group(3))
        if has_unit or len(rest) == 2 or (first >= 10 and rest[0] >= 10):
            tokens.append((m.start(), re.sub(r"\s+", "", m.group(0))))
            spans.append(m.span())

    def overlaps(a: int, b: int) -> bool:
        return any(a < e and s < b for s, e in spans)

    for m in _MEASURE_RE.finditer(norm):
        if overlaps(*m.span()):
            continue
        tokens.append((m.start(), re.sub(r"\s+", " ", m.group(0)).strip()))
        spans.append(m.span())

    for m in _TALLA_RE.finditer(norm):
        if overlaps(*m.span()):
            continue
        tokens.append((m.start(1), m.group(1)))
        spans.append(m.span())

    for m in _MULTI_SIZE_RE.finditer(norm):
        if overlaps(*m.span()):
            continue
        tokens.append((m.start(), m.group(1)))
        spans.append(m.span())

    single = [t for t in _single_letter_sizes(base) if t not in {tok for _, tok in tokens}]
    ordered = [tok for _, tok in sorted(tokens)] + single
    return _dedupe(ordered), spans, single


def _find_colors(norm: str) -> tuple[list[str], list[tuple[int, int]]]:
    colors, spans = [], []
    for m in _COLOR_RE.finditer(norm):
        value = m.group("multi") or m.group("ctx") or m.group("plain")
        colors.append(re.sub(r"\s+", " ", value))
        spans.append(m.span())
    return _dedupe(colors), spans


_CONNECTORS = {"de", "del", "con", "para", "en", "y", "x", "por", "a", "la", "el", "los", "las", "e", "o", "+", "-"}
#: A core made only of these words carries no product identity.
_BARE_CORE_WORDS = {
    "combo", "combos", "kit", "set", "pack", "paquete", "promo", "promocion", "oferta",
    "duo", "dúo", "trio", "trío", "juego", "caja", "lote", "unidad", "unidades", "und", "+",
}


def _strip_connectors(tokens: list[str]) -> list[str]:
    while tokens and tokens[-1] in _CONNECTORS:
        tokens.pop()
    while tokens and tokens[0] in _CONNECTORS:
        tokens.pop(0)
    return tokens


def analyze_title(title: str | None, *, sku: str | None = None) -> TitleAnalysis:
    """Compute clean title, identity core and variant signals in one pass."""
    empty_signals = {
        "quantity": None,
        "is_combo": False,
        "size_tokens": [],
        "color_tokens": [],
        "variant_tokens": [],
    }
    norm = normalize_title(title, sku=sku)
    if not norm:
        return TitleAnalysis(clean="", core="", signals=empty_signals)

    base = _base_text(title)
    quantity, qty_span = _find_quantity(norm)
    sizes, size_spans, single_sizes = _find_sizes(norm, base)
    colors, color_spans = _find_colors(norm)
    is_combo = bool(
        _COMBO_WORD_RE.search(norm)
        or _PLUS_BETWEEN_RE.search(norm)
        or (qty_span is not None and _QTY_PROMO_RE.fullmatch(norm[qty_span[0]:qty_span[1]]))
    )
    signals = {
        "quantity": quantity,
        "is_combo": is_combo,
        "size_tokens": sizes,
        "color_tokens": colors,
        "variant_tokens": _dedupe(sizes + colors),
    }

    # ── identity core: drop quantity / size / colour spans ──
    spans = list(size_spans) + list(color_spans)
    if qty_span:
        spans.append(qty_span)
    chars = list(norm)
    for s, e in spans:
        for i in range(s, e):
            chars[i] = " "
    core_tokens = "".join(chars).split()
    if single_sizes:
        # single-letter sizes are removed as whole tokens (last occurrence)
        for size in single_sizes:
            for i in range(len(core_tokens) - 1, -1, -1):
                if core_tokens[i] == size:
                    del core_tokens[i]
                    break
    core = _clean_punctuation(" ".join(_strip_connectors(core_tokens)))
    core = " ".join(_strip_connectors(core.split()))
    if not core or all(tok in _BARE_CORE_WORDS for tok in core.split()):
        # "combo 2" -> "combo" would merge unrelated listings: keep the clean title
        core = norm
    core = _WS_RE.sub(" ", fold_accents(core)).strip()
    return TitleAnalysis(clean=norm, core=core, signals=signals)


def extract_title_signals(title: str | None, *, sku: str | None = None) -> dict:
    """Structured variant signals of a title.

    Returns ``{quantity, is_combo, size_tokens, color_tokens, variant_tokens}``
    where ``variant_tokens`` is the ordered union of sizes and colours.
    """
    return analyze_title(title, sku=sku).signals


def title_core(title: str | None, *, sku: str | None = None) -> str:
    """Identity key: normalized title without quantity / size / colour tokens.

    Accent-folded (``audífonos`` == ``audifonos``) so that spelling variants of
    the same product collapse; this is the string to compare or embed.
    """
    return analyze_title(title, sku=sku).core
