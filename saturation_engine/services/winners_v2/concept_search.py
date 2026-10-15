"""Competencia por **concepto** ``concepto-v1``: cuántas identidades de proveedor venden lo que un dropshipper buscaría
(D-518 (1), D-535; agente-concepto, H-560…H-564, D-540…D-544; ``docs/winners-v2.md`` §16).

Why (research 07, H-556): a dropshipper does not look at our clusters. He types the **concept** in Dropi's search box
(«pasta dental hidroxiapatita», «cojín coxis», «irrigador oral») and counts the suppliers that sell it. The
hydroxyapatite toothpaste that the list showed as «1 supplier, 96 %» is sold by 13 identities spread over 12 clusters;
the oral irrigator by 143. ``tipo-v1`` (head noun + bge ball) misses synonyms («bra» vs «brasier») and English or
brand-first titles; the over-partition (H-530: 44 % of clusters have copies outside) makes the per-cluster count an
underestimate. A false hero costs the dropshipper a 0.5–2 M COP test (H-555).

What this module does, per candidate PRODUCT cluster (pure functions + a thin DB layer):

1. **Search index** (:class:`SearchIndex`) over every active sellable listing of the catalogue (not only the build):
   folded title words reduced to a *stem* (:func:`stem`: accents, h/y/z/v/k spellings, doubled letters, plural and
   gender endings) with an inverted index. A query term also matches spelling variants (edit distance 1–2 on long
   stems), truncations («hydroxyap») and compounds («nanohidroxiapatita») (:meth:`SearchIndex.expand`). No text index
   exists in ``mse_dev`` (no ``pg_trgm``) and building one would be a heavy write on a shared DB: the in-memory index
   takes seconds.
2. **Concept terms** (:func:`derive_concept`): from the cluster's titles, clean brand-ish/code/noise words («Dropi
   Cup», units, colours, marketing words), map synonyms and translations (:data:`SYNONYM_GROUPS`: bra ↔ brasier ↔
   sostén, pasta ↔ crema dental ↔ toothpaste, cojín ↔ almohada …), take the **product noun** and the **hook
   attribute** (the word that makes it *this* product) and write 2–4 display queries («pasta dental hidroxiapatita»,
   «crema dental hydroxyapatite», «hidroxiapatita»). An optional LLM step can propose the terms instead
   (``method="llm"``); the counting is the same.
3. **Count** (:func:`count_concept`): listings matching the concept (noun ∧ hook, or the hook alone when it implies the
   noun) plus the cluster's own listings; optionally only the hits whose bge-m3 title vector is close enough to the
   cluster's (same concept, not just a shared word). ``concept_suppliers`` = distinct supplier identities
   (``supplier_groups`` ``sg-v2``).

Nothing of v1, ranking, ``sat-v1`` or ``tipo-v1`` changes; the command ``score_concept_competition`` writes only the
``concept_*`` columns of ``winners_v2`` (migration ``0028``).
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field

import numpy as np

CONCEPT_VERSION = "concepto-v1.1"  # v1.1 (agente-marca): «bolsa» ≠ «bolso», vetos de sinónimos, guarda de uso

#: Levels by the identities selling the concept (D-537 ``conc``: ≤ 3 → 1; 4–6 → 0.6; 7–12 → 0.3; > 12 → 0).
LEVEL_LOW, LEVEL_MID, LEVEL_HIGH, LEVEL_SATURATED = "low", "mid", "high", "saturated"
LEVELS = (LEVEL_LOW, LEVEL_MID, LEVEL_HIGH, LEVEL_SATURATED)
LEVEL_LABELS = {LEVEL_LOW: "≤ 3", LEVEL_MID: "4–6", LEVEL_HIGH: "7–12", LEVEL_SATURATED: "> 12"}
#: ``conc`` component of ``hero-v1`` (D-537) per level.
LEVEL_WEIGHT = {LEVEL_LOW: 1.0, LEVEL_MID: 0.6, LEVEL_HIGH: 0.3, LEVEL_SATURATED: 0.0}

CONCEPT_V1: dict = {
    "version": CONCEPT_VERSION,
    "low_max": 3,
    "mid_max": 6,
    "high_max": 12,
}


def level_of(n: int | None, cfg: Mapping = CONCEPT_V1) -> str | None:
    if n is None:
        return None
    if n <= int(cfg["low_max"]):
        return LEVEL_LOW
    if n <= int(cfg["mid_max"]):
        return LEVEL_MID
    if n <= int(cfg["high_max"]):
        return LEVEL_HIGH
    return LEVEL_SATURATED


# ── text normalisation ───────────────────────────────────────────────────────
_WORD_RE = re.compile(r"[a-zñ0-9]+")


def fold(text: str | None) -> str:
    """Lowercase, accents removed (``ñ`` kept)."""
    text = (text or "").lower().replace("ñ", "\x00")
    text = "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))
    return text.replace("\x00", "ñ")


def words(title: str | None) -> list[str]:
    return _WORD_RE.findall(fold(title))


_SKEL_SUBS = (("ph", "f"), ("ñ", "n"), ("y", "i"), ("z", "s"), ("v", "b"), ("k", "c"), ("w", "u"))


def skeleton(word: str) -> str:
    """Spelling skeleton of a folded word: ph→f, y→i, z→s, v→b, k→c, w→u, doubled letters collapsed. «hydroxyapatite»
    and «hidroxiapatita» → «hidroxiapatite» / «hidroxiapatita». The h is kept: dropping it maps English «hair» to
    «air» and «shampoo» away from «champú» anyway (a synonym). Pure."""
    w = word
    for a, b in _SKEL_SUBS:
        w = w.replace(a, b)
    return re.sub(r"(.)\1+", r"\1", w)


#: Words whose masculine and feminine name different products: the gender vowel is kept so that they do not merge
#: with a synonym group of the other gender (agente-marca, 28 sep): «bolsa» de agua caliente, térmica o de gel is
#: not a «bolso» (the cartera/bolso group counted handbags for a colic hot-water bag, 1941117); «medio» (half, size)
#: is not «medias» (socks).
KEEP_GENDER = frozenset({"bolsa", "medio"})


def stem(word: str) -> str:
    """Skeleton without plural and gender endings: «térmicas» / «térmico» → «termic», «reafirmantes» → «reafirmant»,
    «medias» → «medi». Numbers and words of ≤ 3 letters are kept as they are; the words of :data:`KEEP_GENDER` keep
    their gender vowel («bolsas» → «bolsa», «bolso» → «bols»). Pure."""
    w = skeleton(word)
    if len(w) <= 3 or w.isdigit():
        return w
    if len(w) > 4 and w.endswith("es") and w[-3] not in "aeiou":
        w = w[:-2]
    elif w.endswith("s"):
        w = w[:-1]
    if w in _KEEP_GENDER_SK:
        return w
    if len(w) >= 5 and w[-1] in "aeiou":
        w = w[:-1]
    return w


_KEEP_GENDER_SK = frozenset(skeleton(w) for w in KEEP_GENDER)


#: Adjective prefixes glued to a word («nanohidroxiapatita», «minicargador»): the rest is the searchable word.
ADJ_PREFIXES = ("nano", "micro", "mini", "multi", "anti", "super", "ultra", "bio", "eco", "mega", "maxi", "hiper",
                "extra", "semi")


def fuzzy_limit(n: int) -> int:
    """Edits tolerated between two stems of ``n`` letters: 1 up to 10, 2 up to 13, 3 from 14."""
    return 1 if n <= 10 else 2 if n <= 13 else 3


def split_prefix(s: str, known: Mapping[str, int] | None = None, min_rest: int = 6) -> str | None:
    """The word inside an adjective-prefixed stem («nanohidroxiapatit» → «hidroxiapatit»), or None. With ``known``
    (stem → anything), the rest must be a catalogue stem."""
    for p in ADJ_PREFIXES:
        if s.startswith(p) and len(s) - len(p) >= min_rest:
            rest = s[len(p):]
            if known is None or rest in known:
                return rest
    return None


def edit_distance(a: str, b: str, limit: int = 3) -> int:
    """Levenshtein distance, stopping early above ``limit`` (returns ``limit + 1``). Pure."""
    if abs(len(a) - len(b)) > limit:
        return limit + 1
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i] + [0] * len(b)
        best = cur[0]
        for j, cb in enumerate(b, 1):
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb))
            best = min(best, cur[j])
        if best > limit:
            return limit + 1
        prev = cur
    return prev[-1]


# ── search index over the catalogue ──────────────────────────────────────────
#: A term alternative: the stems that must all be in a title («crema dental» → ("crem", "dental")).
Alt = tuple[str, ...]


@dataclass
class SearchIndex:
    """Inverted index of title stems over a set of listings (the active sellable catalogue). Pure (numpy)."""

    pids: np.ndarray  # int64, one per listing
    identities: np.ndarray  # int64 supplier identity per listing
    vocab: dict[str, int]  # stem → id
    postings: list[np.ndarray]  # stem id → sorted listing rows (int32)
    df_ident: np.ndarray  # stem id → distinct identities with the stem
    first_ident: np.ndarray  # stem id → distinct identities whose title opens with the stem (a head noun)
    tok_ptr: np.ndarray  # listing row → offset in tok_ids (CSR)
    tok_ids: np.ndarray  # stems of each listing, in title order (ids; duplicates kept)
    tok_content: np.ndarray  # bool per token: a content word (not noise, no digit, ≥ 3 letters)
    surface: dict[str, str] = field(default_factory=dict)  # stem → its most used folded word (labels)
    titles: list = field(default_factory=list)  # raw title per listing (the cluster's own titles, examples)
    _expand_cache: dict = field(default_factory=dict)
    _by_len: dict = field(default_factory=dict)

    @classmethod
    def build(cls, pids: Sequence[int], identities: Sequence[int], titles: Sequence[str | None]) -> SearchIndex:
        vocab: dict[str, int] = {}
        post: list[list[int]] = []
        idents: list[set] = []
        firsts: list[set] = []
        ptr = [0]
        toks: list[int] = []
        cont: list[bool] = []
        forms: dict[str, Counter] = defaultdict(Counter)
        for row, (ident, title) in enumerate(zip(identities, titles)):
            seen = set()
            first = True
            for w in words(title):
                s = stem(w)
                forms[s][w] += 1
                sid = vocab.get(s)
                if sid is None:
                    sid = vocab[s] = len(post)
                    post.append([])
                    idents.append(set())
                    firsts.append(set())
                toks.append(sid)
                cont.append(len(w) >= 3 and w not in NOISE_WORDS and not any(ch.isdigit() for ch in w))
                if first and not w.isdigit() and not any(ch.isdigit() for ch in w) and w not in NOISE_WORDS:
                    firsts[sid].add(int(ident))
                    first = False
                if sid not in seen:
                    seen.add(sid)
                    post[sid].append(row)
                    idents[sid].add(int(ident))
            ptr.append(len(toks))
        return cls(pids=np.asarray(pids, dtype=np.int64), identities=np.asarray(identities, dtype=np.int64),
                   vocab=vocab, postings=[np.asarray(p, dtype=np.int32) for p in post],
                   df_ident=np.array([len(s) for s in idents], dtype=np.int32),
                   first_ident=np.array([len(s) for s in firsts], dtype=np.int32),
                   tok_ptr=np.asarray(ptr, dtype=np.int64), tok_ids=np.asarray(toks, dtype=np.int32),
                   tok_content=np.asarray(cont, dtype=bool),
                   surface={s: c.most_common(1)[0][0] for s, c in forms.items()},
                   titles=list(titles))

    def __len__(self) -> int:
        return len(self.pids)

    @property
    def n_all_identities(self) -> int:
        """Distinct supplier identities of the catalogue."""
        n = self.__dict__.get("_n_all")
        if n is None:
            n = self.__dict__["_n_all"] = int(len(np.unique(self.identities)))
        return n

    def listing_title(self, row: int) -> str | None:
        return self.titles[row] if self.titles else None

    def first_content(self) -> np.ndarray:
        """First content word of every listing (stem id, -1 = none), skipping :data:`GENERIC_HEADS`. Cached."""
        out = self.__dict__.get("_first_content")
        if out is not None:
            return out
        skip = {self.vocab[g] for g in GENERIC_HEADS if g in self.vocab}
        out = np.full(len(self.pids), -1, dtype=np.int32)
        ptr, ids, cont = self.tok_ptr, self.tok_ids, self.tok_content
        for row in range(len(self.pids)):
            for k in range(ptr[row], ptr[row + 1]):
                if cont[k] and int(ids[k]) not in skip:
                    out[row] = ids[k]
                    break
        self.__dict__["_first_content"] = out
        return out

    def heads(self, *, min_first: int = 3, min_df: int = 20, scan: int = 3) -> np.ndarray:
        """Head noun of every listing (stem id, -1 = none): the first of its first ``scan`` content words that opens
        the titles of ≥ ``min_first`` identities and is used by ≥ ``min_df`` (a common noun, not a brand), skipping
        :data:`GENERIC_HEADS` («máquina depiladora» → depiladora). Cached."""
        key = (min_first, min_df, scan)
        cache = self.__dict__.setdefault("_heads", {})
        if key in cache:
            return cache[key]
        skip = {self.vocab[g] for g in GENERIC_HEADS if g in self.vocab}
        good = (self.first_ident >= min_first) & (self.df_ident >= min_df)
        out = np.full(len(self.pids), -1, dtype=np.int32)
        ptr, ids, cont = self.tok_ptr, self.tok_ids, self.tok_content
        for row in range(len(self.pids)):
            seen = 0
            for k in range(ptr[row], ptr[row + 1]):
                if not cont[k]:
                    continue
                t = int(ids[k])
                if t in skip:
                    continue
                if good[t]:
                    out[row] = t
                    break
                seen += 1
                if seen >= scan:
                    break
        cache[key] = out
        return out

    def listing_stems(self, row: int) -> list[str]:
        inv = self._inverse()
        return [inv[i] for i in self.tok_ids[self.tok_ptr[row]:self.tok_ptr[row + 1]]]

    def _inverse(self) -> list[str]:
        inv = self.__dict__.get("_inv")
        if inv is None:
            inv = [""] * len(self.vocab)
            for s, i in self.vocab.items():
                inv[i] = s
            self.__dict__["_inv"] = inv
        return inv

    def df(self, s: str) -> int:
        """Distinct identities with the stem (exact)."""
        sid = self.vocab.get(s)
        return 0 if sid is None else int(self.df_ident[sid])

    def expand(self, s: str) -> frozenset[int]:
        """Stem ids a query stem matches: itself, spelling variants (:func:`fuzzy_limit`, same first letter), longer
        stems that start with it, alone or after an adjective prefix («hidroxiapatit» → «hidroxiapatite7»,
        «nanohidroxiapatit»), and truncations of it (a catalogue stem of ≥ 7 letters that is a prefix of a query stem
        of ≥ 9: «hidroxiap»). Words of < 7 letters only match themselves (short words have too many neighbours)."""
        hit = self._expand_cache.get(s)
        if hit is not None:
            return hit
        out = set()
        sid = self.vocab.get(s)
        if sid is not None:
            out.add(sid)
        n = len(s)
        if n >= 7 and not s.isdigit():
            lim = fuzzy_limit(n)
            if not self._by_len:
                for v, i in self.vocab.items():
                    self._by_len.setdefault(len(v), []).append((v, i))
            for ln in range(n - lim, n + lim + 1):
                for v, i in self._by_len.get(ln, ()):
                    if v[0] == s[0] and v != s and edit_distance(s, v, lim) <= lim:
                        out.add(i)
            for ln, items in self._by_len.items():
                if ln > n:
                    for v, i in items:
                        if v.startswith(s) or any(v.startswith(p) and v[len(p):].startswith(s) for p in ADJ_PREFIXES):
                            out.add(i)
                elif 7 <= ln < n and n >= 9:
                    for v, i in items:
                        if s.startswith(v):
                            out.add(i)
        res = frozenset(out)
        self._expand_cache[s] = res
        return res

    def correct(self, s: str, *, min_df: int = 2) -> str:
        """A rare stem (≤ 2 identities) of ≥ 11 letters replaced by the most used catalogue stem within
        :func:`fuzzy_limit` edits and the same first letter («nanohidroaptatit» → «nanohidroxiapatit»); else itself.
        Shorter words are left alone: «vitarox» is a brand, not a typo of «bitácora»."""
        if self.df(s) > 2:
            return s
        if len(s) < 11:
            return s
        lim = fuzzy_limit(len(s))
        best, best_df = s, self.df(s)
        if not self._by_len:
            self.expand(s)
        for ln in range(len(s) - lim, len(s) + lim + 1):
            for v, i in self._by_len.get(ln, ()):
                d = int(self.df_ident[i])
                if d >= min_df and d > best_df and v[0] == s[0] and edit_distance(s, v, lim) <= lim:
                    best, best_df = v, d
        return best

    def complete(self, word: str) -> str | None:
        """A truncated word («antides» → «antideslizante»): when its spelling skeleton (≥ 6 letters) opens a catalogue
        stem at least 2 letters longer that ≥ 5 identities and ≥ 3 times as many as the word itself use, that stem (the
        most used); else None."""
        sk = skeleton(fold(word))
        if len(sk) < 6:
            return None
        own = self.df(stem(word))
        if own > 10:
            return None
        if not self._by_len:
            self.expand(sk)
        best, best_df = None, max(5, 3 * own) - 1
        for ln, items in self._by_len.items():
            if ln >= len(sk) + 2:
                for v, i in items:
                    d = int(self.df_ident[i])
                    if d > best_df and v.startswith(sk):
                        best, best_df = v, d
        return best

    def rows_stem(self, s: str) -> np.ndarray:
        ids = self.expand(s)
        if not ids:
            return np.zeros(0, dtype=np.int32)
        if len(ids) == 1:
            return self.postings[next(iter(ids))]
        return np.unique(np.concatenate([self.postings[i] for i in ids]))

    def rows_alt(self, alt: Alt) -> np.ndarray:
        """Listings whose title has every stem of the alternative (each with its variants)."""
        out = None
        for s in sorted(alt, key=lambda x: self.df(x)):
            r = self.rows_stem(s)
            out = r if out is None else np.intersect1d(out, r, assume_unique=True)
            if not len(out):
                break
        return np.zeros(0, dtype=np.int32) if out is None else out

    def rows_group(self, group: Iterable[Alt]) -> np.ndarray:
        """Listings matching any alternative of a term group (synonyms, translations)."""
        parts = [self.rows_alt(a) for a in group]
        parts = [p for p in parts if len(p)]
        if not parts:
            return np.zeros(0, dtype=np.int32)
        return parts[0] if len(parts) == 1 else np.unique(np.concatenate(parts))

    def rows_query(self, groups: Sequence[Iterable[Alt]]) -> np.ndarray:
        """Listings matching every term group (AND of ORs)."""
        out = None
        for g in groups:
            r = self.rows_group(g)
            out = r if out is None else np.intersect1d(out, r, assume_unique=True)
            if not len(out):
                break
        return np.zeros(0, dtype=np.int32) if out is None else out

    def n_identities(self, rows: np.ndarray) -> int:
        return int(len(np.unique(self.identities[rows]))) if len(rows) else 0


# ── vocabulary: noise words and synonyms ─────────────────────────────────────
#: Function words: never a concept term.
STOPWORDS = frozenset("""
a al and con de del e el en for la las lo los o of para por sin su sus the un una uno unos unas with y x mas tu te
se que como muy es son todo toda todos todas cada
""".split())

#: Words a dropshipper does not type to find the product: marketing, packaging, quantities, people, colours, sizes and
#: the «Dropi Cup» label (H-557). A product noun or hook is never one of them.
NOISE_WORDS = STOPWORDS | frozenset("""
combo combos kit kits set sets pack packs paquete paquetes promo promocion oferta ofertas descuento lote lotes
duo trio par pares juego juegos surtido surtidos caja cajas und unid unidad unidades pcs pz pzs piezas pieza
nuevo nueva nuevos nuevas new original originales premium pro plus max ultra super mini maxi mega gran grande top hot
tipo estilo modelo edicion version serie linea marca generico generica importado importada calidad garantia
elegante elegantes hermoso hermosa hermosos hermosas lindo linda lindos lindas bonito bonita practico practica
exclusivo exclusiva increible innovador innovadora moderno moderna lujoso lujosa lujo fabuloso espectacular
black friday days sale dropi cup dropicup cyber cyberdays navidad navideno navidena regalo obsequio gratis envio
mejor mejores alta alto aaa replica full best completo completa semi anti efectivo efectiva perfecto perfecta
dig pre ref cod
ideal especial uno dos tres cuatro cinco seis siete ocho nueve diez once doce quince veinte cien mil
dama damas hombre hombres mujer mujeres caballero caballeros nino nina ninos ninas unisex infantil adulto adultos
niño niña niños niñas pequeño pequeña pequeños pequeñas año años
bebe bebes kids men women
negro negra blanco blanca rojo roja azul verde rosado rosada rosa gris beige cafe morado morada amarillo amarilla
naranja dorado dorada plateado plateada fucsia lila vinotinto transparente multicolor colores color colors
talla tallas pequeno pequena mediano mediana
ml gr g grs kg cm mm mt mts lt lts litro litros oz mah w v hz gb tb pulgadas cc onzas
""".split())

#: Synonyms and translations a dropshipper tries when searching (research 06 §3.2, research 07 §3.3). The first entry
#: is the display form. Multi-word entries need every word in the title (any order). Spelling variants
#: («hidroxiapatita» / «hydroxyapatite», «champú» / «shampoo») are handled by :func:`stem` and fuzzy matching, not here.
SYNONYM_GROUPS: tuple[tuple[str, ...], ...] = (
    ("brasier", "bra", "brassier", "brasiere", "sosten", "sujetador", "bralette"),
    ("pasta dental", "crema dental", "crema de dientes", "dentifrico", "toothpaste"),
    ("cojin", "almohada", "cushion", "pillow"),
    ("irrigador", "water flosser", "hidropulsor", "irrigator"),
    ("medias", "calcetines", "calcetas", "socks"),
    ("shampoo", "champu", "shampu"),
    ("smartwatch", "smart watch", "reloj inteligente"),
    ("reloj", "watch"),
    ("audifonos", "auriculares", "earbuds", "headphones", "audifono"),
    ("parlante", "altavoz", "bocina", "speaker"),
    ("depiladora", "epilator", "depilador"),
    ("termica", "thermal"),
    ("mochila", "morral", "backpack"),
    ("tapete", "alfombra"),
    ("camiseta", "franela", "playera", "tshirt"),
    ("tenis", "zapatillas", "sneakers"),
    ("lampara", "lamp"),
    ("masajeador", "massager"),
    ("aspiradora", "vacuum"),
    ("licuadora", "blender"),
    ("freidora de aire", "air fryer", "airfryer"),
    ("perfume", "fragancia", "colonia"),
    ("serum", "suero"),
    ("gomitas", "gummies", "gomas"),
    ("proteina", "protein", "whey"),
    ("cortina", "curtain"),
    ("organizador", "organizer"),
    ("cargador", "charger"),
    ("cepillo", "brush"),
    ("patillera", "trimmer", "cortapatillas"),
    ("afeitadora", "rasuradora", "maquina de afeitar", "shaver"),
    ("cartera", "bolso", "handbag"),
    ("canguro", "rinonera", "banano"),
    ("gafas", "lentes", "anteojos", "sunglasses"),
    ("camara", "camera"),
    ("tablero", "pizarra", "pizarron", "whiteboard"),
    ("perforadora", "perforador"),
    ("mancuernas", "pesas", "dumbbell"),
    ("tableta", "tablet"),
    ("duvet", "edredon", "cobertor", "acolchado"),
    ("cubrelecho", "colcha", "cubrecama"),
    ("broca", "drill bit"),
    ("proyector", "projector"),
    ("peluche", "plush"),
    ("estante", "repisa"),
    ("compresor", "comprensor"),
    ("ashwagandha", "ashawagandha", "ashwaganda"),
    ("apoyabrazos", "reposabrazos", "descansabrazos"),
    ("chaqueta", "chamarra", "campera", "jacket"),
    ("sudadera", "jogger"),
    ("buso", "buzo", "hoodie", "saco"),
)


def _alt(phrase: str) -> Alt:
    return tuple(stem(w) for w in words(phrase) if w not in STOPWORDS) or (stem(phrase),)


#: stem alternative → its synonym group (alternatives as stem tuples); built once.
SYNONYMS: dict[Alt, tuple[Alt, ...]] = {}
for _g in SYNONYM_GROUPS:
    _alts = tuple(dict.fromkeys(_alt(p) for p in _g))
    for _a in _alts:
        SYNONYMS.setdefault(_a, _alts)


def synonym_group(alt: Alt, context: Iterable[str] | None = None) -> tuple[Alt, ...]:
    """The synonym alternatives of a term (itself first when it has none). With ``context`` (the stems of the cluster's
    title), a term whose :data:`SYNONYM_VETO` word is in the title keeps no synonyms: «reloj de pared» is not a
    «watch», «suero oral» is not a «serum»."""
    if context is not None:
        veto = _VETO.get(alt)
        if veto and veto & set(context):
            return (alt,)
    return SYNONYMS.get(alt, (alt,))


#: Context words that make a synonym group wrong for a term (agente-marca, 28 sep; same risk as «bolsa» ↔ «bolso»):
#: the term names another product when the title also has one of them. Keys are display words of
#: :data:`SYNONYM_GROUPS`.
SYNONYM_VETO: dict[str, str] = {
    "reloj": "pared despertador arena cocina",
    "suero": "oral rehidratante fisiologico hidratacion",
    "bocina": "carro moto bicicleta auto pito",
    "franela": "limpieza microfibra pano trapo",
    "tablero": "ajedrez damas parques electrico carro auto moto",
    "tableta": "chocolate pastillas capsulas efervescentes vitamina suplemento",
    "lentes": "contacto camara celular macro lupa",
    "fragancia": "carro auto ambiente ambientador difusor hogar vela velas",
    "saco": "boxeo box dormir arena basura yute fique papel regalo lona estopa",
    "gomas": "pelo cabello borrar elasticas elasticos",
    "tenis": "mesa raqueta raquetas pelota pelotas padel",
    "banano": "fruta platano deshidratado",
}
_VETO: dict[Alt, frozenset] = {}
for _w, _v in SYNONYM_VETO.items():
    _VETO[_alt(_w)] = frozenset(stem(x) for x in _v.split())

#: Display text of each synonym alternative (the phrase as written in :data:`SYNONYM_GROUPS`).
ALT_LABEL: dict[Alt, str] = {}
for _g in SYNONYM_GROUPS:
    for _p in _g:
        ALT_LABEL.setdefault(_alt(_p), _p)

#: Modifiers that describe a product without naming what makes it *this* product (material, power, finish): one of
#: them is the hook only when the title has no other candidate.
GENERIC_ATTRS = frozenset(stem(w) for w in """
electrico electrica recargable portatil inalambrico inalambrica usb led digital automatico automatica ajustable
plegable profesional multifuncional multifuncion impermeable resistente ergonomico ergonomica acero cuero madera
plastico algodon metal metalico aluminio vidrio bambu tela lana silicona espuma poliester nylon cristal inoxidable
suave comodo comoda clasico clasica casual natural organico sencillo basico practico silencioso silenciosa
tradicional moderno moderna fino fina liviano liviana ligero ligera resistente duradero duradera
nano micro multi hiper extra bio eco
""".split())

#: What follows one of these in a title is a gift, an accessory or the second product of a combo («irrigador oral kit
#: boquillas gratis», «shampoo en barra x2 + aceite», «maleta mas tenis»): the concept is the main product before it.
_SPLIT_RE = re.compile(r"\s*(?:\+|\(|\bmas\b|\bincluye\b|\bgratis\b|\bregalo\b|\bobsequio\b|(?<=\w)\s+kit\b)")
_LEAD_RE = re.compile(r"^(?:\s*(?:combo|combos|kit|set|pack|x\s*\d+|\d+\s*x|\d+)\b)+")


def main_segment(title: str | None) -> str:
    """The main product of a title: leading «combo / kit / x2» dropped and cut before «+», «(», «más», «incluye»,
    «gratis», «regalo» or a «kit» after the product («combo cariñosito + carpa camping» → «cariñosito»). The whole
    folded title when the cut leaves no word."""
    t = fold(title)
    t = _LEAD_RE.sub(" ", t).strip()
    for part in _SPLIT_RE.split(t):
        if content_words(part):
            return part.strip()
    return t


def content_words(text: str) -> list[str]:
    """Folded words of a title that can be concept terms: no noise/function words, no numbers or codes with digits, at
    least 3 letters (order kept, duplicates dropped)."""
    out = []
    for w in _WORD_RE.findall(fold(text)):
        if len(w) < 3 or w in NOISE_WORDS or any(ch.isdigit() for ch in w):
            continue
        if w not in out:
            out.append(w)
    return out


# ── use of the product («para cólicos») and the «uso distinto» guard ─────────
#: Conditions, body parts and targets that say what a product is **for** (agente-marca, 28 sep; the owner's case of the
#: thermal plush for colics against toy plushies): a listing of the same concept or brand without them sells another
#: use. Folded.
USE_WORDS = frozenset("""
colicos colico colic gases dolor dolores migrana jaqueca espalda cuello lumbar cervical rodilla rodillas tobillo
tobillos juanetes varices hinchadas hinchados hinchazon circulacion ronquidos ronquido apnea insomnio ansiedad estres
postura embarazo embarazada embarazadas lactancia caspa canas calvicie alopecia acne manchas ojeras arrugas celulitis
estrias hongos verrugas cicatrices quemaduras picaduras mosquitos zancudos cucarachas ratones ratas hormigas pulgas
garrapatas piojos diabetes colesterol higado prostata menopausia menstruacion menstrual estrenimiento digestion
reflujo gastritis hemorroides incontinencia sudoracion mareo nauseas tos gripa congestion sinusitis alergia asma
artritis artrosis fibromialgia ciatica tendinitis esguince escoliosis diastasis flacidez papada sobrepeso obesidad
acuario pecera mascota mascotas perro perros gato gatos
""".split())
#: Words after «para» / «contra» that end the use phrase (who it is for, not what it is for: «para mujer»).
_USE_SKIP = frozenset("el la los las de del su sus tu".split())


def use_words(title: str | None, max_after: int = 2) -> list[str]:
    """What the product is for, as folded words: up to ``max_after`` content words after «para» / «contra» («faja
    para piernas hinchadas» → piernas, hinchadas), and a word of :data:`USE_WORDS` or an «anti…» word with the word
    after it («bolsa térmica de cólicos peluche» → colicos, peluche; «shampoo anticaspa» → anticaspa). Stops at noise,
    audience and numbers («para mujer», «para 2»). Pure."""
    ws = words(title)
    out: list[str] = []
    used: set[int] = set()

    def phrase(start: int, limit: int) -> None:
        k = 0
        for j in range(start, len(ws)):
            x = ws[j]
            if x in _USE_SKIP:
                continue
            if x in NOISE_WORDS or x in STOPWORDS or len(x) < 3 or any(ch.isdigit() for ch in x):
                break
            out.append(x)
            used.add(j)
            k += 1
            if k >= limit:
                break

    for i, w in enumerate(ws):
        if i in used:
            continue
        if w in ("para", "contra"):
            phrase(i + 1, max_after)
        elif w in USE_WORDS or (w.startswith("anti") and len(w) > 6):
            # the use and the word right after it («bolsa térmica de cólicos peluche» → colicos, peluche), like the
            # phrase after «para»
            phrase(i, max_after)
    return list(dict.fromkeys(out))


def use_coverage(use: Sequence[str], exclude_stems: Iterable[str], rows: Iterable[int],
                 row_stems: Callable[[int], Iterable[str]]) -> tuple[list[str], list[int]]:
    """The use words not already required by the search (``exclude_stems``) and the rows whose title has every one of
    them (by :func:`stem`). With no such word, every row. Pure."""
    excl = set(exclude_stems)
    need = [u for u in use if stem(u) not in excl]
    if not need:
        return [], list(rows)
    want = {stem(u) for u in need}
    return need, [r for r in rows if want <= set(row_stems(r))]


# ── concept derivation (rules) ───────────────────────────────────────────────
CONCEPT_V1.update({
    "noun_min_first": 3,  # a head noun opens the titles of >= 3 identities (tipo-v1)
    "noun_scan": 4,  # content words looked at for the noun
    "hook_share_max": 0.30,  # a hook is sold with the noun by <= 30 % of the noun's identities (else it is implied)
    "hook_min_ident": 2,  # ... and by >= 2 identities (else a brand, a code or a typo)
    "hook_alone_max": 40,  # a hook of <= 40 identities is searched alone too when ...
    "hook_alone_share": 0.25,  # ... >= 25 % of its identities sell it with the noun (the hook implies the noun)
    "broad_noun": 50,  # a noun of >= 50 identities is too broad to stand for a named product (vitarox entrenador)
    "name_max_df": 2,  # a word of <= 2 identities is a name (brand, model) when no hook exists
    "colloc_share": 0.50,  # the word after the noun joins it when >= 50 % of the noun's identities use it («chao canas»)
    "unique_min_df": 3,  # a word used by >= 3 identities is a real word (not a brand or a typo) for «noun+unique»
    "hook_min_lift": 0.5,  # a hook is at least half as common with the noun as in the whole catalogue («barra» 0.8)
    # semantic recall (None = off): listings with the noun whose bge-m3 title cosine to the cluster is >= tau_sem count
    # although they lack the hook word (cv2.7: 599 of 61,303 clusters change level, ≤ 3 → more; none on the sample)
    "tau_sem": 0.85,
    "max_queries": 4,
})

#: Heads that do not name the product («máquina depiladora», «aparato de masaje»): the noun is the next word.
GENERIC_HEADS = frozenset(stem(w) for w in "maquina maquinas aparato equipo dispositivo producto articulo cuidado"
                          .split())

#: Head nouns of accessories, parts and packaging: a hit that opens with one of them («boquillas para irrigador»,
#: «funda para cojín», «organizador de medias», «accesorios de irrigador») sells something else, not the concept.
ACCESSORY_HEADS = frozenset(stem(w) for w in """
funda fundas forro forros estuche estuches repuesto repuestos boquilla boquillas accesorio accesorios protector
protectores soporte soportes cargador cargadores cable cables correa correas tapa tapas filtro filtros recambio
recambios organizador organizadores mica micas molde moldes sticker stickers vinilo vinilos cubierta cubiertas
""".split())


@dataclass
class Concept:
    """Search terms of a cluster's concept and how they were chosen."""

    kind: str  # noun+hook / noun / noun+unique / named / name / none
    groups: list  # queries: each a list (AND) of synonym groups (tuples of Alt, OR)
    queries: list[str]  # the searches as a dropshipper would type them
    noun: str | None = None
    hook: str | None = None
    method: str = "rules"
    notes: dict = field(default_factory=dict)
    noun_group: tuple = ()  # the noun and its synonyms (alternatives): where the semantic recall looks

    def stems(self) -> set[str]:
        """Every stem of the concept's queries (the allowed head nouns of a hit, :func:`count_concept`)."""
        return {s for q in self.groups for g in q for alt in g for s in alt}


def _label(alt: Alt, surface: Mapping[str, str]) -> str:
    if alt in ALT_LABEL:
        return ALT_LABEL[alt]
    return " ".join(surface.get(s, s) for s in alt)


def _find_noun(stems: Sequence[str], idx: SearchIndex, cfg: Mapping) -> Alt | None:
    """The product noun: a synonym phrase of the title (multi-word first: «crema dental», «smart watch»), else the
    first of the first ``noun_scan`` words that opens the titles of >= ``noun_min_first`` identities (skipping
    :data:`GENERIC_HEADS`: «máquina depiladora» → depiladora)."""
    have = set(stems)
    phrases = [a for a in SYNONYMS if len(a) > 1 and set(a) <= have]
    if phrases:
        return min(phrases, key=lambda a: (min(stems.index(s) for s in a), -len(a)))
    for s in [x for x in stems if x not in GENERIC_HEADS][: int(cfg["noun_scan"])]:
        if s in GENERIC_ATTRS:
            continue  # «digital», «portátil»: they open titles but do not name a product
        sid = idx.vocab.get(s)
        if sid is not None and int(idx.first_ident[sid]) >= int(cfg["noun_min_first"]):
            return (s,)
    return None


def _attr_stats(s: str, noun_rows: np.ndarray, n_noun: int, idx: SearchIndex, word: str | None = None) -> dict:
    """An attribute word with its spelling fixed (:meth:`SearchIndex.complete`, :meth:`SearchIndex.correct`,
    :func:`split_prefix`) and how many identities use it alone (``n_a``) and with the noun (``n_na``, ``share`` of the
    noun's identities)."""
    fixed = (idx.complete(word) if word else None) or idx.correct(s)
    inner = split_prefix(fixed, idx.vocab) if idx.df(fixed) <= 2 else None
    use = inner if inner and idx.df(inner) >= 3 else fixed
    g = synonym_group((use,))
    rows_a = idx.rows_group(g)
    rows_na = np.intersect1d(noun_rows, rows_a, assume_unique=True)
    n_na = idx.n_identities(rows_na)
    return {"stem": s, "use": use, "n_a": idx.n_identities(rows_a), "n_na": n_na,
            "share": round(n_na / max(n_noun, 1), 4), "generic": use in GENERIC_ATTRS, "group": g}


def derive_concept(titles: Sequence[str], idx: SearchIndex, cfg: Mapping = CONCEPT_V1) -> Concept:
    """Rules (``concepto-v1``): the noun and the hook of the cluster's main title.

    * main segment of ``titles[0]`` (the representative; the next titles only when it has no content word);
    * noun (:func:`_find_noun`) and its synonyms; the word right after it joins it when ≥ ``colloc_share`` of the
      noun's identities use it too («chao canas»: a name, not a noun and an attribute);
    * hook = the first word after the noun, in title order, sold with the noun by ≥ ``hook_min_ident`` identities and
      by ≤ ``hook_share_max`` of the noun's (else it is implied: «irrigador oral»), materials and power words last;
      also searched alone when it is rare (≤ ``hook_alone_max`` identities) and ≥ ``hook_alone_share`` of them sell
      it with the noun («hidroxiapatita», «coxis»);
    * no hook: a rare word (≤ ``name_max_df`` identities) before a broad noun is a name («vitarox entrenador» →
      vitarox); else the noun alone («irrigador», «irrigador oral waterpik»); no noun: the first words (a named
      product: «mammoth»)."""
    seg = ""
    for t in titles:
        seg = main_segment(t)
        if content_words(seg):
            break
    cw = content_words(seg)
    if not cw:
        return Concept(kind="none", groups=[], queries=[], notes={"segment": seg})
    surface: dict[str, str] = {}
    stems: list[str] = []
    for w in cw:
        s = stem(w)
        if s not in stems:
            stems.append(s)
            surface[s] = w
    notes: dict = {"segment": seg}
    noun = _find_noun(stems, idx, cfg)
    if noun is None:
        name = [s for s in stems if s not in GENERIC_HEADS][:2] or stems[:1]
        return Concept(kind="name", groups=[[((s,),) for s in name]], queries=[" ".join(surface[s] for s in name)],
                       notes=notes)
    context = {stem(w) for w in words(titles[0] if titles else seg)} | set(stems)
    noun_g = synonym_group(noun, context)
    if len(noun_g) == 1 and noun in SYNONYMS and len(SYNONYMS[noun]) > 1:
        notes["synonym_veto"] = True
    noun_rows = idx.rows_group(noun_g)
    n_noun = idx.n_identities(noun_rows)
    noun_label = _label(noun, surface)
    after = [s for s in stems if s not in noun]
    pos = max(stems.index(s) for s in noun if s in stems) if any(s in stems for s in noun) else -1
    nxt = stems[pos + 1] if 0 <= pos + 1 < len(stems) and stems[pos + 1] not in noun else None
    if nxt is not None and nxt not in GENERIC_ATTRS:
        st = _attr_stats(nxt, noun_rows, n_noun, idx, surface.get(nxt))
        if st["n_na"] >= int(cfg["hook_min_ident"]) and st["share"] >= float(cfg["colloc_share"]):
            noun_g = tuple(tuple(a) + (st["use"],) for a in noun_g)
            noun_rows = idx.rows_group(noun_g)
            notes["collocation"] = {"word": nxt, "share": st["share"], "noun_identities_before": n_noun}
            n_noun = idx.n_identities(noun_rows)
            noun_label = f"{noun_label} {surface.get(nxt, nxt)}"
            noun = noun + (st["use"],)
            after = [s for s in after if s != nxt]
    notes["noun_identities"] = n_noun
    cands = [_attr_stats(s, noun_rows, n_noun, idx, surface.get(s)) for s in after]
    # lift = P(word | noun) / P(word): a word much less common with this noun than in the whole catalogue («plancha …
    # control» 0.14, «casco deportivo» 0.26, «camiseta sport» 0.3) is not a feature of the product
    n_all = max(idx.n_all_identities, 1)
    for c in cands:
        c["lift"] = round(c["share"] / max(c["n_a"] / n_all, 1e-9), 2) if c["n_a"] else 0.0
    notes["attrs"] = [{k: v for k, v in c.items() if k != "group"} for c in cands]
    ok = [c for c in cands if c["n_na"] >= int(cfg["hook_min_ident"]) and c["share"] <= float(cfg["hook_share_max"])
          and c["lift"] >= float(cfg["hook_min_lift"])]
    # material, power and finish words («metálico», «recargable», «cómodas») never make the hook: with only them the
    # concept is the noun (a hook of 2 identities out of «zapatillas cómodas» would call a crowded type unique)
    hook = next((c for c in ok if not c["generic"]), None)
    syn_labels = [ALT_LABEL.get(a, " ".join(a)) for a in noun_g if a != noun and len(noun) == 1][:1]
    if hook is not None:
        hl = (surface.get(hook["use"]) if hook["use"] == hook["stem"] else None) or _label((hook["use"],), idx.surface)
        groups = [[noun_g, hook["group"]]]
        queries = [f"{noun_label} {hl}"] + [f"{x} {hl}" for x in syn_labels]
        alone = (hook["n_a"] <= int(cfg["hook_alone_max"])
                 and hook["n_na"] >= float(cfg["hook_alone_share"]) * hook["n_a"])
        if alone:
            groups.append([hook["group"]])
            queries.append(hl)
        notes["hook_alone"] = alone
        return Concept(kind="noun+hook", groups=groups, queries=queries[: int(cfg["max_queries"])], noun=noun_label,
                       hook=hl, notes=notes, noun_group=noun_g)
    # a real word (≥ ``unique_min_df`` identities use it) that no other supplier combines with the noun («cartera
    # corcho», «cuadros gobelino», «tableta dino»): the product is unique by it, or the word is only a design detail
    # of a crowded type; the rules cannot tell which, so the level stays undetermined (neither promoted nor buried)
    # (only for a noun of more than ``high_max`` identities: a narrow noun already counts few, «chao canas» 7)
    uniq = next((c for c in cands if not c["generic"] and c["n_na"] <= 1 and c["n_a"] >= int(cfg["unique_min_df"])
                 and c["share"] <= float(cfg["hook_share_max"])), None) if n_noun > int(cfg["high_max"]) else None
    if uniq is not None:
        ul = (surface.get(uniq["use"]) if uniq["use"] == uniq["stem"] else None) or _label((uniq["use"],), idx.surface)
        return Concept(kind="noun+unique", groups=[[noun_g, uniq["group"]]], queries=[f"{noun_label} {ul}"],
                       noun=noun_label, hook=ul, notes=notes, noun_group=noun_g)
    # a brand before the noun («Vitarox Entrenador 5-en-1») names the product; after it («irrigador oral waterpik») it
    # is a model of a concept that the noun already describes
    noun_pos = min((stems.index(s) for s in noun if s in stems), default=0)
    names = [c for c in cands if idx.df(c["use"]) <= int(cfg["name_max_df"]) and c["stem"].isalpha()
             and len(c["stem"]) >= 4 and stems.index(c["stem"]) < noun_pos]
    if names and n_noun >= int(cfg["broad_noun"]):
        nm_stem = names[0]["use"]
        nm = surface.get(nm_stem, nm_stem)
        return Concept(kind="named", groups=[[noun_g, ((nm_stem,),)], [((nm_stem,),)]],
                       queries=[f"{noun_label} {nm}", nm], noun=noun_label, hook=nm, notes=notes, noun_group=noun_g)
    return Concept(kind="noun", groups=[[noun_g]], queries=[noun_label] + syn_labels[:1], noun=noun_label,
                   notes=notes, noun_group=noun_g)


@dataclass
class ConceptCount:
    suppliers: int  # identities selling the concept (the cluster's own included)
    listings: int
    own_suppliers: int
    rows: np.ndarray  # matched listing rows (own included)
    dropped_head: int = 0  # listings matched but dropped: their first word is an accessory
    suppliers_lexical: int = 0  # identities of the lexical matches (+ own), before the accessory filter
    semantic_added: int = 0  # listings added by the semantic recall (same noun, near-identical title)


@dataclass
class TitleVectors:
    """bge-m3 title vectors aligned with a :class:`SearchIndex` (float16, L2-normalised; ``ok`` = has a vector)."""

    mat: np.ndarray
    ok: np.ndarray

    def centroid(self, rows: Sequence[int]) -> np.ndarray | None:
        rows = [int(r) for r in rows if self.ok[int(r)]]
        if not rows:
            return None
        c = self.mat[rows].astype(np.float32).mean(axis=0)
        n = float(np.linalg.norm(c))
        return c / n if n > 0 else None

    def cosines(self, rows: np.ndarray, centroid: np.ndarray) -> np.ndarray:
        """Cosine of each row to ``centroid`` (-1 for rows without a vector)."""
        if not len(rows):
            return np.zeros(0, dtype=np.float32)
        sims = self.mat[rows].astype(np.float32) @ centroid
        return np.where(self.ok[rows], sims, -1.0)


def count_concept(concept: Concept, idx: SearchIndex, own_rows: Sequence[int] = (), *,
                  head_filter: bool = True, vectors: TitleVectors | None = None, tau_sem: float | None = None
                  ) -> ConceptCount:
    """Identities selling the concept: the listings matching any of its queries whose first word is not an accessory
    (:data:`ACCESSORY_HEADS`: «boquillas para irrigador», «funda para cojín»), plus the cluster's own listings."""
    parts = [idx.rows_query(g) for g in concept.groups]
    own = np.asarray(sorted(set(int(r) for r in own_rows)), dtype=np.int32)
    parts = [p for p in parts if len(p)]
    hits = np.unique(np.concatenate(parts)) if parts else np.zeros(0, dtype=np.int32)
    lexical = np.union1d(hits, own).astype(np.int32)
    added = 0
    if vectors is not None and tau_sem is not None and concept.noun_group and concept.kind in ("noun+hook", "named"):
        # semantic recall: listings with the noun whose title is near-identical to the cluster's although they lack
        # the hook word («zapatillas de dama» for «nuevas zapatillas dama cómodas»; a model written another way)
        cen = vectors.centroid(own)
        if cen is not None:
            cand = np.setdiff1d(idx.rows_group(concept.noun_group), lexical, assume_unique=False)
            sem = cand[vectors.cosines(cand, cen) >= float(tau_sem)]
            added = int(len(sem))
            if added:
                hits = np.union1d(hits, sem).astype(np.int32)
    dropped = 0
    if head_filter and len(hits):
        firsts = idx.first_content()[hits]
        allowed = set()
        for s in concept.stems():
            allowed |= idx.expand(s)
        acc = {idx.vocab[a] for a in ACCESSORY_HEADS if a in idx.vocab} - allowed
        keep = ~np.isin(firsts, np.fromiter(acc, dtype=np.int32, count=len(acc)))
        dropped = int((~keep).sum())
        hits = hits[keep]
    rows = np.union1d(hits, own).astype(np.int32)
    return ConceptCount(suppliers=idx.n_identities(rows), listings=int(len(rows)), own_suppliers=idx.n_identities(own),
                        rows=rows, dropped_head=dropped, suppliers_lexical=idx.n_identities(lexical),
                        semantic_added=added)


# ── concept terms from a local LLM (optional; ``method="llm"``) ──────────────
#: JSON schema of the LLM answer (Ollama structured output).
LLM_SCHEMA: dict = {
    "type": "object",
    "properties": {
        "producto": {"type": "string"},
        "sustantivo": {"type": "string"},
        "sinonimos": {"type": "array", "items": {"type": "string"}},
        "gancho": {"type": "string"},
        "variantes_gancho": {"type": "array", "items": {"type": "string"}},
        "marca": {"type": "string"},
        "nombre_conocido": {"type": "boolean"},
    },
    "required": ["producto", "sustantivo", "sinonimos", "gancho", "variantes_gancho", "marca", "nombre_conocido"],
}

LLM_SYSTEM = (
    "Eres un dropshipper colombiano experto en el catálogo de Dropi. Para cada producto dices qué escribirías en el "
    "buscador de Dropi para encontrar a TODOS los proveedores que venden ese mismo producto o uno que compite "
    "directamente con él (misma función y mismo gancho, de cualquier marca). Respondes solo JSON."
)

LLM_PROMPT = """Producto (título del proveedor y otros títulos del mismo producto):
{titles}

Devuelve:
- "producto": qué es, en 2 a 6 palabras genéricas en español, sin marca ni código.
- "sustantivo": el tipo de producto que se busca (1 o 2 palabras, en singular): "pasta dental", "faja", "proyector".
- "sinonimos": 0 a 4 sinónimos o traducciones del sustantivo que usan los vendedores en Colombia.
- "gancho": la característica que hace que sea ESTE producto y no cualquier {{sustantivo}} (1 o 2 palabras: "carbón
  activado", "reductora", "astronauta"); "" si el sustantivo solo ya lo describe (por ejemplo "irrigador").
  Nunca una marca, un color, una talla, una cantidad ni palabras de venta ("original", "promo", "Dropi Cup").
- "variantes_gancho": 0 a 3 formas distintas de escribir el gancho (inglés, sin tilde, abreviado).
- "marca": la marca o nombre propio del título, si hay; "" si no.
- "nombre_conocido": true solo si el público busca el producto por ese nombre propio (un producto viral de marca).
Si el título es solo una marca o un código, usa lo que sepas de ella para decir qué producto es.

Ejemplos:
"PASTA DENTAL CARBON ACTIVADO BLANQUEADORA 100G" -> {{"producto": "pasta dental de carbón activado", "sustantivo":
"pasta dental", "sinonimos": ["crema dental", "toothpaste"], "gancho": "carbón activado", "variantes_gancho":
["carbon", "charcoal"], "marca": "", "nombre_conocido": false}}
"Faja Colombiana Reductora Moldeadora Talla M" -> {{"producto": "faja reductora", "sustantivo": "faja",
"sinonimos": ["cinturilla"], "gancho": "reductora", "variantes_gancho": ["moldeadora"], "marca": "",
"nombre_conocido": false}}
"LAMPARA ASTRONAUTA PROYECTOR GALAXIA" -> {{"producto": "proyector de galaxia astronauta", "sustantivo":
"proyector", "sinonimos": ["lampara"], "gancho": "astronauta", "variantes_gancho": ["astronaut"], "marca": "",
"nombre_conocido": false}}
"TITAN GEL GOLD 50ML" -> {{"producto": "gel de agrandamiento masculino", "sustantivo": "gel", "sinonimos":
["crema"], "gancho": "agrandamiento", "variantes_gancho": ["alargamiento", "titan"], "marca": "Titan Gel",
"nombre_conocido": true}}
"""


def llm_prompt(titles: Sequence[str], max_titles: int = 4) -> str:
    uniq = list(dict.fromkeys(t.strip() for t in titles if t and t.strip()))[:max_titles]
    return LLM_PROMPT.format(titles="\n".join(f"- {t}" for t in uniq))


def _alts(texts: Iterable[str]) -> list[Alt]:
    out: list[Alt] = []
    for t in texts:
        if not t or not str(t).strip():
            continue
        a = tuple(stem(w) for w in words(str(t)) if w not in NOISE_WORDS)
        if a and a not in out:
            out.append(a)
            for s in synonym_group(a):
                if s not in out:
                    out.append(s)
    return out


def concept_from_terms(terms: Mapping, idx: SearchIndex, titles: Sequence[str] = (), cfg: Mapping = CONCEPT_V1
                       ) -> Concept:
    """A :class:`Concept` from the LLM's terms (noun + synonyms, hook + variants, brand), counted with the same index
    and the same «hook alone» rule as the rules. Falls back to :func:`derive_concept` when the noun is empty."""
    noun_g = tuple(_alts([terms.get("sustantivo", ""), *(terms.get("sinonimos") or [])]))
    if not noun_g:
        c = derive_concept(titles, idx, cfg)
        c.notes["llm_fallback"] = True
        return c
    hook_g = tuple(_alts([terms.get("gancho", ""), *(terms.get("variantes_gancho") or [])]))
    noun_rows = idx.rows_group(noun_g)
    n_noun = idx.n_identities(noun_rows)
    notes: dict = {"llm": dict(terms), "noun_identities": n_noun}
    noun_label = str(terms.get("sustantivo", "")).strip().lower()
    groups: list = []
    queries: list[str] = []
    if hook_g:
        hook_label = str(terms.get("gancho", "")).strip().lower()
        rows_a = idx.rows_group(hook_g)
        n_a = idx.n_identities(rows_a)
        n_na = idx.n_identities(np.intersect1d(noun_rows, rows_a, assume_unique=True))
        groups.append([noun_g, hook_g])
        queries.append(f"{noun_label} {hook_label}")
        syn = [s for s in (terms.get("sinonimos") or []) if s][:1]
        queries += [f"{s.lower()} {hook_label}" for s in syn]
        alone = n_a <= int(cfg["hook_alone_max"]) and n_na >= float(cfg["hook_alone_share"]) * n_a and n_a > 0
        if alone:
            groups.append([hook_g])
            queries.append(hook_label)
        notes.update({"hook_n_a": n_a, "hook_n_na": n_na, "hook_alone": alone})
        kind = "noun+hook"
    else:
        groups.append([noun_g])
        queries.append(noun_label)
        kind = "noun"
        hook_label = None
    brand = str(terms.get("marca", "") or "").strip()
    if brand and terms.get("nombre_conocido"):
        b = _alts([brand])
        if b:
            groups.append([tuple(b)])
            queries.append(brand.lower())
    return Concept(kind=kind, groups=groups, queries=list(dict.fromkeys(queries))[: int(cfg["max_queries"])],
                   noun=noun_label, hook=hook_label, method="llm", notes=notes, noun_group=noun_g)


def llm_terms(titles: Sequence[str], *, model: str = "qwen3:8b", image: bytes | None = None,
              timeout: float = 120) -> tuple[dict | None, dict]:
    """Ask the local model (Ollama) for the concept terms. Returns ``(terms or None, timing)``. A vision model
    (``qwen2.5vl:7b``) can also see the listing's photo."""
    from saturation_engine.services import ollama_llm

    res = ollama_llm.chat_json(model, llm_prompt(titles), images=[image] if image else None, schema=LLM_SCHEMA,
                               system=LLM_SYSTEM, temperature=0, num_predict=300, timeout=timeout, think=False)
    data = res.data if isinstance(res.data, dict) and res.data.get("sustantivo") is not None else None
    return data, {"latency_s": round(res.latency_s, 2), "load_s": res.load_s, "model": model}


# ── DB layer: measure a build and write the concept_* columns ───────────────
CONCEPT_FIELDS = ["concept_suppliers", "concept_listings", "concept_level", "concept_queries", "concept_version",
                  "concept_breakdown"]
#: Concept kinds whose count is evidence (a product noun was recognised); the others get ``concept_level`` NULL.
DETERMINED_KINDS = ("noun+hook", "noun")


def concept_level_for(n: int | None, concept: Concept, cfg: Mapping = CONCEPT_V1) -> str | None:
    """The stored level: :func:`level_of` when the concept has a product noun and a hook (or the noun alone), else
    None («sin determinar»): a name, a brand or a unique combination counts few listings, which is not evidence of
    little competition (the same reason as tipo-v1's H-528). A narrow search that still finds more than ``mid_max``
    identities («nano hidroxiapatita» 8) is a lower bound: that level is kept."""
    if concept.kind in DETERMINED_KINDS:
        return level_of(n, cfg)
    return level_of(n, cfg) if n is not None and n > int(cfg["mid_max"]) else None


def _rows(sql: str, params: list | None = None) -> list[tuple]:
    from django.db import connection

    with connection.cursor() as cur:
        cur.execute(sql, params or [])
        return cur.fetchall()


def load_index(identity_version: str | None) -> SearchIndex:
    """Search index over every active sellable listing with a supplier (today's catalogue, not only the build's:
    what the dropshipper sees in Dropi), identities of ``identity_version`` (None = accounts)."""
    from saturation_engine.services import supplier_identity as si
    from saturation_engine.services.clustering_v2.data import map_identities
    from saturation_engine.services.saturation_metrics import ELIGIBLE_LISTING_KINDS

    rows = _rows("""SELECT product_id, supplier_id, COALESCE(title, '') FROM products
                    WHERE is_active AND listing_kind = ANY(%s) AND supplier_id IS NOT NULL ORDER BY product_id""",
                 [list(ELIGIBLE_LISTING_KINDS)])
    pids = np.array([r[0] for r in rows], dtype=np.int64)
    sup = np.array([r[1] for r in rows], dtype=np.int64)
    group_of = si.load_group_map(identity_version) if identity_version else {}
    idents = map_identities(sup, group_of)
    return SearchIndex.build(pids, idents, [r[2] for r in rows])


def parse_halfvec(blobs: Sequence[bytes], dim: int = 1024) -> np.ndarray:
    """pgvector ``halfvec_send`` bytes (uint16 dim, uint16 unused, ``dim`` × float16 big-endian) → float32 (n, dim).
    Pure."""
    if not blobs:
        return np.zeros((0, dim), dtype=np.float32)
    raw = np.frombuffer(b"".join(bytes(b) for b in blobs), dtype=np.uint8).reshape(len(blobs), 4 + 2 * dim)
    return raw[:, 4:].copy().view(">f2").astype(np.float32)


def _fetch_bge_halfvec(pids: Sequence[int]) -> tuple[np.ndarray, np.ndarray]:
    """``fetch_vectors`` without psycopg 3 (its binary DLL can be blocked by Windows application control, H-705):
    the vectors travel as ``halfvec_send`` bytea through Django's psycopg2 cursor (2 KB per row)."""
    rows = _rows("SELECT product_id, halfvec_send(emb_bge::halfvec) FROM product_title_embeddings "
                 "WHERE emb_bge IS NOT NULL AND product_id = ANY(%s) ORDER BY product_id", [[int(x) for x in pids]])
    ids = np.array([r[0] for r in rows], dtype=np.int64)
    return ids, parse_halfvec([r[1] for r in rows])


def load_vectors(idx: SearchIndex, chunk: int = 8192) -> TitleVectors:
    """bge-m3 title vectors of the index's listings (``product_title_embeddings.emb_bge``), float16 and L2-normalised:
    ≈ 2 KB per listing (≈ 460 MB for 226k)."""
    try:
        from saturation_engine.services.retrieval import fetch_vectors

        import psycopg  # noqa: F401  - the binary module is what application control can block
    except ImportError:
        fetch_vectors = None

    mat = np.zeros((len(idx.pids), 1024), dtype=np.float16)
    ok = np.zeros(len(idx.pids), dtype=bool)
    for a in range(0, len(idx.pids), chunk):
        want = idx.pids[a:a + chunk]
        if fetch_vectors is None:
            ids, m = _fetch_bge_halfvec(want)
        else:
            ids, m = fetch_vectors("SELECT product_id, emb_bge FROM product_title_embeddings WHERE emb_bge IS NOT "
                                   "NULL AND product_id = ANY(%s) ORDER BY product_id", [[int(x) for x in want]], 1024)
        if not len(ids):
            continue
        pos = a + np.searchsorted(want, ids)
        m = m / np.maximum(np.linalg.norm(m, axis=1, keepdims=True), 1e-9)
        mat[pos] = m.astype(np.float16)
        ok[pos] = True
    return TitleVectors(mat=mat, ok=ok)


_LEXICON = None


def _ordinary(w: str) -> bool:
    """A use word must be an ordinary word (Spanish, or a word of use): «henna para cejas Perfect» keeps «cejas», not
    the brand-ish «perfect». Uses the ``marca-v1`` lexicon (loaded once)."""
    global _LEXICON
    from . import brand_search as bs

    if _LEXICON is None:
        try:
            _LEXICON = bs.Lexicon.load()
        except OSError:  # pragma: no cover - lexicon file missing: keep every word
            _LEXICON = bs.Lexicon()
    return bs.is_use_word(w, _LEXICON)


def use_guard(titles: Sequence[str], concept: Concept, cnt: ConceptCount, own: Sequence[int], idx: SearchIndex,
              cfg: Mapping = CONCEPT_V1) -> dict:
    """The «concepto concurrido, uso distinto» guard (agente-marca, 28 sep): the use words of the cluster's first title
    that has any (canonical, representative, then the members': :func:`use_words`) that the concept's search does not already require, the identities whose counted listings also
    carry them (own included) and ``use_mismatch`` = the concept counts more than ``low_max`` identities but only
    ``low_max`` or fewer sell it for this use. The API then neither buries the cluster by its concept nor lets the
    concept move its level. Pure (over the index)."""
    use: list[str] = []
    for t in titles:  # canonical and representative titles first, then the members' (the same product)
        use = [u for u in use_words(t) if _ordinary(u)]
        if use:
            break
    own_set = {int(r) for r in own}
    others = [int(r) for r in cnt.rows if int(r) not in own_set]
    need, rows = use_coverage(use, concept.stems(), others, idx.listing_stems)
    if not need:
        return {"use_words": use, "use_needed": [], "use_suppliers": cnt.suppliers, "use_mismatch": False}
    sup = idx.n_identities(np.asarray(sorted(own_set | set(rows)), dtype=np.int32))
    low = int(cfg["low_max"])
    return {"use_words": use, "use_needed": need, "use_suppliers": sup,
            "use_mismatch": bool(cnt.suppliers > low and sup <= low)}


@dataclass
class ConceptRun:
    build: str
    cfg: dict
    identity_version: str | None
    results: dict  # cluster_id → {"suppliers", "listings", "level", "queries", "breakdown"}
    info: dict


def _examples(idx: SearchIndex, rows: np.ndarray, own_idents: set, row_cluster: np.ndarray, k: int = 5) -> list[dict]:
    """Up to ``k`` matched listings of other identities, one per identity, preferring distinct clusters."""
    out, seen_i, seen_c = [], set(own_idents), set()
    for pass_ in (0, 1):
        for r in rows:
            ident = int(idx.identities[r])
            cl = int(row_cluster[r]) if row_cluster is not None else -1
            if ident in seen_i or (pass_ == 0 and cl in seen_c and cl >= 0):
                continue
            seen_i.add(ident)
            seen_c.add(cl)
            out.append({"product_id": int(idx.pids[r]), "identity": ident, "cluster_id": cl if cl >= 0 else None})
            if len(out) >= k:
                return out
    return out


def measure(build: str, cfg: Mapping = CONCEPT_V1, *, clusters: Sequence[int], identity_version: str | None,
            llm: Mapping[int, Mapping] | None = None, progress=None) -> ConceptRun:
    """Concept of each cluster (rules; LLM terms when ``llm`` has them) and its count over today's catalogue.
    Read-only. Memory: the index (≈ 250 MB for 226k listings) and the build's membership arrays."""
    import time as _time

    say = progress or (lambda msg: None)
    t0 = _time.monotonic()
    idx = load_index(identity_version)
    say(f"índice: {len(idx):,} listados, {len(idx.vocab):,} raíces ({_time.monotonic() - t0:.0f} s)")
    tau_sem = cfg.get("tau_sem")
    vectors = None
    if tau_sem is not None:
        vectors = load_vectors(idx)
        say(f"vectores bge-m3: {int(vectors.ok.sum()):,} de {len(idx):,} listados ({_time.monotonic() - t0:.0f} s)")
    mem = _rows("SELECT product_id, cluster_id FROM cluster_membership_v2 WHERE build_version = %s "
                "AND level = 'PRODUCT' ORDER BY product_id", [build])
    m_pid = np.array([r[0] for r in mem], dtype=np.int64)
    m_cl = np.array([r[1] for r in mem], dtype=np.int64)
    pos = np.searchsorted(idx.pids, m_pid)
    ok = (pos < len(idx.pids)) & (idx.pids[np.clip(pos, 0, len(idx.pids) - 1)] == m_pid)
    row_cluster = np.full(len(idx.pids), -1, dtype=np.int64)
    row_cluster[pos[ok]] = m_cl[ok]
    want = set(int(c) for c in clusters)
    members: dict[int, list[int]] = defaultdict(list)
    for r, c in zip(pos[ok], m_cl[ok]):
        if int(c) in want:
            members[int(c)].append(int(r))
    info_rows = _rows("""SELECT c.cluster_id, c.canonical_title, p.title FROM clusters_v2 c
                         LEFT JOIN products p ON p.product_id = c.representative_product_id
                         WHERE c.cluster_id = ANY(%s)""", [list(want)])
    titles_of = {int(c): [t for t in (ct, rt) if t] for c, ct, rt in info_rows}
    t1 = _time.monotonic()
    say(f"miembros: {len(mem):,} filas del build; {len(want):,} clústeres a medir ({t1 - t0:.0f} s)")
    results = {}
    llm = llm or {}
    for n_done, cid in enumerate(sorted(want), 1):
        own = members.get(cid, [])
        titles = titles_of.get(cid, []) + [str(t) for t in (idx.listing_title(r) for r in own) if t]
        terms = llm.get(cid)
        concept = concept_from_terms(terms, idx, titles, cfg) if terms else derive_concept(titles, idx, cfg)
        cnt = count_concept(concept, idx, own, vectors=vectors, tau_sem=tau_sem)
        own_idents = {int(idx.identities[r]) for r in own}
        guard = use_guard(titles, concept, cnt, own, idx, cfg)
        cl = row_cluster[cnt.rows]
        bd = {
            "kind": concept.kind, "method": concept.method, "noun": concept.noun, "hook": concept.hook,
            "own_suppliers": cnt.own_suppliers, "lexical_suppliers": cnt.suppliers_lexical,
            "semantic_added": cnt.semantic_added,
            "dropped_accessories": cnt.dropped_head, "clusters": int(len(np.unique(cl[cl >= 0]))),
            "noun_identities": concept.notes.get("noun_identities"), "hook_alone": concept.notes.get("hook_alone"),
            "collocation": concept.notes.get("collocation"),
            "attrs": [{k: a.get(k) for k in ("stem", "use", "n_a", "n_na", "share", "lift")}
                      for a in concept.notes.get("attrs", [])][:6],
            "examples": _examples(idx, cnt.rows, own_idents, row_cluster),
            **guard,
        }
        if concept.method == "llm":
            bd["llm"] = concept.notes.get("llm")
        results[cid] = {"suppliers": cnt.suppliers, "listings": cnt.listings,
                        "level": concept_level_for(cnt.suppliers, concept, cfg), "queries": concept.queries,
                        "breakdown": bd}
        if n_done % 10000 == 0:
            say(f"{n_done:,}/{len(want):,} clústeres ({_time.monotonic() - t1:.0f} s)")
    t2 = _time.monotonic()
    info = {"listings": len(idx), "stems": len(idx.vocab), "identity_version": identity_version,
            "measured": len(results), "llm_terms": sum(1 for c in results if c in llm),
            "timing": {"load_s": round(t1 - t0, 1), "measure_s": round(t2 - t1, 1)}}
    return ConceptRun(build=build, cfg=dict(cfg), identity_version=identity_version, results=results, info=info)


def example_titles(pids: Sequence[int]) -> dict[int, str]:
    if not pids:
        return {}
    return {int(p): t for p, t in _rows("SELECT product_id, title FROM products WHERE product_id = ANY(%s)",
                                        [[int(x) for x in pids]])}


def persist(build: str, run: ConceptRun, *, batch_size: int = 2000, only_measured: bool = False) -> dict:
    """Write ``CONCEPT_FIELDS`` of the measured winners (only those columns). Winners of the build not measured get
    them NULL (a stale value of an earlier run must not survive), unless ``only_measured`` (a run on a list of
    clusters, e.g. undoing ``concepto-v2`` there: the other rows keep their values)."""
    from django.db import transaction

    from saturation_engine.models import WinnerV2

    titles = example_titles([e["product_id"] for r in run.results.values() for e in r["breakdown"]["examples"]])
    written = cleared = 0
    with transaction.atomic():
        objs = list(WinnerV2.objects.filter(build_version=build).only("id", "cluster_id", *CONCEPT_FIELDS))
        dirty = []
        for w in objs:
            r = run.results.get(w.cluster_id)
            if r is None:
                if w.concept_version is not None and not only_measured:
                    for f in CONCEPT_FIELDS:
                        setattr(w, f, None)
                    dirty.append(w)
                    cleared += 1
                continue
            bd = dict(r["breakdown"])
            bd["examples"] = [{**e, "title": titles.get(e["product_id"])} for e in bd["examples"]]
            w.concept_suppliers = int(r["suppliers"])
            w.concept_listings = int(r["listings"])
            w.concept_level = r["level"]
            w.concept_queries = list(r["queries"])
            w.concept_version = run.cfg["version"]
            w.concept_breakdown = bd
            dirty.append(w)
            written += 1
        WinnerV2.objects.bulk_update(dirty, CONCEPT_FIELDS, batch_size=batch_size)
    return {"written": written, "cleared": cleared}


def clear(build: str) -> int:
    from saturation_engine.models import WinnerV2

    return WinnerV2.objects.filter(build_version=build).exclude(concept_version=None).update(
        **{f: None for f in CONCEPT_FIELDS})


def _pct(x: Sequence[int]) -> dict:
    a = np.asarray(list(x), dtype=float)
    if not len(a):
        return {}
    return {k: float(np.percentile(a, q)) for k, q in (("p10", 10), ("p50", 50), ("p80", 80), ("p90", 90))}


def summarize(run: ConceptRun, *, view_m: Mapping[int, int | None] | None = None,
              deliverable: Mapping[int, bool | None] | None = None) -> dict:
    """Levels, kinds and percentiles of the measured clusters, overall and per explorer view («≤ m» deliverables)."""
    def block(cids: list[int]) -> dict:
        res = [run.results[c] for c in cids]
        lv = Counter(r["level"] or "unknown" for r in res)
        kinds = Counter(r["breakdown"]["kind"] for r in res)
        return {"n": len(res), "levels": {k: lv.get(k, 0) for k in (*LEVELS, "unknown")}, "kinds": dict(kinds),
                "suppliers": _pct([r["suppliers"] for r in res]),
                "gt6": sum(1 for r in res if r["level"] and r["suppliers"] > 6),
                "gt12": sum(1 for r in res if r["level"] and r["suppliers"] > 12),
                "use_mismatch": sum(1 for r in res if r["breakdown"].get("use_mismatch"))}

    out = {"info": run.info, "all": block(list(run.results))}
    if view_m:
        by = {}
        for m in (1, 2, 3, 4):
            sel = [c for c in run.results if view_m.get(c) is not None and view_m[c] <= m
                   and (deliverable is None or deliverable.get(c))]
            by[str(m)] = block(sel)
        out["by_view"] = by
    return out
