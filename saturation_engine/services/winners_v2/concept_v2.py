"""Competencia por concepto ``concepto-v2``: cuántas identidades de proveedor venden la **misma función** (agente-concepto-v2,
H-705…H-714, D-685…D-694; ``docs/winners-v2.md`` §17.4).

Why (H-675, H-676): ``concepto-v1.1`` counts the listings that share the cluster's *noun + hook* words. On the 20 first
of the «éxito» order, 8 had their concept full in Dropi (≥ 5 stores selling the same function) and v1.1 called 6 of
them ``low``: the words are too literal («hair care» for minoxidil, «limpiador higado» misses «liver cleanse detox»),
and plain bge-m3 title neighbours do not help either (brand names dominate short titles; evidence §2).

What a dropshipper does, and what this module copies:

1. **Search terms by function** (one LLM call, :func:`terms_prompt`): what the product is, what it is for, and 3–6 short
   searches he would type in Dropi to find every product that competes for the same need (generic words, active
   ingredient, Spanish and English, no brand).
2. **Candidates** (:func:`candidates`): the listings matching any search in the catalogue index of ``concepto-v1``
   (same stems, spelling variants and synonym vetoes), plus the nearest bge-m3 title neighbours; one listing per
   identity (the closest to the cluster), at most ``max_candidates`` identities.
3. **Judge** (one LLM call, :func:`judge_prompt`): which candidates a buyer would take *instead of* this product (same
   need, same kind of product; accessories, other body parts or uses and word-only matches are out).
4. **Count** = the cluster's own identities + the accepted ones; level with the cuts of v1 (≤ 3 / 4–6 / 7–12 / > 12).
   When every candidate slot is used, the count is a lower bound.

The DB layer reuses ``concept_search`` (index, vectors, membership, ``persist``): v2 writes the same ``concept_*``
columns with ``concept_version = "concepto-v2"``; ``concepto-v1.1`` stays as it was and a run of
``score_concept_competition --version concepto-v1.1`` restores it.
"""

from __future__ import annotations

import time
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field

import numpy as np

from . import concept_search as cs

CONCEPT_V2_VERSION = "concepto-v2"

CONCEPT_V2: dict = {
    **cs.CONCEPT_V1,
    "version": CONCEPT_V2_VERSION,
    "model": "qwen3:8b",
    "max_candidates": 30,  # identities shown to the judge
    "sem_neighbours": 10,  # extra identities from the bge-m3 title neighbours of the cluster (0 = off)
    "sem_min_cos": 0.70,  # ... only if at least this close
    "accept": ("mismo", "parecido"),  # judge labels that count as a competitor
    "judge_mode": "labels3",  # labels3 (mismo / parecido / otro) or binary (si / no)
    "judge_think": False,
    "judge_chunk": 0,  # candidates per judge call (0 = all in one call)
    "max_queries": 6,
    "max_query_rows": 4000,  # a search matching more listings than this is too broad to be a concept (skipped)
    "titles_for_llm": 4,
    "tau_sem": None,  # v1's semantic recall is replaced by the neighbours above
}


# ── 1. search terms by function ─────────────────────────────────────────────
TERMS_SCHEMA: dict = {
    "type": "object",
    "properties": {
        "producto": {"type": "string"},
        "funcion": {"type": "string"},
        "busquedas": {"type": "array", "items": {"type": "string"}},
        "marca": {"type": "string"},
    },
    "required": ["producto", "funcion", "busquedas", "marca"],
}

TERMS_SYSTEM = (
    "Eres un dropshipper colombiano experto en el catálogo de Dropi. Sabes qué es cada producto aunque el título sea "
    "una marca, y buscas a sus competidores por la necesidad que resuelve, no por la marca. Respondes solo JSON."
)

TERMS_PROMPT = """Producto (títulos del proveedor; categoría: {category}):
{titles}

Devuelve:
- "producto": qué es, en 2 a 7 palabras genéricas en español, sin marca ni cantidad. Si es para un usuario concreto
  (mascotas, perros, gatos, bebés, niños, hombre, mujer), dilo.
- "funcion": para qué lo compra el cliente final, en 3 a 10 palabras.
- "busquedas": 4 a 6 búsquedas cortas (1 a 3 palabras cada una) que escribirías en el buscador de Dropi para encontrar
  TODOS los productos que compiten por esa misma necesidad, de cualquier marca:
  * el nombre genérico y sus sinónimos en Colombia, con las formas que usan los proveedores (verbo o sustantivo,
    singular o plural);
  * el ingrediente o principio activo si lo hay (aunque esté en el título) y su nombre en inglés;
  * el nombre en inglés del tipo de producto si los proveedores lo usan.
  Nunca la marca del producto, nunca una palabra suelta tan general que traiga otras cosas ("crema", "suplemento",
  "kit", "set", "spray", "gel", "aceite", "cabello").
- "marca": la marca o nombre propio del título, "" si no hay.

Ejemplos:
"ASHWAGANDHA KSM-66 60 CAPS NATURAL HEALTH" -> {{"producto": "ashwagandha en cápsulas", "funcion": "reducir el estrés
y mejorar el sueño", "busquedas": ["ashwagandha", "ashwaganda", "withania", "anti estres capsulas"], "marca": "Natural
Health"}}
"COLLAR ANTIPULGAS PERRO 8 MESES" -> {{"producto": "collar antipulgas para perro", "funcion": "proteger al perro de
pulgas y garrapatas", "busquedas": ["collar antipulgas", "antipulgas perro", "collar garrapatas", "flea collar"],
"marca": ""}}
"""


def terms_prompt(titles: Sequence[str], category: str | None = None, max_titles: int = 4) -> str:
    uniq = list(dict.fromkeys(t.strip() for t in titles if t and t.strip()))[:max_titles]
    return TERMS_PROMPT.format(titles="\n".join(f"- {t}" for t in uniq), category=category or "sin categoría")


def clean_terms(data: Mapping | None, max_queries: int = 6) -> dict | None:
    """The LLM answer with the searches folded, de-duplicated and capped; None when it has no search."""
    if not isinstance(data, Mapping):
        return None
    qs = []
    for q in data.get("busquedas") or []:
        q = " ".join(cs.words(str(q)))
        if q and q not in qs:
            qs.append(q)
    if not qs:
        return None
    return {"producto": str(data.get("producto") or "").strip(), "funcion": str(data.get("funcion") or "").strip(),
            "busquedas": qs[:max_queries], "marca": str(data.get("marca") or "").strip()}


# ── 2. candidates ────────────────────────────────────────────────────────────
#: Words that LLM searches add to a concept but that do not name it («suplemento tiroides», «crema despigmentante»,
#: «tiroides natural»): optional when the search has another word.
QUERY_GENERIC = frozenset(cs.stem(w) for w in """
suplemento suplementos natural naturales soporte apoyo crema cremas tratamiento gel aceite spray kit set capsulas
capsula polvo liquido liquida mujer mujeres hombre hombres nino ninos nina ninas producto productos cuidado salud
original premium profesional bebida jarabe tabletas gomitas
""".split())


def query_alt(q: str) -> cs.Alt:
    """A search as the stems that must all be in a title (noise words out; :data:`QUERY_GENERIC` words out when
    another word remains)."""
    alt = tuple(cs.stem(w) for w in cs.words(q) if w not in cs.NOISE_WORDS)
    core = tuple(s for s in alt if s not in QUERY_GENERIC)
    return core or alt


def query_rows(q: str, idx: cs.SearchIndex, context: set[str] | None = None, *, min_identities: int = 3,
               max_word_rows: int = 1500) -> np.ndarray:
    """Listings matching a search: every word (or its synonym group, with v1.1's vetoes in ``context``) with the
    index's spelling expansion. A search of several words that finds fewer than ``min_identities`` identities also
    takes each of its words alone when the word is specific (≤ ``max_word_rows`` listings): «infeccion vaginal» →
    «vaginal»; the judge decides afterwards."""
    alt = query_alt(q)
    if not alt:
        return np.zeros(0, dtype=np.int32)
    if len(alt) > 1 and alt in cs.SYNONYMS:  # a multi-word synonym phrase («crema dental»)
        return idx.rows_group(cs.synonym_group(alt, context))
    groups = [cs.synonym_group((s,), context) for s in alt]
    rows = idx.rows_query(groups)
    if len(alt) > 1 and idx.n_identities(rows) < min_identities:
        parts = [rows]
        for g in groups:
            r = idx.rows_group(g)
            if 0 < len(r) <= max_word_rows:
                parts.append(r)
        rows = np.unique(np.concatenate(parts)).astype(np.int32)
    return rows


def nearest(vectors: cs.TitleVectors, cen: np.ndarray, k: int = 400, chunk: int = 32768) -> list[tuple[int, float]]:
    """The ``k`` listing rows closest to ``cen`` (cosine, descending), computed in float32 chunks (no 1 GB copy)."""
    rows: list[np.ndarray] = []
    sims: list[np.ndarray] = []
    c = cen.astype(np.float32)
    for a in range(0, len(vectors.mat), chunk):
        s = vectors.mat[a:a + chunk].astype(np.float32) @ c
        s = np.where(vectors.ok[a:a + chunk], s, -1.0)
        top = np.argpartition(-s, min(k, len(s) - 1))[:k] if len(s) > k else np.arange(len(s))
        rows.append(top + a)
        sims.append(s[top])
    if not rows:
        return []
    r, s = np.concatenate(rows), np.concatenate(sims)
    order = np.argsort(-s)[:k]
    return [(int(r[i]), float(s[i])) for i in order]


@dataclass
class Candidates:
    rows: np.ndarray  # one listing row per candidate identity, closest to the cluster first
    lexical_identities: int  # distinct identities (not own) matching any search, before the cap
    per_query: dict = field(default_factory=dict)  # search → identities (not own)
    skipped: list = field(default_factory=list)  # searches too broad
    semantic: int = 0  # candidate identities that came only from the title neighbours
    capped: bool = False


def candidates(terms: Mapping, idx: cs.SearchIndex, own_rows: Sequence[int], vectors: cs.TitleVectors | None,
               cfg: Mapping = CONCEPT_V2, context: set[str] | None = None) -> Candidates:
    own = np.asarray(sorted({int(r) for r in own_rows}), dtype=np.int32)
    own_idents = {int(idx.identities[r]) for r in own}
    parts, per_q, skipped = [], {}, []
    for q in terms["busquedas"]:
        rows = query_rows(q, idx, context)
        if len(rows) > int(cfg["max_query_rows"]):
            skipped.append(q)
            continue
        rows = np.setdiff1d(rows, own, assume_unique=False)
        per_q[q] = len({int(i) for i in idx.identities[rows]} - own_idents)
        if len(rows):
            parts.append(rows)
    lex = np.unique(np.concatenate(parts)).astype(np.int32) if parts else np.zeros(0, dtype=np.int32)
    lex_idents = {int(i) for i in idx.identities[lex]} - own_idents
    cen = vectors.centroid(own) if vectors is not None else None
    if cen is not None and len(lex):
        score = vectors.cosines(lex, cen)
    else:
        score = np.zeros(len(lex), dtype=np.float32)
    best: dict[int, tuple[float, int]] = {}
    for r, s in zip(lex.tolist(), score.tolist()):
        i = int(idx.identities[r])
        if i in own_idents:
            continue
        if i not in best or s > best[i][0]:
            best[i] = (s, r)
    k = int(cfg["max_candidates"])
    ranked = sorted(best.items(), key=lambda kv: -kv[1][0])
    capped = len(ranked) > k
    chosen = [r for _, (s, r) in ranked[:k]]
    n_sem = 0
    if cen is not None and int(cfg.get("sem_neighbours") or 0) > 0:
        have = own_idents | {int(idx.identities[r]) for r in chosen}
        for r, s in nearest(vectors, cen, k=400):
            if s < float(cfg["sem_min_cos"]) or n_sem >= int(cfg["sem_neighbours"]):
                break
            i = int(idx.identities[r])
            if i in have:
                continue
            have.add(i)
            chosen.append(int(r))
            n_sem += 1
    return Candidates(rows=np.asarray(chosen, dtype=np.int32), lexical_identities=len(lex_idents), per_query=per_q,
                      skipped=skipped, semantic=n_sem, capped=capped)


# ── 3. judge ─────────────────────────────────────────────────────────────────
JUDGE_LABELS = ("mismo", "parecido", "otro")

JUDGE_SCHEMA: dict = {
    "type": "object",
    "properties": {"r": {"type": "array", "items": {"type": "string", "enum": list(JUDGE_LABELS)}}},
    "required": ["r"],
}

JUDGE_SYSTEM = (
    "Eres un dropshipper colombiano. Decides qué productos del catálogo de Dropi compiten directamente con uno dado: "
    "un cliente compraría uno u otro para la misma necesidad. Eres estricto. Respondes solo JSON."
)

JUDGE_PROMPT = """Producto de referencia: {producto}
Para qué sirve: {funcion}
Título: {title}
Categoría: {category}

Productos de otros proveedores:
{items}

Devuelve "r": una etiqueta por producto, en el mismo orden ({n} etiquetas):
- "mismo": el mismo tipo de producto para la misma necesidad (otra marca, presentación, cantidad o fórmula).
- "parecido": otro formato que resuelve EXACTAMENTE la misma necesidad del mismo usuario; un cliente dudaría entre los
  dos (gel exfoliante y sérum exfoliante; cápsulas y gotas del mismo suplemento).
- "otro": todo lo demás: otra necesidad u otro efecto, otra parte del cuerpo, otro usuario (persona frente a mascota,
  adulto frente a bebé), otro alimento u otro material; un aparato frente a un producto que se consume; un accesorio o
  repuesto; solo comparte una palabra; un combo donde el producto de referencia no es lo principal.
"""


def judge_prompt(terms: Mapping, title: str, cand_titles: Sequence[str], category: str | None = None) -> str:
    items = "\n".join(f"{i}. {(t or '').strip()[:90]}" for i, t in enumerate(cand_titles, 1))
    return JUDGE_PROMPT.format(producto=terms.get("producto") or title, funcion=terms.get("funcion") or "",
                               title=title, category=category or "sin categoría", items=items, n=len(cand_titles))


def judged(data: Mapping | None, n: int) -> list[str]:
    """The judge's labels, one per candidate (missing or invalid → «otro»)."""
    lab = list(data.get("r") or []) if isinstance(data, Mapping) else []
    out = [str(x).strip().lower() if str(x).strip().lower() in JUDGE_LABELS else "otro" for x in lab[:n]]
    return out + ["otro"] * (n - len(out))


JUDGE_BIN_SCHEMA: dict = {
    "type": "object",
    "properties": {"r": {"type": "array", "items": {"type": "string", "enum": ["si", "no"]}}},
    "required": ["r"],
}

JUDGE_BIN_PROMPT = """Producto de referencia: {producto}
Para qué sirve: {funcion}
Título: {title}
Categoría: {category}

Productos de otros proveedores:
{items}

Devuelve "r": "si" o "no" por producto, en el mismo orden ({n} respuestas).
"si" solo si un cliente que busca el producto de referencia compraría ese producto EN SU LUGAR: la misma necesidad,
el mismo usuario y el mismo uso; puede cambiar la marca, la presentación, la cantidad o el formato.
"no" si sirve para otra necesidad u otro efecto, es para otra parte del cuerpo u otro usuario (persona o mascota,
adulto o bebé), es un aparato frente a algo que se consume, es un accesorio o repuesto, o solo comparte palabras.
"""


def judge_bin_prompt(terms: Mapping, title: str, cand_titles: Sequence[str], category: str | None = None) -> str:
    items = "\n".join(f"{i}. {(t or '').strip()[:90]}" for i, t in enumerate(cand_titles, 1))
    return JUDGE_BIN_PROMPT.format(producto=terms.get("producto") or title, funcion=terms.get("funcion") or "",
                                   title=title, category=category or "sin categoría", items=items,
                                   n=len(cand_titles))


def judged_bin(data: Mapping | None, n: int) -> list[str]:
    """Binary answers mapped to the labels of :func:`judged` (si → mismo, else otro)."""
    lab = list(data.get("r") or []) if isinstance(data, Mapping) else []
    out = ["mismo" if str(x).strip().lower() in ("si", "sí") else "otro" for x in lab[:n]]
    return out + ["otro"] * (n - len(out))


# ── 4. one cluster ───────────────────────────────────────────────────────────
LLMFn = Callable[..., tuple[dict | None, dict]]  # (prompt, schema, system, think=False) → (data, timing)


def ollama_fn(model: str = "qwen3:8b", timeout: float = 180) -> LLMFn:
    from saturation_engine.services import ollama_llm

    def call(prompt: str, schema: dict, system: str, think: bool = False) -> tuple[dict | None, dict]:
        res = ollama_llm.chat_json(model, prompt, schema=schema, system=system, temperature=0,
                                   num_predict=3000 if think else 400, timeout=timeout * (3 if think else 1),
                                   think=think, keep_alive="15m", num_ctx=8192 if think else 4096)
        return (res.data if isinstance(res.data, dict) else None), {"latency_s": round(res.latency_s or 0, 2)}

    return call


def measure_cluster(titles: Sequence[str], category: str | None, own_rows: Sequence[int], idx: cs.SearchIndex,
                    vectors: cs.TitleVectors | None, llm: LLMFn, cfg: Mapping = CONCEPT_V2) -> dict:
    """Concept-v2 of one cluster: ``{"suppliers", "listings", "level", "queries", "breakdown"}`` (the shape of
    ``concept_search.measure`` results) or None when the LLM gave no usable terms."""
    t0 = time.monotonic()
    raw, tm1 = llm(terms_prompt(titles, category, int(cfg["titles_for_llm"])), TERMS_SCHEMA, TERMS_SYSTEM)
    terms = clean_terms(raw, int(cfg["max_queries"]))
    if terms is None:
        return None
    context = {cs.stem(w) for t in titles[:1] for w in cs.words(t)}
    cand = candidates(terms, idx, own_rows, vectors, cfg, context)
    own = sorted({int(r) for r in own_rows})
    own_idents = {int(idx.identities[r]) for r in own}
    acc: list[int] = []
    labels: list[str] = []
    accept = set(cfg["accept"])
    tm2: dict = {}
    if len(cand.rows):
        ctitles = [idx.listing_title(int(r)) for r in cand.rows]
        think = bool(cfg.get("judge_think"))
        size = int(cfg.get("judge_chunk") or 0) or len(ctitles)
        labels, lat = [], []
        for a in range(0, len(ctitles), size):
            part = ctitles[a:a + size]
            if cfg.get("judge_mode") == "binary":
                data, tm2 = llm(judge_bin_prompt(terms, titles[0] if titles else "", part, category),
                                JUDGE_BIN_SCHEMA, JUDGE_SYSTEM, think=think)
                labels += judged_bin(data, len(part))
            else:
                data, tm2 = llm(judge_prompt(terms, titles[0] if titles else "", part, category), JUDGE_SCHEMA,
                                JUDGE_SYSTEM, think=think)
                labels += judged(data, len(part))
            lat.append(tm2.get("latency_s"))
        tm2 = {"latency_s": round(sum(x or 0 for x in lat), 2)}
        acc = [i for i, lb in enumerate(labels) if lb in accept]
    acc_rows = [int(cand.rows[i]) for i in acc]
    acc_idents = {int(idx.identities[r]) for r in acc_rows} - own_idents
    n = len(own_idents) + len(acc_idents)
    lower_bound = cand.capped and len(acc) >= int(0.8 * len(cand.rows))
    bd = {
        "kind": "function", "method": "llm-judge", "noun": terms["producto"], "hook": None,
        "funcion": terms["funcion"], "marca": terms["marca"],
        "own_suppliers": len(own_idents), "candidates": int(len(cand.rows)),
        "lexical_suppliers": cand.lexical_identities, "semantic_candidates": cand.semantic,
        "accepted": len(acc_idents), "labels": dict(Counter(labels)),
        "same_suppliers": len(own_idents | {int(idx.identities[int(cand.rows[i])]) for i, lb in enumerate(labels)
                                            if lb == "mismo"}), "per_query": cand.per_query, "skipped_queries": cand.skipped,
        "lower_bound": bool(lower_bound),
        "rejected_examples": [{"product_id": int(idx.pids[int(r)])} for i, r in enumerate(cand.rows.tolist())
                              if i not in acc][:5],
        "examples": [{"product_id": int(idx.pids[r]), "identity": int(idx.identities[r]), "cluster_id": None}
                     for r in acc_rows[:5]],
        "use_mismatch": False,
        "judged": [[int(idx.pids[int(r)]), lb] for r, lb in zip(cand.rows.tolist(), labels)],
        "timing_s": round(time.monotonic() - t0, 2),
        "llm_latency_s": [tm1.get("latency_s"), tm2.get("latency_s")],
    }
    return {"suppliers": n, "listings": len(own) + len(acc_rows), "level": cs.level_of(n, cfg),
            "queries": terms["busquedas"], "breakdown": bd}
