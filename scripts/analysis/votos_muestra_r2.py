"""Muestra de 200 productos para la ronda 2 del «Tinder de productos» (agente-votos-2, 2026-10-15).

La ronda 1 (``votos_muestra.py``, 200 productos de ``cv2.8``) la votaron el dueño, un dropshipper y un comprador. La
ronda 2 es un **muestreo activo** sobre ``cv2.9`` (build publicado) para aprender más donde más se aprende. Reparto
exacto (200):

- ``apuesta`` (50): los mejores del orden «éxito» (``exito-v1``, el de ``?orden=exito``: mezcla por categoría) que no
  salieron en la ronda 1, sin repetir concepto (un grupo de tipo y un título parecido, bge-m3, por apuesta).
- ``duda`` (70): los de probabilidad predicha de «sí» más cercana a la frontera (muestreo por incertidumbre), repartidos
  por categoría. El modelo es una regresión logística L2 sobre los votos de la ronda 1 (etiqueta graduada del dueño
  confirmada por el dropshipper, como ``exito-v1``); rasgos: estratos y, si mejoran la AUC fuera de muestra, imagen
  SigLIP y título bge-m3. La frontera es el umbral de máxima exactitud balanceada fuera de muestra.
- ``parecido`` (40): 5 vecinos (imagen SigLIP + título bge-m3, ya en la BD) de cada uno de los 8 productos en que el
  dueño y el dropshipper dijeron «sí» los dos; nunca el mismo producto en otra cuenta (mismo clúster, misma foto,
  título casi idéntico o mismo ``title_core``).
- ``no_probable`` (25): puntuación de éxito baja (cuartil inferior de lo que el orden «éxito» considera), diversos.
- ``control`` (15): productos de la ronda 1 (sí, no y duda del dueño) para medir la consistencia. Se marcan solo en
  ``estrato`` y ``seleccion-log.json``; la tarjeta de la página no los distingue.

Mismos filtros de elegibilidad que la ronda 1 (``votos_muestra.POOL_SQL``): vigencia ``vista``, ``PRODUCT``, costo
≥ 1,000 COP, foto principal real, sin contenido adulto, visto en el censo desde 2026-09-25. Nada de los 200 de la
ronda 1 (ni el mismo clúster de ``cv2.9``) salvo los controles. Las apuestas, la zona de duda y los probables «no»
salen de lo que ``?orden=exito`` ordena (compuerta de valor aprobada, 1–4 proveedores, sin catálogo ni insumos).

Solo lectura de ``mse_dev``. **Toda la lectura va en una sola transacción ``REPEATABLE READ`` de solo lectura** y
``exito`` se lee en la primera consulta: otro agente puede reescribir ``concept_*`` y ``exito`` de ``cv2.9`` durante el
día y la muestra queda congelada con la versión y la puntuación leídas (``exito_version``, ``exito_score``). Usa
``psycopg2`` porque el ``psycopg`` binario de este equipo está bloqueado por el control de aplicaciones.

Uso (desde el worktree):

    OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 py scripts/analysis/votos_muestra_r2.py [--dry-run]

Salidas en ``docs/evidencia/votos-ronda2/``: ``muestra-200.json`` (mismo esquema que el de la ronda 1 más
``exito_version``, ``exito_score``, ``prob_si``), ``pagina-ids.json``, ``fotos/<product_id>.jpg``,
``composicion.md`` y ``seleccion-log.json``.
"""

from __future__ import annotations

import argparse
import json
import math
import random
import re
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))
import votos_analisis as va  # noqa: E402
import votos_muestra as vm  # noqa: E402
from saturation_engine.services.image_urls import image_url_candidates  # noqa: E402

OUT_DIR = ROOT / "docs" / "evidencia" / "votos-ronda2"
R1_DIR = ROOT / "docs" / "evidencia" / "muestra-votos"
BUILD = "cv2.9"
SEED = 20261015
QUOTAS = {"apuesta": 50, "duda": 70, "parecido": 40, "no_probable": 25, "control": 15}
N_TOTAL = sum(QUOTAS.values())
PER_WINNER = 5
CONTROL_PLAN = {"si": 7, "no": 7, "duda": 1}     # voto del dueño en la ronda 1
MIX_EXP = 0.5                                     # exito.MIX_EXP: la mezcla por categoría de ?orden=exito
EXITO_MAX_SUPPLIERS = 4                           # views/v2/winners.EXITO_MAX_SUPPLIERS
EXCLUDED_KINDS = ("catalog", "insumo")            # views/v2/winners.EXCLUDED_KINDS
CONCEPT_ORDER = ("low", "mid", "high", "saturated")
OWNER, DROPSHIPPER = "Sebas", "Alexander"
TITLE_DUP_STRATUM = 0.80    # coseno bge-m3 entre títulos del mismo estrato = el mismo concepto
TITLE_DUP_ANY = 0.80        # y entre estratos distintos (una apuesta no repite el concepto de un parecido)
TITLE_DUP_NEIGHBORS = 0.92  # entre dos vecinos de un mismo ganador
SAME_PRODUCT_IMG = 0.93     # coseno SigLIP de la foto principal frente al ganador = la misma foto
SAME_PRODUCT_TITLE = 0.95   # coseno bge-m3 frente al ganador = el mismo título en otra cuenta
DUDA_BAND = 280            # banda de candidatos más cercanos a la frontera entre los que se reparte la zona de duda
STAGE2_SIZE = 3000          # candidatos con embeddings para la zona de duda
NO_PROB_QUANTILE = 0.25     # «puntuación baja de éxito»: cuartil inferior
# Revisión a ojo de las hojas de contacto de la ronda 2 (2026-10-15): se rechazan al elegirlos.
REVISION_VISUAL_R2 = {
    2164790: "la foto es una captura de pantalla de un video, no el producto",
    2203082: "la foto son dos ojos de dibujo animado, no un suplemento",
}
#: Contenido adulto que el filtro de la ronda 1 no cubre («Doble Estimulación Max» era un vibrador sin categoría).
ADULT_EXTRA_RE = re.compile(r"\b(estimulacion|ereccion|orgasm\w*|masturb\w*|pene|clitor\w*|potenciador sexual)\b")
STRATA_VOCAB = {
    "categoria": [*vm.CAT_GROUPS, "otros"],
    "banda_costo": [b for b, *_ in vm.COST_BANDS],
    "tipo": vm.TYPE_VALUES,
    "saturacion": vm.LEVELS,
    "demanda": vm.DEMAND_VALUES,
}
CAT_LABEL = {"belleza": "Belleza", "bienestar": "Bienestar", "salud": "Salud", "hogar": "Hogar",
             "tecnologia": "Tecnología", "herramientas": "Herramientas", "vehiculos": "Vehículos",
             "jugueteria": "Juguetería", "mascotas": "Mascotas", "bebe": "Bebé", "deportes": "Deportes",
             "moda": "Moda", "otros": "Otros"}


# ── funciones puras ───────────────────────────────────────────────────────────────────────────────────────────────
def vote_value(v: str | None) -> float | None:
    """sí = 1, duda = 0.5, no = 0 (como ``exito-v1``)."""
    return {"S": 1.0, "D": 0.5, "N": 0.0}.get(v)


def graded_label(owner: str | None, dropshipper: str | None) -> float | None:
    """Etiqueta graduada de ``exito-v1``: 0.75·dueño + 0.25·dropshipper (el dueño manda). ``None`` si falta el dueño;
    sin dropshipper cuenta solo el dueño."""
    o = vote_value(owner)
    if o is None:
        return None
    d = vote_value(dropshipper)
    return o if d is None else 0.75 * o + 0.25 * d


def binary_label(g: float | None) -> int | None:
    """1 si g ≥ 0.75 (sí del dueño), 0 si g ≤ 0.25; las zonas de duda (entre medias) no entrenan."""
    if g is None:
        return None
    return 1 if g >= 0.75 - 1e-9 else 0 if g <= 0.25 + 1e-9 else None


def votes_by_rater(records: list[dict], id_map: dict[str, int]) -> dict[str, dict[int, str]]:
    """``{votante: {product_id: S|N|D}}`` desde los registros de ``votos_analisis.parse_codes``."""
    out: dict[str, dict[int, str]] = defaultdict(dict)
    for r in records:
        pid = id_map.get(r["producto_id"])
        if pid is not None:
            out[r["alias"]][pid] = r["voto"]
    return dict(out)


def winners_both_yes(votes: dict[str, dict[int, str]], owner=OWNER, dropshipper=DROPSHIPPER) -> list[int]:
    """Productos en que el dueño y el dropshipper dijeron «sí» (los 8 ganadores de la ronda 1)."""
    o, d = votes.get(owner, {}), votes.get(dropshipper, {})
    return sorted(p for p, v in o.items() if v == "S" and d.get(p) == "S")


def pick_controls(votes: dict[str, dict[int, str]], winners: list[int], rng: random.Random, plan=None,
                  owner=OWNER, dropshipper=DROPSHIPPER) -> dict[str, list[int]]:
    """Candidatos a control por voto del dueño, en orden de preferencia (se toman los primeros que sigan siendo
    elegibles). Los «sí» empiezan por 2 ganadores (lo más valioso de comprobar) y siguen con los demás sí del dueño
    mezclando los confirmados y los no confirmados por el dropshipper; los «no» mezclan los unánimes y los que el
    dropshipper salvó."""
    plan = plan or CONTROL_PLAN
    o, d = votes.get(owner, {}), votes.get(dropshipper, {})
    by = {"si": [p for p, v in o.items() if v == "S"], "no": [p for p, v in o.items() if v == "N"],
          "duda": [p for p, v in o.items() if v == "D"]}
    out: dict[str, list[int]] = {}
    win = sorted(winners)
    rng.shuffle(win)
    for k, pids in by.items():
        pids = sorted(pids)
        rng.shuffle(pids)
        if k == "si":
            rest = [p for p in pids if p not in winners]
            conf = [p for p in rest if d.get(p) == "S"]
            noconf = [p for p in rest if d.get(p) != "S"]
            mixed = [x for pair in zip(noconf, conf + noconf[len(noconf):]) for x in pair]
            mixed += [p for p in noconf + conf if p not in mixed]
            out[k] = win[:2] + mixed + win[2:]
        elif k == "no":
            unan = [p for p in pids if d.get(p) == "N"]
            saved = [p for p in pids if d.get(p) != "N"]
            mixed = [x for pair in zip(unan, saved + unan[len(saved):]) for x in pair]
            mixed += [p for p in unan + saved if p not in mixed]
            out[k] = mixed
        else:
            out[k] = pids
    return out


def strata_vec(d: dict) -> list[float]:
    """Rasgos de estratos de un producto (``categoria``, ``banda_costo``, ``tipo``, ``saturacion``, ``demanda``,
    ``costo_cop``): uno-caliente con un vocabulario fijo + log del costo."""
    out: list[float] = []
    for dim, vocab in STRATA_VOCAB.items():
        v = d.get(dim)
        out += [1.0 if v == x else 0.0 for x in vocab]
    out.append(math.log(max(1, d.get("costo_cop") or 1)))
    return out


def balanced_threshold(y, p) -> tuple[float, float]:
    """Umbral de ``p`` que maximiza la exactitud balanceada (media de sensibilidad y especificidad) y su valor."""
    y = np.asarray(y)
    p = np.asarray(p, dtype=float)
    best_t, best = 0.5, -1.0
    for t in np.unique(p):
        pred = p >= t
        tpr = float(pred[y == 1].mean()) if (y == 1).any() else 0.0
        tnr = float((~pred[y == 0]).mean()) if (y == 0).any() else 0.0
        b = (tpr + tnr) / 2
        if b > best + 1e-12:
            best, best_t = b, float(t)
    return best_t, best


def uncertainty_order(rows: list[dict], t: float, rng: random.Random) -> list[dict]:
    """Filas por cercanía de ``prob_si`` a la frontera ``t`` (las más inciertas primero); empates al azar."""
    keyed = [(abs(r["prob_si"] - t), rng.random(), i) for i, r in enumerate(rows)]
    return [rows[i] for _, _, i in sorted(keyed)]


def fill_by_quota(order: list[dict], quotas: dict[str, int], key: str, accept) -> list[dict]:
    """Recorre ``order`` y toma las filas que ``accept(row)`` deje, hasta ``quotas[row[key]]`` por valor de ``key``.
    Segunda pasada: lo que no se llenó se completa con las más inciertas de cualquier valor. Devuelve los tomados."""
    got: Counter = Counter()
    taken: list[dict] = []
    seen: set[int] = set()
    for pass_no in (1, 2):
        total = sum(quotas.values())
        for r in order:
            if len(taken) >= total:
                break
            if id(r) in seen:
                continue
            if pass_no == 1 and got[r[key]] >= quotas.get(r[key], 0):
                continue
            seen.add(id(r))
            if accept(r):
                taken.append(r)
                got[r[key]] += 1
    return taken


def exito_order_key(r: dict) -> tuple:
    """Orden puro de ``?orden=exito`` (views/v2/winners): exito_score ↓, vigencia (sin_ver_censo después), nivel de
    saturación ↑, rango del concepto ↑, vendibilidad ↓, valor ↓, proveedores ↑, cluster_id."""
    lvl = vm.LEVELS.index(vm.saturation_level(r.get("gate_passed"), r.get("sat_view_m"), r.get("brand_suppliers")))
    if r.get("use_mismatch") in (True, "true", "True"):
        conc = 1
    else:
        conc = CONCEPT_ORDER.index(r["concept_level"]) if r.get("concept_level") in CONCEPT_ORDER else 1
    score = r.get("exito_score")
    return (-(score if score is not None else -1e18), 1 if r.get("vigencia") == "sin_ver_censo" else 0, lvl, conc,
            -(r.get("sellability_score") if r.get("sellability_score") is not None else -1e18),
            -(r.get("value_score") if r.get("value_score") is not None else -1e18),
            r["n_suppliers"] if r.get("n_suppliers") is not None else 1e18, r["cluster_id"])


def exito_mixed_order(rows: list[dict], mix_exp: float = MIX_EXP) -> list[dict]:
    """Réplica de ``?orden=exito`` (D-647): puesto k de cada clúster dentro de su categoría (``exito_breakdown.cat``) en
    el orden puro y lista por ``exito_score / k^mix_exp``; dentro de una categoría el orden no cambia. ``rows`` ya
    trae solo lo que pasa los filtros (compuerta, 1–4 proveedores, sin catálogo ni insumos)."""
    pure = sorted(rows, key=exito_order_key)
    k: Counter = Counter()
    mixed = []
    for i, r in enumerate(pure):
        c = r.get("cat")
        k[c] += 1
        s = r.get("exito_score")
        mixed.append((-((s if s is not None else -1.0) / (k[c] ** mix_exp)), i, r))
    mixed.sort(key=lambda t: (t[0], t[1]))
    out = []
    for pos, (_, _, r) in enumerate(mixed, 1):
        out.append({**r, "exito_rank_mix": pos})
    return out


_STOP = {"para", "con", "sin", "los", "las", "del", "por", "kit", "set", "pack", "combo", "caja", "unidades", "unidad",
         "und", "tipo", "como", "mas", "muy", "pro", "plus", "max", "nuevo", "nueva", "premium", "original"}


def concept_stems(title: str | None) -> frozenset:
    """Raíces (5 letras) de las palabras con contenido de un título: sin tildes, sin números ni palabras vacías."""
    out = set()
    for w in re.findall(r"[a-z]+", vm.fold(title)):
        if len(w) >= 4 and w not in _STOP:
            out.add(w[:5])
    return frozenset(out)


def concept_overlap(a: str | None, b: str | None) -> bool:
    """Dos títulos del mismo concepto: comparten ≥ 2 raíces y al menos 2/3 de las del título más corto («mascara de
    labios tratamiento» frente a «mascarilla de labios»)."""
    sa, sb = concept_stems(a), concept_stems(b)
    k = len(sa & sb)
    return k >= 2 and k / max(1, min(len(sa), len(sb))) >= 2 / 3


def cos(a, b) -> float:
    return float(np.dot(a, b))


def combine_similarity(sim_img: float | None, sim_tit: float | None) -> float | None:
    """Similitud de un vecino con un ganador: media de los dos cosenos; con uno solo, ese."""
    vals = [s for s in (sim_img, sim_tit) if s is not None]
    return float(sum(vals) / len(vals)) if vals else None


def same_product(sim_img, sim_tit, same_cluster: bool, same_core: bool) -> str | None:
    """Motivo por el que un vecino es **el mismo producto** que el ganador en otra cuenta (se descarta), o ``None``."""
    if same_cluster:
        return "mismo_cluster"
    if same_core:
        return "mismo_title_core"
    if sim_img is not None and sim_img >= SAME_PRODUCT_IMG:
        return f"misma_foto:{sim_img:.3f}"
    if sim_tit is not None and sim_tit >= SAME_PRODUCT_TITLE:
        return f"mismo_titulo:{sim_tit:.3f}"
    return None


def page_ids(items: list[dict], seed: int, prefix: str = "w") -> list[dict]:
    """Ids de página ``w001…`` en orden barajado (semilla ``seed``); devuelve los items en ese orden con ``id``."""
    order = list(range(len(items)))
    random.Random(seed).shuffle(order)
    out = []
    for pos, idx in enumerate(order, 1):
        out.append({**items[idx], "id": f"{prefix}{pos:03d}"})
    return out


def page_map(items: list[dict]) -> list[dict]:
    """``pagina-ids.json``: ``[{id, t, c, k, f}]`` como en la ronda 1 (título con mayúscula inicial, categoría con
    nombre, costo y foto)."""
    out = []
    for it in items:
        t = it["titulo"]
        out.append({"id": it["id"], "t": t[:1].upper() + t[1:], "c": CAT_LABEL.get(it["categoria"], it["categoria"]),
                    "k": it["costo_cop"], "f": it["foto"]})
    return out


def quota_by_sqrt(sizes: dict[str, int], total: int, min_per: int = 1) -> dict[str, int]:
    return vm.category_targets({k: v for k, v in sizes.items() if v > 0}, total, min_per=min_per)


# ── BD (psycopg2, una sola transacción de solo lectura con instantánea fija) ──────────────────────────────────────
def connect():
    import psycopg2

    env = vm.read_env(ROOT / ".env")
    conn = psycopg2.connect(host=env.get("POSTGRES_HOST", "localhost"), port=env.get("POSTGRES_PORT", "5434"),
                            dbname=env.get("POSTGRES_DB", "mse_dev"), user=env.get("POSTGRES_USER"),
                            password=env.get("POSTGRES_PASSWORD"),
                            options="-c default_transaction_read_only=on -c statement_timeout=900000 "
                                    "-c max_parallel_workers_per_gather=0")
    conn.set_session(isolation_level="REPEATABLE READ", readonly=True, autocommit=False)
    return conn


EXITO_SQL = """
SELECT w.cluster_id, w.exito_score, w.exito_version, w.exito_breakdown->>'cat' AS cat, w.vigencia, w.gate_passed,
       w.n_suppliers, w.type_kind, w.concept_level, w.sat_view_m, w.brand_suppliers, w.sellability_score,
       w.value_score, w.concept_breakdown->>'use_mismatch' AS use_mismatch
FROM winners_v2 w WHERE w.build_version = %(build)s
"""
R1_CLUSTERS_SQL = """
SELECT DISTINCT cm.cluster_id FROM cluster_membership_v2 cm
WHERE cm.build_version = %(build)s AND cm.product_id = ANY(%(pids)s)
"""
VEC_SQL_IMG = """
SELECT DISTINCT ON (pi.product_id) pi.product_id, ie.embedding_visual::text
FROM product_images pi JOIN image_embeddings ie ON ie.image_id = pi.id AND ie.stale_since IS NULL
WHERE pi.position = 0 AND pi.product_id = ANY(%s) AND ie.embedding_visual IS NOT NULL
ORDER BY pi.product_id, ie.image_id
"""
VEC_SQL_TIT = "SELECT product_id, emb_bge::text FROM product_title_embeddings WHERE product_id = ANY(%s) AND emb_bge IS NOT NULL"


def _unit(txt: str) -> np.ndarray:
    v = np.asarray(json.loads(txt), dtype=np.float32)
    n = float(np.linalg.norm(v))
    return v / n if n else v


class Vectors:
    """Embeddings de la foto principal (SigLIP) y del título (bge-m3), con caché; todos L2-normalizados."""

    def __init__(self, conn):
        self.conn = conn
        self.img: dict[int, np.ndarray | None] = {}
        self.tit: dict[int, np.ndarray | None] = {}

    def load(self, pids, chunk: int = 1000) -> None:
        todo = sorted({int(p) for p in pids} - set(self.img))
        for i in range(0, len(todo), chunk):
            part = todo[i:i + chunk]
            with self.conn.cursor() as cur:
                cur.execute(VEC_SQL_IMG, (part,))
                got_i = {int(p): _unit(t) for p, t in cur.fetchall() if t}
                cur.execute(VEC_SQL_TIT, (part,))
                got_t = {int(p): _unit(t) for p, t in cur.fetchall() if t}
            for p in part:
                self.img[p], self.tit[p] = got_i.get(p), got_t.get(p)

    def get(self, pid: int):
        self.load([pid])
        return self.img.get(int(pid)), self.tit.get(int(pid))

    def knn(self, kind: str, vec: np.ndarray, k: int) -> list[tuple[int, float]]:
        """Vecinos por pgvector (exacto, sin índice). ``kind``: ``img`` (todas las fotos vigentes) o ``tit``."""
        txt = "[" + ",".join(f"{x:.6f}" for x in vec) + "]"
        if kind == "img":
            sql = ("SELECT ie.product_id, 1 - (ie.embedding_visual <=> %(v)s::vector) FROM image_embeddings ie "
                   "WHERE ie.stale_since IS NULL AND ie.embedding_visual IS NOT NULL "
                   "ORDER BY ie.embedding_visual <=> %(v)s::vector LIMIT %(k)s")
        else:
            sql = ("SELECT t.product_id, 1 - (t.emb_bge <=> %(v)s::vector) FROM product_title_embeddings t "
                   "WHERE t.emb_bge IS NOT NULL ORDER BY t.emb_bge <=> %(v)s::vector LIMIT %(k)s")
        with self.conn.cursor() as cur:
            cur.execute(sql, {"v": txt, "k": k})
            return [(int(p), float(c)) for p, c in cur.fetchall()]


# ── selección ─────────────────────────────────────────────────────────────────────────────────────────────────────
class SelectorR2(vm.Selector):
    """``votos_muestra.Selector`` con las reglas de la ronda 2: nada de la ronda 1 (salvo los controles), un grupo de
    tipo por apuesta/duda/no_probable, títulos parecidos (bge-m3) = el mismo concepto, y tope por proveedor."""

    def __init__(self, targets, checker, log, vectors: Vectors, r1_pids: set[int], r1_clusters: set[int]):
        super().__init__(targets, checker, log)
        self.vectors, self.r1_pids, self.r1_clusters = vectors, r1_pids, r1_clusters
        self.stratum = "control"
        self.meta: dict[int, str] = {}      # product_id → estrato de la ronda 2

    def set_stratum(self, name: str, targets: dict | None = None) -> None:
        self.stratum = name
        if targets is not None:
            self.targets = targets
        self.counts = {d: Counter() for d in vm.DIMS}
        for r in self.chosen:
            if r["grupo"] == name:
                for d in vm.DIMS:
                    self.counts[d][r[d]] += 1

    def allowed(self, row: dict, strict: bool = True) -> str | None:
        pid = int(row["product_id"])
        if pid in vm.REVISION_VISUAL or pid in REVISION_VISUAL_R2:
            return "revision_visual"
        if self.stratum != "control" and (pid in self.r1_pids or row["cluster_id"] in self.r1_clusters):
            return "ronda1"
        if row["cluster_id"] in self.clusters:
            return "cluster_repetido"
        if strict and self.by_identity[row["identidad"]] >= vm.MAX_PER_SUPPLIER:
            return "tope_proveedor"
        if strict and self.stratum in ("apuesta", "duda", "no_probable") and row.get("type_group") is not None:
            key = (row["tipo"], row["type_group"])
            if self.type_groups[key] >= (vm.INSUMO_PER_GROUP if row["tipo"] == "insumo" else 1):
                return "grupo_tipo_repetido"
        core = (row.get("title_core") or "").strip()
        if core and core in self.cores:
            return "title_core_repetido"
        if self.stratum != "parecido":
            for r in self.chosen:
                if concept_overlap(row.get("title"), r.get("title")):
                    return f"concepto_parecido:{int(r['product_id'])}"
        _, tv = self.vectors.get(pid)
        if tv is not None:
            for r in self.chosen:
                if self.stratum == "parecido" and r["grupo"] == "control":
                    continue
                if self.stratum == "parecido" and r["grupo"] == "parecido":
                    thr = TITLE_DUP_NEIGHBORS
                elif r["grupo"] == self.stratum:
                    thr = TITLE_DUP_STRATUM
                else:
                    thr = TITLE_DUP_ANY if self.stratum != "parecido" else 1.1
                ov = self.vectors.tit.get(int(r["product_id"]))
                if ov is not None and cos(tv, ov) >= thr:
                    return f"titulo_parecido:{int(r['product_id'])}:{cos(tv, ov):.3f}"
        return None


def owner_eligibility(r: dict, cutoff_dt: datetime) -> str | None:
    """Mismas condiciones que los buenos del dueño de la ronda 1 (listado propio), para los controles."""
    if r.get("cluster_id") is None:
        return "sin clúster PRODUCT en el build"
    if r.get("vigencia") != "vista":
        return f"vigencia={r.get('vigencia')}"
    if not r.get("is_active") or r.get("listing_kind") != "PRODUCT":
        return f"activo={r.get('is_active')} listing_kind={r.get('listing_kind')}"
    if r.get("last_seen_at") is None or r["last_seen_at"] < cutoff_dt:
        return f"last_seen_at={r.get('last_seen_at')}"
    if (r.get("sale_price") or 0) < vm.MIN_COST_COP:
        return "costo < mínimo"
    if not r.get("image_id"):
        return "sin foto en posición 0"
    if not r.get("is_product_photo"):
        return "foto no real"
    if not r.get("emb_fresh"):
        return "embedding de la foto desactualizado"
    return None


def make_clf(blocks, cs, inner):
    from sklearn.linear_model import LogisticRegressionCV
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import FunctionTransformer, StandardScaler

    weights = np.concatenate([np.full(d, 1 / math.sqrt(d)) for d in blocks])
    return make_pipeline(StandardScaler(), FunctionTransformer(va._scale_columns, kw_args={"w": weights}),
                         LogisticRegressionCV(Cs=cs, cv=inner, scoring="roc_auc", max_iter=2000))


def fit_model(X, y, blocks):
    cs = np.logspace(-4, 1, 8)
    inner = max(2, min(4, int(np.bincount(y).min())))
    return make_clf(blocks, cs, inner).fit(X, y)


def feature_matrix(rows: list[dict], vecs: Vectors | None, use_emb: bool):
    """(X, bloques): estratos y, si ``use_emb``, imagen SigLIP y título bge-m3 (ceros si faltan)."""
    S = np.asarray([strata_vec(r) for r in rows], dtype=float)
    if not use_emb:
        return S, [S.shape[1]]
    di = dt = None
    for r in rows:
        i, t = vecs.get(int(r["product_id"]))
        di = len(i) if i is not None else di
        dt = len(t) if t is not None else dt
    I = np.zeros((len(rows), di or 1))
    T = np.zeros((len(rows), dt or 1))
    for n, r in enumerate(rows):
        i, t = vecs.get(int(r["product_id"]))
        if i is not None:
            I[n] = i
        if t is not None:
            T[n] = t
    return np.hstack([S, I, T]), [S.shape[1], I.shape[1], T.shape[1]]


def md_table(title, rows, head):
    return vm.md_table(title, rows, head)


def build_item(r: dict, round_id: str | None = None) -> dict:
    """Producto de ``muestra-200.json``: el mismo esquema de la ronda 1 (``id`` se asigna después)."""
    pid = int(r["product_id"])
    e = {"grupo": r["grupo"], "categoria": r["categoria"], "banda_costo": r["banda_costo"], "tipo": r["tipo"],
         "saturacion": r["saturacion"], "demanda": r["demanda"]}
    for k in ("parecido_a", "control", "exito_rank_mezcla", "prob_fuente"):
        if r.get(k) is not None:
            e[k] = r[k]
    return {
        "id": None, "product_id": pid, "cluster_id": int(r["cluster_id"]),
        "titulo": vm.clean_title(r["title"]), "titulo_original": r["title"],
        "categoria": r["categoria"], "categoria_dropi": r["categoria_dropi"], "costo_cop": r["costo_cop"],
        "foto": f"fotos/{pid}.jpg",
        "foto_url": image_url_candidates(r["image_url"], "https://d39ru7awumhhs2.cloudfront.net/")[0],
        "estrato": e,
        "senales": {
            "n_proveedores": r.get("n_suppliers"), "demand_units": r.get("demand_units"),
            "demand_users": r.get("demand_users"), "concept_level": r.get("concept_level"),
            "type_level": r.get("type_level"), "type_group": r.get("type_group"),
            "brand_suppliers": r.get("brand_suppliers"), "gate_passed": r.get("gate_passed"),
            "sat_view_m": r.get("sat_view_m"),
            "precio_sugerido_cop": None if r.get("suggested_price") is None else int(r["suggested_price"]),
            "foto_score_no_producto": round(float(r["photo_score"]), 4) if r.get("photo_score") is not None else None,
        },
        "proveedor": r.get("store_name") or r.get("supplier_name"), "supplier_id": r.get("supplier_id"),
        "exito_version": r.get("exito_version"),
        "exito_score": None if r.get("exito_score") is None else round(float(r["exito_score"]), 2),
        "prob_si": None if r.get("prob_si") is None else round(float(r["prob_si"]), 4),
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--build", default=BUILD)
    ap.add_argument("--seed", type=int, default=SEED)
    ap.add_argument("--out-dir", default=str(OUT_DIR))
    ap.add_argument("--stage2", type=int, default=STAGE2_SIZE)
    ap.add_argument("--dry-run", action="store_true", help="sin descargar fotos ni escribir la muestra")
    args = ap.parse_args(argv)

    t0 = time.time()
    out_dir = Path(args.out_dir)
    photo_dir = out_dir / "fotos"
    if not args.dry_run:
        photo_dir.mkdir(parents=True, exist_ok=True)
        for old in photo_dir.glob("*.jpg"):
            old.unlink()
    rng = random.Random(args.seed)
    conn = connect()
    params = {"build": args.build, "detector": vm.DETECTOR, "cutoff": vm.SEEN_CUTOFF, "sg": vm.IDENTITY_VERSION,
              "min_cost": vm.MIN_COST_COP}
    log: list[dict] = []

    # 0. exito: UNA lectura, la primera consulta de la instantánea.
    allw = vm.fetch_dicts(conn, EXITO_SQL, params)
    read_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    exito_by_cluster = {r["cluster_id"]: r for r in allw}
    versions = Counter(r["exito_version"] for r in allw)
    n_scored = sum(1 for r in allw if r["exito_score"] is not None)
    print(f"exito leído {read_at}: {len(allw)} filas, {n_scored} con puntuación, versiones {dict(versions)}")

    # 1. Votos de la ronda 1.
    records = []
    for f in sorted((R1_DIR / "votos-reales").glob("*.txt")):
        records += va.parse_codes(f.read_text(encoding="utf-8"))
    id_map = va.load_id_map(R1_DIR / "pagina-ids.json")
    votes = votes_by_rater(records, id_map)
    r1 = json.loads((R1_DIR / "muestra-200.json").read_text(encoding="utf-8"))["productos"]
    r1_by_pid = {int(p["product_id"]): p for p in r1}
    r1_pids = set(r1_by_pid)
    winners = winners_both_yes(votes)
    print(f"ronda 1: {len(r1_pids)} productos; votantes {sorted(votes)}; ganadores {winners}")

    # 2. R1 con los estratos de cv2.9 (para el modelo) y los clústeres de cv2.9 que contienen a la ronda 1.
    r1_rows_raw = vm.fetch_dicts(conn, vm.OWNER_SQL, {**params, "pids": sorted(r1_pids)})
    r1_rows = {int(r["product_id"]): r for r in r1_rows_raw}
    r1_clusters = {c for (c,) in _fetch_rows(conn, R1_CLUSTERS_SQL, {**params, "pids": sorted(r1_pids)})}
    cutoff_dt = datetime.fromisoformat(vm.SEEN_CUTOFF)

    # 3. Universo (mismo POOL_SQL que la ronda 1, sobre cv2.9) y filtros del orden «éxito».
    pool_raw = vm.fetch_dicts(conn, vm.POOL_SQL, params)
    pool = []
    for r in pool_raw:
        er = vm.enrich(r)
        if er is None or vm.ADULT_TITLE_RE.search(vm.fold(er.get("title")))                 or ADULT_EXTRA_RE.search(vm.fold(er.get("title"))):
            continue
        x = exito_by_cluster.get(er["cluster_id"], {})
        er["exito_score"], er["exito_version"], er["cat"] = x.get("exito_score"), x.get("exito_version"), x.get("cat")
        pool.append(er)
    pool.sort(key=lambda r: r["cluster_id"])
    pool_by_pid = {int(r["product_id"]): r for r in pool}
    print(f"universo: {len(pool_raw)} clústeres elegibles, {len(pool)} sin contenido adulto "
          f"({time.time()-t0:.0f} s)")

    def passes_exito_filters(x: dict) -> bool:
        return bool(x.get("gate_passed")) and x.get("n_suppliers") is not None \
            and 1 <= x["n_suppliers"] <= EXITO_MAX_SUPPLIERS and x.get("type_kind") not in EXCLUDED_KINDS

    ordered_all = exito_mixed_order([x for x in allw if passes_exito_filters(x)])
    print(f"orden éxito: {len(ordered_all)} clústeres pasan sus filtros")
    mix_rank = {x["cluster_id"]: x["exito_rank_mix"] for x in ordered_all}
    cand = [r for r in pool if r["cluster_id"] in mix_rank and r["cluster_id"] not in r1_clusters
            and int(r["product_id"]) not in r1_pids]
    for r in cand:
        r["exito_rank_mezcla"] = mix_rank[r["cluster_id"]]
    print(f"candidatos de la ronda 2 (elegibles, en el orden éxito, fuera de la ronda 1): {len(cand)}")

    # 4. Modelo de P(sí) con los votos de la ronda 1.
    vecs = Vectors(conn)
    vecs.load(r1_pids)
    train = []
    for pid in sorted(r1_pids):
        g = binary_label(graded_label(votes.get(OWNER, {}).get(pid), votes.get(DROPSHIPPER, {}).get(pid)))
        if g is None:
            continue
        raw = r1_rows.get(pid)
        if raw is not None and raw.get("cluster_id") is not None:
            enr = vm.enrich(dict(raw))
        else:
            enr = None
        if enr is not None:
            row, src = enr, "cv2.9"
        else:
            e = r1_by_pid[pid]["estrato"]
            row, src = {**e, "costo_cop": r1_by_pid[pid]["costo_cop"], "product_id": pid}, "ronda1"
        row["product_id"] = pid
        train.append({**row, "y": g, "fuente_estratos": src})
    y = np.asarray([t["y"] for t in train])
    print(f"entrenamiento: {len(train)} productos, {int(y.sum())} sí; estratos de cv2.9 en "
          f"{sum(t['fuente_estratos'] == 'cv2.9' for t in train)}")
    Xs, bs = feature_matrix(train, None, False)
    Xf, bf = feature_matrix(train, vecs, True)
    ev_s = va.evaluate(Xs, y, repeats=5, seed=args.seed, blocks=bs)
    ev_f = va.evaluate(Xf, y, repeats=5, seed=args.seed, blocks=bf)
    use_emb = ev_f["auc_p05"] > ev_s["auc_p05"] + 0.01
    ev = ev_f if use_emb else ev_s
    thr, bacc = balanced_threshold(y, ev["oof"])
    model = fit_model(Xf if use_emb else Xs, y, bf if use_emb else bs)
    modelo_meta = {
        "etiqueta": "y = 1 si 0.75·dueño + 0.25·dropshipper ≥ 0.75 (sí del dueño), 0 si ≤ 0.25; la zona intermedia no entrena",
        "n": len(train), "positivos": int(y.sum()),
        "solo_estratos": {k: ev_s[k] for k in ("auc", "auc_p05", "auc_p95", "bacc", "brier")},
        "estratos_imagen_titulo": {k: ev_f[k] for k in ("auc", "auc_p05", "auc_p95", "bacc", "brier")},
        "elegido": "estratos+imagen+titulo" if use_emb else "solo_estratos",
        "frontera_prob_si": round(thr, 4), "exactitud_balanceada_en_la_frontera": round(bacc, 4),
    }
    print(json.dumps(modelo_meta, ensure_ascii=False))
    oof_by_pid = {t["product_id"]: p for t, p in zip(train, ev["oof"])}

    def predict(rows: list[dict]) -> np.ndarray:
        if use_emb:
            vecs.load([int(r["product_id"]) for r in rows])
        X, _ = feature_matrix(rows, vecs, use_emb)
        return model.predict_proba(X)[:, 1]

    # 5. Selección.
    checker = vm.PhotoChecker(conn, photo_dir, args.dry_run)
    r1_checker_note = "fotos de la ronda 1 no se comparan con las de la ronda 2 salvo los controles"
    sel = SelectorR2({"categoria": {}}, checker, log, vecs, r1_pids, r1_clusters)

    # 5a. Controles (ronda 1): sí/no/duda del dueño que sigan siendo elegibles hoy.
    plan = pick_controls(votes, winners, rng)
    control_excluded = []
    sel.set_stratum("control", {d: {} for d in vm.DIMS})
    for voto, pids in plan.items():
        n_ok = 0
        for pid in pids:
            if n_ok >= CONTROL_PLAN[voto]:
                break
            raw = r1_rows.get(pid)
            why = owner_eligibility(raw, cutoff_dt) if raw is not None else "no está en products"
            if why is None and vm.category_group(raw.get("cat_cluster") or raw.get("cat_product")) is None:
                why = "categoría excluida"
            er = vm.enrich(dict(raw)) if why is None else None
            if why is None and er is None:
                why = "sin costo"
            if why is None:
                x = exito_by_cluster.get(er["cluster_id"], {})
                er["exito_score"], er["exito_version"] = x.get("exito_score"), x.get("exito_version")
                er["control"] = {"id_ronda1": r1_by_pid[pid]["id"], "voto_dueno": votes[OWNER].get(pid),
                                 "voto_dropshipper": votes[DROPSHIPPER].get(pid),
                                 "voto_comprador": votes.get("Sergio", {}).get(pid),
                                 "ganador": pid in winners}
                if sel.take(er, "control", strict=False):
                    n_ok += 1
                    continue
                why = log[-1]["motivo"]
            control_excluded.append({"product_id": pid, "voto": voto, "motivo": why})
        print(f"control {voto}: {n_ok}/{CONTROL_PLAN[voto]}")

    # 5b. Parecidos a los ganadores.
    sel.set_stratum("parecido", {d: {} for d in vm.DIMS})
    vecs.load(winners)
    nb_info = {}
    for w in winners:
        wi, wt = vecs.get(w)
        wrow = r1_rows.get(w) or {}
        wcore = (wrow.get("title_core") or "").strip()
        cnt = {"candidatos": 0, "no_en_universo": 0}
        sims = defaultdict(dict)
        for kind, vec in (("img", wi), ("tit", wt)):
            if vec is None:
                continue
            for pid, c in vecs.knn(kind, vec, 600):
                sims[pid][kind] = c
        cnt["candidatos"] = len(sims)
        vecs.load(list(sims))
        ranked = []
        for pid, s in sims.items():
            if pid == w:
                continue
            r = pool_by_pid.get(pid)
            if r is None:
                cnt["no_en_universo"] += 1
                continue
            i, t = vecs.get(pid)
            si = cos(wi, i) if (wi is not None and i is not None) else None
            st = cos(wt, t) if (wt is not None and t is not None) else None
            ranked.append((combine_similarity(si, st), si, st, r))
        ranked.sort(key=lambda x: -x[0])
        got = 0
        for s, si, st, r in ranked:
            if got >= PER_WINNER:
                break
            same = same_product(si, st, r["cluster_id"] == wrow.get("cluster_id"),
                                bool(wcore) and (r.get("title_core") or "").strip() == wcore)
            if same:
                log.append({"product_id": int(r["product_id"]), "grupo": "parecido", "motivo": f"mismo_producto:{same}",
                            "ganador": w})
                continue
            r["parecido_a"] = {"ganador_product_id": w, "ganador_id_ronda1": r1_by_pid[w]["id"],
                               "sim_imagen": None if si is None else round(si, 4),
                               "sim_titulo": None if st is None else round(st, 4), "sim": round(s, 4)}
            if sel.take(r, "parecido"):
                got += 1
        nb_info[w] = {"titulo": r1_by_pid[w]["titulo"], "vecinos": got, **cnt}
        print(f"ganador {w} {r1_by_pid[w]['titulo'][:40]}: {got} vecinos ({cnt})")
    short = QUOTAS["parecido"] - sum(1 for r in sel.chosen if r["grupo"] == "parecido")
    if short > 0:
        print(f"faltan {short} parecidos: se completan con los siguientes más parecidos de cualquier ganador")
        extra = []
        # segunda pasada barata: vecinos por imagen de cualquier ganador, ya cargados en la caché
        pool_pids = [p for p in vecs.img if p in pool_by_pid]
        for w in winners:
            wi, wt = vecs.get(w)
            wcore = (r1_rows.get(w, {}).get("title_core") or "").strip()
            for pid in pool_pids:
                r = pool_by_pid[pid]
                i, t = vecs.get(pid)
                si = cos(wi, i) if (wi is not None and i is not None) else None
                st = cos(wt, t) if (wt is not None and t is not None) else None
                s = combine_similarity(si, st)
                if s is not None and not same_product(si, st, False, bool(wcore) and (r.get("title_core") or "").strip() == wcore):
                    extra.append((s, w, si, st, r))
        extra.sort(key=lambda x: -x[0])
        for s, w, si, st, r in extra:
            if short <= 0:
                break
            if int(r["product_id"]) in {int(c["product_id"]) for c in sel.chosen}:
                continue
            r["parecido_a"] = {"ganador_product_id": w, "ganador_id_ronda1": r1_by_pid[w]["id"],
                               "sim_imagen": None if si is None else round(si, 4),
                               "sim_titulo": None if st is None else round(st, 4), "sim": round(s, 4)}
            if sel.take(r, "parecido"):
                short -= 1

    # 5c. Apuestas: lo mejor del orden «éxito» (mezclado) que no salió en la ronda 1, sin repetir concepto.
    sel.set_stratum("apuesta", {d: {} for d in vm.DIMS})
    n_ap = 0
    for r in sorted(cand, key=lambda r: r["exito_rank_mezcla"]):
        if n_ap >= QUOTAS["apuesta"]:
            break
        if sel.take(r, "apuesta"):
            n_ap += 1
    print(f"apuestas: {n_ap} (hasta el puesto {max((r['exito_rank_mezcla'] for r in sel.chosen if r['grupo'] == 'apuesta'), default=None)} del orden éxito)")

    # 5d. Zona de duda: probabilidad más cercana a la frontera.
    sizes_c = Counter(r["categoria"] for r in cand)
    taken_pids = {int(r["product_id"]) for r in sel.chosen}
    # Etapa 1 (solo estratos): preselección de STAGE2 candidatos cercanos a la frontera, por categoría.
    Xs_c, _ = feature_matrix(cand, None, False)
    s1 = make_clf(bs, np.logspace(-4, 1, 8), max(2, min(4, int(np.bincount(y).min())))).fit(
        feature_matrix(train, None, False)[0], y)
    p1 = s1.predict_proba(Xs_c)[:, 1]
    thr1, _ = balanced_threshold(y, ev_s["oof"])
    for r, p in zip(cand, p1):
        r["prob_si"] = float(p)
    stage2_pool = [r for r in cand if int(r["product_id"]) not in taken_pids]
    if use_emb:
        qs2 = quota_by_sqrt(Counter(r["categoria"] for r in stage2_pool), args.stage2, min_per=40)
        sub = fill_by_quota(uncertainty_order(stage2_pool, thr1, rng), qs2, "categoria", lambda r: True)
        print(f"etapa 1: {len(sub)} candidatos con embeddings ({time.time()-t0:.0f} s)")
        p2 = predict(sub)
        for r, p in zip(sub, p2):
            r["prob_si"] = float(p)
        thr_d, duda_pool = thr, sub
    else:
        thr_d, duda_pool = thr1, stage2_pool
    order = uncertainty_order(duda_pool, thr_d, rng)
    band = order[:DUDA_BAND]
    tg = {"categoria": quota_by_sqrt(Counter(r["categoria"] for r in band), QUOTAS["duda"], min_per=2)}
    for d in ("banda_costo", "saturacion", "demanda"):
        tg[d] = vm.share_targets(vm.TARGET_SHARES[d], QUOTAS["duda"])
    tg["tipo"] = vm.share_targets({"hero": 0.6, "sin_medir": 0.4, "catalog": 0.0, "insumo": 0.0}, QUOTAS["duda"])
    sel.set_stratum("duda", tg)
    n_du = sel.greedy(band, QUOTAS["duda"], "duda", rng)
    for r in order[DUDA_BAND:]:           # si la banda no alcanza, lo siguiente más incierto
        if n_du >= QUOTAS["duda"]:
            break
        if sel.take(r, "duda"):
            n_du += 1
    pd = [r["prob_si"] for r in sel.chosen if r["grupo"] == "duda"]
    print(f"duda: {n_du}/{QUOTAS['duda']}; frontera {thr_d:.3f}; prob_si {min(pd):.3f}–{max(pd):.3f}")

    # 5e. Probables «no»: cuartil inferior del éxito, diversos (déficit de estratos como la ronda 1).
    taken_pids = {int(r["product_id"]) for r in sel.chosen}
    scores = sorted(r["exito_score"] for r in cand if r.get("exito_score") is not None)
    cut = scores[int(len(scores) * NO_PROB_QUANTILE)] if scores else 0.0
    low = [r for r in cand if r.get("exito_score") is not None and r["exito_score"] <= cut
           and int(r["product_id"]) not in taken_pids]
    tg = {"categoria": vm.category_targets(dict(Counter(r["categoria"] for r in low)), QUOTAS["no_probable"], min_per=1)}
    for d in ("banda_costo", "saturacion"):
        tg[d] = vm.share_targets(vm.TARGET_SHARES[d], QUOTAS["no_probable"])
    tg["tipo"] = {k: v for k, v in vm.share_targets({"hero": 0.7, "sin_medir": 0.3, "catalog": 0.0, "insumo": 0.0},
                                                   QUOTAS["no_probable"]).items()}
    tg["demanda"] = vm.share_targets(vm.TARGET_SHARES["demanda"], QUOTAS["no_probable"])
    sel.set_stratum("no_probable", tg)
    n_no = sel.greedy(low, QUOTAS["no_probable"], "no_probable", rng)
    print(f"probables no: {n_no}/{QUOTAS['no_probable']} (corte de éxito {cut:.2f}, {len(low)} candidatos)")

    chosen = list(sel.chosen)
    print(f"total {len(chosen)} ({time.time()-t0:.0f} s)")

    # 6. P(sí) de todos (los controles, fuera de muestra) y armado de la muestra.
    vecs.load([int(r["product_id"]) for r in chosen])
    pall = predict(chosen)
    for r, p in zip(chosen, pall):
        pid = int(r["product_id"])
        if r["grupo"] == "control" and pid in oof_by_pid:
            r["prob_si"], r["prob_fuente"] = float(oof_by_pid[pid]), "fuera_de_muestra"
        else:
            r["prob_si"], r["prob_fuente"] = float(p), "ajuste_completo"
    items = [build_item(r) for r in chosen]
    items = page_ids(items, args.seed + 1)

    # 7. Salidas.
    grupo_c = Counter(it["estrato"]["grupo"] for it in items)
    cross = defaultdict(Counter)
    for it in items:
        cross[it["estrato"]["categoria"]][it["estrato"]["grupo"]] += 1
    sizes = Counter(r["categoria"] for r in pool)
    cats = sorted(cross, key=lambda c: -sum(cross[c].values()))
    groups = list(QUOTAS)
    md = ["# Composición de la muestra de la ronda 2 (generado por `scripts/analysis/votos_muestra_r2.py`)", "",
          f"- Build `{args.build}`, semilla {args.seed}, {datetime.now().strftime('%Y-%m-%d %H:%M')} (hora local).",
          f"- `exito` leído a las {read_at} (instantánea REPEATABLE READ): versión {dict(versions)}; "
          f"{n_scored} de {len(allw)} clústeres con puntuación.",
          f"- Universo elegible: {len(pool_raw)} clústeres; {len(pool)} sin contenido adulto; {len(cand)} candidatos "
          f"(en el orden éxito y fuera de la ronda 1).",
          f"- Elegidos: {len(items)} ({', '.join(f'{k} {grupo_c.get(k, 0)}' for k in groups)}).",
          f"- Descartes durante la selección: {len(log)} ({dict(Counter(e['motivo'].split(':')[0] for e in log))}).", ""]
    md.append(md_table("Estrato (meta exacta)", [(g, grupo_c.get(g, 0), QUOTAS[g]) for g in groups], ("estrato", "n", "meta")))
    md.append(md_table("Categoría × estrato", [(c, sum(cross[c].values()), *[cross[c][g] for g in groups], sizes[c])
                                               for c in cats], ("categoría", "n", *groups, "universo")))
    for dim, vals in (("banda_costo", [b for b, *_ in vm.COST_BANDS]), ("tipo", vm.TYPE_VALUES),
                      ("saturacion", vm.LEVELS), ("demanda", vm.DEMAND_VALUES)):
        rows = []
        for v in vals:
            rows.append((v, sum(1 for it in items if it["estrato"][dim] == v),
                         *[sum(1 for it in items if it["estrato"][dim] == v and it["estrato"]["grupo"] == g) for g in groups]))
        md.append(md_table(dim, rows, (dim, "n", *groups)))
    pr = defaultdict(list)
    for it in items:
        pr[it["estrato"]["grupo"]].append(it)
    md.append(md_table("prob_si y exito_score por estrato (mediana; mín–máx)",
                       [(g, f"{np.median([i['prob_si'] for i in v]):.3f}",
                         f"{min(i['prob_si'] for i in v):.3f}–{max(i['prob_si'] for i in v):.3f}",
                         f"{np.median([i['exito_score'] for i in v if i['exito_score'] is not None] or [float('nan')]):.1f}")
                        for g, v in ((g, pr[g]) for g in groups)], ("estrato", "prob_si mediana", "prob_si rango", "exito_score mediana")))
    md.append(md_table("Parecidos por ganador", [(w, nb_info[w]["titulo"], nb_info[w]["vecinos"]) for w in winners],
                       ("product_id del ganador", "título", "vecinos elegidos")))
    md.append(md_table("Controles por voto del dueño en la ronda 1",
                       [(v, sum(1 for it in items if it["estrato"]["grupo"] == "control" and
                                it["estrato"]["control"]["voto_dueno"] == {"si": "S", "no": "N", "duda": "D"}[v]))
                        for v in ("si", "no", "duda")], ("voto del dueño", "n")))
    md.append(md_table("Modelo de P(sí) (votos de la ronda 1, validación cruzada 5 × 5)",
                       [("solo estratos", *[f"{ev_s[k]:.3f}" for k in ("auc", "auc_p05", "bacc", "brier")]),
                        ("estratos + imagen + título", *[f"{ev_f[k]:.3f}" for k in ("auc", "auc_p05", "bacc", "brier")])],
                       ("rasgos", "AUC", "AUC p5", "exactitud balanceada", "Brier")))
    md.append(f"- Modelo elegido: **{modelo_meta['elegido']}**; frontera de P(sí) = {thr_d:.3f} "
              f"(exactitud balanceada {bacc:.3f}); {len(train)} productos de entrenamiento, {int(y.sum())} sí.\n")
    costs = sorted(it["costo_cop"] for it in items)
    total_bytes = sum(checker.bytes.values())
    md += [f"- Costo: mínimo {costs[0]:,}, mediana {costs[len(costs)//2]:,}, máximo {costs[-1]:,} COP;".replace(",", "."),
           f"- Fotos: {len(checker.bytes)} archivos, {total_bytes/1024/1024:.2f} MB; lado mayor {vm.PHOTO_SIDE} px, JPEG calidad "
           f"{vm.PHOTO_QUALITY}.", ""]
    verif = {"fotos_ok": 0, "fotos_faltan": [], "sha1_repetidos": 0, "phash_min": None, "siglip_max": None}
    if not args.dry_run:
        import imagehash
        from PIL import Image

        hs = {}
        for it in items:
            try:
                with Image.open(out_dir / it["foto"]) as im:
                    im.load()
                    hs[it["product_id"]] = imagehash.phash(im.convert("RGB"))
                verif["fotos_ok"] += 1
            except Exception:
                verif["fotos_faltan"].append(it["product_id"])
        ids = list(hs)
        verif["phash_min"] = min((int(hs[a] - hs[b]) for i, a in enumerate(ids) for b in ids[i + 1:]), default=None)
        verif["sha1_repetidos"] = len(checker.digests) - len(set(checker.digests.values()))
    if len(checker.vecs) > 1:
        m = np.stack(list(checker.vecs.values()))
        sim = m @ m.T
        np.fill_diagonal(sim, -1)
        verif["siglip_max"] = round(float(sim.max()), 4)
    md.append(md_table("Verificación final de fotos", sorted(verif.items()), ("comprobación", "valor")))

    meta = {
        "generado": datetime.now().strftime("%Y-%m-%d %H:%M"), "script": "scripts/analysis/votos_muestra_r2.py",
        "ronda": 2, "build": args.build, "semilla": args.seed, "n": len(items), "reparto": QUOTAS,
        "filtros": {"vigencia": "vista", "last_seen_desde": vm.SEEN_CUTOFF, "listing_kind": "PRODUCT", "activo": True,
                    "costo_min_cop": vm.MIN_COST_COP,
                    "foto_real": f"photo_content {vm.DETECTOR} is_product_photo (posición 0)",
                    "categorias_excluidas": sorted(vm.EXCLUDED_CATS),
                    "orden_exito": {"compuerta": True, "proveedores": [1, EXITO_MAX_SUPPLIERS],
                                    "tipos_excluidos": list(EXCLUDED_KINDS), "mezcla_exp": MIX_EXP}},
        "exito": {"leido": read_at, "versiones": dict(versions), "clusteres": len(allw), "con_puntuacion": n_scored,
                  "nota": "Una sola lectura en una transacción REPEATABLE READ; la muestra guarda esa versión y puntuación."},
        "modelo_prob_si": modelo_meta,
        "ganadores_ronda1": [{"product_id": w, "id_ronda1": r1_by_pid[w]["id"], "titulo": r1_by_pid[w]["titulo"]} for w in winners],
        "foto": {"lado_mayor_px": vm.PHOTO_SIDE, "calidad_jpeg": vm.PHOTO_QUALITY, "dup_phash_max": vm.PHASH_MAX,
                 "dup_siglip_min": vm.SIGLIP_DUP, "bytes_total": total_bytes},
        "verificacion": verif,
        "aviso_pagina": "No mostrar 'estrato', 'senales', 'exito_*' ni 'prob_si' a los votantes: sesgan el voto y "
                        "delatarían los controles. La tarjeta lleva foto, título y costo; el orden es el de 'id' "
                        "(ya barajado, estratos mezclados).",
    }
    if args.dry_run:
        for it in items:
            e = it["estrato"]
            print(f"{it['id']} {e['grupo'][:8]:8} {e['categoria'][:8]:8} {it['costo_cop']:>7} {e['tipo'][:7]:7} "
                  f"p={it['prob_si']:.2f} x={it['exito_score']} {it['titulo']}")
    print("\n".join(md))
    if not args.dry_run:
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "muestra-200.json").write_text(
            json.dumps({"meta": meta, "productos": items}, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
        (out_dir / "pagina-ids.json").write_text(json.dumps(page_map(items), ensure_ascii=False), encoding="utf-8")
        (out_dir / "composicion.md").write_text("\n".join(md), encoding="utf-8")
        (out_dir / "seleccion-log.json").write_text(
            json.dumps({"descartes": log, "controles_excluidos": control_excluded,
                        "control_plan_candidatos": {k: len(v) for k, v in plan.items()},
                        "nota_fotos": r1_checker_note}, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    print(f"listo en {time.time()-t0:.0f} s")
    return 0


def _fetch_rows(conn, sql, params):
    with conn.cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchall()


if __name__ == "__main__":
    raise SystemExit(main())
