#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Estudio empírico de calibración de señales de similitud para la nueva etapa
de clustering (resolución de entidades: "mismo producto físico vendido por
distintos proveedores" vs "productos distintos").

SOLO LECTURA sobre la BD: la sesión se abre con ``read_only = True``.

Qué hace (ver docs/evidencia/2026-09-24-similarity-study.md):
  1. Grafos kNN (top-30, coseno) sobre el centroide visual SigLIP, el vector de
     texto almacenado (título | HTML[:500] | atributos) y un embedding
     solo-título recalculado con paraphrase-multilingual-MiniLM-L12-v2.
  2. Etiquetas gratuitas (proxies): positivos = pares entre proveedores con
     título normalizado idéntico, con el mismo archivo de imagen (nombre
     distintivo) o con pHash casi idéntico (muestra descargada); negativos =
     pares del mismo proveedor, separados en "variantes" (título casi igual) y
     "distintos" (título distinto o categorías Dropi disjuntas).
  3. Separabilidad por señal (AUC, P/R por umbral, zona gris, reglas de 2
     señales) en dos esquemas: E1 empírico y E2 compuesto sin circularidad.
  4. Diagnóstico de encadenamiento: componentes conexas por umbral, kNN mutuo,
     average-linkage (scipy) y la mejor regla fusionada; pureza de proveedor.
  5. Hoja de revisión: 30 pares entre proveedores por banda visual.

Salidas: docs/evidencia/similarity-study/{tablas.md, componentes_top10.md, proxies_casos_limite.md,
metrics.json, review_pairs.csv, *.png}; caché en .../cache/ (gitignored).

Ejemplos:
    py scripts/similarity_study.py                     # corrida completa
    py scripts/similarity_study.py --sample 3000       # corrida rápida
    py scripts/similarity_study.py --no-download       # sin descargar imágenes
"""
from __future__ import annotations

import argparse
import collections
import concurrent.futures as cf
import csv
import hashlib
import io
import json
import math
import os
import pickle
import re
import sys
import time
import unicodedata
import urllib.parse
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))
from saturation_engine.services.image_urls import resolve_image_url  # noqa: E402  (H-216: base del CDN)

OUT_DIR = REPO / "docs" / "evidencia" / "similarity-study"
CACHE_DIR = OUT_DIR / "cache"

T0 = time.time()
STAGES: dict[str, float] = {}


def log(msg: str) -> None:
    print(f"[{time.time() - T0:7.1f}s] {msg}", flush=True)


class Stage:
    def __init__(self, name: str):
        self.name = name

    def __enter__(self):
        self.t = time.time()
        log(f"== {self.name} ...")
        return self

    def __exit__(self, *exc):
        STAGES[self.name] = round(time.time() - self.t, 1)
        log(f"== {self.name} listo en {STAGES[self.name]} s")


# ----------------------------------------------------------------------------
# Constantes
# ----------------------------------------------------------------------------
K = 30                                   # vecinos por nodo en los grafos kNN
VIS_PAIR_FLOOR = 0.70                    # pares visuales exactos que se guardan
TAUS = [0.85, 0.88, 0.90, 0.92, 0.95]    # umbrales del diagnóstico de encadenamiento
PR_THRESHOLDS = [round(0.80 + 0.01 * i, 2) for i in range(19)]  # 0.80 … 0.98
REVIEW_BANDS = [(0.80, 0.85), (0.85, 0.90), (0.90, 0.95), (0.95, 1.0001)]
TITLE_MODEL = "paraphrase-multilingual-MiniLM-L12-v2"
MAX_PAIRS_PER_TITLE_GROUP = 45           # evita que un grupo enorme domine
MAX_SUPPLIERS_PER_GROUP = 10             # grupos con >10 proveedores = genéricos
NEG_CAP_PER_SUPPLIER = 2000              # diversifica negativos (proveedores gigantes)
PHASH_NEAR = 4                           # hamming <= 4 = casi idéntico
MUTUAL_K = 10
N_SYNTH = 20000                          # positivos compuestos (E2)

STOP = set("""de del la las el los y e o u para por con sin en a al un una unos unas su sus tu mi
que se lo le the and for with of to in on x es mas muy tipo""".split())
MARKETING = set("""nuevo nueva nuevos nuevas original originales oferta ofertas promo promocion gratis envio
premium calidad alta super mejor hot sale venta ultimo ultimas unidad unidades""".split())
SIZES = set("""xs s m l xl xxl xxxl 2xl 3xl 4xl 5xl talla tallas unica u std estandar""".split())
COLORS = set("""negro negra negros blanco blanca blancos azul azules rojo roja verde amarillo amarilla rosa
rosado rosada gris beige cafe marron morado morada lila naranja fucsia dorado dorada plateado plateada
avena camel vino bebe claro clara oscuro oscura turquesa coral menta nude crema mostaza palo transparente
multicolor colores color hueso arena terracota salmon celeste aguamarina perla champagne cobre bronce
black white blue red green pink gray grey""".split())
NOISE_TITLE = re.compile(r"^(envio|envios|flete|domicilio|recargo)\b|\b(envio|flete)s? prioritario|producto de prueba|\bprueba\b|\btest\b")
GENERIC_CATS = {"otro", "otros", "novedades", "accesorios", "mad"}

# Paleta (skill dataviz, instancia de referencia, modo claro)
C_SURF, C_INK, C_INK2, C_MUTED, C_GRID, C_AXIS = "#fcfcfb", "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#c3c2b7"
SERIES = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#4a3aa7", "#e34948"]
BLUE_RAMP = ["#86b6ef", "#5598e7", "#2a78d6", "#1c5cab", "#104281"]


# ----------------------------------------------------------------------------
# Utilidades
# ----------------------------------------------------------------------------
def read_dotenv(path: Path) -> dict:
    env = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            env[k.strip()] = v.strip().strip('"').strip("'")
    return env


def fmt_int(x) -> str:
    return f"{int(x):,}"


def fmt(x, nd=3) -> str:
    if x is None:
        return "–"
    try:
        xf = float(x)
    except (TypeError, ValueError):
        return str(x)
    if not math.isfinite(xf):
        return "–"
    return f"{xf:.{nd}f}"


def md_table(headers, rows) -> str:
    out = ["| " + " | ".join(str(h) for h in headers) + " |",
           "|" + "|".join("---" for _ in headers) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(c) for c in r) + " |")
    return "\n".join(out)


def fold_accents(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


_PUNCT = re.compile(r"[^\w\s]|_", re.UNICODE)


def norm_title(t: str) -> str:
    """NFKC, minúsculas, sin tildes, sin puntuación, espacios colapsados."""
    t = unicodedata.normalize("NFKC", t or "").lower()
    t = fold_accents(t)
    t = _PUNCT.sub(" ", t)
    return " ".join(t.split())


_UNIT = re.compile(r"^\d+([.,]\d+)?(ml|cm|mm|m|mts?|gr?|grs|kg|mg|mah|w|v|l|lts?|oz|pcs|pzs?|und|uds|gb|tb|mb|hz|mp|k|p|x|pulg|in)$")
_REFCODE = re.compile(r"\b(ref|cod|codigo|código|sku|item)\s*[:#.\-]?\s*[\w\-]+", re.I)


def _is_code(tok: str) -> bool:
    if re.fullmatch(r"\d{5,}", tok):
        return True
    if len(tok) >= 5 and re.fullmatch(r"[a-z0-9\-./]+", tok) and re.search(r"[a-z]", tok) and not _UNIT.match(tok):
        digits = sum(ch.isdigit() for ch in tok)
        return digits >= 2 and digits / len(tok) >= 0.30
    return False


def title_for_embedding(t: str) -> str:
    """Normalización ligera para el embedding solo-título: minúsculas (NFKC),
    sin prefijos ref/cod/sku, sin códigos alfanuméricos largos (>=5 chars con
    >=30 % dígitos, p. ej. 'Z413L') ni números de >=5 dígitos."""
    s = unicodedata.normalize("NFKC", t or "").lower()
    s = _REFCODE.sub(" ", s)
    s = re.sub(r"[|/\\_*#\[\]{}()\"“”]+", " ", s)
    toks = [tok for tok in s.split() if not _is_code(tok.strip(".,;:!?-"))]
    out = " ".join(toks).strip()
    return out or " ".join(s.split())


def info_tokens(nt: str) -> list[str]:
    return [t for t in nt.split() if t not in STOP and t not in MARKETING and (len(t) >= 2 or t.isdigit())]


def core_tokens(toks) -> frozenset:
    return frozenset(t for t in toks if t not in SIZES and t not in COLORS and not re.fullmatch(r"\d{1,2}", t))


def jaccard(a: frozenset, b: frozenset) -> float:
    u = len(a | b)
    return len(a & b) / u if u else float("nan")


def norm_cat(name: str) -> str:
    return fold_accents(str(name)).strip().lower()


def quote_url(u: str) -> str:
    """Algunas URLs vienen ya codificadas (%20) y otras con espacios/ñ crudos:
    se normaliza con unquote → quote para no codificar dos veces."""
    return urllib.parse.quote(urllib.parse.unquote(u), safe=":/") if u else ""


# ----------------------------------------------------------------------------
# 0. Datos
# ----------------------------------------------------------------------------
def connect(args):
    import psycopg
    from pgvector.psycopg import register_vector
    env = {**read_dotenv(REPO / ".env"), **os.environ}
    pw = args.db_password or env.get("POSTGRES_PASSWORD") or env.get("PGPASSWORD")
    conninfo = psycopg.conninfo.make_conninfo(host=args.db_host, port=args.db_port, dbname=args.db_name,
                                              user=args.db_user, password=pw)
    conn = psycopg.connect(conninfo)
    conn.read_only = True  # cualquier escritura fallaría: estudio de solo lectura
    register_vector(conn)
    return conn


def load_snapshot(args) -> dict:
    path = CACHE_DIR / "db_snapshot.pkl"
    if path.exists() and not args.refresh:
        log(f"snapshot desde caché {path.name}")
        with open(path, "rb") as f:
            return pickle.load(f)
    conn = connect(args)
    cur = conn.cursor()
    cur.execute("""SELECT product_id, title, sale_price, suggested_price, supplier_id, url_image_s3,
                          COALESCE(raw_data->'categories', '[]'::jsonb)
                   FROM products ORDER BY product_id""")
    rows = cur.fetchall()
    n = len(rows)
    pid = np.array([r[0] for r in rows], dtype=np.int64)
    index = {int(p): i for i, p in enumerate(pid)}
    D = {
        "pid": pid,
        "title": [r[1] or "" for r in rows],
        "sale": np.array([float(r[2]) if r[2] is not None else np.nan for r in rows]),
        "sugg": np.array([float(r[3]) if r[3] is not None else np.nan for r in rows]),
        "sup": np.array([int(r[4]) if r[4] is not None else -1 for r in rows], dtype=np.int64),
        "url": [resolve_image_url(r[5]) or "" for r in rows],
        "cats": [sorted({norm_cat(c.get("name")) for c in (r[6] or []) if isinstance(c, dict) and c.get("name")})
                 for r in rows],
    }
    bcur = conn.cursor(binary=True)
    log("cargando centroides visuales ...")
    vis = np.zeros((n, 1152), np.float32)
    has_vis = np.zeros(n, bool)
    bcur.execute("SELECT product_id, embedding_visual FROM product_embeddings")
    for p, v in bcur:
        i = index.get(int(p))
        if i is not None and v is not None:
            vis[i] = np.asarray(v, dtype=np.float32)
            has_vis[i] = True
    log("cargando embeddings por imagen ...")
    bcur.execute("SELECT product_id, image_id, embedding_visual FROM image_embeddings ORDER BY product_id, image_id")
    img_rows = [(index[int(p)], v) for p, _, v in bcur if int(p) in index and v is not None]
    img_pidx = np.array([r[0] for r in img_rows], dtype=np.int64)
    img = (np.stack([np.asarray(r[1], dtype=np.float32) for r in img_rows]) if img_rows
           else np.zeros((0, 1152), np.float32))
    del img_rows
    log("cargando vectores de texto almacenados ...")
    txt = np.zeros((n, 384), np.float32)
    has_txt = np.zeros(n, bool)
    txt_html = np.zeros(n, bool)
    bcur.execute("SELECT product_id, embedding_text, (text_source ~ '<[a-zA-Z/!]') FROM product_text_embeddings")
    for p, v, h in bcur:
        i = index.get(int(p))
        if i is not None and v is not None:
            txt[i] = np.asarray(v, dtype=np.float32)
            has_txt[i] = True
            txt_html[i] = bool(h)
    cur.execute("SELECT product_id, url, is_main FROM product_images")
    gallery = [(index[int(p)], resolve_image_url(u) or "", bool(m)) for p, u, m in cur.fetchall() if int(p) in index]
    conn.close()
    D.update(vis=vis, has_vis=has_vis, img=img, img_pidx=img_pidx, txt=txt, has_txt=has_txt,
             txt_html=txt_html, gallery=gallery)
    with open(path, "wb") as f:
        pickle.dump(D, f, protocol=5)
    return D


def l2n(X: np.ndarray) -> np.ndarray:
    nrm = np.linalg.norm(X, axis=1, keepdims=True)
    nrm[nrm == 0] = 1
    return (X / nrm).astype(np.float32)


def prepare(D: dict, args) -> dict:
    n_all = len(D["pid"])
    if args.sample:
        rng = np.random.default_rng(args.seed)
        keep = np.sort(rng.choice(n_all, size=min(args.sample, n_all), replace=False))
        remap = -np.ones(n_all, np.int64)
        remap[keep] = np.arange(len(keep))
        S = {}
        for k in ("pid", "sale", "sugg", "sup", "vis", "has_vis", "txt", "has_txt", "txt_html"):
            S[k] = D[k][keep]
        for k in ("title", "url", "cats"):
            S[k] = [D[k][i] for i in keep]
        m = remap[D["img_pidx"]] >= 0
        S["img"] = D["img"][m]
        S["img_pidx"] = remap[D["img_pidx"][m]]
        S["gallery"] = [(int(remap[i]), u, mm) for i, u, mm in D["gallery"] if remap[i] >= 0]
        D = S
    D["vis"] = l2n(D["vis"])
    D["txt"] = l2n(D["txt"])
    D["img"] = l2n(D["img"])
    n = len(D["pid"])
    order = np.argsort(D["img_pidx"], kind="stable")
    D["img"] = D["img"][order]
    D["img_pidx"] = D["img_pidx"][order]
    D["img_off"] = np.concatenate([[0], np.cumsum(np.bincount(D["img_pidx"], minlength=n))]).astype(np.int64)
    D["ntitle"] = [norm_title(t) for t in D["title"]]
    D["itok"] = [frozenset(info_tokens(nt)) for nt in D["ntitle"]]
    D["ctok"] = [core_tokens(s) for s in D["itok"]]
    D["cset"] = [frozenset(c for c in cs if c not in GENERIC_CATS) for cs in D["cats"]]
    D["etitle"] = [title_for_embedding(t) for t in D["title"]]
    D["rtitle"] = [" ".join(unicodedata.normalize("NFKC", t or "").lower().split()) for t in D["title"]]
    D["n"] = n
    D["tag"] = f"s{args.sample}_seed{args.seed}" if args.sample else "full"
    return D


def title_embeddings(D: dict, key: str = "etitle") -> np.ndarray:
    h = hashlib.sha1(("\n".join(D[key]) + TITLE_MODEL).encode("utf-8")).hexdigest()[:12]
    path = CACHE_DIR / f"ttl_{h}.npy"
    if path.exists():
        log(f"embeddings solo-título desde caché {path.name}")
        return np.load(path)
    os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
    os.environ.setdefault("TRANSFORMERS_VERBOSITY", "error")
    try:
        from transformers.utils import logging as hf_logging
        hf_logging.disable_progress_bar()
        hf_logging.set_verbosity_error()
    except Exception:  # noqa: BLE001
        pass
    from sentence_transformers import SentenceTransformer
    model = SentenceTransformer(TITLE_MODEL, device="cpu")
    E = model.encode(D[key], batch_size=256, normalize_embeddings=True, show_progress_bar=False,
                     convert_to_numpy=True).astype(np.float32)
    np.save(path, E)
    return E


# ----------------------------------------------------------------------------
# 1. kNN exacto (+ pares visuales >= piso)
# ----------------------------------------------------------------------------
def knn_exact(X: np.ndarray, rows: np.ndarray, sup: np.ndarray, k: int, floor: float | None,
              chunk: int = 512):
    """X: vectores normalizados de los nodos `rows` (índices globales).
    Devuelve nbr (global) y sim (n,k); si floor: pares (gi<gj) con sim>=floor
    e histogramas de todos los pares (entre proveedores / mismo proveedor)."""
    n = len(rows)
    kk = min(k, n - 1)
    nbr = np.empty((n, kk), np.int64)
    sim = np.empty((n, kk), np.float32)
    PI, PJ, PS = [], [], []
    bins = np.linspace(-1, 1, 4001)
    h_cross = np.zeros(4000, np.int64)
    h_same = np.zeros(4000, np.int64)
    srow = sup[rows]
    for s in range(0, n, chunk):
        e = min(n, s + chunk)
        Mx = X[s:e] @ X.T
        ar = np.arange(e - s)
        Mx[ar, ar + s] = -2.0
        part = np.argpartition(-Mx, kk, axis=1)[:, :kk]
        ps = np.take_along_axis(Mx, part, 1)
        o = np.argsort(-ps, axis=1)
        nbr[s:e] = rows[np.take_along_axis(part, o, 1)]
        sim[s:e] = np.take_along_axis(ps, o, 1)
        if floor is not None:
            upper = np.arange(n)[None, :] > (ar[:, None] + s)
            same = srow[s:e, None] == srow[None, :]
            h_cross += np.histogram(Mx[upper & ~same], bins=bins)[0]
            h_same += np.histogram(Mx[upper & same], bins=bins)[0]
            r, c = np.nonzero((Mx >= floor) & upper)
            PI.append(rows[r + s]); PJ.append(rows[c]); PS.append(Mx[r, c])
            del upper, same
        del Mx
    out = {"nbr": nbr, "sim": sim, "rows": rows}
    if floor is not None:
        I = np.concatenate(PI); J = np.concatenate(PJ); S = np.concatenate(PS)
        out.update(pi=np.minimum(I, J), pj=np.maximum(I, J), ps=S.astype(np.float32),
                   h_cross=h_cross, h_same=h_same, h_bins=bins)
    return out


def knn_cache_key(D: dict, X: np.ndarray, rows: np.ndarray, floor) -> str:
    """Fingerprint of everything the cached kNN depends on (revisión H-131).

    The file used to be keyed only by ``D["tag"]`` ("full" / sample+seed): after
    ``--refresh`` reloaded a changed snapshot, the old ``nbr/pi/pj/rows`` (row
    positions of the *old* snapshot) were reused and pointed at other products.
    """
    h = hashlib.sha1()
    for arr in (D["pid"], D["sup"], rows, X):
        h.update(memoryview(np.ascontiguousarray(arr)).cast("B"))
    h.update(f"{K}|{floor}".encode())
    return h.hexdigest()[:12]


def cached_knn(name: str, D: dict, X: np.ndarray, rows: np.ndarray, floor):
    path = CACHE_DIR / f"knn_{name}_{D['tag']}_{knn_cache_key(D, X, rows, floor)}.npz"
    if path.exists():
        log(f"kNN {name} desde caché {path.name}")
        z = np.load(path)
        return {k: z[k] for k in z.files}
    res = knn_exact(X, rows, D["sup"], K, floor)
    np.savez(path, **res)
    return res


def pair_dot(X: np.ndarray, I: np.ndarray, J: np.ndarray, chunk: int = 20000) -> np.ndarray:
    out = np.empty(len(I), np.float32)
    for s in range(0, len(I), chunk):
        out[s:s + chunk] = np.einsum("ij,ij->i", X[I[s:s + chunk]], X[J[s:s + chunk]])
    return out


def img_max_cos(D: dict, I: np.ndarray, J: np.ndarray) -> np.ndarray:
    off, img = D["img_off"], D["img"]
    out = np.full(len(I), np.nan, np.float32)
    for t, (i, j) in enumerate(zip(I.tolist(), J.tolist())):
        a0, a1, b0, b1 = off[i], off[i + 1], off[j], off[j + 1]
        if a1 > a0 and b1 > b0:
            out[t] = float((img[a0:a1] @ img[b0:b1].T).max())
    return out


# ----------------------------------------------------------------------------
# 2. Señales por par
# ----------------------------------------------------------------------------
SIGNALS = {
    "vis": "coseno visual (centroide SigLIP)",
    "vis_img_max": "coseno visual máx. imagen-imagen",
    "txt": "coseno texto almacenado (título+HTML)",
    "ttl": "coseno solo-título (recalculado)",
    "ttl_raw": "coseno solo-título sin quitar códigos",
    "jac": "Jaccard de tokens del título",
    "price": "ratio de precio min/max",
    "f_mean": "fusión mean(vis, ttl)",
    "f_min": "fusión min(vis, ttl)",
    "f_w64": "fusión 0.6·vis + 0.4·ttl",
    "f_max": "fusión max(vis, ttl)",
    "f_w64_txt": "fusión 0.6·vis + 0.4·txt (≈ legado)",
}
VIS_TYPE = {"vis", "vis_img_max"}
TXT_TYPE = {"txt", "ttl", "ttl_raw", "jac"}
POSI_MIN_VIS = 0.75  # POS_I* = POS_I con vis >= 0.75 (quita imágenes genéricas/plantilla; ver casos límite)


def add_fused(sig: dict) -> dict:
    v, t = sig["vis"], sig["ttl"]
    sig["f_mean"] = (v + t) / 2
    sig["f_min"] = np.minimum(v, t)
    sig["f_w64"] = 0.6 * v + 0.4 * t
    sig["f_max"] = np.fmax(v, t)  # si falta vis, usa el texto
    sig["f_w64_txt"] = 0.6 * v + 0.4 * sig["txt"]
    return sig


def pair_signals(D: dict, I: np.ndarray, J: np.ndarray, with_img: bool = False) -> dict:
    hv = D["has_vis"][I] & D["has_vis"][J]
    vis = pair_dot(D["vis"], I, J)
    vis[~hv] = np.nan
    ht = D["has_txt"][I] & D["has_txt"][J]
    txt = pair_dot(D["txt"], I, J)
    txt[~ht] = np.nan
    ttl = pair_dot(D["ttl"], I, J)
    ttl_raw = pair_dot(D["ttl_raw"], I, J)
    itok = D["itok"]
    jac = np.array([jaccard(itok[i], itok[j]) for i, j in zip(I.tolist(), J.tolist())], np.float32)
    sa, sb = D["sale"][I], D["sale"][J]
    with np.errstate(invalid="ignore", divide="ignore"):
        price = np.where((sa > 0) & (sb > 0), np.minimum(sa, sb) / np.maximum(sa, sb), np.nan).astype(np.float32)
    sig = {"vis": vis, "txt": txt, "ttl": ttl, "ttl_raw": ttl_raw, "jac": jac, "price": price}
    sig["vis_img_max"] = img_max_cos(D, I, J) if with_img else np.full(len(I), np.nan, np.float32)
    return add_fused(sig)


# ----------------------------------------------------------------------------
# 3. Proxies
# ----------------------------------------------------------------------------
def title_proxy(D: dict, rng) -> dict:
    groups = collections.defaultdict(list)
    for i, nt in enumerate(D["ntitle"]):
        if nt:
            groups[nt].append(i)
    sup = D["sup"]
    st = collections.Counter()
    loose, strict = [], []
    raw_pairs = 0
    for nt, mem in groups.items():
        sups = {int(sup[i]) for i in mem}
        if len(sups) < 2:
            continue
        st["grupos_multi_proveedor"] += 1
        pairs = [(a, b) for x, a in enumerate(mem) for b in mem[x + 1:] if sup[a] != sup[b]]
        raw_pairs += len(pairs)
        toks = info_tokens(nt)
        if NOISE_TITLE.search(nt):
            st["excl_ruido_grupos"] += 1; st["excl_ruido_pares"] += len(pairs); continue
        if len(toks) < 2:
            st["excl_corto_grupos"] += 1; st["excl_corto_pares"] += len(pairs); continue
        if len(sups) > MAX_SUPPLIERS_PER_GROUP:
            st["excl_generico_grupos"] += 1; st["excl_generico_pares"] += len(pairs); continue
        if len(pairs) > MAX_PAIRS_PER_TITLE_GROUP:
            sel = rng.choice(len(pairs), MAX_PAIRS_PER_TITLE_GROUP, replace=False)
            pairs = [pairs[s] for s in sorted(sel)]
        is_strict = len(toks) >= 3 or any(any(ch.isdigit() for ch in t) for t in toks)
        loose.extend(pairs)
        st["grupos_laxos"] += 1
        if is_strict:
            strict.extend(pairs)
            st["grupos_estrictos"] += 1
    st["pares_crudos"] = raw_pairs
    st["pares_laxos"] = len(loose)
    st["pares_estrictos"] = len(strict)
    return {"loose": np.array(loose, np.int64).reshape(-1, 2), "strict": np.array(strict, np.int64).reshape(-1, 2),
            "stats": dict(st)}


_TS = re.compile(r"\d{4}-\d{2}-\d{2}|\d{1,2}\.\d{2}\.\d{2}|\d{8}[_t ]\d{4,6}")
_GENERIC_STEM = re.compile(
    r"^(\d+|images?|imagen(es)?|img|image|foto|fotos|photo|picture|pic|descarga|download|captura|screenshot|"
    r"main-image|diapositiva|slide|shopping|portada|principal|banner|logo|untitled( design)?|sin t[ií]tulo|"
    r"producto( privado)?|product|dise[nñ]o sin t[ií]tulo|whatsapp image|copia de|copy of|image-tool-lambda|"
    r"w=\d+.*|h=\d+.*|[a-z]{1,3})[\s_\-\.]*\d*$")
_GENERIC_WORDS = {"image", "imagen", "foto", "photo", "whatsapp", "captura", "pantalla", "screenshot", "diseno",
                  "titulo", "sin", "untitled", "design", "producto", "privado", "shopping", "diapositiva", "main",
                  "copia", "descarga", "principal", "portada", "banner", "copy", "fit", "pad", "cover", "webp"}


def filename_key(url: str):
    """Nombre de archivo original (sin la marca temporal de subida de Dropi) si
    es distintivo: contiene fecha/hora, un identificador alfanumérico largo o
    >=2 palabras descriptivas. Los nombres genéricos ('1.jpg', 'descarga.jpg',
    parámetros de CDN, 'Diseño sin título') se descartan."""
    b = urllib.parse.unquote(url.rsplit("/", 1)[-1]).strip().lower()
    b = re.sub(r"^(1[5-8]\d{8}){1,2}", "", b)
    stem = b.rsplit(".", 1)[0] if "." in b else b
    stem_c = re.sub(r"\s*\(\d+\)$", "", stem).strip()
    if not stem_c or _GENERIC_STEM.match(stem_c):
        return None, None
    if _TS.search(stem):
        return b, "marca_temporal"
    runs = re.findall(r"[a-z0-9]{10,}", re.sub(r"[-_]", "", stem))
    if any(re.search(r"\d", r) and re.search(r"[a-z]", r) for r in runs):
        return b, "identificador"
    words = [w for w in re.findall(r"[a-zñáéíóú]{4,}", stem) if fold_accents(w) not in _GENERIC_WORDS]
    if len(words) >= 2:
        return b, "descriptivo"
    return None, None


def file_proxy(D: dict) -> dict:
    sup = D["sup"]
    by_key = collections.defaultdict(set)
    main_key = collections.defaultdict(set)
    kinds = {}
    for i, u, m in D["gallery"]:
        k, kind = filename_key(u)
        if k is None:
            continue
        by_key[k].add(i)
        kinds[k] = kind
        if m:
            main_key[k].add(i)
    pairs = collections.Counter()
    main_pairs = set()
    st = collections.Counter()
    for k, mem in by_key.items():
        sups = {int(sup[i]) for i in mem}
        if len(sups) < 2:
            continue
        st["archivos_compartidos"] += 1
        st[f"archivos_{kinds[k]}"] += 1
        if len(sups) > MAX_SUPPLIERS_PER_GROUP:
            st["excl_generico"] += 1
            continue
        mem = sorted(mem)
        for x, a in enumerate(mem):
            for b in mem[x + 1:]:
                if sup[a] != sup[b]:
                    pairs[(a, b)] += 1
                    if a in main_key[k] and b in main_key[k]:
                        main_pairs.add((a, b))
    arr = np.array(sorted(pairs), np.int64).reshape(-1, 2)
    st["pares"] = len(arr)
    st["pares_imagen_principal"] = len(main_pairs)
    st["pares_2+_archivos"] = sum(1 for v in pairs.values() if v >= 2)
    # basename completo idéntico (incluye marca temporal de subida de Dropi)
    full = collections.defaultdict(set)
    for i, u, m in D["gallery"]:
        if m and u:
            full[u.rsplit("/", 1)[-1]].add(i)
    cnt = 0
    for mem in full.values():
        mem = sorted(mem)
        cnt += sum(1 for x, a in enumerate(mem) for b in mem[x + 1:] if sup[a] != sup[b])
    st["pares_basename_completo_principal"] = cnt
    return {"pairs": arr, "main": main_pairs, "stats": dict(st)}


# --------------------------- pHash ------------------------------------------
def fetch_phash(urls: list[str]):
    """Descarga la imagen principal (url_image_s3; si el objeto ya no existe en
    el CDN —403— prueba las imágenes marcadas is_main en product_images) y
    devuelve pHash (64 bits), desviación estándar de grises y bytes."""
    import requests
    from PIL import Image
    import imagehash
    last = None
    attempts = [(u, a) for u in urls for a in range(2)]
    for n_try, (url, attempt) in enumerate(attempts):
        try:
            r = requests.get(quote_url(url), timeout=(5, 25))
            if r.status_code != 200:
                last = f"http {r.status_code}"
                if r.status_code in (403, 404):
                    continue
                time.sleep(0.5 * (attempt + 1))
                continue
            im = Image.open(io.BytesIO(r.content))
            try:
                im.draft("L", (256, 256))
            except Exception:  # noqa: BLE001
                pass
            im = im.convert("L")
            small = np.asarray(im.resize((64, 64)), dtype=np.float32)
            return {"h": str(imagehash.phash(im)), "std": round(float(small.std()), 2), "bytes": len(r.content),
                    "fallback": url != urls[0]}
        except Exception as e:  # noqa: BLE001
            last = type(e).__name__
            time.sleep(0.5 * (attempt + 1))
    return {"err": last}


def phash_sample(D: dict, KV: dict, tprox: dict, fprox: dict, n_target: int, rng):
    """Elige productos a descargar: pares visuales entre proveedores
    estratificados por banda, pares de título idéntico, pares de archivo
    compartido y, para completar, productos aleatorios."""
    has_url = np.array([bool(u) for u in D["url"]])
    chosen: list[int] = []
    seen = set()
    strat_pairs = []

    def add(i):
        i = int(i)
        if i not in seen and has_url[i]:
            seen.add(i); chosen.append(i)

    sup = D["sup"]
    pi, pj, ps = KV["pi"], KV["pj"], KV["ps"]
    cross = sup[pi] != sup[pj]
    bands = [(0.70, 0.75), (0.75, 0.80), (0.80, 0.85), (0.85, 0.90), (0.90, 0.95), (0.95, 1.01)]
    per_band = max(10, n_target // 30)
    for lo, hi in bands:
        idx = np.nonzero(cross & (ps >= lo) & (ps < hi))[0]
        if len(idx) == 0:
            continue
        sel = rng.choice(idx, min(per_band, len(idx)), replace=False)
        for t in sel:
            if has_url[pi[t]] and has_url[pj[t]]:
                strat_pairs.append((int(pi[t]), int(pj[t]), float(ps[t]), f"{lo:.2f}-{min(hi, 1.0):.2f}"))
                add(pi[t]); add(pj[t])
    budget_title = len(chosen) + n_target // 5
    tp = tprox["strict"]
    for t in rng.permutation(len(tp)):
        if len(chosen) >= budget_title:
            break
        add(tp[t, 0]); add(tp[t, 1])
    budget_file = len(chosen) + n_target // 5
    fp = fprox["pairs"]
    for t in rng.permutation(len(fp)):
        if len(chosen) >= budget_file:
            break
        add(fp[t, 0]); add(fp[t, 1])
    for i in rng.permutation(D["n"]):
        if len(chosen) >= n_target:
            break
        add(i)
    return chosen[:max(n_target, 0)], strat_pairs


def run_phash(D: dict, chosen: list[int], download: bool, workers: int) -> dict:
    path = CACHE_DIR / "phash_cache.json"
    cache = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    # los errores cacheados se reintentan (p. ej. tras corregir la codificación de URLs)
    todo = [i for i in chosen if "h" not in cache.get(str(int(D["pid"][i])), {})]
    mains = collections.defaultdict(list)
    for i, u, m in D["gallery"]:
        if m and u:
            mains[i].append(u)
    if todo and download:
        log(f"descargando {len(todo)} imágenes principales (pHash) con {workers} hilos ...")
        with cf.ThreadPoolExecutor(workers) as ex:
            futs = {ex.submit(fetch_phash, [D["url"][i]] + [u for u in mains[i] if u != D["url"][i]]): i
                    for i in todo}
            for c, f in enumerate(cf.as_completed(futs), 1):
                cache[str(int(D["pid"][futs[f]]))] = f.result()
                if c % 500 == 0:
                    log(f"   {c}/{len(todo)}")
                    path.write_text(json.dumps(cache), encoding="utf-8")
        path.write_text(json.dumps(cache), encoding="utf-8")
    elif todo:
        log(f"--no-download: {len(todo)} imágenes sin pHash en caché se omiten")
    res = {}
    for i in chosen:
        r = cache.get(str(int(D["pid"][i])))
        if r is not None:
            res[i] = r
    return res


def phash_proxy(D: dict, ph: dict, strat_pairs: list) -> dict:
    ok = [(i, int(r["h"], 16)) for i, r in ph.items() if "h" in r and r.get("std", 0) >= 8.0]
    st = {"muestra": len(ph), "descargadas_ok": sum(1 for r in ph.values() if "h" in r),
          "errores": sum(1 for r in ph.values() if "err" in r),
          "via_respaldo_product_images": sum(1 for r in ph.values() if r.get("fallback")),
          "baja_informacion(std<8)": sum(1 for r in ph.values() if "h" in r and r.get("std", 0) < 8.0),
          "kB_medios_por_imagen": float(np.mean([r["bytes"] for r in ph.values() if "bytes" in r]) / 1024) if ph else 0.0}
    if not ok:
        return {"pairs": np.zeros((0, 2), np.int64), "exact": set(), "stats": st, "strat": []}
    idx = np.array([i for i, _ in ok], np.int64)
    H = np.array([h for _, h in ok], np.uint64)
    sup = D["sup"][idx]
    pairs, exact = set(), set()
    for s in range(0, len(H), 512):
        X = np.bitwise_count(H[s:s + 512, None] ^ H[None, :])
        r, c = np.nonzero(X <= PHASH_NEAR)
        m = (c > r + s) & (sup[r + s] != sup[c])
        for a, b, d in zip(idx[r[m] + s], idx[c[m]], X[r[m], c[m]]):
            a, b = int(min(a, b)), int(max(a, b))
            pairs.add((a, b))
            if d == 0:
                exact.add((a, b))
    st["pares_casi_identicos(h<=4)"] = len(pairs)
    st["pares_identicos(h=0)"] = len(exact)
    hmap = {i: h for i, h in ok}
    strat = []
    for a, b, v, band in strat_pairs:
        if a in hmap and b in hmap:
            strat.append((band, v, int(np.bitwise_count(np.uint64(hmap[a]) ^ np.uint64(hmap[b])))))
    return {"pairs": np.array(sorted(pairs), np.int64).reshape(-1, 2), "exact": exact, "stats": st, "strat": strat}


# ----------------------------------------------------------------------------
# 4. Métricas de separabilidad
# ----------------------------------------------------------------------------
def auc_hm(pos: np.ndarray, neg: np.ndarray, n1_eff: int | None = None):
    """AUC (Mann-Whitney) + IC95 % de Hanley-McNeil. ``n1_eff`` usa el tamaño
    efectivo de positivos cuando estos se remuestrearon (E2)."""
    from scipy.stats import rankdata
    pos = pos[np.isfinite(pos)]; neg = neg[np.isfinite(neg)]
    n1, n2 = len(pos), len(neg)
    if n1 < 5 or n2 < 5:
        return float("nan"), float("nan"), float("nan"), n1, n2
    r = rankdata(np.concatenate([pos, neg]))
    a = (r[:n1].sum() - n1 * (n1 + 1) / 2) / (n1 * n2)
    q1, q2 = a / (2 - a), 2 * a * a / (1 + a)
    if n1_eff:
        n1 = min(n1, n1_eff)
    se = math.sqrt(max(a * (1 - a) + (n1 - 1) * (q1 - a * a) + (n2 - 1) * (q2 - a * a), 0) / (n1 * n2))
    return float(a), float(a - 1.96 * se), float(a + 1.96 * se), n1, n2


def rates(pos: np.ndarray, neg: np.ndarray, thr) -> dict:
    """TPR/FPR/precisión con prior balanceado (π=0.5) y con la mezcla natural."""
    pos = np.sort(pos[np.isfinite(pos)]); neg = np.sort(neg[np.isfinite(neg)])
    thr = np.atleast_1d(np.asarray(thr, float))
    tp = len(pos) - np.searchsorted(pos, thr, side="left")
    fp = len(neg) - np.searchsorted(neg, thr, side="left")
    tpr = tp / max(len(pos), 1); fpr = fp / max(len(neg), 1)
    with np.errstate(invalid="ignore", divide="ignore"):
        pb = np.where(tpr + fpr > 0, tpr / (tpr + fpr), np.nan)
        pn = np.where(tp + fp > 0, tp / (tp + fp), np.nan)
        f1 = np.where(pb + tpr > 0, 2 * pb * tpr / (pb + tpr), 0.0)
    return {"thr": thr, "tpr": tpr, "fpr": fpr, "prec_bal": pb, "prec_nat": pn, "f1_bal": np.nan_to_num(f1),
            "n_pos": len(pos), "n_neg": len(neg)}


def best_threshold(pos, neg):
    grid = np.round(np.arange(0.0, 1.0001, 0.005), 3)
    R = rates(pos, neg, grid)
    b = int(np.argmax(R["f1_bal"]))
    p = pos[np.isfinite(pos)]
    t90 = float(np.quantile(p, 0.10, method="lower")) if len(p) else float("nan")
    R90 = rates(pos, neg, [t90])
    return {"f1": {k: float(R[k][b]) for k in ("thr", "tpr", "fpr", "prec_bal", "prec_nat", "f1_bal")},
            "p_at_r90": {k: float(R90[k][0]) for k in ("thr", "tpr", "fpr", "prec_bal", "prec_nat", "f1_bal")}}


def rule_grid(P: dict, N: dict):
    """Búsqueda en rejilla de reglas de 1-2 señales. P, N: dicts de arrays."""
    out = []
    A = np.round(np.arange(0.70, 0.995, 0.01), 2)
    pv_all, nv_all = P["vis"], N["vis"]
    okp = np.isfinite(pv_all); okn = np.isfinite(nv_all)
    npos, nneg = int(okp.sum()), int(okn.sum())

    def summarize(fam, params, tp, fp):
        tpr, fpr = tp / npos, fp / nneg
        pb = tpr / (tpr + fpr) if tpr + fpr > 0 else float("nan")
        pn = tp / (tp + fp) if tp + fp > 0 else float("nan")
        f1 = 2 * pb * tpr / (pb + tpr) if (tpr > 0 and pb == pb) else 0.0
        out.append({"familia": fam, "params": params, "tpr": tpr, "fpr": fpr, "prec_bal": pb, "prec_nat": pn,
                    "f1_bal": f1})

    for other, bgrid in (("ttl", np.round(np.arange(0.30, 1.0001, 0.01), 2)),
                         ("jac", np.round(np.arange(0.0, 1.0001, 0.05), 2)),
                         ("txt", np.round(np.arange(0.30, 1.0001, 0.01), 2))):
        po, no = np.nan_to_num(P[other], nan=-9), np.nan_to_num(N[other], nan=-9)
        for a in A:
            mp = okp & (pv_all >= a); mn = okn & (nv_all >= a)
            sp = np.sort(po[mp]); sn = np.sort(no[mn])
            tps = len(sp) - np.searchsorted(sp, bgrid, "left")
            fps = len(sn) - np.searchsorted(sn, bgrid, "left")
            for b, tp, fp in zip(bgrid, tps, fps):
                summarize(f"AND(vis,{other})", {"a": float(a), "b": float(b)}, int(tp), int(fp))
    # escalonada: vis>=h  OR  (vis>=l AND ttl>=b)
    po, no = np.nan_to_num(P["ttl"], nan=-9), np.nan_to_num(N["ttl"], nan=-9)
    bgrid = np.round(np.arange(0.40, 0.9601, 0.05), 2)
    for h in np.round(np.arange(0.85, 0.995, 0.01), 2):
        base_p = int((okp & (pv_all >= h)).sum()); base_n = int((okn & (nv_all >= h)).sum())
        for l in A[A < h]:
            mp = okp & (pv_all >= l) & (pv_all < h); mn = okn & (nv_all >= l) & (nv_all < h)
            sp = np.sort(po[mp]); sn = np.sort(no[mn])
            tps = base_p + len(sp) - np.searchsorted(sp, bgrid, "left")
            fps = base_n + len(sn) - np.searchsorted(sn, bgrid, "left")
            for b, tp, fp in zip(bgrid, tps, fps):
                summarize("ESCALONADA(vis|vis&ttl)", {"h": float(h), "l": float(l), "b": float(b)}, int(tp), int(fp))
    grid = np.round(np.arange(0.30, 1.0001, 0.005), 3)
    for s in ("vis", "vis_img_max", "ttl", "txt", "f_mean", "f_min", "f_w64", "f_max", "f_w64_txt"):
        pp, nn = P[s][okp], N[s][okn]
        pp = np.sort(np.nan_to_num(pp, nan=-9)); nn = np.sort(np.nan_to_num(nn, nan=-9))
        tps = len(pp) - np.searchsorted(pp, grid, "left")
        fps = len(nn) - np.searchsorted(nn, grid, "left")
        for t, tp, fp in zip(grid, tps, fps):
            summarize(f"UMBRAL({s})", {"c": float(t)}, int(tp), int(fp))
    return out


def pick_rules(rows, families=None):
    rs = [r for r in rows if families is None or any(r["familia"].startswith(f) for f in families)]
    best_f1 = max(rs, key=lambda r: (r["f1_bal"], r["tpr"]))
    cands = [r for r in rs if r["tpr"] >= 0.90]
    best_p = max(cands, key=lambda r: (r["prec_bal"], r["tpr"])) if cands else None
    return best_f1, best_p


def apply_rule(rule: dict, sig: dict) -> np.ndarray:
    fam, p = rule["familia"], rule["params"]
    v = np.nan_to_num(sig["vis"], nan=-9)
    if fam.startswith("AND("):
        other = fam[len("AND(vis,"):-1]
        return (v >= p["a"]) & (np.nan_to_num(sig[other], nan=-9) >= p["b"])
    if fam.startswith("ESCALONADA"):
        t = np.nan_to_num(sig["ttl"], nan=-9)
        return (v >= p["h"]) | ((v >= p["l"]) & (t >= p["b"]))
    if fam.startswith("UMBRAL("):
        s = fam[len("UMBRAL("):-1]
        return np.nan_to_num(sig[s], nan=-9) >= p["c"]
    raise ValueError(fam)


def rule_str(r: dict) -> str:
    p = r["params"]
    fam = r["familia"]
    if fam.startswith("AND("):
        other = fam[len("AND(vis,"):-1]
        return f"vis ≥ {p['a']:.2f} Y {other} ≥ {p['b']:.2f}"
    if fam.startswith("ESCALONADA"):
        return f"vis ≥ {p['h']:.2f} O (vis ≥ {p['l']:.2f} Y ttl ≥ {p['b']:.2f})"
    s = fam[len("UMBRAL("):-1]
    return f"{s} ≥ {p['c']:.3f}"


# ----------------------------------------------------------------------------
# 5. Encadenamiento
# ----------------------------------------------------------------------------
def components(n: int, I: np.ndarray, J: np.ndarray) -> np.ndarray:
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    g = coo_matrix((np.ones(len(I), np.int8), (I, J)), shape=(n, n))
    return connected_components(g, directed=False)[1]


def avg_linkage_fused_labels(D: dict, c: float, pi, pj, fs, w_ttl: float, same_sup_penalty: float = 0.0,
                             max_comp: int = 9000):
    """Average-linkage sobre la similitud fusionada (1-w)·vis + w·ttl, cortado
    en c. Exacto si todo par con fusión ≥ c está en (pi, pj): con pares
    guardados desde vis ≥ 0.70 y w = 0.4 eso vale para c ≥ 0.82. Devuelve
    (etiquetas, tamaño de la mayor componente previa)."""
    from scipy.cluster.hierarchy import fcluster, linkage
    n = D["n"]
    m = fs >= c
    lab = components(n, pi[m], pj[m])
    sizes = np.bincount(lab)
    out = np.arange(n, dtype=np.int64)
    nxt = n
    V, L, sup = D["vis"], D["ttl"], D["sup"]
    for comp in np.nonzero(sizes >= 2)[0]:
        mem = np.nonzero(lab == comp)[0]
        if len(mem) > max_comp:
            raise MemoryError(f"componente de {len(mem)} nodos > {max_comp}")
        if len(mem) == 2 and not (same_sup_penalty and sup[mem[0]] == sup[mem[1]]):
            out[mem] = nxt; nxt += 1; continue
        Vm, Lm, sm = V[mem].astype(np.float64), L[mem].astype(np.float64), sup[mem]
        cond = np.empty(len(mem) * (len(mem) - 1) // 2)
        pos = 0
        for s in range(0, len(mem), 256):
            S = (1 - w_ttl) * (Vm[s:s + 256] @ Vm.T) + w_ttl * (Lm[s:s + 256] @ Lm.T)
            for r in range(S.shape[0]):
                row = s + r
                seg = 1.0 - S[r, row + 1:]
                if same_sup_penalty:
                    seg = seg + same_sup_penalty * (sm[row + 1:] == sm[row])
                cond[pos:pos + len(seg)] = np.clip(seg, 0, None)
                pos += len(seg)
        Z = linkage(cond, method="average")
        f = fcluster(Z, t=1.0 - c + 1e-9, criterion="distance")
        out[mem] = f + nxt
        nxt += int(f.max()) + 1
    return out, int(sizes.max())


def avg_linkage_labels(D: dict, tau: float, pi, pj, ps, same_sup_penalty: float = 0.0) -> np.ndarray:
    """Average-linkage exacto (coseno) cortado en 1-τ. Exacto porque todo
    clúster average-link a similitud ≥ τ está contenido en una componente del
    grafo de pares ≥ τ (el promedio ≥ τ implica algún par ≥ τ).
    ``same_sup_penalty`` > 0 suma esa distancia a los pares del mismo proveedor
    (cannot-link suave: dos listados del mismo proveedor nunca se unen solos,
    pero un clúster grande puede absorber una variante)."""
    from scipy.cluster.hierarchy import fcluster, linkage
    n = D["n"]
    m = ps >= tau
    lab = components(n, pi[m], pj[m])
    out = np.arange(n, dtype=np.int64)
    nxt = n
    X = D["vis"]
    sup = D["sup"]
    for c in np.nonzero(np.bincount(lab) >= 2)[0]:
        mem = np.nonzero(lab == c)[0]
        if len(mem) == 2 and not (same_sup_penalty and sup[mem[0]] == sup[mem[1]]):
            out[mem] = nxt; nxt += 1; continue
        Xm = X[mem].astype(np.float64)
        sm = sup[mem]
        cond = np.empty(len(mem) * (len(mem) - 1) // 2)
        pos = 0
        for s in range(0, len(mem), 256):
            S = Xm[s:s + 256] @ Xm.T
            for r in range(S.shape[0]):
                row = s + r
                seg = 1.0 - S[r, row + 1:]
                if same_sup_penalty:
                    seg = seg + same_sup_penalty * (sm[row + 1:] == sm[row])
                cond[pos:pos + len(seg)] = np.clip(seg, 0, None)
                pos += len(seg)
        Z = linkage(cond, method="average")
        f = fcluster(Z, t=1.0 - tau + 1e-9, criterion="distance")
        out[mem] = f + nxt
        nxt += int(f.max()) + 1
    return out


def cluster_stats(labels: np.ndarray, sup: np.ndarray) -> dict:
    _, lab = np.unique(labels, return_inverse=True)
    size = np.bincount(lab)
    ls = np.unique(np.stack([lab, sup]), axis=1)
    nsup = np.bincount(ls[0], minlength=len(size))
    big = size >= 2
    sz = size[big]; ns = nsup[big]
    if len(sz) == 0:
        return {"clusters": 0}
    return {
        "clusters": int(len(sz)), "nodos_en_clusters": int(sz.sum()), "max": int(sz.max()),
        "p50": float(np.median(sz)), "p90": float(np.quantile(sz, 0.9)), "p99": float(np.quantile(sz, 0.99)),
        "n>10": int((sz > 10).sum()), "n>50": int((sz > 50).sum()), "n>200": int((sz > 200).sum()),
        "multi_proveedor": int((ns >= 2).sum()),
        "pureza_proveedor": float((ns == sz).mean()),
        "listados_por_proveedor": float((sz / ns).mean()),
        "sizes": sz,
    }


def top_components(labels, D, rng, k=10, n_titles=8):
    _, lab = np.unique(labels, return_inverse=True)
    size = np.bincount(lab)
    order = np.argsort(-size)[:k]
    out = []
    for c in order:
        if size[c] < 2:
            break
        mem = np.nonzero(lab == c)[0]
        sc = collections.Counter(int(D["sup"][i]) for i in mem)
        pick = mem if len(mem) <= n_titles else rng.choice(mem, n_titles, replace=False)
        titles = [D["title"][i][:55].replace("|", "/").strip() for i in pick]
        out.append({"size": int(len(mem)), "n_sup": len(sc), "top_sup": sc.most_common(4), "titles": titles})
    return out


# ----------------------------------------------------------------------------
# 6. Gráficas
# ----------------------------------------------------------------------------
def setup_mpl():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({
        "figure.facecolor": C_SURF, "axes.facecolor": C_SURF, "savefig.facecolor": C_SURF,
        "axes.edgecolor": C_AXIS, "axes.labelcolor": C_INK2, "xtick.color": C_MUTED, "ytick.color": C_MUTED,
        "text.color": C_INK, "axes.titlecolor": C_INK, "axes.grid": True, "grid.color": C_GRID, "grid.linewidth": 0.6,
        "axes.spines.top": False, "axes.spines.right": False, "axes.axisbelow": True,
        "font.family": "sans-serif", "font.sans-serif": ["Segoe UI", "DejaVu Sans"], "font.size": 9,
        "axes.titlesize": 10, "axes.titleweight": "bold", "legend.frameon": False, "lines.linewidth": 2,
        "legend.fontsize": 8,
    })
    return plt


def savefig(plt, fig, name):
    p = OUT_DIR / name
    fig.tight_layout()
    fig.savefig(p, dpi=110)
    plt.close(fig)
    return p.name


def ccdf(ax, values, color, label, lw=1.6):
    xs = np.sort(np.asarray(values))
    if len(xs) == 0:
        return
    ys = 1 - np.arange(len(xs)) / len(xs)
    ax.step(xs, ys, where="post", color=color, lw=lw, label=label)


# ----------------------------------------------------------------------------
# main
# ----------------------------------------------------------------------------
def main():
    for stream in (sys.stdout, sys.stderr):  # consola Windows (cp1252) → UTF-8
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sample", type=int, default=0, help="usar N productos aleatorios (corrida rápida)")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--phash-n", type=int, default=None,
                    help="productos a descargar para pHash (def. 3000; 300 con --sample)")
    ap.add_argument("--no-download", action="store_true", help="no descargar imágenes; usar solo la caché de pHash")
    ap.add_argument("--workers", type=int, default=16, help="hilos de descarga")
    ap.add_argument("--refresh", action="store_true", help="ignorar la caché del snapshot de BD")
    ap.add_argument("--db-host", default="127.0.0.1")
    ap.add_argument("--db-port", default="5434")
    ap.add_argument("--db-name", default="mse_dev")
    ap.add_argument("--db-user", default="mse_admin")
    ap.add_argument("--db-password", default=None, help="por defecto POSTGRES_PASSWORD de .env/entorno")
    args = ap.parse_args()
    if args.phash_n is None:
        args.phash_n = 300 if args.sample else 3000
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(args.seed)
    M: dict = {"comando": "py scripts/similarity_study.py " + " ".join(sys.argv[1:]),
               "fecha": time.strftime("%Y-%m-%d %H:%M"), "seed": args.seed}
    T: list[str] = []  # secciones de tablas.md

    # ---------------------------------------------------------------- datos
    with Stage("0_datos"):
        D = load_snapshot(args)
        D = prepare(D, args)
        D["ttl"] = title_embeddings(D)
        D["ttl_raw"] = title_embeddings(D, "rtitle")
        n = D["n"]
        sup = D["sup"]
        M["datos"] = {
            "productos": n, "proveedores": int(len(np.unique(sup))),
            "con_visual": int(D["has_vis"].sum()), "con_texto_almacenado": int(D["has_txt"].sum()),
            "embeddings_por_imagen": int(len(D["img"])),
            "texto_almacenado_con_html": int(D["txt_html"].sum()),
            "titulos_modificados_por_quitar_codigos": int(sum(
                1 for a, b in zip(D["title"], D["etitle"])
                if " ".join(re.sub(r"[|/\\_*#\[\]{}()\"“”]+", " ", unicodedata.normalize("NFKC", a).lower()).split()) != b)),
            "imagenes_galeria": len(D["gallery"])}
        log(f"datos: {M['datos']}")

    # ---------------------------------------------------------------- kNN
    with Stage("1_knn"):
        vis_rows = np.nonzero(D["has_vis"])[0]
        KV = cached_knn("vis", D, D["vis"][vis_rows], vis_rows, VIS_PAIR_FLOOR)
        all_rows = np.arange(n)
        KT = cached_knn("txt", D, D["txt"], all_rows, None)
        KL = cached_knn("ttl", D, D["ttl"], all_rows, None)
        KR = cached_knn("ttlraw", D, D["ttl_raw"], all_rows, None)
        spaces = {"vis": KV, "txt": KT, "ttl": KL, "ttl_raw": KR}
        pi, pj, ps = KV["pi"], KV["pj"], KV["ps"]
        log(f"pares visuales ≥ {VIS_PAIR_FLOOR}: {len(pi):,}")

    # ---------------------------------------------------------------- proxies
    with Stage("2_proxies"):
        TP = title_proxy(D, rng)
        FP = file_proxy(D)
        chosen, strat = phash_sample(D, KV, TP, FP, args.phash_n, rng)
        ph = run_phash(D, chosen, not args.no_download, args.workers)
        PP = phash_proxy(D, ph, strat)
        log(f"proxy título: {TP['stats']}")
        log(f"proxy archivo: {FP['stats']}")
        log(f"proxy pHash: {PP['stats']}")

        # conjunto candidato C = pares visuales >= piso ∪ kNN30 (visual, texto, título)
        keys = [pi * n + pj]
        for sp in (KV, KT, KL, KR):
            a = np.repeat(sp["rows"], sp["nbr"].shape[1]); b = sp["nbr"].reshape(-1)
            keys.append(np.minimum(a, b) * n + np.maximum(a, b))
        Ck = np.unique(np.concatenate(keys))
        del keys
        CI, CJ = Ck // n, Ck % n
        cross_C = sup[CI] != sup[CJ]
        log(f"conjunto candidato C: {len(Ck):,} pares ({int(cross_C.sum()):,} entre proveedores)")
        # negativos: pares del mismo proveedor dentro de C
        sI, sJ = CI[~cross_C], CJ[~cross_C]
        ctok, cset, ntit = D["ctok"], D["cset"], D["ntitle"]
        var_m = np.zeros(len(sI), bool); diff_m = np.zeros(len(sI), bool); cat_m = np.zeros(len(sI), bool)
        for t, (i, j) in enumerate(zip(sI.tolist(), sJ.tolist())):
            ci, cj = ctok[i], ctok[j]
            if (ci and ci == cj) or (ntit[i] and ntit[i] == ntit[j]):
                var_m[t] = True
                continue
            if ci and cj and jaccard(ci, cj) <= 0.2:
                diff_m[t] = True
            if cset[i] and cset[j] and not (cset[i] & cset[j]):
                cat_m[t] = True
        neg_stats = {"pares_mismo_proveedor_en_C": int(len(sI)), "variantes(VAR)": int(var_m.sum()),
                     "distintos_por_titulo(DIFF)": int(diff_m.sum()), "categorias_disjuntas(CAT)": int(cat_m.sum()),
                     "DIFF∩CAT": int((diff_m & cat_m).sum()),
                     "ambiguos(ni VAR ni DIFF ni CAT)": int((~var_m & ~diff_m & ~cat_m).sum())}

        def cap_per_supplier(mask):
            idx = np.nonzero(mask)[0]
            s = sup[sI[idx]]
            keep = []
            for sv in np.unique(s):
                mm = idx[s == sv]
                keep.append(mm if len(mm) <= NEG_CAP_PER_SUPPLIER else rng.choice(mm, NEG_CAP_PER_SUPPLIER, replace=False))
            return np.sort(np.concatenate(keep)) if keep else np.zeros(0, np.int64)

        diff_idx, cat_idx, var_idx = cap_per_supplier(diff_m), cap_per_supplier(cat_m), cap_per_supplier(var_m)
        neg_stats.update({"DIFF_usados(tope 2000/proveedor)": int(len(diff_idx)), "CAT_usados": int(len(cat_idx)),
                          "VAR_usados": int(len(var_idx))})
        log(f"negativos: {neg_stats}")
        M["proxies"] = {"titulo": TP["stats"], "archivo": FP["stats"], "phash": PP["stats"], "negativos": neg_stats}

    # ---------------------------------------------------------------- tabla de evaluación
    with Stage("3_senales"):
        sets = collections.OrderedDict()
        sets["POS_T"] = TP["strict"]
        sets["POS_T_laxo"] = TP["loose"]
        sets["POS_F"] = FP["pairs"]
        sets["POS_H"] = PP["pairs"]
        sets["NEG_DIFF"] = np.stack([sI[diff_idx], sJ[diff_idx]], 1) if len(diff_idx) else np.zeros((0, 2), np.int64)
        sets["NEG_CAT"] = np.stack([sI[cat_idx], sJ[cat_idx]], 1) if len(cat_idx) else np.zeros((0, 2), np.int64)
        sets["VAR"] = np.stack([sI[var_idx], sJ[var_idx]], 1) if len(var_idx) else np.zeros((0, 2), np.int64)
        allp = np.concatenate([v for v in sets.values() if len(v)])
        ek = np.unique(np.minimum(allp[:, 0], allp[:, 1]) * n + np.maximum(allp[:, 0], allp[:, 1]))
        EI, EJ = ek // n, ek % n
        ES = pair_signals(D, EI, EJ, with_img=True)
        mem = {}
        for name, v in sets.items():
            mem[name] = (np.isin(ek, np.minimum(v[:, 0], v[:, 1]) * n + np.maximum(v[:, 0], v[:, 1])) if len(v)
                         else np.zeros(len(ek), bool))
        mem["POS_I"] = mem["POS_F"] | mem["POS_H"]
        mem["POS"] = mem["POS_T"] | mem["POS_I"]
        mem["NEG_CAT"] = mem["NEG_CAT"] & ~mem["VAR"]
        mem["NEG_DIFF"] = mem["NEG_DIFF"] & ~mem["VAR"]
        mem["NEG"] = mem["NEG_DIFF"] | mem["NEG_CAT"]
        bv = D["has_vis"][EI] & D["has_vis"][EJ]
        inC = np.isin(ek, Ck)
        in_knn = {}
        for name, sp in spaces.items():
            a = np.repeat(sp["rows"], sp["nbr"].shape[1]); b = sp["nbr"].reshape(-1)
            in_knn[name] = np.isin(ek, np.unique(np.minimum(a, b) * n + np.maximum(a, b)))
        M["conteos_eval"] = {name: {"pares": int(m.sum()), "con_visual_ambos": int((m & bv).sum()),
                                    "en_C": int((m & inC).sum()),
                                    **{f"en_kNN{K}_{s}": int((m & in_knn[s]).sum()) for s in spaces}}
                             for name, m in mem.items()}
        log(f"conteos de evaluación: {json.dumps(M['conteos_eval'])}")

    # ---------------------------------------------------------------- calidad de vecinos
    with Stage("4_calidad_vecinos"):
        qual = {}
        pos_i_pairs = np.stack([EI[mem["POS_I"]], EJ[mem["POS_I"]]], 1)
        pos_t_pairs = np.stack([EI[mem["POS_T"]], EJ[mem["POS_T"]]], 1)
        for name, sp in spaces.items():
            rows = sp["rows"]
            q = {}
            k = 10
            nb = sp["nbr"][:, :k]
            q["mismo_proveedor@10"] = float((sup[nb] == sup[rows][:, None]).mean())
            vc, vc90, cnt = 0.0, 0, 0
            for s in range(0, len(rows), 2000):
                a = rows[s:s + 2000]; b = nb[s:s + 2000]
                ok = D["has_vis"][a][:, None] & D["has_vis"][b]
                sims = np.einsum("id,ikd->ik", D["vis"][a], D["vis"][b])
                vc += float(sims[ok].sum()); vc90 += int((sims[ok] >= 0.90).sum()); cnt += int(ok.sum())
            q["coseno_visual_medio@10"] = vc / max(cnt, 1)
            q["frac_visual≥0.90@10"] = vc90 / max(cnt, 1)
            agree, tot = 0, 0
            for a, row in zip(rows.tolist(), nb.tolist()):
                if not cset[a]:
                    continue
                for b in row:
                    if cset[b]:
                        tot += 1; agree += bool(cset[a] & cset[b])
            q["acuerdo_categoria@10"] = agree / max(tot, 1)
            for pname, pp in (("POS_I", pos_i_pairs), ("POS_T", pos_t_pairs)):
                for kk in (1, 5, 10, 30):
                    rr = np.repeat(rows, kk); nn_ = sp["nbr"][:, :kk].reshape(-1)
                    keyset = np.unique(np.concatenate([rr * n + nn_, nn_ * n + rr]))
                    ok = (D["has_vis"][pp[:, 0]] & D["has_vis"][pp[:, 1]]) if name == "vis" else np.ones(len(pp), bool)
                    hit = np.isin(pp[ok, 0] * n + pp[ok, 1], keyset)
                    q[f"recall@{kk}_{pname}"] = float(hit.mean()) if len(hit) else float("nan")
            for kk in (1, 5, 10, 30):
                col = sp["sim"][:, min(kk, sp["sim"].shape[1]) - 1]
                q[f"sim_vecino{kk}_p10"] = float(np.quantile(col, 0.10))
                q[f"sim_vecino{kk}_p50"] = float(np.median(col))
                q[f"sim_vecino{kk}_p90"] = float(np.quantile(col, 0.90))
            for tau in (0.85, 0.90, 0.95):
                q[f"frac_vecino30≥{tau}"] = float((sp["sim"][:, -1] >= tau).mean())
            qual[name] = q
        M["calidad_vecinos"] = qual
        deg = {}
        for tau in [0.80] + TAUS:
            m = ps >= tau
            d = np.bincount(np.concatenate([pi[m], pj[m]]), minlength=n)[KV["rows"]]
            deg[tau] = {"media": float(d.mean()), "p50": float(np.median(d)), "p90": float(np.quantile(d, 0.9)),
                        "p99": float(np.quantile(d, 0.99)), "max": int(d.max()), "frac_aislados": float((d == 0).mean()),
                        "frac_grado>30": float((d > 30).mean()), "deg": d}
        M["grado_visual"] = {f"{k:.2f}": {kk: vv for kk, vv in v.items() if kk != "deg"} for k, v in deg.items()}

    # ---------------------------------------------------------------- separabilidad
    with Stage("5_separabilidad"):
        sig_names = list(SIGNALS)
        E1P = {s: ES[s][mem["POS"] & bv] for s in sig_names}
        E1N = {s: ES[s][mem["NEG"] & bv] for s in sig_names}
        # E2: positivos compuestos (independencia condicional dado "match"):
        # señales visuales de POS_T (no circular para lo visual), textuales de
        # POS_I (no circular para el texto); negativos = NEG_CAT (definido por
        # categorías Dropi, independiente de título e imagen).
        iT = np.nonzero(mem["POS_T"] & bv)[0]
        # POS_I* = POS_I con vis >= POSI_MIN_VIS: filtrar por lo visual NO sesga las
        # señales textuales bajo independencia condicional y elimina imágenes
        # genéricas compartidas por productos distintos (proxies_casos_limite.md).
        mem["POS_I*"] = mem["POS_I"] & bv & (np.nan_to_num(ES["vis"], nan=-9) >= POSI_MIN_VIS)
        iI = np.nonzero(mem["POS_I*"])[0]
        iI_raw = np.nonzero(mem["POS_I"] & bv)[0]
        iU = np.nonzero(mem["POS"] & bv)[0]
        M["conteos_eval"]["POS_I*"] = {"pares": int(mem["POS_I*"].sum()), "con_visual_ambos": int(mem["POS_I*"].sum()),
                                       "en_C": int((mem["POS_I*"] & inC).sum()),
                                       **{f"en_kNN{K}_{s_}": int((mem["POS_I*"] & in_knn[s_]).sum()) for s_ in spaces}}

        def synth(src_t, src_i):
            dT = rng.choice(src_t, N_SYNTH); dI = rng.choice(src_i, N_SYNTH); dU = rng.choice(iU, N_SYNTH)
            P = {"vis": ES["vis"][dT], "vis_img_max": ES["vis_img_max"][dT], "txt": ES["txt"][dI],
                 "ttl": ES["ttl"][dI], "ttl_raw": ES["ttl_raw"][dI], "jac": ES["jac"][dI], "price": ES["price"][dU]}
            return add_fused(P)

        E2P = synth(iT, iI) if (len(iT) and len(iI)) else {}
        E2P_raw = synth(iT, iI_raw) if (len(iT) and len(iI_raw)) else {}
        negcat = mem["NEG_CAT"] & bv
        E2N = {s: ES[s][negcat] for s in sig_names}
        combos = [("POS_T", "NEG_CAT"), ("POS_T", "NEG_DIFF"), ("POS_I*", "NEG_CAT"), ("POS_I", "NEG_CAT"),
                  ("POS_I", "NEG_DIFF"),
                  ("POS_H", "NEG"), ("POS_F", "NEG"), ("POS_T_laxo", "NEG"), ("POS_T", "VAR")]
        auc_rows = []
        AUC = {}
        for s in sig_names:
            row = [f"`{s}`"]
            a1 = auc_hm(E1P[s], E1N[s])
            n_eff = len(iT) if s in VIS_TYPE else (len(iI) if s in TXT_TYPE else min(len(iT), len(iI)))
            a2 = auc_hm(E2P[s], E2N[s], n1_eff=n_eff) if E2P else (float("nan"),) * 5
            AUC[s] = {"E1": a1, "E2": a2}
            a2r = auc_hm(E2P_raw[s], E2N[s], n1_eff=n_eff) if E2P_raw else (float("nan"),) * 5
            AUC[s]["E2_POS_I_sin_filtrar"] = a2r
            row += [f"{fmt(a1[0])} [{fmt(a1[1])}–{fmt(a1[2])}]", f"{fmt(a2[0])} [{fmt(a2[1])}–{fmt(a2[2])}]",
                    fmt(a2r[0])]
            for p_, n_ in combos:
                a = auc_hm(ES[s][mem[p_] & bv], ES[s][mem[n_] & bv])
                AUC[s][f"{p_}|{n_}"] = a
                circ = ((s in VIS_TYPE and p_ in ("POS_I", "POS_I*", "POS_H", "POS_F"))
                        or (s in TXT_TYPE and p_.startswith("POS_T"))
                        or (s in TXT_TYPE and n_ in ("NEG_DIFF", "NEG", "VAR"))
                        or s.startswith("f_"))
                row.append(fmt(a[0]) + ("†" if circ else ""))
            auc_rows.append(row)
        M["auc"] = {s: {k: list(v) for k, v in d.items()} for s, d in AUC.items()}
        pr_tables = {}
        for s in sig_names:
            for ename, P_, N_ in (("E1", E1P, E1N), ("E2", E2P, E2N)):
                if P_:
                    pr_tables[(s, ename)] = rates(P_[s], N_[s], PR_THRESHOLDS)
        best = {s: {"E1": best_threshold(E1P[s], E1N[s]), "E2": best_threshold(E2P[s], E2N[s]) if E2P else None}
                for s in sig_names}
        M["mejor_umbral"] = best
        # zona gris visual
        posT_vis = ES["vis"][mem["POS_T"] & bv]
        neg_vis = ES["vis"][mem["NEG"] & bv]
        negcat_vis = ES["vis"][negcat]
        gz = {"vis_q05_POS_T": float(np.quantile(posT_vis, 0.05)), "vis_q10_POS_T": float(np.quantile(posT_vis, 0.10)),
              "vis_q50_POS_T": float(np.quantile(posT_vis, 0.50)),
              "vis_q99_NEG": float(np.quantile(neg_vis, 0.99)), "vis_q95_NEG": float(np.quantile(neg_vis, 0.95)),
              "vis_q99_NEG_CAT": float(np.quantile(negcat_vis, 0.99)) if len(negcat_vis) else float("nan")}
        hb, hc = KV["h_bins"], KV["h_cross"]
        centers = (hb[:-1] + hb[1:]) / 2

        def cross_count(lo, hi):
            return int(hc[(centers >= lo) & (centers < hi)].sum())

        overlap = gz["vis_q05_POS_T"] < gz["vis_q99_NEG"]
        lo, hi = min(gz["vis_q05_POS_T"], gz["vis_q99_NEG"]), max(gz["vis_q05_POS_T"], gz["vis_q99_NEG"])
        gz.update({"solapan": bool(overlap), "banda": [lo, hi],
                   "todos_pares_cruzados_en_banda": cross_count(lo, hi) if overlap else 0,
                   "todos_pares_cruzados_sobre_banda": cross_count(hi, 1.01),
                   "todos_pares_cruzados_≥0.70": cross_count(0.70, 1.01),
                   "todos_pares_cruzados": int(hc.sum())})
        gz["ttl_q05_POS_I"] = float(np.quantile(ES["ttl"][mem["POS_I*"]], 0.05))
        gz["ttl_q10_POS_I"] = float(np.quantile(ES["ttl"][mem["POS_I*"]], 0.10))
        gz["ttl_q05_POS_I_sin_filtrar"] = float(np.quantile(ES["ttl"][mem["POS_I"]], 0.05))
        gz["ttl_q99_NEG_CAT"] = float(np.quantile(ES["ttl"][mem["NEG_CAT"]], 0.99))
        gz["ttl_q99_NEG"] = float(np.quantile(ES["ttl"][mem["NEG"]], 0.99))
        # ¿dónde caen los pares con pHash casi idéntico respecto de la banda?
        ph_vis = ES["vis"][mem["POS_H"] & bv]
        gz["POS_H_con_visual"] = int(len(ph_vis))
        gz["POS_H_bajo_banda"] = int((ph_vis < lo).sum())
        gz["POS_H_en_banda"] = int(((ph_vis >= lo) & (ph_vis < hi)).sum())
        gz["POS_H_sobre_banda"] = int((ph_vis >= hi).sum())
        log(f"zona gris: {gz}")
        # precisión esperada según el prior de coincidencias entre candidatos (E2)
        prior_rows = []
        P_, N_ = (E2P, E2N) if E2P else (E1P, E1N)
        for s, ths in (("vis", (0.83, 0.85, 0.88, 0.90, 0.92, 0.95)), ("f_w64", (0.80, 0.85, 0.88, 0.90)),
                       ("ttl", (0.80, 0.90, 0.95))):
            R = rates(P_[s], N_[s], ths)
            for t_, tpr_, fpr_ in zip(R["thr"], R["tpr"], R["fpr"]):
                row = [f"`{s}` ≥ {t_:.2f}", fmt(tpr_), fmt(fpr_, 4)]
                for pri in (0.5, 0.2, 0.1, 0.05, 0.02):
                    den = pri * tpr_ + (1 - pri) * fpr_
                    row.append(fmt(pri * tpr_ / den if den > 0 else float("nan")))
                prior_rows.append(row)

    # ---------------------------------------------------------------- reglas
    with Stage("6_reglas"):
        RULES = {}
        for ename, P_, N_ in (("E1", E1P, E1N), ("E2", E2P, E2N)):
            if not P_:
                continue
            rows = rule_grid(P_, N_)
            fams = sorted({r["familia"] for r in rows})
            RULES[ename] = {"rows": rows, "por_familia": {f: pick_rules(rows, [f]) for f in fams},
                            "multi": pick_rules(rows, ["AND(", "ESCALONADA", "UMBRAL(f_"])}
        M["reglas"] = {e: {"multi_F1": [rule_str(R["multi"][0]), R["multi"][0]],
                           "multi_P@R90": [rule_str(R["multi"][1]), R["multi"][1]] if R["multi"][1] else None,
                           "por_familia": {f: {"F1": [rule_str(a), a], "P@R90": [rule_str(b), b] if b else None}
                                           for f, (a, b) in R["por_familia"].items()}}
                       for e, R in RULES.items()}
        ref = "E2" if "E2" in RULES else "E1"
        rule_f1, rule_p90 = RULES[ref]["multi"]
        log(f"regla multi-señal ({ref}) F1: {rule_str(rule_f1)} | P@R90: {rule_str(rule_p90) if rule_p90 else None}")

    # ---------------------------------------------------------------- señales en C, zona gris y encadenamiento
    with Stage("7_encadenamiento"):
        CS = pair_signals(D, CI, CJ, with_img=False)
        v = CS["vis"]
        t = CS["ttl"]
        band = (cross_C & (v >= gz["banda"][0]) & (v < gz["banda"][1])) if gz["solapan"] else np.zeros(len(CI), bool)
        t_acc = gz["ttl_q99_NEG_CAT"]
        t_rej = min(gz["ttl_q05_POS_I"], gz["ttl_q99_NEG_CAT"])
        g_accept = band & (t >= t_acc)
        g_reject = band & (t < t_rej)
        gz["C_pares_cruzados"] = int(cross_C.sum())
        gz["C_pares_cruzados_en_banda"] = int(band.sum())
        gz["C_banda_aceptados_por_titulo(ttl≥q99 NEG_CAT)"] = int(g_accept.sum())
        gz["C_banda_rechazados_por_titulo(ttl<q05 POS_I)"] = int(g_reject.sum())
        gz["C_banda_para_arbitro"] = int((band & ~g_accept & ~g_reject).sum())
        gz["C_productos_en_banda"] = int(len(np.unique(np.concatenate([CI[band], CJ[band]])))) if band.any() else 0
        gz["C_pares_cruzados_sobre_banda"] = int((cross_C & (v >= gz["banda"][1])).sum())
        if E2P:
            fpos = E2P["f_w64"][np.isfinite(E2P["f_w64"])]
            fneg = E2N["f_w64"][np.isfinite(E2N["f_w64"])]
            f_lo, f_hi = float(np.quantile(fpos, 0.05)), float(np.quantile(fneg, 0.99))
            fw = CS["f_w64"]
            gz["f_w64_q05_POS_E2"], gz["f_w64_q99_NEG_CAT"] = f_lo, f_hi
            gz["f_w64_solapan"] = bool(f_lo < f_hi)
            gz["C_pares_cruzados_banda_f_w64"] = (int((cross_C & (fw >= f_lo) & (fw < f_hi)).sum())
                                                  if f_lo < f_hi else 0)
        # sensibilidad de la zona gris a la definición de sus bordes
        gz_sens = []
        posI_ttl = ES["ttl"][mem["POS_I*"]]
        for qlo, qhi in ((0.05, 0.99), (0.05, 0.95), (0.10, 0.99), (0.10, 0.95)):
            b_lo, b_hi = float(np.quantile(posT_vis, qlo)), float(np.quantile(neg_vis, qhi))
            if b_lo >= b_hi:
                gz_sens.append([f"q{int(qlo*100):02d}(POS_T) / q{int(qhi*100)}(NEG)", f"{b_lo:.3f} ≥ {b_hi:.3f}: sin solape",
                                "0", "0", "0", "0", "0"])
                continue
            bm = cross_C & (v >= b_lo) & (v < b_hi)
            for tq in (0.05, 0.10):
                t_r = float(np.quantile(posI_ttl, tq))
                acc = bm & (t >= t_acc)
                rej = bm & (t < min(t_r, t_acc))
                gz_sens.append([f"q{int(qlo*100):02d}(POS_T) / q{int(qhi*100)}(NEG); rechazo ttl<q{int(tq*100):02d}(POS_I)={t_r:.3f}",
                                f"[{b_lo:.3f}, {b_hi:.3f})", fmt_int(cross_count(b_lo, b_hi)), fmt_int(bm.sum()),
                                fmt_int(acc.sum()), fmt_int(rej.sum()), fmt_int((bm & ~acc & ~rej).sum())])
        # perfil por banda visual de los pares candidatos entre proveedores
        band_rows = []
        cset_ = D["cset"]
        for b_lo, b_hi in ((0.70, 0.75), (0.75, 0.80), (0.80, 0.85), (0.85, 0.90), (0.90, 0.95), (0.95, 1.01)):
            bm = np.nonzero(cross_C & (v >= b_lo) & (v < b_hi))[0]
            if len(bm) == 0:
                continue
            tt, jj, pp_ = t[bm], CS["jac"][bm], CS["price"][bm]
            samp = bm if len(bm) <= 200000 else rng.choice(bm, 200000, replace=False)
            shared = [bool(cset_[a] & cset_[b]) for a, b in zip(CI[samp].tolist(), CJ[samp].tolist()) if cset_[a] and cset_[b]]
            band_rows.append([f"[{b_lo:.2f}, {min(b_hi, 1.0):.2f}{']' if b_hi > 1 else ')'}", fmt_int(len(bm)),
                              fmt(float(np.median(tt))), fmt(float((tt >= t_acc).mean())), fmt(float((tt < 0.5).mean())),
                              fmt(float(np.nanmedian(jj))), fmt(float(np.nanmedian(pp_))),
                              fmt(float(np.mean(shared))) if shared else "–"])
        for rname, r in (("regla_F1", rule_f1), ("regla_P@R90", rule_p90)):
            if r is None:
                continue
            m = apply_rule(r, CS)
            gz[f"C_pares_cruzados_aceptados_{rname}"] = int((m & cross_C).sum())
            gz[f"C_pares_mismo_proveedor_aceptados_{rname}"] = int((m & ~cross_C).sum())
        M["zona_gris"] = gz
        M["zona_gris_sensibilidad"] = gz_sens
        M["perfil_bandas"] = band_rows
        graphs = collections.OrderedDict()
        rows = KV["rows"]
        kk = min(MUTUAL_K, KV["nbr"].shape[1])
        rr = np.repeat(rows, kk); nn_ = KV["nbr"][:, :kk].reshape(-1)
        dk = rr * n + nn_
        rk = nn_ * n + rr
        mutual_keys = np.unique(dk[np.isin(dk, rk)])
        mut = np.isin(pi * n + pj, mutual_keys)
        same_v = sup[pi] == sup[pj]
        for tau in TAUS:
            m = ps >= tau
            graphs[("single-link (componentes conexas)", tau)] = components(n, pi[m], pj[m])
            graphs[("kNN-mutuo (k=10)", tau)] = components(n, pi[m & mut], pj[m & mut])
            graphs[("single-link sin aristas mismo-proveedor", tau)] = components(n, pi[m & ~same_v], pj[m & ~same_v])
            graphs[("average-linkage (scipy, coseno)", tau)] = avg_linkage_labels(D, tau, pi, pj, ps)
            graphs[("average-linkage + cannot-link suave (mismo proveedor +1.0)", tau)] = avg_linkage_labels(
                D, tau, pi, pj, ps, same_sup_penalty=1.0)
        # average-linkage sobre la similitud fusionada 0.6·vis + 0.4·ttl (exacto para c ≥ 0.82)
        fs_v = 0.6 * ps + 0.4 * pair_dot(D["ttl"], pi, pj)
        fused_giant = {}
        for c_, pen in ((0.85, 1.0), (0.88, 1.0), (0.90, 1.0), (0.88, 0.0)):
            name_ = ("average-linkage fusión 0.6·vis+0.4·ttl" + (" + cannot-link suave" if pen else ""), c_)
            try:
                graphs[name_], fused_giant[f"{name_[0]} @ {c_}"] = avg_linkage_fused_labels(D, c_, pi, pj, fs_v, 0.4, pen)
            except MemoryError as e:
                log(f"omitido {name_}: {e}")
        M["fusion_componente_previa_max"] = fused_giant
        fam = RULES[ref]["por_familia"]
        extra_rules = [("regla multi-señal mejor F1", rule_f1), ("regla multi-señal mejor P@R90", rule_p90),
                       ("AND(vis,ttl) mejor F1", fam.get("AND(vis,ttl)", (None, None))[0]),
                       ("ESCALONADA mejor F1", fam.get("ESCALONADA(vis|vis&ttl)", (None, None))[0]),
                       ("f_w64 mejor P@R90", fam.get("UMBRAL(f_w64)", (None, None))[1])]
        seen_rules = set()
        for rname, r in extra_rules:
            if r is None or rule_str(r) in seen_rules:
                continue
            seen_rules.add(rule_str(r))
            m = apply_rule(r, CS)
            graphs[(f"{rname} [{ref}]: {rule_str(r)}", None)] = components(n, CI[m], CJ[m])
        chain = collections.OrderedDict((key, cluster_stats(lab, sup)) for key, lab in graphs.items())
        M["encadenamiento"] = {f"{k[0]} @ {k[1]}": {kk_: vv for kk_, vv in v.items() if kk_ != "sizes"}
                               for k, v in chain.items()}
        tops = collections.OrderedDict((key, top_components(lab, D, rng)) for key, lab in graphs.items()
                                       if key[1] in (0.85, 0.90, None) and not key[0].startswith("single-link sin"))

    # ---------------------------------------------------------------- hoja de revisión
    with Stage("8_revision"):
        cross_v = sup[pi] != sup[pj]
        rev = []
        for lo_, hi_ in REVIEW_BANDS:
            idx = np.nonzero(cross_v & (ps >= lo_) & (ps < hi_))[0]
            sel = np.sort(rng.choice(idx, min(30, len(idx)), replace=False)) if len(idx) else []
            label = f"[{lo_:.2f}-{min(hi_, 1.0):.2f}" + ("]" if hi_ > 1 else ")")
            for t_ in sel:
                rev.append((label, int(pi[t_]), int(pj[t_])))
        RI = np.array([r[1] for r in rev], np.int64); RJ = np.array([r[2] for r in rev], np.int64)
        RS = pair_signals(D, RI, RJ, with_img=True)
        fields = ["banda_visual", "product_id_a", "product_id_b", "title_a", "title_b", "supplier_a", "supplier_b",
                  "sale_price_a", "sale_price_b", "suggested_price_a", "suggested_price_b", "image_url_a", "image_url_b",
                  "cos_visual", "cos_visual_max_imagen", "cos_titulo", "cos_texto_almacenado", "jaccard_titulo",
                  "ratio_precio", "label", "notas"]
        with open(OUT_DIR / "review_pairs.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(fields)
            for t_, (band_, i, j) in enumerate(rev):
                w.writerow([band_, int(D["pid"][i]), int(D["pid"][j]), D["title"][i], D["title"][j], int(sup[i]),
                            int(sup[j]), fmt(D["sale"][i], 0), fmt(D["sale"][j], 0), fmt(D["sugg"][i], 0),
                            fmt(D["sugg"][j], 0), quote_url(D["url"][i]), quote_url(D["url"][j]),
                            fmt(RS["vis"][t_], 4), fmt(RS["vis_img_max"][t_], 4), fmt(RS["ttl"][t_], 4),
                            fmt(RS["txt"][t_], 4), fmt(RS["jac"][t_], 3), fmt(RS["price"][t_], 3), "", ""])
        M["revision"] = dict(collections.Counter(r[0] for r in rev))

    # ---------------------------------------------------------------- gráficas
    with Stage("9_graficas"):
        plt = setup_mpl()
        figs = []
        # 01 similitud del k-ésimo vecino
        fig, axes = plt.subplots(1, 3, figsize=(11, 3.2), sharey=True)
        for ax, (name, lbl) in zip(axes, (("vis", "Visual (centroide SigLIP)"), ("txt", "Texto almacenado (título+HTML)"),
                                           ("ttl", "Solo-título (recalculado)"))):
            sp = spaces[name]
            for c, k in zip(SERIES[:3], (1, 10, 30)):
                ax.hist(sp["sim"][:, min(k, sp["sim"].shape[1]) - 1], bins=np.linspace(0.3, 1.0, 71), histtype="step",
                        color=c, lw=1.6, label=f"vecino {k}", density=True)
            ax.set_title(lbl); ax.set_xlabel("coseno")
        axes[0].set_ylabel("densidad"); axes[0].legend(loc="upper left")
        figs.append(savefig(plt, fig, "01_knn_similitud_vecinos.png"))
        # 02 grado exacto visual (CCDF)
        fig, ax = plt.subplots(figsize=(6, 3.6))
        for c, tau in zip(BLUE_RAMP, TAUS):
            ccdf(ax, np.maximum(deg[tau]["deg"], 0.8), c, f"τ = {tau:.2f}")
        ax.set_xscale("log"); ax.set_yscale("log")
        ax.set_xlabel("grado (vecinos con coseno visual ≥ τ; 0 dibujado en 0.8)")
        ax.set_ylabel("fracción de productos ≥ x")
        ax.set_title("Grado del grafo visual exacto (CCDF)"); ax.legend()
        figs.append(savefig(plt, fig, "02_grado_visual_ccdf.png"))
        # 03 calidad de vecinos texto
        mets = [("mismo_proveedor@10", "mismo proveedor@10\n(menos es mejor)"), ("acuerdo_categoria@10", "acuerdo de\ncategoría@10"),
                ("frac_visual≥0.90@10", "vecinos con\nvisual ≥ 0.90"), ("recall@10_POS_I", "recall@10\nPOS_I (imagen)"),
                ("recall@30_POS_I", "recall@30\nPOS_I (imagen)"), ("recall@10_POS_T", "recall@10\nPOS_T (título) †")]
        fig, ax = plt.subplots(figsize=(9, 3.8))
        xs = np.arange(len(mets)); wdt = 0.27
        for c, (name, lbl), off in ((SERIES[1], ("txt", "texto almacenado (título+HTML)"), -wdt),
                                    (SERIES[0], ("ttl", "solo-título (sin códigos)"), 0.0),
                                    (SERIES[2], ("ttl_raw", "solo-título (con códigos)"), wdt)):
            vals = [qual[name][m] for m, _ in mets]
            bars = ax.bar(xs + off, vals, wdt - 0.04, color=c, label=lbl)
            for b_, v_ in zip(bars, vals):
                ax.text(b_.get_x() + b_.get_width() / 2, v_ + 0.01, f"{v_:.2f}", ha="center", va="bottom", fontsize=7,
                        color=C_INK2)
        ax.set_xticks(xs, [l for _, l in mets], fontsize=8); ax.set_ylim(0, 1.1); ax.legend(loc="upper left")
        ax.set_title("Calidad de vecinos kNN (k=10/30): texto almacenado vs solo-título († circular para solo-título)")
        figs.append(savefig(plt, fig, "03_calidad_vecinos_texto.png"))
        # 04 distribuciones por señal
        show = ["vis", "vis_img_max", "txt", "ttl", "jac", "price", "f_w64", "f_min", "f_max"]
        fig, axes = plt.subplots(3, 3, figsize=(11, 8.2))
        bins = np.linspace(0, 1, 51)
        for ax, s in zip(axes.flat, show):
            for c, (lbl, m) in ((SERIES[0], ("POS_T título idéntico", mem["POS_T"])),
                                (SERIES[2], ("POS_I misma imagen", mem["POS_I"])),
                                (SERIES[1], ("NEG mismo proveedor, distinto", mem["NEG"]))):
                x = ES[s][m & bv]; x = x[np.isfinite(x)]
                if len(x):
                    ax.hist(np.clip(x, 0, 1), bins=bins, histtype="step", density=True, color=c, lw=1.6, label=lbl)
            x = ES[s][mem["VAR"] & bv]; x = x[np.isfinite(x)]
            if len(x):
                ax.hist(np.clip(x, 0, 1), bins=bins, histtype="step", density=True, color=C_MUTED, lw=1.0,
                        label="VAR variantes mismo proveedor")
            ax.set_title(f"{s}: {SIGNALS[s]}", fontsize=8.5)
        axes.flat[0].legend(loc="upper left", fontsize=7)
        figs.append(savefig(plt, fig, "04_distribuciones_por_senal.png"))
        # 05 ROC
        from sklearn.metrics import roc_curve
        fig, axes = plt.subplots(1, 2, figsize=(10, 4))
        for ax, (ename, P_, N_) in zip(axes, (("E1 empírico", E1P, E1N), ("E2 compuesto (sin circularidad)", E2P, E2N))):
            if not P_:
                continue
            for c, s in zip(SERIES, ["vis", "vis_img_max", "txt", "ttl", "jac", "f_w64", "f_min", "price"]):
                p_ = P_[s][np.isfinite(P_[s])]; q_ = N_[s][np.isfinite(N_[s])]
                if len(p_) < 5 or len(q_) < 5:
                    continue
                fpr_, tpr_, _ = roc_curve(np.r_[np.ones(len(p_)), np.zeros(len(q_))], np.r_[p_, q_])
                ax.plot(fpr_, tpr_, color=c, lw=1.6, label=f"{s} (AUC {auc_hm(p_, q_)[0]:.3f})")
            ax.plot([0, 1], [0, 1], color=C_AXIS, lw=0.8)
            ax.set_xlabel("FPR"); ax.set_ylabel("TPR"); ax.set_title(ename); ax.legend(loc="lower right", fontsize=7)
        figs.append(savefig(plt, fig, "05_roc.png"))
        # 06 P/R vs umbral
        fig, axes = plt.subplots(1, 3, figsize=(11, 3.4), sharey=True)
        P_, N_ = (E2P, E2N) if E2P else (E1P, E1N)
        for ax, s in zip(axes, ("vis", "ttl", "f_w64")):
            grid = np.round(np.arange(0.60, 1.0001, 0.005), 3)
            R = rates(P_[s], N_[s], grid)
            ax.axvspan(0.80, 0.98, color=C_GRID, alpha=0.45, lw=0)
            ax.plot(grid, R["tpr"], color=SERIES[0], label="recall (TPR)")
            ax.plot(grid, R["prec_bal"], color=SERIES[1], label="precisión (π=0.5)")
            ax.plot(grid, R["fpr"], color=SERIES[2], label="FPR")
            ax.set_title(f"{s} ({ref})"); ax.set_xlabel("umbral")
        axes[0].legend(loc="lower left")
        figs.append(savefig(plt, fig, "06_pr_vs_umbral.png"))
        # 07 zona gris visual
        fig, axes = plt.subplots(1, 2, figsize=(11, 3.8))
        ax = axes[0]
        bins = np.linspace(0.3, 1.0, 71)
        ax.hist(posT_vis, bins=bins, density=True, histtype="step", color=SERIES[0], lw=1.8, label="POS_T (título idéntico)")
        ax.hist(neg_vis, bins=bins, density=True, histtype="step", color=SERIES[1], lw=1.8,
                label="NEG (mismo proveedor, distinto)")
        if gz["solapan"]:
            ax.axvspan(*gz["banda"], color=C_MUTED, alpha=0.18, lw=0,
                       label=f"zona gris [{gz['banda'][0]:.3f}, {gz['banda'][1]:.3f})")
        ax.set_xlabel("coseno visual (centroide)"); ax.set_ylabel("densidad"); ax.legend(loc="upper left", fontsize=7)
        ax.set_title("Coseno visual: positivos vs negativos")
        ax = axes[1]
        sel = (centers >= 0.60) & (centers < 1.0)
        cb = np.floor(centers[sel] * 100 + 1e-9) / 100
        agg = collections.OrderedDict()
        for c_, v_ in zip(np.round(cb, 2), hc[sel]):
            agg[c_] = agg.get(c_, 0) + int(v_)
        xs_ = np.array(list(agg)); ys_ = np.array(list(agg.values()))
        ax.bar(xs_ + 0.005, np.maximum(ys_, 0.8), width=0.008, color=SERIES[0])
        if gz["solapan"]:
            ax.axvspan(*gz["banda"], color=C_MUTED, alpha=0.18, lw=0)
        ax.set_yscale("log"); ax.set_xlabel("coseno visual (bins de 0.01)"); ax.set_ylabel("pares entre proveedores")
        ax.set_title("Todos los pares entre proveedores (exacto)")
        figs.append(savefig(plt, fig, "07_zona_gris_visual.png"))
        # 08 heatmap F1 regla AND(vis,ttl)
        rows_ = [r for r in RULES[ref]["rows"] if r["familia"] == "AND(vis,ttl)"]
        av = sorted({r["params"]["a"] for r in rows_}); bvv = sorted({r["params"]["b"] for r in rows_})
        Hm = np.full((len(bvv), len(av)), np.nan)
        ai = {a: x for x, a in enumerate(av)}; bi = {b: x for x, b in enumerate(bvv)}
        for r in rows_:
            Hm[bi[r["params"]["b"]], ai[r["params"]["a"]]] = r["f1_bal"]
        from matplotlib.colors import LinearSegmentedColormap
        cmap = LinearSegmentedColormap.from_list("blue", ["#cde2fb", "#86b6ef", "#3987e5", "#1c5cab", "#0d366b"])
        fig, ax = plt.subplots(figsize=(7.5, 4.6))
        im = ax.imshow(Hm, origin="lower", aspect="auto", cmap=cmap,
                       extent=[av[0] - 0.005, av[-1] + 0.005, bvv[0] - 0.005, bvv[-1] + 0.005])
        best_and = RULES[ref]["por_familia"]["AND(vis,ttl)"][0]
        rp = best_and["params"]
        ax.plot(rp["a"], rp["b"], marker="o", ms=8, mfc="none", mec=C_INK, mew=1.5)
        ax.annotate(f"máx F1 = {best_and['f1_bal']:.3f}", (rp["a"], rp["b"]), xytext=(8, 8),
                    textcoords="offset points", fontsize=8)
        ax.grid(False)
        fig.colorbar(im, ax=ax, label="F1 (π=0.5)")
        ax.set_xlabel("a: umbral visual"); ax.set_ylabel("b: umbral solo-título")
        ax.set_title(f"Regla vis ≥ a Y ttl ≥ b — F1 en {ref}")
        figs.append(savefig(plt, fig, "08_regla_and_f1.png"))
        # 09 tamaños de clúster (CCDF)
        fig, axes = plt.subplots(1, 2, figsize=(11, 3.9), sharey=True)
        ax = axes[0]
        for c, tau in zip(BLUE_RAMP, TAUS):
            ccdf(ax, chain[("single-link (componentes conexas)", tau)].get("sizes", []), c, f"τ = {tau:.2f}")
        ax.set_xscale("log"); ax.set_yscale("log"); ax.set_xlabel("tamaño de clúster (listados)")
        ax.set_ylabel("fracción de clústeres ≥ x"); ax.set_title("Single-link por umbral visual"); ax.legend(fontsize=7)
        ax = axes[1]
        keys = [k_ for k_ in chain if k_[1] == 0.90 and not k_[0].startswith("single-link sin")] + \
               [k_ for k_ in chain if k_[1] is None][:3]
        for c, key in zip(SERIES, keys):
            lbl = key[0] if key[1] is None else f"{key[0]} τ=0.90"
            ccdf(ax, chain[key].get("sizes", []), c, lbl[:62])
        ax.set_xscale("log"); ax.set_yscale("log"); ax.set_xlabel("tamaño de clúster (listados)")
        ax.set_title("Métodos comparados"); ax.legend(fontsize=6.5)
        figs.append(savefig(plt, fig, "09_tamanos_cluster.png"))
        # 10 pHash vs visual
        if PP["strat"]:
            fig, axes = plt.subplots(1, 2, figsize=(10, 3.6))
            bands_ = sorted({s[0] for s in PP["strat"]})
            fr = [float(np.mean([s[2] <= PHASH_NEAR for s in PP["strat"] if s[0] == b])) for b in bands_]
            ns_ = [sum(1 for s in PP["strat"] if s[0] == b) for b in bands_]
            bars = axes[0].bar(range(len(bands_)), fr, color=SERIES[0], width=0.6)
            for b_, v_, n_ in zip(bars, fr, ns_):
                axes[0].text(b_.get_x() + b_.get_width() / 2, v_ + 0.01, f"{v_:.2f}\n(n={n_})", ha="center",
                             fontsize=7, color=C_INK2)
            axes[0].set_xticks(range(len(bands_)), bands_, fontsize=8); axes[0].set_ylim(0, 1.15)
            axes[0].set_xlabel("banda de coseno visual (pares entre proveedores)")
            axes[0].set_ylabel(f"fracción con pHash hamming ≤ {PHASH_NEAR}")
            axes[0].set_title("Imagen principal casi idéntica por banda visual")
            hs = np.array([s[2] for s in PP["strat"]]); vs = np.array([s[1] for s in PP["strat"]])
            axes[1].scatter(vs, hs, s=10, color=SERIES[0], alpha=0.5, edgecolors="none")
            axes[1].axhline(PHASH_NEAR + 0.5, color=C_MUTED, lw=0.8)
            axes[1].set_xlabel("coseno visual (centroide)"); axes[1].set_ylabel("distancia Hamming pHash (64 bits)")
            axes[1].set_title("pHash vs coseno visual")
            figs.append(savefig(plt, fig, "10_phash_vs_visual.png"))
        M["graficas"] = figs

    # ---------------------------------------------------------------- tablas.md
    with Stage("10_tablas"):
        T.append(f"# Tablas generadas por `scripts/similarity_study.py`\n\nComando: `{M['comando']}` · fecha {M['fecha']} · "
                 f"semilla {args.seed}.\n\nTodos los números de este archivo salen del script; el informe los cita.")
        T.append("## T0. Datos\n\n" + md_table(["métrica", "valor"], [[k, fmt_int(v)] for k, v in M["datos"].items()]))
        rows = []
        for name in ("vis", "txt", "ttl", "ttl_raw"):
            q = qual[name]
            rows.append([name] + [f"{q[f'sim_vecino{k}_p10']:.3f} / {q[f'sim_vecino{k}_p50']:.3f} / {q[f'sim_vecino{k}_p90']:.3f}"
                                  for k in (1, 5, 10, 30)]
                        + [f"{q[f'frac_vecino30≥{t_}']:.3f}" for t_ in (0.85, 0.90, 0.95)])
        T.append("## T1. Similitud del k-ésimo vecino (p10 / p50 / p90) y saturación del top-30\n\n"
                 "`v30≥τ` = fracción de nodos cuyo vecino nº30 ya supera τ (el top-30 trunca aristas por encima de τ).\n\n"
                 + md_table(["espacio", "vecino 1", "vecino 5", "vecino 10", "vecino 30", "v30≥0.85", "v30≥0.90", "v30≥0.95"], rows))
        rows = [[t_, fmt(v_["media"], 2), fmt(v_["p50"], 0), fmt(v_["p90"], 0), fmt(v_["p99"], 0), fmt_int(v_["max"]),
                 fmt(v_["frac_aislados"]), fmt(v_["frac_grado>30"])] for t_, v_ in M["grado_visual"].items()]
        T.append("## T2. Grado exacto del grafo visual (todos los pares; solo productos con visual)\n\n"
                 + md_table(["τ", "media", "p50", "p90", "p99", "máx", "frac. aislados", "frac. grado>30"], rows))
        mets = ["mismo_proveedor@10", "acuerdo_categoria@10", "coseno_visual_medio@10", "frac_visual≥0.90@10",
                "recall@1_POS_I", "recall@5_POS_I", "recall@10_POS_I", "recall@30_POS_I",
                "recall@1_POS_T", "recall@10_POS_T", "recall@30_POS_T"]
        rows = [[m] + [fmt(qual[s][m]) for s in ("vis", "txt", "ttl", "ttl_raw")] for m in mets]
        T.append("## T3. Calidad de vecinos: visual vs texto almacenado vs solo-título\n\n"
                 "recall@k = fracción de pares proxy en los que uno está en el top-k del otro. POS_T es circular para `ttl` "
                 "(títulos idénticos ⇒ coseno 1); POS_I es circular para `vis`.\n\n"
                 + md_table(["métrica", "vis", "txt (almacenado)", "ttl (solo-título sin códigos)",
                             "ttl_raw (solo-título con códigos)"], rows))
        rows = []
        for lbl, st in (("título idéntico", TP["stats"]), ("archivo de imagen", FP["stats"]), ("pHash", PP["stats"]),
                        ("mismo proveedor (en C)", neg_stats)):
            for k_, v_ in st.items():
                rows.append([lbl, k_, fmt_int(v_) if isinstance(v_, (int, np.integer)) else fmt(v_, 1)])
        T.append("## T4. Rendimiento de los proxies (etiquetas gratuitas)\n\n" + md_table(["proxy", "conteo", "valor"], rows))
        rows = [[name] + [fmt_int(v_[c]) for c in ("pares", "con_visual_ambos", "en_C", f"en_kNN{K}_vis", f"en_kNN{K}_txt",
                                                    f"en_kNN{K}_ttl")]
                for name, v_ in M["conteos_eval"].items()]
        T.append("## T5. Conjuntos de evaluación y recall de bloqueo\n\n"
                 f"`en C` = el par está en el conjunto candidato (todos los pares visual ≥ {VIS_PAIR_FLOOR} ∪ kNN{K} visual ∪ "
                 f"kNN{K} texto ∪ kNN{K} solo-título). Negativos ya recortados a {NEG_CAP_PER_SUPPLIER} pares por proveedor.\n\n"
                 + md_table(["conjunto", "pares", "con visual (ambos)", "en C", f"en kNN{K} vis", f"en kNN{K} txt",
                             f"en kNN{K} ttl"], rows))
        if PP["strat"]:
            rows = []
            for b in sorted({s[0] for s in PP["strat"]}):
                hs = [s[2] for s in PP["strat"] if s[0] == b]
                rows.append([b, len(hs), fmt(np.mean([h == 0 for h in hs])), fmt(np.mean([h <= PHASH_NEAR for h in hs])),
                             fmt(np.mean([h <= 10 for h in hs])), fmt(float(np.median(hs)), 0)])
            T.append("## T6. pHash de la imagen principal por banda visual (pares entre proveedores, muestra estratificada)\n\n"
                     + md_table(["banda visual", "pares", "h=0", f"h≤{PHASH_NEAR}", "h≤10", "mediana h"], rows))
        hdr = ["señal", "AUC E1 [IC95]", "AUC E2 [IC95]", "AUC E2 (POS_I sin filtrar)"] + [f"{p}↔{q}" for p, q in combos]
        T.append("## T7. AUC por señal y por proxy\n\n"
                 "E1 = POS (POS_T ∪ POS_I) vs NEG (DIFF ∪ CAT, sin variantes); solo pares con visual en ambos. "
                 f"E2 = positivos compuestos por independencia condicional (señales visuales de POS_T, textuales de POS_I* "
                 f"= POS_I con vis ≥ {POSI_MIN_VIS}, n={N_SYNTH:,}; el IC usa el n efectivo de la fuente) vs NEG_CAT "
                 "(definido por categorías Dropi, independiente de título e imagen). La columna 'POS_I sin filtrar' repite E2 "
                 "tomando las señales textuales de todo POS_I (sensibilidad al ruido del proxy). "
                 "† = celda circular (el proxy se definió con esa modalidad; las fusiones son siempre parcialmente "
                 "circulares fuera de E2). IC95 de Hanley-McNeil.\n\n" + md_table(hdr, auc_rows))
        for ename in ("E2", "E1"):
            for s in ("vis", "vis_img_max", "ttl", "ttl_raw", "txt", "jac", "price", "f_w64", "f_mean", "f_min", "f_max",
                      "f_w64_txt"):
                R = pr_tables.get((s, ename))
                if R is None:
                    continue
                rows = [[f"{t_:.2f}", fmt(tp), fmt(fp, 4), fmt(pb), fmt(pn), fmt(f1)]
                        for t_, tp, fp, pb, pn, f1 in zip(R["thr"], R["tpr"], R["fpr"], R["prec_bal"], R["prec_nat"],
                                                          R["f1_bal"])]
                T.append(f"## T8.{ename}.{s} — P/R por umbral ({SIGNALS[s]}; {ename}; n_pos={R['n_pos']:,}, "
                         f"n_neg={R['n_neg']:,})\n\n"
                         + md_table(["umbral", "recall", "FPR", "precisión π=0.5", "precisión mezcla natural", "F1 π=0.5"], rows))
        rows = []
        for s in sig_names:
            for ename in ("E1", "E2"):
                b = best[s][ename]
                if not b:
                    continue
                rows.append([f"`{s}`", ename, fmt(b["f1"]["thr"]), fmt(b["f1"]["f1_bal"]), fmt(b["f1"]["tpr"]),
                             fmt(b["f1"]["prec_bal"]), fmt(b["f1"]["fpr"], 4), fmt(b["p_at_r90"]["thr"]),
                             fmt(b["p_at_r90"]["prec_bal"]), fmt(b["p_at_r90"]["fpr"], 4)])
        T.append("## T9. Mejor umbral único por señal\n\n`p@r90` = umbral en el que el recall es 0.90 (percentil 10 de los "
                 "positivos) y la precisión (π=0.5) que se obtiene ahí.\n\n"
                 + md_table(["señal", "esq.", "umbral F1", "F1", "recall", "precisión", "FPR", "umbral p@r90",
                             "precisión p@r90", "FPR p@r90"], rows))
        T.append(f"## T9b. Precisión esperada según el prior de coincidencias entre los pares candidatos ({ref})\n\n"
                 "precisión(π) = π·recall / (π·recall + (1-π)·FPR). El prior real entre pares candidatos entre proveedores "
                 "es desconocido (se medirá con `review_pairs.csv`); con muchos más negativos que positivos la precisión cae "
                 "aunque el FPR sea de ~1 %.\n\n"
                 + md_table(["regla", "recall", "FPR", "π=0.5", "π=0.2", "π=0.1", "π=0.05", "π=0.02"], prior_rows))
        rows = []
        for ename, R in RULES.items():
            for fam, (a, b) in R["por_familia"].items():
                rows.append([ename, fam, "F1", rule_str(a), fmt(a["f1_bal"]), fmt(a["tpr"]), fmt(a["fpr"], 4),
                             fmt(a["prec_bal"]), fmt(a["prec_nat"])])
                if b:
                    rows.append([ename, fam, "P@R≥0.90", rule_str(b), fmt(b["f1_bal"]), fmt(b["tpr"]), fmt(b["fpr"], 4),
                                 fmt(b["prec_bal"]), fmt(b["prec_nat"])])
            a, b = R["multi"]
            rows.append([ename, "**mejor multi-señal**", "F1", rule_str(a), fmt(a["f1_bal"]), fmt(a["tpr"]),
                         fmt(a["fpr"], 4), fmt(a["prec_bal"]), fmt(a["prec_nat"])])
            if b:
                rows.append([ename, "**mejor multi-señal**", "P@R≥0.90", rule_str(b), fmt(b["f1_bal"]), fmt(b["tpr"]),
                             fmt(b["fpr"], 4), fmt(b["prec_bal"]), fmt(b["prec_nat"])])
        T.append("## T10. Mejores reglas por familia (búsqueda en rejilla)\n\n`UMBRAL(x)` = umbral único; `AND(vis,x)` = "
                 "vis ≥ a Y x ≥ b; `ESCALONADA` = vis ≥ h O (vis ≥ l Y ttl ≥ b). Criterios: F1 con prior π=0.5 y máxima "
                 "precisión sujeta a recall ≥ 0.90. En E2 la 'precisión natural' no es interpretable (el nº de "
                 f"positivos sintéticos, {N_SYNTH:,}, es arbitrario): usar la de π=0.5.\n\n"
                 + md_table(["esq.", "familia", "criterio", "regla", "F1 π=0.5", "recall", "FPR", "precisión π=0.5",
                             "precisión natural"], rows))

        def gzfmt(v_):
            if isinstance(v_, bool):
                return str(v_)
            if isinstance(v_, (int, np.integer)):
                return fmt_int(v_)
            if isinstance(v_, list):
                return f"[{v_[0]:.4f}, {v_[1]:.4f})"
            return fmt(v_, 4)

        T.append("## T11. Zona gris\n\nBanda gris visual = [q05 de `vis` en POS_T, q99 de `vis` en NEG). `todos_*` = "
                 "conteo exacto sobre TODOS los pares entre proveedores con visual (histograma 0.0005); `C_*` = sobre el "
                 "conjunto candidato C. Resolución por título dentro de la banda: aceptar si ttl ≥ q99(NEG_CAT), rechazar si "
                 "ttl < q05(POS_I), el resto va al árbitro.\n\n"
                 + md_table(["métrica", "valor"], [[k_, gzfmt(v_)] for k_, v_ in gz.items()]))
        T.append("## T11b. Sensibilidad de la zona gris visual a la definición de sus bordes\n\n"
                 "Borde inferior = cuantil de `vis` en POS_T; superior = cuantil de `vis` en NEG. Dentro de la banda: aceptar "
                 f"si ttl ≥ q99(NEG_CAT) = {gz['ttl_q99_NEG_CAT']:.3f}; rechazar si ttl < cuantil de POS_I; el resto → árbitro.\n\n"
                 + md_table(["definición", "banda", "pares entre prov. (todos)", "en C", "aceptados por título",
                             "rechazados por título", "→ árbitro"], gz_sens))
        rows = []
        for key, v_ in chain.items():
            if v_.get("clusters", 0) == 0:
                continue
            rows.append([key[0], "–" if key[1] is None else f"{key[1]:.2f}", fmt_int(v_["clusters"]),
                         fmt_int(v_["nodos_en_clusters"]), fmt_int(v_["max"]), fmt(v_["p99"], 1), fmt_int(v_["n>10"]),
                         fmt_int(v_["n>50"]), fmt_int(v_["n>200"]), fmt_int(v_["multi_proveedor"]),
                         fmt(v_["pureza_proveedor"]), fmt(v_["listados_por_proveedor"], 2)])
        T.append("## T12. Encadenamiento: clústeres (tamaño ≥ 2) por método\n\n`pureza` = fracción de clústeres en los que "
                 "ningún proveedor aparece dos veces; `listados/prov.` = media de (tamaño / proveedores distintos).\n\n"
                 + md_table(["método", "τ", "clústeres", "productos", "máx", "p99", ">10", ">50", ">200",
                             "multi-proveedor", "pureza", "listados/prov."], rows))
        T.append("## T14. Perfil de los pares candidatos entre proveedores por banda visual (sin etiquetas)\n\n"
                 f"`ttl≥{gz['ttl_q99_NEG_CAT']:.3f}` = título casi seguro coincidente (q99 de NEG_CAT); `cat. compartida` = "
                 "fracción (entre pares con categorías no genéricas) que comparten alguna categoría Dropi (muestra ≤ 200k).\n\n"
                 + md_table(["banda vis", "pares en C", "mediana ttl", f"ttl≥{gz['ttl_q99_NEG_CAT']:.3f}", "ttl<0.5",
                             "mediana jac", "mediana ratio precio", "cat. compartida"], band_rows))
        (OUT_DIR / "tablas.md").write_text("\n\n".join(T) + "\n", encoding="utf-8")
        # casos límite de los proxies (para auditar el ruido de etiquetas)
        def pair_line(k_):
            i, j = int(EI[k_]), int(EJ[k_])
            return [int(D["pid"][i]), int(D["pid"][j]), int(sup[i]), int(sup[j]), D["title"][i][:60].replace("|", "/"),
                    D["title"][j][:60].replace("|", "/"), fmt(ES["vis"][k_]), fmt(ES["ttl"][k_]), fmt(ES["price"][k_])]

        hdr_c = ["pid a", "pid b", "prov a", "prov b", "título a", "título b", "vis", "ttl", "precio"]
        CL = ["# Casos límite de los proxies\n\nGenerado por `scripts/similarity_study.py`. Sirve para auditar el ruido de "
              "las etiquetas gratuitas: positivos con la señal *no* definitoria baja y negativos con la señal alta."]
        for title_, mask_, key_, asc in (("POS_T (título idéntico) con menor coseno visual", mem["POS_T"] & bv, "vis", True),
                                         ("POS_I (misma imagen, sin filtrar) con menor coseno solo-título", mem["POS_I"], "ttl", True),
                                         ("POS_I* (misma imagen y vis ≥ 0.75) con menor coseno solo-título", mem["POS_I*"], "ttl", True),
                                         ("NEG (mismo proveedor, distinto) con mayor coseno visual", mem["NEG"] & bv, "vis", False),
                                         ("NEG_CAT (categorías disjuntas) con mayor coseno solo-título", mem["NEG_CAT"], "ttl", False)):
            idx_ = np.nonzero(mask_)[0]
            vals = ES[key_][idx_]
            order_ = np.argsort(vals if asc else -vals, kind="stable")[:15]
            CL.append(f"## {title_}\n\n" + md_table(hdr_c, [pair_line(k_) for k_ in idx_[order_]]))
        (OUT_DIR / "proxies_casos_limite.md").write_text("\n\n".join(CL) + "\n", encoding="utf-8")
        TT = ["# Top-10 componentes más grandes por método\n\nGenerado por `scripts/similarity_study.py`. Títulos: muestra "
              "aleatoria de 8 miembros (55 caracteres). Proveedores: los 4 con más listados (`id:n`)."]
        for key, comps in tops.items():
            TT.append(f"## {key[0]}" + ("" if key[1] is None else f" @ τ={key[1]:.2f}"))
            rows = [[x + 1, c["size"], c["n_sup"], ", ".join(f"{s}:{k_}" for s, k_ in c["top_sup"]), " · ".join(c["titles"])]
                    for x, c in enumerate(comps)]
            TT.append(md_table(["#", "tamaño", "prov.", "proveedores principales", "títulos (muestra)"], rows))
        (OUT_DIR / "componentes_top10.md").write_text("\n\n".join(TT) + "\n", encoding="utf-8")

    M["tiempos_s"] = STAGES
    M["duracion_total_s"] = round(time.time() - T0, 1)
    with open(OUT_DIR / "metrics.json", "w", encoding="utf-8") as f:
        json.dump(M, f, ensure_ascii=False, indent=1,
                  default=lambda o: o.tolist() if hasattr(o, "tolist") else (sorted(o) if isinstance(o, set) else str(o)))
    with open(OUT_DIR / "tablas.md", "a", encoding="utf-8") as f:
        f.write("\n## T13. Tiempos por etapa (s)\n\n" + md_table(["etapa", "s"], [[k_, v_] for k_, v_ in STAGES.items()])
                + f"\n\nDuración total: **{M['duracion_total_s']} s**.\n")
    log(f"FIN en {M['duracion_total_s']} s")


if __name__ == "__main__":
    main()
