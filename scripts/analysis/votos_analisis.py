"""Análisis de los votos del «Tinder de productos» (agente-muestra-votos, 2026-09-30).

Entrada (``--votos``, uno o varios archivos o carpetas; se pueden mezclar): los votos de la página «¿Lo venderías?»
sobre la muestra ``docs/evidencia/muestra-votos/muestra-200.json``. La página numera los productos ``v001…v200``;
``pagina-ids.json`` (copia sin editar del mapa de la página) traduce cada id a ``product_id`` (``f`` =
``fotos/<product_id>.jpg``). Formatos:

- (a) CSV individual: ``producto_id,producto,categoria,costo_cop,voto,ya_lo_vio_anunciado,votante,rol,experiencia``;
- (b) CSV consolidado del dueño: ``votante,rol,experiencia,producto_id,producto,categoria,costo_cop,voto,
  ya_lo_vio_anunciado``;
- (c) texto con códigos ``LV1|alias|rol|exp|v001S,v002N*,…`` (S/N/D = sí/no/dudo, ``*`` = ya lo vio anunciado), uno
  por votante, aunque vengan dentro de un mensaje de WhatsApp;
- (d) JSON de la colección ``votos`` de la página: documentos ``{alias, rol, exp, votos: {v001: "S"}, visto: {v001:
  true}, total, actualizado, v: 1}``, sueltos, en lista o envueltos (``documents``, ``docs``… con ``data``);
- y una lista JSON de votos sueltos ``{rater, product_id, vote, ts, reason}``.

``voto`` ∈ si/no/duda (o S/N/D), ``ya_lo_vio_anunciado`` si/no, ``experiencia`` 0–3. Un votante es su alias (sin
distinguir mayúsculas, espacios, comas ni «|», que el código cambia por espacios). Si un votante vota dos veces el
mismo producto cuenta el último voto (por ``ts`` o ``actualizado``; sin hora, el último leído).

Qué calcula (todo en ``--out-dir``: ``informe.md``, ``metricas.json``, ``consenso.csv``, ``votantes.csv``,
``modelo-oof.csv``):

1. **Acuerdo entre votantes:** κ de Fleiss (versión con número de votos variable por producto) con intervalo por
   bootstrap de productos, α de Krippendorff nominal (admite huecos), y κ de Cohen y acuerdo simple por pares. Con
   las tres respuestas y con sí/no (la duda como hueco).
2. **Consenso por producto:** todos sí, todos no, mayoría sí/no (≥ 2/3) o dividido; puntaje (sí − no)/n.
3. **Perfil de cada votante frente al consenso:** tasas de sí/no/duda, acuerdo y κ con la mayoría de los **demás**
   (dejando fuera su propio voto), sesgo (su tasa de sí menos la de los demás en los mismos productos), tiempo
   mediano entre votos y tasa de sí por grupo de la muestra (buenos del dueño, variedades, estratificado); rol,
   experiencia y fracción de «ya lo vio anunciado». **Por rol:** κ dentro de cada rol y acuerdo entre la mayoría de
   un rol y la de otro (p. ej. dueño frente a dropshippers). **«Ya lo vio anunciado»:** tasa de sí según lo haya visto
   o no, y la fracción que lo vio por nivel de saturación del build.
4. **Qué rasgos separan el sí del no:** por categoría, banda de costo, tipo, saturación, demanda y grupo; tasa de sí
   con intervalo de Wilson y χ² con V de Cramér **a nivel de producto** (los votos de un mismo producto no son
   independientes); costo de los productos «sí» frente a los «no» (Mann-Whitney).
5. **Primer modelo:** regresión logística L2 (C elegido por validación interna) sobre los estratos, el centroide
   SigLIP de las imágenes del producto (``image_embeddings``), el embedding bge-m3 del título
   (``product_title_embeddings``; MiniLM si falta) y sus combinaciones. Validación cruzada estratificada repetida
   (5 × R) con AUC, exactitud balanceada y Brier, frente a la clase mayoritaria, y una prueba de permutación de
   etiquetas para el mejor conjunto (con la AUC máxima de todos los conjuntos en cada barajado, para no premiar la
   elección). Los p de los rasgos van también ajustados por Holm. Con ≈ 200 ejemplos el error de la AUC ronda ± 0.04–0.05: el informe da la
   dispersión entre repeticiones, no solo la media.

Uso:

    OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 py scripts/analysis/votos_analisis.py \
        --votos votos-todos.csv codigos.txt individuales/ --out-dir docs/evidencia/muestra-votos/analisis-<fecha>
    ... --simular <carpeta> [--votantes 6 --senal 1 --semilla 7]   # votos simulados en los 4 formatos y termina
    ... --roles dueno,dropshipper   # solo esos roles
    ... --sin-modelo            # solo acuerdo, consenso, roles y rasgos (sin BD)
    ... --emb-cache emb.npz     # guarda / reutiliza los embeddings (para correr sin BD después)

La BD (``mse_dev``, sesión de solo lectura) solo se usa para los embeddings del modelo y la señal de imagen de la
simulación.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import math
import random
import re
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from itertools import combinations
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from saturation_engine.console import utf8_stdio  # noqa: E402

MUESTRA = ROOT / "docs" / "evidencia" / "muestra-votos" / "muestra-200.json"
PAGINA_IDS = ROOT / "docs" / "evidencia" / "muestra-votos" / "pagina-ids.json"
CATS = ("si", "no", "duda")
BIN = ("si", "no")
FEATURE_DIMS = ("grupo", "categoria", "banda_costo", "tipo", "saturacion", "demanda")

_VOTE_MAP = {
    "si": "si", "sí": "si", "s": "si", "yes": "si", "y": "si", "1": "si", "true": "si", "like": "si", "me gusta": "si",
    "interesante": "si", "+": "si",
    "no": "no", "n": "no", "0": "no", "false": "no", "nope": "no", "dislike": "no", "-": "no",
    "duda": "duda", "d": "duda", "dudo": "duda", "dudoso": "duda", "dudosa": "duda", "maybe": "duda", "?": "duda",
    "quizas": "duda", "quizás": "duda", "tal vez": "duda", "skip": "duda", "no se": "duda", "no sé": "duda",
}
_TRUE = {"si", "sí", "s", "yes", "y", "1", "true", "*", "x"}
_FALSE = {"no", "n", "0", "false", ""}
_RATER_KEYS = ("rater", "votante", "alias", "user", "usuario", "viewer", "author", "autor", "email", "nombre", "name")
# Ojo: en los CSV de la página «producto» es el título y «producto_id» el id de la página (v001…).
_PRODUCT_KEYS = ("producto_id", "product_id", "product id", "productId", "pid")
_SAMPLE_KEYS = ("id_muestra", "item", "item_id", "sample_id", "id")
_VOTE_KEYS = ("vote", "voto", "value", "valor", "answer", "respuesta")
_TS_KEYS = ("ts", "timestamp", "time", "fecha", "created_at", "createdAt", "updated_at", "actualizado")
_REASON_KEYS = ("reason", "razon", "razón", "motivo", "comment", "comentario", "nota")
_SEEN_KEYS = ("ya_lo_vio_anunciado", "visto", "seen", "anunciado")
_ROLE_KEYS = ("rol", "role")
_EXP_KEYS = ("experiencia", "exp")
#: Código de texto de la página: ``LV1|alias|rol|exp|v001S,v002N*,…`` (S/N/D = sí/no/dudo; * = ya lo vio anunciado).
CODE_RE = re.compile(r"LV1\|([^|\n]*)\|([^|\n]*)\|([^|\n]*)\|([A-Za-z0-9*,]*)")
_CODE_TOKEN_RE = re.compile(r"^(v\d{3})([SND])(\*?)$")


# ═══════════════════════════════════════════════════════════════════════════════════════════════════════════════
# Lectura de votos
# ═══════════════════════════════════════════════════════════════════════════════════════════════════════════════
def normalize_vote(v) -> str | None:
    if v is None:
        return None
    if isinstance(v, bool):
        return "si" if v else "no"
    return _VOTE_MAP.get(str(v).strip().lower())


def parse_seen(v) -> bool | None:
    """«Ya lo vio anunciado»: True / False / None (sin dato)."""
    if v is None:
        return None
    if isinstance(v, bool):
        return v
    s = str(v).strip().lower()
    return True if s in _TRUE else False if s in _FALSE else None


def parse_exp(v) -> int | None:
    try:
        return int(str(v).strip())
    except (TypeError, ValueError):
        return None


def _first(d: dict, keys):
    for k in keys:
        if k in d and d[k] not in (None, ""):
            return d[k]
    return None


def _rater_name(v) -> str | None:
    if isinstance(v, dict):
        v = _first(v, ("name", "nombre", "alias", "email", "id", "user_id"))
    return None if v is None else " ".join(str(v).split()) or None


def parse_ts(v) -> float | None:
    """Segundos epoch de un ISO 8601 o de un número (s o ms)."""
    if v is None or v == "":
        return None
    if isinstance(v, (int, float)):
        x = float(v)
        return x / 1000.0 if x > 1e11 else x
    s = str(v).strip()
    try:
        return parse_ts(float(s))
    except ValueError:
        pass
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.timestamp()


def _expand(rec: dict) -> list[dict]:
    """Un documento de la colección ``votos`` de la página (``{alias, rol, exp, votos: {v001: "S"}, visto: {v001:
    true}, total, actualizado, v}``) → un registro por voto; cualquier otro registro queda igual."""
    votos = rec.get("votos")
    if not isinstance(votos, dict):
        return [rec]
    visto = rec.get("visto") if isinstance(rec.get("visto"), dict) else {}
    base = {k: v for k, v in rec.items() if k not in ("votos", "visto", "total", "v")}
    return [{**base, "producto_id": pid, "voto": vote, "visto": bool(visto.get(pid))} for pid, vote in votos.items()]


def _records(raw) -> list[dict]:
    """Registros planos de un JSON: lista, lista envuelta (``votos``, ``rows``, ``docs``, ``documents``…),
    documentos con los campos dentro de ``data``/``doc``/``fields`` y documentos de la colección de la página."""
    if isinstance(raw, dict):
        for k in ("votos", "votes", "rows", "docs", "documents", "items", "data", "results"):
            if isinstance(raw.get(k), list):
                return _records(raw[k])
        raw = [raw]
    out = []
    for r in raw or []:
        if not isinstance(r, dict):
            continue
        rec = dict(r)
        for inner in ("data", "doc", "fields", "value"):
            if isinstance(rec.get(inner), dict):
                rec = {**{k: v for k, v in rec.items() if k != inner}, **rec[inner]}
        out.extend(_expand(rec))
    return out


def parse_codes(text: str) -> list[dict]:
    """Registros de los códigos ``LV1|alias|rol|exp|v001S,v002N*,…`` que haya en el texto (uno por votante; sirven
    los mensajes de WhatsApp tal cual)."""
    out = []
    for m in CODE_RE.finditer(text or ""):
        alias, rol, exp, body = m.group(1), m.group(2), m.group(3), m.group(4)
        for tok in body.split(","):
            t = _CODE_TOKEN_RE.match(tok.strip())
            if t:
                out.append({"alias": alias, "rol": rol, "exp": exp, "producto_id": t.group(1), "voto": t.group(2),
                            "visto": bool(t.group(3))})
    return out


def read_input(path: Path) -> list[dict]:
    """Registros de un archivo de votos: CSV (individual o consolidado de la página), JSON (lista de votos o
    exportación de la colección ``votos``) o texto con códigos ``LV1|…``."""
    path = Path(path)
    if path.is_dir():
        out = []
        for p in sorted(path.rglob("*")):
            if p.suffix.lower() in (".csv", ".json", ".txt") and p.is_file():
                out.extend(read_input(p))
        return out
    text = path.read_text(encoding="utf-8-sig")
    if path.suffix.lower() == ".csv":
        rows = csv.DictReader(io.StringIO(text))
        recs = [{(k or "").strip().lower(): (v.strip() if isinstance(v, str) else v) for k, v in r.items()}
                for r in rows]
    elif text.lstrip()[:1] in ("[", "{"):
        recs = _records(json.loads(text))
    else:
        recs = parse_codes(text)
    for r in recs:
        r["_fuente"] = path.name
    return recs


def load_id_map(path: Path | None) -> dict[str, int]:
    """``{"v001": product_id}`` del mapa de la página (``pagina-ids.json``: ``[{id, t, c, k, f: "fotos/<pid>.jpg"}]``)."""
    if not path or not Path(path).exists():
        return {}
    out = {}
    for r in json.loads(Path(path).read_text(encoding="utf-8")):
        m = re.search(r"(\d+)\.jpg$", str(r.get("f", "")))
        if m and r.get("id"):
            out[str(r["id"])] = int(m.group(1))
    return out


def load_votes(raw, sample_ids: dict[str, int], product_ids: set[int]) -> tuple[list[dict], dict]:
    """Votos limpios ``[{rater, product_id, vote, ts, reason, visto, rol, exp, fuente}]`` y un resumen de lo
    descartado. ``raw``: registros ya leídos (``read_input``) o un JSON (lista o envuelto). Un votante es su alias
    (espacios normalizados, sin distinguir mayúsculas). Si vota dos veces el mismo producto cuenta el último voto
    por ``ts`` y, sin ``ts``, el último leído."""
    stats = Counter()
    latest: dict[tuple[str, int], dict] = {}
    display: dict[str, str] = {}
    for i, r in enumerate(_records(raw)):
        stats["filas"] += 1
        rater = _rater_name(_first(r, _RATER_KEYS))
        vote = normalize_vote(_first(r, _VOTE_KEYS))
        pid = None
        p = _first(r, _PRODUCT_KEYS)
        if p is not None:
            s = str(p).strip()
            pid = sample_ids.get(s)
            if pid is None and s.isdigit():
                pid = int(s)
        if pid is None:
            s = _first(r, _SAMPLE_KEYS)
            if s is not None:
                s = str(s).strip()
                pid = sample_ids.get(s)
                if pid is None and s.isdigit() and int(s) in product_ids:
                    pid = int(s)
        if rater is None:
            stats["sin_votante"] += 1
            continue
        if vote is None:
            stats["voto_invalido"] += 1
            continue
        if pid is None or pid not in product_ids:
            stats["producto_fuera_de_muestra"] += 1
            continue
        key_r = re.sub(r"[|,\s]+", " ", rater).strip().casefold()   # el código cambia «,» y «|» por espacio
        rater = display.setdefault(key_r, rater)
        ts = parse_ts(_first(r, _TS_KEYS))
        reason = _first(r, _REASON_KEYS)
        rec = {"rater": rater, "product_id": pid, "vote": vote, "ts": ts,
               "reason": (str(reason).strip() or None) if reason else None,
               "visto": parse_seen(_first(r, _SEEN_KEYS)), "rol": _first(r, _ROLE_KEYS),
               "exp": parse_exp(_first(r, _EXP_KEYS)), "fuente": r.get("_fuente"), "_order": i}
        key = (key_r, pid)
        old = latest.get(key)
        if old is not None:
            stats["sobrescritos"] += 1
            if (ts or 0, i) < (old["ts"] or 0, old["_order"]):
                continue
        latest[key] = rec
    votes = sorted(latest.values(), key=lambda v: (v["rater"], v["ts"] or 0, v["_order"]))
    for v in votes:
        v.pop("_order", None)
    stats["votos_validos"] = len(votes)
    return votes, dict(stats)


def rater_meta(votes: list[dict]) -> dict[str, dict]:
    """Rol y experiencia de cada votante (el valor más frecuente entre sus votos)."""
    out = {}
    for r in sorted({v["rater"] for v in votes}):
        mine = [v for v in votes if v["rater"] == r]
        rol = Counter(str(v["rol"]) for v in mine if v.get("rol")).most_common(1)
        exp = Counter(v["exp"] for v in mine if v.get("exp") is not None).most_common(1)
        out[r] = {"rol": rol[0][0] if rol else None, "exp": exp[0][0] if exp else None}
    return out


# ═══════════════════════════════════════════════════════════════════════════════════════════════════════════════
# Acuerdo
# ═══════════════════════════════════════════════════════════════════════════════════════════════════════════════
def count_matrix(votes_by_item: dict[int, dict[str, str]], cats=CATS, min_raters: int = 2) -> np.ndarray:
    """Filas = productos con ≥ ``min_raters`` votos en ``cats``; columnas = cuántos votaron cada categoría."""
    rows = []
    for _, by_rater in sorted(votes_by_item.items()):
        c = Counter(v for v in by_rater.values() if v in cats)
        if sum(c.values()) >= min_raters:
            rows.append([c[k] for k in cats])
    return np.asarray(rows, dtype=float).reshape(-1, len(cats))


def fleiss_kappa(counts: np.ndarray) -> float:
    """κ de Fleiss sobre una matriz productos × categorías. Admite un número de votos distinto por producto (cada
    producto aporta su acuerdo observado n_ij(n_ij − 1)/(n_i(n_i − 1)); p_j = proporción global): con n constante es
    exactamente la fórmula de Fleiss (1971)."""
    counts = np.asarray(counts, dtype=float)
    if counts.ndim != 2 or len(counts) == 0:
        return float("nan")
    n_i = counts.sum(1)
    keep = n_i >= 2
    counts, n_i = counts[keep], n_i[keep]
    if len(counts) == 0:
        return float("nan")
    p_i = (counts * (counts - 1)).sum(1) / (n_i * (n_i - 1))
    p_bar = p_i.mean()
    p_j = counts.sum(0) / counts.sum()
    p_e = float((p_j ** 2).sum())
    if p_e >= 1.0:
        return float("nan")
    return float((p_bar - p_e) / (1 - p_e))


def krippendorff_alpha_nominal(counts: np.ndarray) -> float:
    """α de Krippendorff nominal desde la matriz productos × categorías (productos con ≥ 2 valores)."""
    counts = np.asarray(counts, dtype=float)
    if counts.ndim != 2 or len(counts) == 0:
        return float("nan")
    m_u = counts.sum(1)
    counts, m_u = counts[m_u >= 2], m_u[m_u >= 2]
    if len(counts) == 0:
        return float("nan")
    n = m_u.sum()
    # Matriz de coincidencias o_ck = Σ_u n_uc (n_uk − [c = k]) / (m_u − 1)
    k = counts.shape[1]
    o = np.zeros((k, k))
    for row, m in zip(counts, m_u):
        o += (np.outer(row, row) - np.diag(row)) / (m - 1)
    n_c = o.sum(1)
    d_o = (o.sum() - np.trace(o)) / n
    d_e = (n * n - (n_c ** 2).sum()) / (n * (n - 1))
    if d_e == 0:
        return float("nan")
    return float(1 - d_o / d_e)


def cohen_kappa(a: list[str], b: list[str], cats=CATS) -> float:
    if not a:
        return float("nan")
    idx = {c: i for i, c in enumerate(cats)}
    m = np.zeros((len(cats), len(cats)))
    for x, y in zip(a, b):
        m[idx[x], idx[y]] += 1
    n = m.sum()
    po = np.trace(m) / n
    pe = float((m.sum(1) / n) @ (m.sum(0) / n))
    if pe >= 1.0:
        return float("nan") if po < 1 else 1.0
    return float((po - pe) / (1 - pe))


def bootstrap_ci(counts: np.ndarray, fn, n_boot: int = 1000, seed: int = 0) -> tuple[float, float]:
    counts = np.asarray(counts)
    if len(counts) < 3:
        return float("nan"), float("nan")
    rng = np.random.default_rng(seed)
    vals = []
    for _ in range(n_boot):
        v = fn(counts[rng.integers(0, len(counts), len(counts))])
        if not math.isnan(v):
            vals.append(v)
    if not vals:
        return float("nan"), float("nan")
    return float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))


def pairwise(votes_by_item: dict[int, dict[str, str]], raters: list[str], cats) -> list[dict]:
    out = []
    for r1, r2 in combinations(raters, 2):
        a, b = [], []
        for by in votes_by_item.values():
            if r1 in by and r2 in by and by[r1] in cats and by[r2] in cats:
                a.append(by[r1])
                b.append(by[r2])
        out.append({"a": r1, "b": r2, "n": len(a), "acuerdo": (sum(x == y for x, y in zip(a, b)) / len(a))
                    if a else float("nan"), "kappa": cohen_kappa(a, b, cats)})
    return out


# ═══════════════════════════════════════════════════════════════════════════════════════════════════════════════
# Consenso y perfiles
# ═══════════════════════════════════════════════════════════════════════════════════════════════════════════════
def consensus_class(si: int, no: int, duda: int) -> str:
    n = si + no + duda
    if n < 2:
        return "pocos_votos"
    if si == n:
        return "todos_si"
    if no == n:
        return "todos_no"
    if si / n >= 2 / 3:
        return "mayoria_si"
    if no / n >= 2 / 3:
        return "mayoria_no"
    return "dividido"


def majority(votes: list[str]) -> str | None:
    """Mayoría simple entre sí y no (la duda no vota); None si empatan o no hay."""
    c = Counter(v for v in votes if v in BIN)
    if c["si"] == c["no"]:
        return None
    return "si" if c["si"] > c["no"] else "no"


def holm(pvals: dict) -> dict:
    """p ajustados por Holm-Bonferroni (los NaN quedan fuera)."""
    ordered = sorted(((k, p) for k, p in pvals.items() if not math.isnan(p)), key=lambda kv: kv[1])
    m = len(ordered)
    out, running = {}, 0.0
    for i, (k, p) in enumerate(ordered):
        running = max(running, min(1.0, (m - i) * p))
        out[k] = running
    return out


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return float("nan"), float("nan")
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return c - h, c + h


def rater_profiles(votes: list[dict], votes_by_item: dict[int, dict[str, str]], raters: list[str],
                   items: dict[int, dict]) -> list[dict]:
    out = []
    for r in raters:
        mine = [v for v in votes if v["rater"] == r]
        c = Counter(v["vote"] for v in mine)
        n = len(mine)
        agree = total = 0
        a_bin, b_bin = [], []
        si_self = si_others = n_bias = 0
        for pid, by in votes_by_item.items():
            if r not in by:
                continue
            others = [v for rr, v in by.items() if rr != r]
            if not others:
                continue
            maj = majority(others)
            if maj is not None and by[r] in BIN:
                total += 1
                agree += by[r] == maj
                a_bin.append(by[r])
                b_bin.append(maj)
            ob = [v for v in others if v in BIN]
            if by[r] in BIN and ob:
                n_bias += 1
                si_self += by[r] == "si"
                si_others += sum(v == "si" for v in ob) / len(ob)
        ts = sorted(v["ts"] for v in mine if v["ts"] is not None)
        # La hora del documento (``actualizado``) es la misma para todos sus votos: sin horas por voto no hay ritmo.
        gaps = [b - a for a, b in zip(ts, ts[1:]) if 0 <= b - a < 1800] if len(set(ts)) > len(ts) // 2 else []
        por_grupo = {}
        for g in ("dueno_bueno", "variedades", "estratificado"):
            vs = [v["vote"] for v in mine if items[v["product_id"]]["estrato"]["grupo"] == g and v["vote"] in BIN]
            por_grupo[g] = (sum(x == "si" for x in vs) / len(vs)) if vs else float("nan")
        out.append({
            "votante": r, "votos": n, "cobertura": n / len(items),
            "si": c["si"] / n if n else float("nan"), "no": c["no"] / n if n else float("nan"),
            "duda": c["duda"] / n if n else float("nan"),
            "acuerdo_mayoria_demas": agree / total if total else float("nan"), "n_acuerdo": total,
            "kappa_mayoria_demas": cohen_kappa(a_bin, b_bin, BIN) if a_bin else float("nan"),
            "sesgo_si": (si_self - si_others) / n_bias if n_bias else float("nan"),
            "seg_mediana_entre_votos": float(np.median(gaps)) if gaps else float("nan"),
            "con_razon": sum(1 for v in mine if v.get("reason")),
            **{f"si_{g}": x for g, x in por_grupo.items()},
        })
    return out


def feature_table(items: dict[int, dict], cons: dict[int, dict], dim: str) -> tuple[list[dict], dict]:
    """Tasa de sí por valor del rasgo (votos) y prueba a nivel de producto (sí-dominante frente a no-dominante)."""
    from scipy.stats import chi2_contingency

    by_val = defaultdict(lambda: {"productos": 0, "si": 0, "no": 0, "duda": 0, "p_si": 0, "p_no": 0})
    for pid, it in items.items():
        c = cons.get(pid)
        if not c or c["n"] == 0:
            continue
        val = it["estrato"].get(dim)
        b = by_val[val]
        b["productos"] += 1
        for k in CATS:
            b[k] += c[k]
        if c["score"] > 0:
            b["p_si"] += 1
        elif c["score"] < 0:
            b["p_no"] += 1
    rows = []
    for val, b in sorted(by_val.items(), key=lambda kv: -kv[1]["productos"]):
        nb = b["si"] + b["no"]
        lo, hi = wilson(b["si"], nb)
        rows.append({"valor": val, **b, "tasa_si": b["si"] / nb if nb else float("nan"), "ic_lo": lo, "ic_hi": hi})
    table = np.array([[r["p_si"], r["p_no"]] for r in rows if r["p_si"] + r["p_no"] > 0])
    test = {"chi2": float("nan"), "p": float("nan"), "cramer_v": float("nan"), "n_productos": int(table.sum())
            if table.size else 0}
    if table.shape[0] >= 2 and (table.sum(0) > 0).all():
        chi2, p, _, _ = chi2_contingency(table)
        n = table.sum()
        test.update(chi2=float(chi2), p=float(p), cramer_v=float(math.sqrt(chi2 / (n * (min(table.shape) - 1)))))
    return rows, test


# ═══════════════════════════════════════════════════════════════════════════════════════════════════════════════
# Embeddings y modelo
# ═══════════════════════════════════════════════════════════════════════════════════════════════════════════════
def _connect():
    import psycopg

    env = {}
    for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            env[k.strip()] = v.strip().strip('"').strip("'")
    return psycopg.connect(host=env.get("POSTGRES_HOST", "localhost"), port=env.get("POSTGRES_PORT", "5434"),
                           dbname=env.get("POSTGRES_DB", "mse_dev"), user=env.get("POSTGRES_USER"),
                           password=env.get("POSTGRES_PASSWORD"),
                           options="-c default_transaction_read_only=on -c statement_timeout=600000")


def _l2(m: np.ndarray) -> np.ndarray:
    n = np.linalg.norm(m, axis=1, keepdims=True)
    n[n == 0] = 1
    return m / n


def load_embeddings(pids: list[int], cache: Path | None = None) -> dict[str, dict[int, np.ndarray]]:
    """``{"imagen": {pid: centroide SigLIP}, "titulo": {pid: bge-m3 o MiniLM}}`` (L2-normalizados)."""
    if cache and cache.exists():
        z = np.load(cache)
        out = {"imagen": {}, "titulo": {}}
        for key in out:
            ids, mat = z[f"{key}_ids"], z[f"{key}_mat"]
            out[key] = {int(i): mat[j] for j, i in enumerate(ids)}
        out["_titulo_modelo"] = str(z["titulo_modelo"]) if "titulo_modelo" in z else None
        if set(pids) <= set(out["imagen"]) | set(out["titulo"]):
            return out
    conn = _connect()
    img: dict[int, list] = defaultdict(list)
    with conn.cursor() as cur:
        cur.execute("SELECT product_id, embedding_visual::text FROM image_embeddings "
                    "WHERE product_id = ANY(%s) AND embedding_visual IS NOT NULL", (pids,))
        for pid, txt in cur.fetchall():
            img[int(pid)].append(np.asarray(json.loads(txt), dtype=np.float32))
        cur.execute("SELECT product_id, emb_bge::text, emb_minilm::text FROM product_title_embeddings "
                    "WHERE product_id = ANY(%s)", (pids,))
        tit_rows = cur.fetchall()
    conn.close()
    out = {"imagen": {}, "titulo": {}}
    for pid, vs in img.items():
        m = _l2(np.stack(vs)).mean(0)
        out["imagen"][pid] = m / (np.linalg.norm(m) or 1)
    bge = {int(p): b for p, b, _ in tit_rows if b}
    use_bge = len(bge) >= 0.9 * len(tit_rows) if tit_rows else False
    for pid, b, mini in tit_rows:
        txt = b if use_bge else mini
        if txt:
            v = np.asarray(json.loads(txt), dtype=np.float32)
            out["titulo"][int(pid)] = v / (np.linalg.norm(v) or 1)
    out["_titulo_modelo"] = "bge-m3" if use_bge else "minilm"
    if cache:
        cache.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(cache, titulo_modelo=np.array(out["_titulo_modelo"]),
                            **{f"{k}_ids": np.array(list(out[k])) for k in ("imagen", "titulo")},
                            **{f"{k}_mat": np.stack(list(out[k].values())) if out[k] else np.zeros((0, 1))
                               for k in ("imagen", "titulo")})
    return out


def strata_matrix(items: dict[int, dict], pids: list[int]) -> tuple[np.ndarray, list[str]]:
    dims = ("categoria", "banda_costo", "tipo", "saturacion", "demanda")
    vals = {d: sorted({str(items[p]["estrato"][d]) for p in pids}) for d in dims}
    names = [f"{d}={v}" for d in dims for v in vals[d]] + ["log_costo"]
    rows = []
    for p in pids:
        e = items[p]["estrato"]
        rows.append([1.0 if str(e[d]) == v else 0.0 for d in dims for v in vals[d]]
                    + [math.log(max(1, items[p]["costo_cop"]))])
    return np.asarray(rows, dtype=float), names


def _scale_columns(X, w):
    return X * w


def evaluate(X: np.ndarray, y: np.ndarray, repeats: int, seed: int, cs=None, blocks=None) -> dict:
    """AUC, exactitud balanceada y Brier fuera de muestra con 5 × ``repeats`` pliegues estratificados; C de la
    regresión logística L2 elegido dentro de cada pliegue de entrenamiento (validación interna de 4 pliegues).

    ``blocks``: tamaños de los bloques de columnas (estratos, imagen, título) cuando se combinan. Tras estandarizar,
    cada bloque se multiplica por 1/√dim para que los 1,152 ejes de la imagen no ahoguen a los 28 de los estratos con
    una sola C. La exactitud balanceada usa como umbral la tasa de positivos del entrenamiento."""
    from sklearn.linear_model import LogisticRegressionCV
    from sklearn.metrics import balanced_accuracy_score, brier_score_loss, roc_auc_score
    from sklearn.model_selection import RepeatedStratifiedKFold
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import FunctionTransformer, StandardScaler

    cs = cs if cs is not None else np.logspace(-4, 1, 8)
    blocks = blocks or [X.shape[1]]
    weights = np.concatenate([np.full(d, 1 / math.sqrt(d)) for d in blocks])
    n_splits = max(2, min(5, int(np.bincount(y).min())))
    rskf = RepeatedStratifiedKFold(n_splits=n_splits, n_repeats=repeats, random_state=seed)
    per_rep = defaultdict(lambda: {"auc": [], "bacc": [], "brier": []})
    oof_sum = np.zeros(len(y))
    oof_n = np.zeros(len(y))
    for k, (tr, te) in enumerate(rskf.split(X, y)):
        rep = k // n_splits
        inner = max(2, min(4, int(np.bincount(y[tr]).min())))
        clf = make_pipeline(StandardScaler(), FunctionTransformer(_scale_columns, kw_args={"w": weights}),
                            LogisticRegressionCV(Cs=cs, cv=inner, scoring="roc_auc", max_iter=2000))
        clf.fit(X[tr], y[tr])
        p = clf.predict_proba(X[te])[:, 1]
        oof_sum[te] += p
        oof_n[te] += 1
        if len(set(y[te])) == 2:
            per_rep[rep]["auc"].append(roc_auc_score(y[te], p))
        per_rep[rep]["bacc"].append(balanced_accuracy_score(y[te], (p >= y[tr].mean()).astype(int)))
        per_rep[rep]["brier"].append(brier_score_loss(y[te], p))
    rep_auc = [float(np.mean(v["auc"])) for v in per_rep.values() if v["auc"]]
    rep_bacc = [float(np.mean(v["bacc"])) for v in per_rep.values()]
    rep_brier = [float(np.mean(v["brier"])) for v in per_rep.values()]
    base = float(np.mean(y))
    return {
        "auc": float(np.mean(rep_auc)), "auc_sd_repeticiones": float(np.std(rep_auc)),
        "auc_p05": float(np.percentile(rep_auc, 5)), "auc_p95": float(np.percentile(rep_auc, 95)),
        "auc_sd_pliegues": float(np.std([a for v in per_rep.values() for a in v["auc"]])),
        "bacc": float(np.mean(rep_bacc)), "brier": float(np.mean(rep_brier)),
        "brier_base": float(base * (1 - base)), "n": int(len(y)), "positivos": int(y.sum()),
        "pliegues": n_splits, "repeticiones": repeats, "oof": (oof_sum / np.maximum(oof_n, 1)).tolist(),
    }


def permutation_test(sets: dict, blocks: dict, y: np.ndarray, observed: float, n_perm: int, seed: int) -> dict:
    """Prueba de permutación del **mejor** conjunto de rasgos: en cada barajado de etiquetas se evalúan todos los
    conjuntos (5 pliegues × 1) y se guarda la AUC máxima, así la elección del mejor entre cinco no infla el
    resultado. p = (1 + nulas ≥ observada)/(1 + permutaciones)."""
    rng = np.random.default_rng(seed)
    vals = []
    for i in range(n_perm):
        yp = rng.permutation(y)
        vals.append(max(evaluate(X, yp, repeats=1, seed=seed + i + 1, blocks=blocks[k])["auc"]
                        for k, X in sets.items()))
    ge = sum(v >= observed for v in vals)
    return {"permutaciones": n_perm, "auc_nula_media": float(np.mean(vals)),
            "auc_nula_p95": float(np.percentile(vals, 95)), "p_valor": (1 + ge) / (1 + n_perm)}


# ═══════════════════════════════════════════════════════════════════════════════════════════════════════════════
# Simulación
# ═══════════════════════════════════════════════════════════════════════════════════════════════════════════════
#: Votantes simulados: (alias, rol, experiencia). El último vota al azar (su perfil lo tiene que delatar).
SIM_RATERS = [("Sebas", "dueno", "3"), ("Caro, dropshipper de Cali", "dropshipper", "2"), ("Andrés", "dropshipper", "3"),
              ("Lu Medellín", "dropshipper", "1"), ("Compradora", "comprador", "0"), ("Pipe", "proveedor", "2"),
              ("Mafe", "dropshipper", "1")]


def simulate(items: dict[int, dict], page_ids: dict[int, str], n_raters: int, signal: float, seed: int,
             emb=None) -> list[dict]:
    """Documentos de la colección ``votos`` de la página, simulados.

    Atractivo latente del producto × ``signal``: sube con los buenos del dueño, la saturación baja, la demanda y (si
    hay embeddings) una dirección aleatoria del espacio SigLIP; baja con variedades, costo alto, insumo y catálogo.
    Cada votante suma su sesgo y su ruido; el último vota al azar. Umbrales ±0.6 → S / D / N; cobertura 85–100 %.
    «Ya lo vio anunciado» es más probable con saturación alta o descartable, con demanda y con experiencia."""
    rng = np.random.default_rng(seed)
    pids = sorted(items)
    direction = None
    if emb is not None and emb.get("imagen"):
        dim = len(next(iter(emb["imagen"].values())))
        direction = rng.normal(size=dim)
        direction /= np.linalg.norm(direction)
        proj = {p: float(emb["imagen"][p] @ direction) for p in pids if p in emb["imagen"]}
        mu, sd = np.mean(list(proj.values())), np.std(list(proj.values())) or 1.0
        proj = {p: (v - mu) / sd for p, v in proj.items()}
    appeal = {}
    for p in pids:
        e = items[p]["estrato"]
        a = 0.0
        a += {"dueno_bueno": 1.0, "variedades": -1.0}.get(e["grupo"], 0.0)
        a += {"muy_baja": 0.5, "baja": 0.3, "descartable": -0.5}.get(e["saturacion"], 0.0)
        a += 0.4 if e["demanda"] == "con_demanda" else 0.0
        a += -0.4 if e["banda_costo"] == "alta" else 0.0
        a += {"insumo": -0.6, "catalog": -0.2}.get(e["tipo"], 0.0)
        if direction is not None:
            a += 0.8 * proj.get(p, 0.0)
        appeal[p] = signal * a + rng.normal(0, 0.5)
    roster = SIM_RATERS[: max(1, n_raters - 1)] + [("Azar", "dropshipper", "0")]
    t0 = datetime(2026, 10, 1, 9, 0, tzinfo=timezone.utc).timestamp()
    docs = []
    for r, (alias, rol, exp) in enumerate(roster):
        rnd = alias == "Azar"
        bias, noise, coverage = rng.normal(0, 0.4), rng.uniform(0.4, 1.0), rng.uniform(0.85, 1.0)
        votos, visto = {}, {}
        for p in rng.permutation(pids):
            p = int(p)
            if rng.random() > coverage:
                continue
            u = rng.normal(0, 1.5) if rnd else appeal[p] + bias + rng.normal(0, noise)
            vid = page_ids[p]
            votos[vid] = "S" if u > 0.6 else "N" if u < -0.6 else "D"
            e = items[p]["estrato"]
            z = -1.5 + 1.5 * (e["saturacion"] in ("alta", "descartable")) + 0.8 * (e["demanda"] == "con_demanda") \
                + 0.3 * int(exp)
            if rng.random() < 1 / (1 + math.exp(-z)):
                visto[vid] = True
        docs.append({"alias": alias, "rol": rol, "exp": exp, "votos": votos, "visto": visto, "total": len(votos),
                     "actualizado": datetime.fromtimestamp(t0 + 3600 * r, timezone.utc).isoformat(), "v": 1})
    return docs


def _csv_text(rows: list[list]) -> str:
    """Como la página: todos los campos entre comillas, comillas dobladas, líneas con ``\\n``."""
    return "\n".join(",".join('"' + str(x).replace('"', '""') + '"' for x in r) for r in rows)


def write_sim_formats(docs: list[dict], page: list[dict], out_dir: Path) -> dict[str, Path]:
    """Los cuatro formatos de entrada que produce la página, con los mismos votos:
    (a) CSV individual por votante, (b) CSV consolidado del dueño, (c) códigos ``LV1|…`` y (d) JSON de la colección."""
    out_dir.mkdir(parents=True, exist_ok=True)
    by_id = {p["id"]: p for p in page}
    word = {"S": "si", "N": "no", "D": "duda"}
    paths = {}
    # (d) exportación de la colección (documentos con id y data, como la lista de ArtifactData).
    coll = {"documents": [{"id": f"uid-{i + 1:02d}", "data": d} for i, d in enumerate(docs)]}
    paths["d"] = out_dir / "votos-coleccion.json"
    paths["d"].write_text(json.dumps(coll, ensure_ascii=False, indent=1), encoding="utf-8")
    # (b) consolidado del dueño.
    rows = [["votante", "rol", "experiencia", "producto_id", "producto", "categoria", "costo_cop", "voto",
             "ya_lo_vio_anunciado"]]
    for d in docs:
        for vid, x in d["votos"].items():
            p = by_id[vid]
            rows.append([d["alias"], d["rol"], d["exp"], vid, p["t"], p["c"], "" if p["k"] is None else p["k"],
                         word[x], "si" if d["visto"].get(vid) else "no"])
    paths["b"] = out_dir / "votos-todos.csv"
    paths["b"].write_text(_csv_text(rows), encoding="utf-8")
    # (a) un CSV por votante, en el orden de la página.
    ind = out_dir / "individuales"
    ind.mkdir(exist_ok=True)
    for d in docs:
        rows = [["producto_id", "producto", "categoria", "costo_cop", "voto", "ya_lo_vio_anunciado", "votante", "rol",
                 "experiencia"]]
        for p in page:
            if p["id"] in d["votos"]:
                rows.append([p["id"], p["t"], p["c"], "" if p["k"] is None else p["k"], word[d["votos"][p["id"]]],
                             "si" if d["visto"].get(p["id"]) else "no", d["alias"], d["rol"], d["exp"]])
        (ind / ("votos-" + re.sub(r"[^\w-]+", "_", d["alias"]) + ".csv")).write_text(_csv_text(rows),
                                                                                      encoding="utf-8")
    paths["a"] = ind
    # (c) códigos, uno por votante; el primero como llega por WhatsApp.
    lines = []
    for i, d in enumerate(docs):
        clean = re.sub(r"[|,\n\r]", " ", d["alias"]).strip()
        parts = [p["id"] + d["votos"][p["id"]] + ("*" if d["visto"].get(p["id"]) else "") for p in page
                 if p["id"] in d["votos"]]
        code = f"LV1|{clean}|{d['rol']}|{d['exp']}|" + ",".join(parts)
        lines.append(("Mis votos de «¿Lo venderías?»:\n" if i == 0 else "") + code)
    paths["c"] = out_dir / "codigos.txt"
    paths["c"].write_text("\n".join(lines) + "\n", encoding="utf-8")
    return paths


# ═══════════════════════════════════════════════════════════════════════════════════════════════════════════════
# Informe
# ═══════════════════════════════════════════════════════════════════════════════════════════════════════════════
def _rel(path) -> str:
    """Ruta relativa al repositorio cuando se puede (el informe no debe llevar la ruta de un worktree)."""
    try:
        return Path(path).resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return str(path)


def fmt(x, d=3):
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "—"
    if isinstance(x, float):
        return f"{x:.{d}f}"
    return str(x)


def md_table(head: list[str], rows: list[list]) -> str:
    out = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    out += ["| " + " | ".join(fmt(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def main(argv=None) -> int:
    utf8_stdio()
    ap = argparse.ArgumentParser(description="Acuerdo, consenso, rasgos y primer modelo de los votos")
    ap.add_argument("--votos", nargs="+", help="archivos o carpetas de votos: CSV individuales o consolidado, "
                    "códigos LV1 (.txt) o JSON de la colección; se pueden mezclar")
    ap.add_argument("--muestra", default=str(MUESTRA))
    ap.add_argument("--ids", default=str(PAGINA_IDS), help="mapa v### → producto de la página (pagina-ids.json)")
    ap.add_argument("--roles", help="solo estos roles, separados por coma (p. ej. dueno,dropshipper)")
    ap.add_argument("--out-dir", help="carpeta de salida (por defecto, «analisis» junto a la primera entrada)")
    ap.add_argument("--sin-modelo", action="store_true", help="sin embeddings ni regresión (no usa la BD)")
    ap.add_argument("--repeticiones", type=int, default=10, help="repeticiones de la validación cruzada 5×R")
    ap.add_argument("--permutaciones", type=int, default=100, help="permutaciones de etiquetas (mejor conjunto)")
    ap.add_argument("--bootstrap", type=int, default=1000)
    ap.add_argument("--emb-cache", help="archivo .npz para guardar / reutilizar los embeddings")
    ap.add_argument("--semilla", type=int, default=20260930)
    ap.add_argument("--simular", help="escribe votos simulados en esta carpeta, en los cuatro formatos, y termina")
    ap.add_argument("--votantes", type=int, default=6)
    ap.add_argument("--senal", type=float, default=1.0, help="fuerza de la señal simulada (0 = votos sin señal)")
    args = ap.parse_args(argv)
    t0 = time.time()

    muestra = json.loads(Path(args.muestra).read_text(encoding="utf-8"))
    prods = muestra["productos"] if isinstance(muestra, dict) else muestra
    items = {int(it["product_id"]): it for it in prods}
    sample_ids = {it["id"]: int(it["product_id"]) for it in prods}
    page_map = load_id_map(Path(args.ids))
    conflicts = sum(1 for k, v in page_map.items() if k in sample_ids and sample_ids[k] != v)
    if conflicts:
        print(f"AVISO: {conflicts} ids de la página apuntan a otro producto que en la muestra; manda la página")
    sample_ids.update(page_map)

    if args.simular:
        emb = None if args.sin_modelo else load_embeddings(sorted(items), Path(args.emb_cache) if args.emb_cache
                                                           else None)
        inv = {pid: vid for vid, pid in sample_ids.items() if pid in items}
        page = json.loads(Path(args.ids).read_text(encoding="utf-8")) if Path(args.ids).exists() else [
            {"id": it["id"], "t": it["titulo"], "c": it["categoria_dropi"], "k": it["costo_cop"], "f": it["foto"]}
            for it in prods]
        docs = simulate(items, inv, args.votantes, args.senal, args.semilla, emb)
        paths = write_sim_formats(docs, page, Path(args.simular))
        print(f"{sum(d['total'] for d in docs)} votos simulados de {len(docs)} votantes → "
              + ", ".join(f"({k}) {_rel(v)}" for k, v in sorted(paths.items())))
        return 0
    if not args.votos:
        ap.error("falta --votos (o --simular)")

    records = [r for path in args.votos for r in read_input(Path(path))]
    votes, stats = load_votes(records, sample_ids, set(items))
    meta = rater_meta(votes)
    if args.roles:
        keep = {x.strip() for x in args.roles.split(",") if x.strip()}
        votes = [v for v in votes if meta[v["rater"]]["rol"] in keep]
        stats["votos_tras_filtro_de_roles"] = len(votes)
    first = Path(args.votos[0])
    out_dir = Path(args.out_dir) if args.out_dir else (first if first.is_dir() else first.parent) / "analisis"
    out_dir.mkdir(parents=True, exist_ok=True)
    raters = sorted({v["rater"] for v in votes})
    by_item: dict[int, dict[str, str]] = defaultdict(dict)
    for v in votes:
        by_item[v["product_id"]][v["rater"]] = v["vote"]
    metrics: dict = {"lectura": stats, "votantes": raters, "productos_con_voto": len(by_item),
                     "muestra": len(items), "generado": datetime.now().strftime("%Y-%m-%d %H:%M")}
    md = [f"# Análisis de votos del «Tinder de productos»", "",
          f"- Generado por `scripts/analysis/votos_analisis.py` el {metrics['generado']} (hora local).",
          f"- Entradas: {', '.join('`' + _rel(v) + '`' for v in args.votos)}; muestra: `{_rel(args.muestra)}` "
          f"({len(items)} productos); ids de la página: `{_rel(args.ids)}` ({len(page_map)})"
          + (f"; solo roles {args.roles}" if args.roles else "") + ".",
          f"- Lectura: {stats}. Votantes: {len(raters)}; productos con al menos un voto: {len(by_item)}.", ""]

    # 1. Acuerdo
    md += ["## 1. Acuerdo entre votantes", ""]
    agree_rows = []
    for label, cats in (("sí / no / duda", CATS), ("sí / no (duda = hueco)", BIN)):
        cm = count_matrix(by_item, cats)
        complete = count_matrix({p: by for p, by in by_item.items() if len(by) == len(raters)}, cats,
                                min_raters=len(raters)) if len(raters) >= 2 else np.zeros((0, len(cats)))
        fk = fleiss_kappa(cm)
        lo, hi = bootstrap_ci(cm, fleiss_kappa, args.bootstrap, args.semilla)
        ka = krippendorff_alpha_nominal(cm)
        fk_c = fleiss_kappa(complete) if len(complete) else float("nan")
        agree_rows.append([label, len(cm), fk, f"[{fmt(lo)}, {fmt(hi)}]", ka, len(complete), fk_c])
        metrics[f"acuerdo_{'3' if cats == CATS else '2'}"] = {
            "productos": len(cm), "fleiss_kappa": fk, "fleiss_ic95": [lo, hi], "krippendorff_alpha": ka,
            "productos_completos": len(complete), "fleiss_kappa_completos": fk_c}
    md += [md_table(["respuestas", "productos (≥ 2 votos)", "κ Fleiss", "IC 95 % (bootstrap)", "α Krippendorff",
                     "productos con todos los votantes", "κ Fleiss (completos)"], agree_rows), "",
           "Lectura habitual de κ (Landis y Koch): < 0.20 leve, 0.21–0.40 regular, 0.41–0.60 moderado, "
           "0.61–0.80 sustancial, > 0.80 casi perfecto.", ""]
    pw3 = pairwise(by_item, raters, CATS)
    pw2 = pairwise(by_item, raters, BIN)
    metrics["pares"] = [{**a, "kappa_bin": b["kappa"], "n_bin": b["n"], "acuerdo_bin": b["acuerdo"]}
                        for a, b in zip(pw3, pw2)]
    md += ["### Por pares", "", md_table(["votante A", "votante B", "n", "acuerdo", "κ Cohen", "n sí/no",
                                          "acuerdo sí/no", "κ sí/no"],
                                         [[a["a"], a["b"], a["n"], a["acuerdo"], a["kappa"], b["n"], b["acuerdo"],
                                           b["kappa"]] for a, b in zip(pw3, pw2)]), ""]

    # 2. Consenso
    cons = {}
    for pid, by in by_item.items():
        c = Counter(by.values())
        n = sum(c.values())
        cons[pid] = {"si": c["si"], "no": c["no"], "duda": c["duda"], "n": n,
                     "score": (c["si"] - c["no"]) / n if n else 0.0, "clase": consensus_class(c["si"], c["no"],
                                                                                               c["duda"])}
    cc = Counter(c["clase"] for c in cons.values())
    metrics["consenso"] = dict(cc)
    md += ["## 2. Consenso por producto", "",
           md_table(["clase", "productos"], [[k, cc.get(k, 0)] for k in
                                             ("todos_si", "mayoria_si", "dividido", "mayoria_no", "todos_no",
                                              "pocos_votos")]), ""]
    with open(out_dir / "consenso.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "product_id", "titulo", "grupo", "categoria", "costo_cop", "tipo", "saturacion", "demanda",
                    "si", "no", "duda", "n", "score", "clase"])
        for pid, it in sorted(items.items(), key=lambda kv: kv[1]["id"]):
            c = cons.get(pid, {"si": 0, "no": 0, "duda": 0, "n": 0, "score": 0.0, "clase": "sin_votos"})
            e = it["estrato"]
            w.writerow([it["id"], pid, it["titulo"], e["grupo"], e["categoria"], it["costo_cop"], e["tipo"],
                        e["saturacion"], e["demanda"], c["si"], c["no"], c["duda"], c["n"], f"{c['score']:.3f}",
                        c["clase"]])

    def top(clase, k=15):
        rows = [(pid, c) for pid, c in cons.items() if c["clase"] == clase]
        rows.sort(key=lambda t: (-t[1]["n"], items[t[0]]["id"]))
        return [[items[p]["id"], items[p]["titulo"], items[p]["estrato"]["grupo"], items[p]["costo_cop"],
                 f"{c['si']}/{c['no']}/{c['duda']}"] for p, c in rows[:k]]

    for clase, title in (("todos_si", "Todos dicen sí"), ("todos_no", "Todos dicen no")):
        rows = top(clase)
        if rows:
            md += [f"### {title} (hasta 15)", "", md_table(["id", "título", "grupo", "costo", "sí/no/duda"], rows),
                   ""]
    div = sorted(((p, c) for p, c in cons.items() if c["n"] >= 3), key=lambda t: (abs(t[1]["score"]), -t[1]["n"]))
    if div:
        md += ["### Los más divididos (hasta 15)", "",
               md_table(["id", "título", "grupo", "costo", "sí/no/duda"],
                        [[items[p]["id"], items[p]["titulo"], items[p]["estrato"]["grupo"], items[p]["costo_cop"],
                          f"{c['si']}/{c['no']}/{c['duda']}"] for p, c in div[:15]]), ""]

    # 3. Perfiles
    prof = rater_profiles(votes, by_item, raters, items)
    for p in prof:
        mine = [v for v in votes if v["rater"] == p["votante"]]
        seen = [v["visto"] for v in mine if v.get("visto") is not None]
        p["rol"] = meta.get(p["votante"], {}).get("rol")
        p["experiencia"] = meta.get(p["votante"], {}).get("exp")
        p["visto_anunciado"] = sum(seen) / len(seen) if seen else float("nan")
        p["fuentes"] = ",".join(sorted({str(v.get("fuente")) for v in mine if v.get("fuente")}))
    metrics["votantes_perfil"] = prof
    md += ["## 3. Perfil de cada votante frente al consenso de los demás", "",
           md_table(["votante", "rol", "exp.", "votos", "cobertura", "% sí", "% no", "% duda", "% ya lo vio anunciado",
                     "acuerdo con la mayoría de los demás", "κ", "sesgo de sí", "s entre votos",
                     "sí en buenos del dueño", "sí en variedades", "sí en estratificado", "con razón"],
                    [[p["votante"], p["rol"], p["experiencia"], p["votos"], p["cobertura"], p["si"], p["no"],
                      p["duda"], p["visto_anunciado"], p["acuerdo_mayoria_demas"], p["kappa_mayoria_demas"],
                      p["sesgo_si"], p["seg_mediana_entre_votos"], p["si_dueno_bueno"], p["si_variedades"],
                      p["si_estratificado"], p["con_razon"]] for p in prof]), "",
           "«Sesgo de sí» = su tasa de sí menos la de los demás en los mismos productos (positivo = más permisivo). "
           "Un κ cercano a 0 con la mayoría de los demás indica un criterio propio o votos al azar. «s entre votos» "
           "solo existe si la entrada trae la hora de cada voto (la página no la exporta).", ""]
    with open(out_dir / "votantes.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(prof[0]) if prof else ["votante"])
        w.writeheader()
        for p in prof:
            w.writerow(p)

    # 3b. Por rol
    roles = defaultdict(list)
    for r in raters:
        roles[meta.get(r, {}).get("rol") or "sin_rol"].append(r)
    role_rows, role_major = [], {}
    for rol, rs in sorted(roles.items(), key=lambda kv: -len(kv[1])):
        sub = {p: {r: x for r, x in by.items() if r in rs} for p, by in by_item.items()}
        sub = {p: by for p, by in sub.items() if by}
        vs = [x for by in sub.values() for x in by.values()]
        nb = sum(x in BIN for x in vs)
        fk = fleiss_kappa(count_matrix(sub, BIN)) if len(rs) >= 2 else float("nan")
        role_major[rol] = {p: majority(list(by.values())) for p, by in sub.items()}
        role_rows.append([rol, len(rs), len(vs), (sum(x == "si" for x in vs) / nb) if nb else float("nan"), fk])
    pair_rows = []
    for a, b in combinations(sorted(role_major), 2):
        common = [p for p in role_major[a] if p in role_major[b] and role_major[a][p] and role_major[b][p]]
        xa, xb = [role_major[a][p] for p in common], [role_major[b][p] for p in common]
        pair_rows.append([a, b, len(common), (sum(x == y for x, y in zip(xa, xb)) / len(common)) if common
                          else float("nan"), cohen_kappa(xa, xb, BIN) if common else float("nan")])
    metrics["roles"] = {"por_rol": role_rows, "entre_roles": pair_rows}
    md += ["### 3b. Por rol", "",
           md_table(["rol", "votantes", "votos", "tasa de sí", "κ Fleiss sí/no dentro del rol"], role_rows), ""]
    if pair_rows:
        md += ["Mayoría de un rol frente a la de otro (productos donde las dos mayorías existen, sin empate):", "",
               md_table(["rol A", "rol B", "productos", "acuerdo", "κ sí/no"], pair_rows), ""]

    # 3c. Ya lo vio anunciado
    seen_votes = [v for v in votes if v.get("visto") is not None]
    if seen_votes:
        from scipy.stats import spearmanr as _spearman

        rows = []
        for flag, label in ((True, "ya lo vio anunciado"), (False, "no lo ha visto")):
            vs = [v["vote"] for v in seen_votes if v["visto"] is flag]
            nb = sum(x in BIN for x in vs)
            k = sum(x == "si" for x in vs)
            lo, hi = wilson(k, nb)
            rows.append([label, len(vs), k, nb - k, sum(x == "duda" for x in vs), (k / nb) if nb else float("nan"),
                         f"[{fmt(lo, 2)}, {fmt(hi, 2)}]"])
        share = {}
        for v in seen_votes:
            share.setdefault(v["product_id"], []).append(1.0 if v["visto"] else 0.0)
        share = {p: float(np.mean(x)) for p, x in share.items()}
        by_level = defaultdict(list)
        for p, x in share.items():
            by_level[items[p]["estrato"]["saturacion"]].append(x)
        lvl_rows = [[lv, len(by_level[lv]), float(np.mean(by_level[lv]))] for lv in
                    ("muy_baja", "baja", "media", "alta", "descartable") if by_level.get(lv)]
        ps = sorted(share)
        nsup = [items[p].get("senales", {}).get("n_proveedores") or 0 for p in ps]
        rho = _spearman([share[p] for p in ps], nsup) if len(ps) > 3 else None
        rho_score = _spearman([share[p] for p in ps if p in cons], [cons[p]["score"] for p in ps if p in cons]) \
            if len(ps) > 3 else None
        metrics["visto_anunciado"] = {
            "votos_con_dato": len(seen_votes), "tasa_visto": sum(v["visto"] for v in seen_votes) / len(seen_votes),
            "voto_por_visto": rows, "por_saturacion": lvl_rows,
            "spearman_visto_nproveedores": None if rho is None else [float(rho.statistic), float(rho.pvalue)],
            "spearman_visto_puntaje": None if rho_score is None else [float(rho_score.statistic),
                                                                       float(rho_score.pvalue)]}
        md += ["### 3c. «Ya lo vio anunciado»", "",
               f"{len(seen_votes)} votos traen el dato; {fmt(metrics['visto_anunciado']['tasa_visto'])} dicen que ya "
               "lo vieron anunciado. Es lo que declara el votante, no una medición.", "",
               md_table(["", "votos", "sí", "no", "duda", "tasa de sí", "IC 95 %"], rows), "",
               md_table(["saturación (build)", "productos", "fracción media de votantes que lo vieron"], lvl_rows),
               ""]
        if rho is not None:
            md += [f"ρ de Spearman entre la fracción que lo vio anunciado y `n_proveedores` del build: "
                   f"{fmt(float(rho.statistic), 2)} (p = {fmt(float(rho.pvalue), 4)}); con el puntaje de consenso: "
                   f"{fmt(float(rho_score.statistic), 2)} (p = {fmt(float(rho_score.pvalue), 4)}).", ""]

    # 4. Rasgos
    md += ["## 4. Qué rasgos separan el sí del no", "",
           "Tasa de sí = sí / (sí + no) de los votos, con IC de Wilson al 95 %. La prueba χ² es a nivel de producto "
           "(productos con más sí que no frente a más no que sí), porque los votos de un mismo producto no son "
           "independientes. Con ≈ 200 productos, un valor con menos de 15 productos casi no informa.", ""]
    metrics["rasgos"] = {}
    tables = {dim: feature_table(items, cons, dim) for dim in FEATURE_DIMS}
    adj = holm({d: t[1]["p"] for d, t in tables.items()})
    for dim, (rows, test) in tables.items():
        test["p_holm"] = adj.get(dim, float("nan"))
        metrics["rasgos"][dim] = {"tabla": rows, "prueba": test}
        md += [f"### {dim}", "",
               md_table(["valor", "productos", "votos sí", "votos no", "votos duda", "tasa de sí", "IC 95 %",
                         "productos sí > no", "productos no > sí"],
                        [[r["valor"], r["productos"], r["si"], r["no"], r["duda"], r["tasa_si"],
                          f"[{fmt(r['ic_lo'], 2)}, {fmt(r['ic_hi'], 2)}]", r["p_si"], r["p_no"]] for r in rows]), "",
               f"χ² = {fmt(test['chi2'], 2)}, p = {fmt(test['p'], 4)} (Holm sobre los {len(tables)} rasgos: "
               f"{fmt(test['p_holm'], 4)}), V de Cramér = {fmt(test['cramer_v'], 2)} "
               f"(n = {test['n_productos']} productos).", ""]
    from scipy.stats import mannwhitneyu, spearmanr

    c_si = [items[p]["costo_cop"] for p, c in cons.items() if c["score"] > 0]
    c_no = [items[p]["costo_cop"] for p, c in cons.items() if c["score"] < 0]
    cost_test = {}
    if len(c_si) >= 3 and len(c_no) >= 3:
        u = mannwhitneyu(c_si, c_no)
        rho = spearmanr([items[p]["costo_cop"] for p in cons], [c["score"] for c in cons.values()])
        cost_test = {"mediana_si": float(np.median(c_si)), "mediana_no": float(np.median(c_no)),
                     "mann_whitney_p": float(u.pvalue), "spearman_rho": float(rho.statistic),
                     "spearman_p": float(rho.pvalue)}
        md += [f"Costo: mediana {cost_test['mediana_si']:,.0f} COP en los productos «sí» frente a "
               f"{cost_test['mediana_no']:,.0f} en los «no» (Mann-Whitney p = {fmt(cost_test['mann_whitney_p'], 4)}); "
               f"ρ de Spearman costo–puntaje = {fmt(cost_test['spearman_rho'], 2)} "
               f"(p = {fmt(cost_test['spearman_p'], 4)}).".replace(",", "."), ""]
    metrics["costo"] = cost_test

    # 5. Modelo
    if not args.sin_modelo:
        pids = [p for p in sorted(cons) if cons[p]["score"] != 0]
        y = np.array([1 if cons[p]["score"] > 0 else 0 for p in pids])
        md += ["## 5. Primer modelo (regresión logística, validación cruzada)", ""]
        if len(pids) < 20 or min(np.bincount(y, minlength=2)) < 5:
            md += [f"No hay suficientes productos con consenso para entrenar ({len(pids)}; "
                   f"sí {int(y.sum())}, no {int(len(y) - y.sum())}).", ""]
        else:
            emb = load_embeddings(sorted(items), Path(args.emb_cache) if args.emb_cache else None)
            S, _ = strata_matrix(items, pids)
            dims_img = len(next(iter(emb["imagen"].values())))
            dims_tit = len(next(iter(emb["titulo"].values())))
            I = np.stack([emb["imagen"].get(p, np.zeros(dims_img)) for p in pids])
            T = np.stack([emb["titulo"].get(p, np.zeros(dims_tit)) for p in pids])
            sets = {"estratos": S, "imagen": I, "titulo": T, "imagen+titulo": np.hstack([I, T]),
                    "todo": np.hstack([S, I, T])}
            blocks = {"estratos": None, "imagen": None, "titulo": None,
                      "imagen+titulo": [I.shape[1], T.shape[1]], "todo": [S.shape[1], I.shape[1], T.shape[1]]}
            falta = {"imagen": sum(p not in emb["imagen"] for p in pids),
                     "titulo": sum(p not in emb["titulo"] for p in pids)}
            res = {}
            for name, X in sets.items():
                t = time.time()
                res[name] = evaluate(X, y, args.repeticiones, args.semilla, blocks=blocks[name])
                print(f"modelo {name}: AUC {res[name]['auc']:.3f} ± {res[name]['auc_sd_repeticiones']:.3f} "
                      f"({time.time() - t:.0f} s)")
            best = max(res, key=lambda k: res[k]["auc"])
            perm = permutation_test(sets, blocks, y, res[best]["auc"], args.permutaciones, args.semilla) \
                if args.permutaciones > 0 else {}
            metrics["modelo"] = {"etiqueta": "producto con más sí que no (1) frente a más no que sí (0); empates fuera",
                                 "n": len(pids), "positivos": int(y.sum()), "titulo_modelo": emb.get("_titulo_modelo"),
                                 "sin_embedding": falta,
                                 "resultados": {k: {kk: vv for kk, vv in v.items() if kk != "oof"}
                                                for k, v in res.items()},
                                 "mejor": best, "permutacion": perm}
            md += [f"Etiqueta: 1 si el producto tiene más sí que no, 0 si tiene más no que sí (empates fuera): "
                   f"{len(pids)} productos, {int(y.sum())} positivos. Embedding de título: "
                   f"{emb.get('_titulo_modelo')}. Sin embedding: {falta}.", "",
                   md_table(["rasgos", "dim.", "AUC media", "± sd (repeticiones)", "AUC p5–p95", "sd entre pliegues",
                             "exactitud balanceada", "Brier", "Brier base"],
                            [[k, sets[k].shape[1], v["auc"], v["auc_sd_repeticiones"],
                              f"{fmt(v['auc_p05'])}–{fmt(v['auc_p95'])}", v["auc_sd_pliegues"], v["bacc"],
                              v["brier"], v["brier_base"]] for k, v in res.items()]), "",
                   f"Validación: {res[best]['pliegues']} pliegues estratificados × {args.repeticiones} repeticiones; "
                   f"C de la regresión L2 elegido por validación interna (AUC) dentro de cada pliegue; en las "
                   f"combinaciones cada bloque pesa 1/√dim. La clase mayoritaria da AUC 0.5 y el «Brier base». "
                   f"«sd entre pliegues» es la incertidumbre de una sola partición (≈ 36 productos por pliegue).", ""]
            if perm:
                md += [f"Prueba de permutación del mejor conjunto («{best}», AUC {fmt(res[best]['auc'])}): "
                       f"{perm['permutaciones']} barajados de etiquetas, en cada uno la AUC máxima de los "
                       f"{len(sets)} conjuntos; AUC nula media {fmt(perm['auc_nula_media'])}, "
                       f"p95 {fmt(perm['auc_nula_p95'])}; "
                       f"p = {fmt(perm['p_valor'], 4)}.", ""]
            with open(out_dir / "modelo-oof.csv", "w", encoding="utf-8", newline="") as f:
                w = csv.writer(f)
                w.writerow(["id", "product_id", "titulo", "y", *[f"p_{k}" for k in res]])
                for i, p in enumerate(pids):
                    w.writerow([items[p]["id"], p, items[p]["titulo"], int(y[i]),
                                *[f"{res[k]['oof'][i]:.3f}" for k in res]])

    (out_dir / "metricas.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=1, default=float),
                                           encoding="utf-8")
    (out_dir / "informe.md").write_text("\n".join(md), encoding="utf-8")
    print("\n".join(md[:12]))
    print(f"→ {out_dir} ({time.time() - t0:.0f} s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
