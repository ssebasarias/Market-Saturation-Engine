"""Competencia por **marca o nombre propio** ``marca-v1``: cuántas identidades de proveedor venden el producto con el
mismo nombre (D-524; agente-marca, H-580…H-584, D-560…D-564; ``docs/evidencia/2026-09-28-competencia-marca.md``).

Why (H-540): 19 of 70 head candidates that the build gave as «1 supplier» are sold by 4–42 identities in Dropi, and
most are searched **by name**: Truly 28, Rainbow Light 9, Ceelike 6, Love Bombed 5, Ultrapods 21, G-Shock 5. Our copy
of the catalogue already has ≈ 90 % of those listings; the matching does not join them because the photo and the rest
of the title differ. ``concepto-v1`` counts the product *type* and misses brands (Truly 7 against 28).

What this module does, per PRODUCT cluster (pure functions + a thin DB layer):

1. **Name candidates** (:func:`phrase_candidates`): the title is split into tokens, and tokens glued by a hyphen or a
   dot form one unit («g-shock», «mini-shave», «ke-ma»). A unit is a *name* (:func:`word_class`) when it is not a
   Spanish word (:class:`Lexicon`: the words of the catalogue that the LibreOffice ``es_CO`` dictionary knows, plus
   English cognates of Spanish words such as «collagen» or «vitality»), not a noise, audience, colour or unit word, not
   a generic English product word («spray», «snack», «hair»), not a word of use («cólicos», «acuario»), has no digits
   (codes and measures) and has ≥ 4 letters. Candidates: every name unit, and every pair of adjacent units with at
   least one name («rainbow light», «love bombed»). Two Spanish words are a description, never a name
   (the owner's rule, 28 sep: a word of use or function never counts as a brand).
2. **Count** (:func:`assess`): the active sellable listings whose title contains the candidate, normalised,
   without accents and tolerant to hyphens and spaces (:func:`title_keys`: «G-SHOCK» = «g shock» = «gshock»),
   restricted to (a) **coherent** listings — bge-m3 title cosine ≥ ``tau`` to the cluster's representative: the same
   name on another product («Adidas Guo Chao» for «Chao Canas», «after shave» for «Mini-shave») does not count; the
   photo is not required —, (b) listings of the **same product type** (the type noun of the title, or the dominant one
   of the matches: «reloj Hello Kitty» does not compete with «Hello Kitty inflable») and (c) listings that also carry
   the product's **use** (:func:`concept_search.use_words`: a Stitch plush toy does not compete with a Stitch colic
   heat pack). ``brand_suppliers`` = distinct supplier
   identities (``supplier_groups`` ``sg-v2``), the cluster's own included; the candidate with most identities wins.
3. The API (``views/v2``) floors the level of the default list with it: ≥ ``floor_media`` identities → at least
   «media», ≥ ``floor_alta`` → «alta» (D-561, propuesta). Nothing of v1, ranking, ``sat-v1``, ``tipo-v1`` or
   ``concepto-v1`` changes; the command ``score_brand_competition`` writes only the ``brand_*`` columns (migration
   ``0032``).
"""

from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from .concept_search import (
    ACCESSORY_HEADS,
    GENERIC_ATTRS,
    GENERIC_HEADS,
    NOISE_WORDS,
    STOPWORDS,
    SYNONYM_GROUPS,
    USE_WORDS,
    fold,
    skeleton,
    stem,
    synonym_group,
    use_coverage,
    use_words,
    words,
)

BRAND_VERSION = "marca-v1"

BRAND_V1: dict = {
    "version": BRAND_VERSION,
    "df_max": 100,  # a single-word name is used by at most 100 identities (else a generic word or a mass brand)
    "min_letters": 4,  # a standalone name has at least 4 letters («nad», «vex» only in a pair; «ke» only glued)
    "min_compound": 4,  # a glued unit («g-shock») has at least 4 letters
    "tau": 0.65,  # bge-m3 title cosine of a matched listing to the representative (H-581)
    "max_span": 4,  # title keys: concatenations of up to 4 consecutive tokens
    "floor_media": 3,  # ≥ 3 identities with the name: the level is at least «media» (D-561)
    "floor_alta": 5,  # ≥ 5: at least «alta»
    "cognate_min_len": 7,  # English cognates of Spanish words are looked for from 7 letters («vitality»)
    "max_examples": 5,
    "noun_min_first": 5,  # a type noun opens the titles of ≥ 5 listings …
    "noun_min_share": 0.15,  # … and ≥ 15 % of the listings that use it (adjectives rarely open a title)
    "dominant_share": 0.5,  # a title without a type noun takes the type of ≥ 50 % of its typed matches
}

LEXICON_PATH = Path(__file__).with_name("data") / "marca-lexico-es.json"

# ── vocabulary ──────────────────────────────────────────────────────────────────
#: English words that describe a product (type, form, material, audience, marketing): never a name on their own. A
#: name may pair with one («rainbow light», «travel hair»). Folded.
EN_GENERIC = frozenset("""
bluetooth wireless smart watch band phone case cover charger cable power bank speaker headphones earbuds headset
spray serum gel cream oil lotion soap shampoo conditioner mask scrub balm butter lip lips nail nails skin face body
hair beard brush comb tooth teeth whitening care beauty makeup make cosmetic cosmetics glow matte glossy gloss
snack snacks food drink tea coffee protein whey vitamin vitamins supplement gummies gummy capsules caps tablets
powder liquid drops shot
bag bags backpack wallet belt cap hat shoes shoe sneakers boots shirt tshirt dress pants jeans jacket hoodie socks
bra underwear lingerie sexy
home house kitchen bath bathroom bed pillow blanket towel light lights lamp led neon fan air water fire ice
car auto bike moto sport sports fitness gym yoga training trainer run running
baby kids kid pet pets dog dogs cat cats toy toys game games play puzzle
man men woman women lady ladies girl girls boy boys unisex
love happy day night good fresh clean pure natural organic vegan keto detox slim fit
magic power energy active plus pro max ultra super mini mega premium deluxe luxury classic vintage style fashion
new original best top hot cool fast easy smart travel kit set pack box gift edition collection series
black white pink blue red green gold silver rose purple
one two three sleeping urban health repair nature care daily life world king queen baby royal
sweet golden candy trendy herbal zoom flex next under monster peach story ball secret glory amber born bond stronger
lure bleu wild dream dreams star stars moon sun sky blue ocean fruit berry cherry vanilla coco coconut honey milk
""".split())

#: Loanwords, fashion and cut words, ingredients and materials that the Spanish dictionary lacks and that describe what
#: a product is or does (the owner's rule, 28 sep: a word of use or function never counts as a brand). Reviewed on the
#: phrases that raised most levels in the ``cv2.8`` dry run (evidence §3). Folded.
FUNCTION_WORDS = frozenset("""
oversize oversized leggins leggings legging pantaloneta pantalonetas biker slider sliders splash crop panty panties
short shorts patineta patinetas pestanina pestañina suplex skinny plug plugs mouse seamless trucker tote print corset
stop tula tulas micelar plastilina gamer diadema satin licrado licrada licra roll palazzo selfie squishy complex
halloween montessori blazer blush bloom cloud dildo dildos vibrador jogger yogger boxer tanga cachetero jean jeans
overol bodysuit croptop hoodie sweater cardigan chaleco camibuso
perfumero perfumeros atomizador body mist
biotina inositol shilajit creatine creatina minoxidil niacinamida berberine berberina bisglicinato glicinato
colageno colagen moringa espirulina spirulina resveratrol melatonina omega keratina argan rosemary romero matcha
ashwagandha maca curcuma citrato quelato hialuronico retinol peptidos probiotico probioticos prebiotico
cuarzo amatista jade onix obsidiana turmalina chakras chakra
sachet sachets press puff puffs taser cleanse cleaner ginseng neru noel osito ositos capibara capibaras unicornio
dinosaurio sirena princesa
""".split())

#: Nouns whose other gender is another noun («bolsa» / «bolso», «gorra» / «gorro»): still type nouns.
GENDER_NOUNS = frozenset("""
bolsa bolsas bolso bolsos gorra gorras gorro gorros cesta cesto puerta puerto gato gata perro perra oso osa
muneco muneca munecos munecas pijama pijamas camisa camiseta camisetas manzana ramo rama palo pala plato plata
""".split())

#: Adjectival endings: never a type noun.
ADJECTIVE_ENDINGS = ("ivo", "iva", "ivos", "ivas", "oso", "osa", "osos", "osas", "ble", "bles")


def _other_gender(w: str) -> str | None:
    """«deportivo» → «deportiva», «cuadradas» → «cuadrados»; None when the word has no gender ending."""
    for a, b in (("os", "as"), ("as", "os"), ("o", "a"), ("a", "o")):
        if w.endswith(a) and len(w) > len(a) + 2:
            return w[: len(w) - len(a)] + b
    return None


#: Category words: they open titles but do not say which product it is («Suplemento Rainbow Light»).
CATEGORY_WORDS = frozenset("""
suplemento suplementos producto productos articulo articulos accesorio accesorios herramienta herramientas
multivitaminico multivitaminicos vitamina vitaminas
""".split())

#: Words that suppliers add to titles and that name nothing (private-product markers, labels, units).
BRAND_NOISE = frozenset("""
priv privado privada privados dropi dropicup cup invima imvima und unds uds ref referencia cod sku
caps cap tabs softgel softgels capsulas tabletas gramos
""".split())

#: Every word of :data:`concept_search.SYNONYM_GROUPS` (product nouns and their translations).
SYN_WORDS = frozenset(w for g in SYNONYM_GROUPS for p in g for w in words(p))
_GENERIC_STEMS = GENERIC_ATTRS | GENERIC_HEADS | ACCESSORY_HEADS


# ── Spanish lexicon (ordinary words) ─────────────────────────────────────────────
#: English → Spanish suffix rewrites on spelling skeletons (:func:`concept_search.skeleton`): «collagen» → colageno,
#: «magnesium» → magnesio, «peptide» → peptido, «vitality» → vitalidad, «caffeine» → cafeina.
COGNATE_REWRITES: tuple[tuple[str, str], ...] = (
    ("ium", "io"), ("ide", "ido"), ("ine", "ina"), ("in", "ina"), ("en", "eno"), ("iti", "idad"), ("ic", "ico"),
    ("ics", "icos"), ("tion", "cion"), ("sion", "sion"), ("ant", "ante"), ("ent", "ente"), ("ous", "oso"),
    ("ate", "ato"), ("ism", "ismo"), ("ist", "ista"), ("ite", "ita"), ("ol", "ol"), ("al", "al"), ("i", "ia"),
)


#: Spanish derivational endings: a word of ≥ 7 letters with one is an ordinary word even when the dictionary lacks it.
SPANISH_ENDINGS = ("able", "ables", "ible", "ibles", "cion", "ciones", "mente", "ador", "adora", "adoras", "adores",
                   "edor", "edora", "idor", "idora", "ante", "antes", "ente", "entes", "iente", "ientes", "ismo",
                   "ista", "istas", "oso", "osa", "osos", "osas", "ivo", "iva", "ivos", "ivas", "izado", "izada",
                   "terapia", "logia", "metro", "grafia", "ico", "ica", "icos", "icas")
#: Prefixes that glue to a Spanish word («multivitaminico», «portacuchillos», «antiarrugas»).
SPANISH_PREFIXES = ("multi", "mini", "super", "ultra", "anti", "auto", "micro", "nano", "extra", "semi", "hiper", "mega",
                    "maxi", "porta", "cubre", "limpia", "quita", "saca", "abre", "corta", "lava", "para", "sobre", "contra")


def cognate_forms(word: str) -> set[str]:
    """Spelling skeletons of the Spanish words an English word could be a cognate of («collagen» → {«colageno», …}).
    Pure."""
    s = skeleton(fold(word)).replace("th", "t")
    return {s[: len(s) - len(a)] + b for a, b in COGNATE_REWRITES if s.endswith(a) and len(s) > len(a) + 2}


def split_compound(w: str, is_word: Callable[[str], bool], min_head: int = 3, min_tail: int = 4) -> bool:
    """A prefix of :data:`SPANISH_PREFIXES` or a word glued to a word («multivitaminico», «rotomartillo»,
    «matacucarachas»): an ordinary compound, not a name. Pure."""
    for p in SPANISH_PREFIXES:
        if w.startswith(p) and len(w) - len(p) >= min_tail and is_word(w[len(p):]):
            return True
    return any(is_word(w[:i]) and is_word(w[i:]) for i in range(min_head, len(w) - min_tail + 1))


@dataclass
class Lexicon:
    """Ordinary words present in the catalogue: Spanish forms (folded), English cognates of Spanish words and
    compounds of Spanish words («multivitaminico»)."""

    spanish: frozenset = frozenset()
    cognates: frozenset = frozenset()
    compounds: frozenset = frozenset()
    skeletons: frozenset = frozenset()
    info: dict = field(default_factory=dict)

    @classmethod
    def of(cls, spanish: Iterable[str], cognates: Iterable[str] = (), compounds: Iterable[str] = (),
           info: dict | None = None) -> Lexicon:
        sp = frozenset(fold(w) for w in spanish)
        return cls(spanish=sp, cognates=frozenset(fold(w) for w in cognates),
                   compounds=frozenset(fold(w) for w in compounds),
                   skeletons=frozenset(skeleton(w) for w in sp), info=dict(info or {}))

    @classmethod
    def load(cls, path: str | Path | None = None) -> Lexicon:
        data = json.loads(Path(path or LEXICON_PATH).read_text(encoding="utf-8"))
        info = {k: v for k, v in data.items() if k not in ("spanish", "cognates", "compounds")}
        return cls.of(data.get("spanish", []), data.get("cognates", []), data.get("compounds", []), info)

    def is_spanish(self, w: str, min_cognate: int = BRAND_V1["cognate_min_len"]) -> bool:
        """A Spanish word of the lexicon, an English cognate of one, a word with a Spanish derivational ending that the
        dictionary lacks («armable», «reafirmante», «oxigenante») or a prefix glued to a Spanish word
        («multivitaminico», «portacuchillos»)."""
        if w in self.spanish or w in self.cognates or w in self.compounds:
            return True
        if len(w) >= 7 and w.endswith(SPANISH_ENDINGS):
            return True
        if len(w) >= 7 and split_compound(w, self.spanish.__contains__):
            return True
        return len(w) >= min_cognate and any(c in self.skeletons for c in cognate_forms(w))


# ── tokens, units and keys ─────────────────────────────────────────────────────
_TOKEN_RE = re.compile(r"[a-zñ0-9]+")
_GLUE = frozenset("-.'’´_")


def tokens(title: str | None) -> list[tuple[str, bool]]:
    """Folded tokens of a title and whether each is glued to the previous one by a single hyphen, dot or apostrophe
    («G-SHOCK» → [(g, False), (shock, True)]). Pure."""
    t = fold(title)
    out: list[tuple[str, bool]] = []
    end = None
    for m in _TOKEN_RE.finditer(t):
        sep = t[end:m.start()] if end is not None else ""
        out.append((m.group(), end is not None and len(sep) == 1 and sep in _GLUE))
        end = m.end()
    return out


@dataclass(frozen=True)
class Unit:
    key: str  # compact form: «gshock»
    surface: str  # as written (folded): «g-shock»
    parts: tuple[str, ...]


def units(title: str | None) -> list[Unit]:
    """Tokens with the glued ones merged: «Afeitadora Mini-shave» → afeitadora, mini-shave. Pure."""
    toks = tokens(title)
    out: list[Unit] = []
    i = 0
    while i < len(toks):
        j = i + 1
        while j < len(toks) and toks[j][1]:
            j += 1
        parts = tuple(w for w, _ in toks[i:j])
        out.append(Unit("".join(parts), "-".join(parts), parts))
        i = j
    return out


def title_keys(title: str | None, max_span: int = BRAND_V1["max_span"]) -> set[str]:
    """Every concatenation of 1 … ``max_span`` consecutive tokens: a name matches whatever its spacing or hyphens
    («G-SHOCK», «G SHOCK», «GSHOCK» all give «gshock»). Pure."""
    ws = [w for w, _ in tokens(title)]
    return {"".join(ws[i:j]) for i in range(len(ws)) for j in range(i + 1, min(len(ws), i + max_span) + 1)}


def word_class(w: str, lex: Lexicon, cfg: Mapping = BRAND_V1) -> str:
    """``code`` (digits), ``noise``, ``short``, ``use`` (a word of use: :data:`concept_search.USE_WORDS`),
    ``generic`` (English product word, synonym-group noun, generic attribute or head), ``es`` (Spanish or cognate) or
    ``name``. Pure."""
    if not w or any(ch.isdigit() for ch in w):
        return "code"
    if w in STOPWORDS or w in NOISE_WORDS or w in BRAND_NOISE:
        return "noise"
    if len(w) < int(cfg["min_letters"]):
        return "short"
    if w in USE_WORDS or (w.startswith("anti") and len(w) > 6):
        return "use"
    if w in EN_GENERIC or w in SYN_WORDS or w in FUNCTION_WORDS or stem(w) in _GENERIC_STEMS:
        return "generic"
    if lex.is_spanish(w, int(cfg["cognate_min_len"])):
        return "es"
    return "name"


def is_use_word(w: str, lex: Lexicon, cfg: Mapping = BRAND_V1) -> bool:
    """A use word must be an ordinary Spanish word or a word of use: «henna para cejas Perfect» keeps «cejas», not the
    brand-ish «perfect»; «chao canas home» keeps «canas», not the English «home». Pure."""
    return w not in EN_GENERIC and word_class(w, lex, cfg) in ("es", "use", "generic", "short")


def unit_class(u: Unit, lex: Lexicon, cfg: Mapping = BRAND_V1) -> str:
    """:func:`word_class` of a single word; a glued unit («g-shock», «ke-ma», «mini-shave») is a ``name`` when it has
    ≥ ``min_compound`` letters, no digits, is not itself a Spanish word and one of its parts is a name or all of them
    are short; ``use`` when a part is a word of use; ``es`` otherwise. Pure."""
    if len(u.parts) == 1:
        return word_class(u.parts[0], lex, cfg)
    if any(any(ch.isdigit() for ch in p) for p in u.parts):
        return "code"
    if len(u.key) < int(cfg["min_compound"]) or lex.is_spanish(u.key, int(cfg["cognate_min_len"])):
        return "es"
    cls = [word_class(p, lex, cfg) for p in u.parts]
    if "use" in cls:
        return "use"
    if "name" in cls or all(c == "short" for c in cls):
        return "name"
    return "es"


@dataclass(frozen=True)
class Candidate:
    key: str  # compact key matched against :func:`title_keys`
    display: str  # «rainbow light», «g-shock»
    n_units: int
    stems: frozenset  # stems of its words (the use guard ignores them)
    rank: int = 1  # tie-break: 2 = a pair of name/English words («rainbow light»), 1 = one name, 0 = Spanish + name

#: Head nouns of spare parts and accessories: a brand after «para» in such a title is the brand of the target device
#: («Inducido para rotomartillo Bosch», «Funda para iPhone»), not of the product.
PART_HEADS = ACCESSORY_HEADS | frozenset(stem(w) for w in """
inducido carbones escobillas rotor estator engranaje pinon repuesto bateria adaptador cabezal cuchilla manguera
rueda llanta pantalla carcasa vidrio templado
""".split())


def phrase_candidates(title: str | None, lex: Lexicon, cfg: Mapping = BRAND_V1) -> list[Candidate]:
    """Name candidates of a title: every ``name`` unit and every pair of adjacent units with at least one ``name``
    and no noise, code, short or use unit in it. In the title of a spare part or accessory (:data:`PART_HEADS`), the
    units after «para» are skipped. Pure."""
    us = units(title)
    cls = [unit_class(u, lex, cfg) for u in us]
    first = next((stem(u.key) for u, c in zip(us, cls) if c not in ("noise", "code", "short")), None)
    if first in PART_HEADS:
        cut = next((i for i, u in enumerate(us) if u.key in ("para", "compatible", "compatibles")), None)
        if cut is not None:
            us, cls = us[:cut], cls[:cut]
    out: dict[str, Candidate] = {}
    bad = ("noise", "code", "short", "use")
    for u, c in zip(us, cls):
        if c == "name" and u.key not in out:
            out[u.key] = Candidate(u.key, u.surface, 1, frozenset(stem(p) for p in u.parts), 1)
    for (u, cu), (v, cv) in zip(zip(us, cls), zip(us[1:], cls[1:])):
        if cu in bad or cv in bad or "name" not in (cu, cv):
            continue
        key = u.key + v.key
        if key not in out:
            # a name with an English partner word is one name («rainbow light», «love bombed»); with a Spanish word or
            # a product noun («peluche stitch», «gummies soursop») the name alone wins a tie
            partner = v if cu == "name" else u
            rank = 2 if (cu == cv == "name" or partner.key in EN_GENERIC) else 0
            out[key] = Candidate(key, f"{u.surface} {v.surface}", 2,
                                 frozenset(stem(p) for p in (*u.parts, *v.parts)), rank)
    return list(out.values())


# ── counting ─────────────────────────────────────────────────────────────────────
@dataclass
class BrandCatalog:
    """Active sellable listings (sorted product ids, supplier identities, titles), the postings of the candidate keys
    and the bge-m3 title vectors of the listings that may be counted (``vec_row`` = row → vector row, -1 = none)."""

    pids: np.ndarray
    identities: np.ndarray
    titles: list
    postings: dict  # key → sorted rows (int32)
    vectors: np.ndarray | None = None  # float16 (n, d), L2-normalised
    vec_row: np.ndarray | None = None
    first_count: Counter = field(default_factory=Counter)  # word → listings whose title opens with it
    word_count: Counter = field(default_factory=Counter)  # word → listings that use it
    _stems: dict = field(default_factory=dict)
    _types: dict = field(default_factory=dict)

    @classmethod
    def build(cls, pids: Sequence[int], identities: Sequence[int], titles: Sequence[str | None], keys: Iterable[str],
              max_span: int = BRAND_V1["max_span"]) -> BrandCatalog:
        want = set(keys)
        post: dict[str, list[int]] = defaultdict(list)
        first, used = Counter(), Counter()
        for row, t in enumerate(titles):
            ws = [w for w, _ in tokens(t)]
            for i in range(len(ws)):
                for j in range(i + 1, min(len(ws), i + max_span) + 1):
                    k = "".join(ws[i:j])
                    if k in want:
                        post[k].append(row)
            used.update(set(ws))
            f = next((w for w in ws if w.isalpha() and len(w) >= 3 and w not in STOPWORDS and w not in NOISE_WORDS
                      and w not in BRAND_NOISE), None)
            if f:
                first[f] += 1
        for k in post:
            post[k] = sorted(set(post[k]))
        return cls(pids=np.asarray(pids, dtype=np.int64), identities=np.asarray(identities, dtype=np.int64),
                   titles=list(titles), postings={k: np.asarray(v, dtype=np.int32) for k, v in post.items()},
                   first_count=first, word_count=used)

    def is_type_noun(self, w: str, lex: Lexicon, cfg: Mapping = BRAND_V1) -> bool:
        """A word that names a product type: an ordinary word (Spanish or generic) that opens the titles of at least
        ``noun_min_first`` listings and ``noun_min_share`` of those that use it (a noun: «reloj», «aceite», «juguete»;
        not an adjective: «cuadrado», «deportivo»), and not a category word («suplemento»)."""
        if w in CATEGORY_WORDS or w.endswith(ADJECTIVE_ENDINGS) or word_class(w, lex, cfg) not in ("es", "generic"):
            return False
        n = max(self.word_count.get(w, 1), 1)
        f = self.first_count.get(w, 0)
        if f < int(cfg["noun_min_first"]) or f < float(cfg["noun_min_share"]) * n:
            return False
        # an adjective inflects for gender: «deportivo» / «deportiva» (sneakers are «deportivos» in Colombia, so the
        # word also opens titles); a noun has one gender («reloj», «crema», «parrilla»)
        other = _other_gender(w)
        return other is None or w in GENDER_NOUNS or self.word_count.get(other, 0) < 0.25 * n

    def type_stems(self, title: str | None, lex: Lexicon, cfg: Mapping = BRAND_V1) -> frozenset:
        """Stems (with their synonym groups) of the type nouns of a title."""
        out = set()
        for w in words(title):
            if self.is_type_noun(w, lex, cfg):
                for alt in synonym_group((stem(w),)):
                    out.update(alt)
        return frozenset(out)

    def row_types(self, row: int, lex: Lexicon, cfg: Mapping = BRAND_V1) -> frozenset:
        t = self._types.get(row)
        if t is None:
            t = self._types[row] = self.type_stems(self.titles[row], lex, cfg)
        return t

    def rows(self, key: str) -> np.ndarray:
        return self.postings.get(key, np.zeros(0, dtype=np.int32))

    def df(self, key: str) -> int:
        r = self.rows(key)
        return int(len(np.unique(self.identities[r]))) if len(r) else 0

    def row_stems(self, row: int) -> set[str]:
        s = self._stems.get(row)
        if s is None:
            s = self._stems[row] = {stem(w) for w in words(self.titles[row])}
        return s

    def vector(self, row: int) -> np.ndarray | None:
        if self.vectors is None or self.vec_row is None:
            return None
        k = int(self.vec_row[row])
        return None if k < 0 else self.vectors[k]

    def set_vectors(self, rows: np.ndarray, mat: np.ndarray) -> None:
        """Vectors for ``rows`` (aligned), L2-normalised and stored as float16."""
        vr = np.full(len(self.pids), -1, dtype=np.int64)
        vr[np.asarray(rows, dtype=np.int64)] = np.arange(len(rows))
        norm = np.maximum(np.linalg.norm(mat, axis=1, keepdims=True), 1e-9)
        self.vectors = (mat / norm).astype(np.float16)
        self.vec_row = vr


@dataclass
class BrandResult:
    phrase: str | None
    key: str | None
    suppliers: int  # identities (own included) of the coherent listings with the name and the product's use
    listings: int
    lexical_suppliers: int  # identities of every listing with the name (own included)
    coherent_suppliers: int  # identities of the coherent listings, before the type and use guards
    use_words: list = field(default_factory=list)
    use_needed: list = field(default_factory=list)
    no_vector: int = 0  # matched listings of other identities without a title vector (not counted)
    rep_vector: bool = True
    candidates: list = field(default_factory=list)  # [{phrase, suppliers, coherent, lexical}]
    examples: list = field(default_factory=list)  # [{product_id, identity, cos}]
    rows: np.ndarray = field(default_factory=lambda: np.zeros(0, dtype=np.int32))
    typed_suppliers: int = 0  # identities after the type guard (before the use guard)
    product_types: list = field(default_factory=list)  # type-noun stems of the title the counted listings must share
    use_blocked: bool = False  # the use guard kept the count below the «media» floor that the typed listings reach
    type_blocked: bool = False  # the type guard kept it below the floor that the coherent listings reach


def assess(titles: Sequence[str | None], own_rows: Sequence[int], cat: BrandCatalog, lex: Lexicon,
           rep_vec: np.ndarray | None, cfg: Mapping = BRAND_V1) -> BrandResult | None:
    """The name of a cluster (candidates of the first of its first two titles with any; see
    :func:`phrase_candidates`) and how many identities sell it. The use words come from that title or, when it has
    none, from the next title that has (``titles`` may go on with the members' titles). None when the titles have no
    name candidate. Pure (over the catalogue)."""
    title, cands = None, []
    for t in list(titles)[:2]:
        cands = phrase_candidates(t, lex, cfg)
        if cands:
            title = t
            break
    if not cands:
        return None
    use: list[str] = []
    for t in [title, *titles]:  # the title with the name, then the others (members: the same product)
        use = [u for u in use_words(t) if is_use_word(u, lex, cfg)]
        if use:
            break
    types = cat.type_stems(title, lex, cfg)
    own = np.asarray(sorted({int(r) for r in own_rows}), dtype=np.int32)
    own_ids = {int(x) for x in cat.identities[own]} if len(own) else set()
    tau = float(cfg["tau"])
    scored = []
    for c in cands:
        rows = cat.rows(c.key)
        lex_ids = {int(x) for x in cat.identities[rows]} if len(rows) else set()
        if len(lex_ids) > int(cfg["df_max"]):
            continue  # used by too many identities: a generic word or a mass brand, not the name of one product
        own_arr = np.fromiter(own_ids, dtype=np.int64, count=len(own_ids))
        others = rows[~np.isin(cat.identities[rows], own_arr)] if len(rows) else rows
        coherent, no_vec, sims = [], 0, {}
        if len(others) and rep_vec is not None and cat.vec_row is not None:
            vr = cat.vec_row[others]
            has = vr >= 0
            no_vec = int((~has).sum())
            if has.any():
                cos = cat.vectors[vr[has]].astype(np.float32) @ rep_vec
                for r, x in zip(others[has], cos):
                    if x >= tau:
                        coherent.append(int(r))
                        sims[int(r)] = float(x)
        # type guard (the «gancho»): a listing with its own product type that is not this product's type sells
        # another product with the same name («reloj Hello Kitty» for «Hello Kitty inflable», «parrilla Gixxer» for
        # «caliper Gixxer»); a listing without a type noun («RAINBOW LIGHT MEN X 3») is the named product itself
        ptypes = types - c.stems
        if not ptypes:
            # a title without a type noun («G-SHOCK CUADRADO DEPORTIVO», «RAINBOW LIGHT»): the product type is the
            # dominant one among the matches (watches for G-Shock); a name spread over many types («capibara»: bags,
            # bottles, umbrellas) is a design, and only its untyped listings count
            # one type per listing (the smallest stem of its type set: deterministic)
            tc = Counter(t for r in coherent for t in {min(cat.row_types(r, lex, cfg) - c.stems, default=None)} if t)
            n_typed = sum(tc.values())
            if n_typed:
                top, k = tc.most_common(1)[0]
                if k >= float(cfg["dominant_share"]) * n_typed:
                    ptypes = frozenset(synonym_group((top,))[0]) | {top}
                else:
                    ptypes = frozenset({"<none>"})  # no type shared: only untyped listings count
        typed = [r for r in coherent if not ptypes or not (cat.row_types(r, lex, cfg) - c.stems)
                 or (cat.row_types(r, lex, cfg) & ptypes)]
        need, kept = use_coverage(use, c.stems, typed, cat.row_stems)
        coh_ids = own_ids | {int(cat.identities[r]) for r in coherent}
        typed_ids = own_ids | {int(cat.identities[r]) for r in typed}
        kept_ids = own_ids | {int(cat.identities[r]) for r in kept}
        scored.append((len(kept_ids), c.rank, -len(rows), c, kept, len(coh_ids), len(lex_ids | own_ids), need,
                       no_vec, sims, len(typed_ids), sorted(ptypes)))
    if not scored:
        return None
    scored.sort(key=lambda x: (x[0], x[1], x[2]), reverse=True)
    n, _, _, c, kept, n_coh, n_lex, need, no_vec, sims, n_typed, ptypes = scored[0]
    kept_rows = np.union1d(np.asarray(kept, dtype=np.int32), own).astype(np.int32)
    ex, seen = [], set(own_ids)
    for r in sorted(kept, key=lambda r: -sims.get(r, 0.0)):
        i = int(cat.identities[r])
        if i in seen:
            continue
        seen.add(i)
        ex.append({"product_id": int(cat.pids[r]), "identity": i, "cos": round(sims.get(r, 0.0), 3)})
        if len(ex) >= int(cfg["max_examples"]):
            break
    return BrandResult(
        phrase=c.display, key=c.key, suppliers=n, listings=int(len(kept_rows)), lexical_suppliers=n_lex,
        coherent_suppliers=n_coh, use_words=use, use_needed=need, no_vector=no_vec, rep_vector=rep_vec is not None,
        candidates=[{"phrase": x[3].display, "suppliers": x[0], "coherent": x[5], "lexical": x[6]} for x in scored[:6]],
        examples=ex, rows=kept_rows, typed_suppliers=n_typed, product_types=ptypes,
        use_blocked=bool(need) and n_typed >= int(cfg["floor_media"]) > n,
        type_blocked=n_coh >= int(cfg["floor_media"]) > n_typed)


def level_floor(suppliers: int | None, cfg: Mapping = BRAND_V1) -> str | None:
    """The lowest saturation level a cluster can have with ``suppliers`` identities selling its name: «alta» from
    ``floor_alta``, «media» from ``floor_media``, else None (no floor). Pure."""
    if suppliers is None:
        return None
    if suppliers >= int(cfg["floor_alta"]):
        return "alta"
    if suppliers >= int(cfg["floor_media"]):
        return "media"
    return None


# ── DB layer ─────────────────────────────────────────────────────────────────────
BRAND_FIELDS = ["brand_phrase", "brand_suppliers", "brand_listings", "brand_version", "brand_breakdown"]


def _rows(sql: str, params: list | None = None) -> list[tuple]:
    from django.db import connection

    with connection.cursor() as cur:
        cur.execute(sql, params or [])
        return cur.fetchall()


def load_catalog_rows(identity_version: str | None) -> tuple[np.ndarray, np.ndarray, list[str]]:
    """Every active sellable listing with a supplier (today's catalogue), sorted by product id, with its supplier
    identity (``identity_version``; None = accounts) and title."""
    from saturation_engine.services import supplier_identity as si
    from saturation_engine.services.clustering_v2.data import map_identities
    from saturation_engine.services.saturation_metrics import ELIGIBLE_LISTING_KINDS

    rows = _rows("""SELECT product_id, supplier_id, COALESCE(title, '') FROM products
                    WHERE is_active AND listing_kind = ANY(%s) AND supplier_id IS NOT NULL ORDER BY product_id""",
                 [list(ELIGIBLE_LISTING_KINDS)])
    pids = np.array([r[0] for r in rows], dtype=np.int64)
    sup = np.array([r[1] for r in rows], dtype=np.int64)
    group_of = si.load_group_map(identity_version) if identity_version else {}
    return pids, map_identities(sup, group_of), [r[2] for r in rows]


def fetch_title_vectors(pids: Sequence[int], chunk: int = 8192) -> tuple[np.ndarray, np.ndarray]:
    """bge-m3 title vectors (``product_title_embeddings.emb_bge``) of ``pids``: (ids found, float32 matrix)."""
    from saturation_engine.services.retrieval import fetch_vectors

    pids = sorted({int(p) for p in pids})
    ids_parts, mats = [], []
    for a in range(0, len(pids), chunk):
        ids, m = fetch_vectors("SELECT product_id, emb_bge FROM product_title_embeddings WHERE emb_bge IS NOT NULL "
                               "AND product_id = ANY(%s) ORDER BY product_id", [pids[a:a + chunk]], 1024)
        if len(ids):
            ids_parts.append(np.asarray(ids, dtype=np.int64))
            mats.append(m.astype(np.float16))
    if not ids_parts:
        return np.zeros(0, dtype=np.int64), np.zeros((0, 1024), dtype=np.float16)
    return np.concatenate(ids_parts), np.concatenate(mats)


@dataclass
class BrandRun:
    build: str
    cfg: dict
    identity_version: str | None
    results: dict  # cluster_id → {"phrase", "suppliers", "listings", "breakdown"} (phrase None = no name)
    info: dict


def measure_targets(targets: Mapping[int, tuple[list, list[int], int | None]], cfg: Mapping = BRAND_V1, *,
                    identity_version: str | None, lexicon: Lexicon | None = None, catalog=None,
                    row_cluster: Mapping[int, int] | None = None, progress=None) -> tuple[dict, dict]:
    """Brand competition of arbitrary targets ``{id: (titles, own product ids, representative product id)}`` over
    today's catalogue (clusters or single listings: the probe validation uses the latter). Returns ``({id: result
    dict}, info)``. Read-only. Memory: the catalogue (≈ 230k titles), the postings of the candidate keys and the title
    vectors of the listings they match (float16)."""
    import time as _time

    say = progress or (lambda msg: None)
    t0 = _time.monotonic()
    lex = lexicon or Lexicon.load()
    pids, idents, titles = catalog if catalog is not None else load_catalog_rows(identity_version)
    say(f"catálogo: {len(pids):,} listados ({_time.monotonic() - t0:.0f} s)")
    cands_of: dict[int, list[Candidate]] = {}
    keys: set[str] = set()
    for tid, (tts, _, _) in targets.items():
        cs = []
        for t in list(tts)[:2]:
            cs = phrase_candidates(t, lex, cfg)
            if cs:
                break
        cands_of[tid] = cs
        keys |= {c.key for c in cs}
    cat = BrandCatalog.build(pids, idents, titles, keys, int(cfg["max_span"]))
    say(f"candidatos: {sum(1 for c in cands_of.values() if c):,} con nombre, {len(keys):,} claves "
        f"({_time.monotonic() - t0:.0f} s)")
    # vectors: every listing matched by a key with ≤ df_max identities, and the representatives / own listings
    need = set()
    for k, r in cat.postings.items():
        if len(np.unique(idents[r])) <= int(cfg["df_max"]):
            need.update(int(x) for x in r)
    pos_of = {int(p): i for i, p in enumerate(pids)}
    for _, own, rep in targets.values():
        need.update(pos_of[int(p)] for p in own if int(p) in pos_of)
    extra = sorted({int(rep) for _, _, rep in targets.values() if rep is not None and int(rep) not in pos_of})
    ids, mat = fetch_title_vectors([int(pids[r]) for r in need] + extra)
    in_cat = np.isin(ids, pids)
    rows = np.searchsorted(pids, ids[in_cat])
    cat.set_vectors(rows, mat[in_cat])
    ext = {int(i): m.astype(np.float32) for i, m in zip(ids[~in_cat], mat[~in_cat])}
    say(f"vectores: {int(in_cat.sum()):,} del catálogo + {len(ext):,} fuera ({_time.monotonic() - t0:.0f} s)")
    out = {}
    for n_done, (tid, (tts, own, rep)) in enumerate(targets.items(), 1):
        own_rows = [pos_of[int(p)] for p in own if int(p) in pos_of]
        rep_vec = None
        if rep is not None:
            if int(rep) in pos_of:
                v = cat.vector(pos_of[int(rep)])
                rep_vec = None if v is None else v.astype(np.float32)
            else:
                rep_vec = ext.get(int(rep))
        if rep_vec is None:
            vs = [cat.vector(r) for r in own_rows]
            vs = [v.astype(np.float32) for v in vs if v is not None]
            if vs:
                c = np.mean(vs, axis=0)
                rep_vec = c / max(float(np.linalg.norm(c)), 1e-9)
        res = assess(tts, own_rows, cat, lex, rep_vec, cfg) if cands_of.get(tid) else None
        out[tid] = _result_dict(res, cat, row_cluster)
        if n_done % 20000 == 0:
            say(f"{n_done:,}/{len(targets):,} ({_time.monotonic() - t0:.0f} s)")
    info = {"listings": int(len(pids)), "keys": len(keys), "vectors": int(in_cat.sum()),
            "lexicon": lex.info, "identity_version": identity_version,
            "timing_s": round(_time.monotonic() - t0, 1)}
    return out, info


def _result_dict(res: BrandResult | None, cat: BrandCatalog, row_cluster: Mapping[int, int] | None) -> dict:
    if res is None:
        return {"phrase": None, "suppliers": None, "listings": None, "breakdown": {"name": False}}
    clusters = None
    if row_cluster is not None:
        clusters = len({row_cluster.get(int(cat.pids[r])) for r in res.rows} - {None})
    bd = {
        "name": True, "key": res.key, "lexical_suppliers": res.lexical_suppliers,
        "coherent_suppliers": res.coherent_suppliers, "typed_suppliers": res.typed_suppliers,
        "product_types": res.product_types, "use_words": res.use_words, "use_needed": res.use_needed,
        "use_blocked": res.use_blocked, "type_blocked": res.type_blocked, "no_vector": res.no_vector,
        "rep_vector": res.rep_vector,
        "clusters": clusters, "candidates": res.candidates, "examples": res.examples,
    }
    return {"phrase": res.phrase, "suppliers": res.suppliers, "listings": res.listings, "breakdown": bd}


def query_clusters(build: str, scope: str = "gate") -> list[int]:
    """Winners to measure: ``gate`` = through the value gate (the four best levels of the default list, D-530);
    ``explorer`` = every cluster the explorer scored; ``all`` = every winner of the build."""
    cond = {"gate": "w.gate_passed", "explorer": "w.explorer_version IS NOT NULL", "all": "TRUE"}[scope]
    return [int(c) for (c,) in _rows(
        f"SELECT w.cluster_id FROM winners_v2 w WHERE w.build_version = %s AND {cond} ORDER BY w.cluster_id", [build])]


def measure(build: str, cfg: Mapping = BRAND_V1, *, clusters: Sequence[int], identity_version: str | None,
            lexicon: Lexicon | None = None, progress=None) -> BrandRun:
    """``marca-v1`` of each cluster (its canonical and representative titles, its PRODUCT members) over today's
    catalogue. Read-only."""
    want = sorted({int(c) for c in clusters})
    info_rows = _rows("""SELECT c.cluster_id, c.canonical_title, p.title, c.representative_product_id
                         FROM clusters_v2 c LEFT JOIN products p ON p.product_id = c.representative_product_id
                         WHERE c.cluster_id = ANY(%s)""", [want])
    mem = _rows("SELECT product_id, cluster_id FROM cluster_membership_v2 WHERE build_version = %s "
                "AND level = 'PRODUCT'", [build])
    members: dict[int, list[int]] = defaultdict(list)
    row_cluster: dict[int, int] = {}
    wset = set(want)
    for p, c in mem:
        row_cluster[int(p)] = int(c)
        if int(c) in wset:
            members[int(c)].append(int(p))
    targets = {}
    title_of = dict(_rows("SELECT product_id, COALESCE(title, '') FROM products WHERE product_id = ANY(%s)",
                          [[p for ps in members.values() for p in ps]])) if members else {}
    for cid, ct, rt, rep in info_rows:
        # the representative's own title first (the name as a supplier wrote it), then the canonical one; the members'
        # titles only lend their use words («… Colic» in a member of «bolsa de agua caliente con diseño stitch»)
        titles = [t for t in (rt, ct) if t]
        titles += [title_of[p] for p in members.get(int(cid), []) if title_of.get(p) and p != rep][:20]
        targets[int(cid)] = (titles, members.get(int(cid), []), rep)
    results, info = measure_targets(targets, cfg, identity_version=identity_version, lexicon=lexicon,
                                    row_cluster=row_cluster, progress=progress)
    info["measured"] = len(results)
    return BrandRun(build=build, cfg=dict(cfg), identity_version=identity_version, results=results, info=info)


def example_titles(pids: Sequence[int]) -> dict[int, str]:
    if not pids:
        return {}
    return {int(p): t for p, t in _rows("SELECT product_id, title FROM products WHERE product_id = ANY(%s)",
                                        [[int(x) for x in pids]])}


def persist(build: str, run: BrandRun, *, batch_size: int = 2000) -> dict:
    """Write ``BRAND_FIELDS`` of the measured winners (only those columns). Winners of the build not measured get them
    NULL (a stale value of an earlier run must not survive): the command is idempotent."""
    from django.db import transaction

    from saturation_engine.models import WinnerV2

    titles = example_titles([e["product_id"] for r in run.results.values()
                             for e in (r["breakdown"].get("examples") or [])])
    written = cleared = 0
    with transaction.atomic():
        objs = list(WinnerV2.objects.filter(build_version=build).only("id", "cluster_id", *BRAND_FIELDS))
        dirty = []
        for w in objs:
            r = run.results.get(w.cluster_id)
            if r is None:
                if w.brand_version is not None:
                    for f in BRAND_FIELDS:
                        setattr(w, f, None)
                    dirty.append(w)
                    cleared += 1
                continue
            bd = dict(r["breakdown"])
            if bd.get("examples"):
                bd["examples"] = [{**e, "title": titles.get(e["product_id"])} for e in bd["examples"]]
            w.brand_phrase = (r["phrase"] or None) and str(r["phrase"])[:64]
            w.brand_suppliers = r["suppliers"]
            w.brand_listings = r["listings"]
            w.brand_version = run.cfg["version"]
            w.brand_breakdown = bd
            dirty.append(w)
            written += 1
        WinnerV2.objects.bulk_update(dirty, BRAND_FIELDS, batch_size=batch_size)
    return {"written": written, "cleared": cleared}


def clear(build: str) -> int:
    from saturation_engine.models import WinnerV2

    return WinnerV2.objects.filter(build_version=build).exclude(brand_version=None).update(
        **{f: None for f in BRAND_FIELDS})


def summarize(run: BrandRun, *, levels: Mapping[int, str] | None = None,
              n_suppliers: Mapping[int, int] | None = None) -> dict:
    """Clusters with a name, identities per bucket, the use guard, and (with ``levels``: the level of the default list
    without the brand) how many would change level."""
    res = run.results
    named = [c for c, r in res.items() if r["phrase"]]
    buckets = Counter()
    for c in named:
        n = res[c]["suppliers"] or 0
        buckets["1" if n <= 1 else "2" if n == 2 else "3-4" if n <= 4 else "5-12" if n <= 12 else ">12"] += 1
    out = {"info": run.info, "measured": len(res), "with_name": len(named),
           "suppliers": {k: buckets.get(k, 0) for k in ("1", "2", "3-4", "5-12", ">12")},
           "use_blocked": sum(1 for c in named if res[c]["breakdown"].get("use_blocked")),
           "type_blocked": sum(1 for c in named if res[c]["breakdown"].get("type_blocked")),
           "no_rep_vector": sum(1 for c in named if not res[c]["breakdown"].get("rep_vector", True))}
    if levels is not None:
        order = ("muy_baja", "baja", "media", "alta", "descartable")
        rank = {k: i for i, k in enumerate(order)}
        moves = Counter()
        for c in named:
            lv = levels.get(c)
            fl = level_floor(res[c]["suppliers"], run.cfg)
            if lv is None or fl is None or lv == "descartable" or rank[fl] <= rank[lv]:
                continue
            moves[f"{lv}->{fl}"] += 1
        out["level_moves"] = dict(sorted(moves.items()))
        out["level_moves_total"] = sum(moves.values())
        if n_suppliers is not None:
            low = [c for c in named if (n_suppliers.get(c) or 0) <= 2 and levels.get(c) in ("muy_baja", "baja")]
            out["protected_low_k"] = {
                "use": sum(1 for c in low if res[c]["breakdown"].get("use_blocked")),
                "type": sum(1 for c in low if res[c]["breakdown"].get("type_blocked")),
                "any": sum(1 for c in low if res[c]["breakdown"].get("use_blocked")
                           or res[c]["breakdown"].get("type_blocked")),
            }
    return out
