"""Lotes de pares para el anotador Claude, carga de sus etiquetas y aritmética del acuerdo.

Protocolo completo: ``docs/etiquetas-claude.md`` (D-190…D-194). Tres scripts lo usan:

* ``scripts/export_review_pairs.py`` — toma pares de las colas de revisión (``views/v2/review.queue_pairs``
  + ``enrich_pairs``: el mismo SQL que la UI), descarga y reduce las fotos a ``raw_data/label_cache/`` y
  escribe ``<lote>/pairs.json`` + ``manifest.md``. Funciones de aquí: :func:`short_description`,
  :func:`load_product_extras`, :func:`image_jobs`, :func:`download_images`, :func:`pair_record`,
  :func:`exported_pair_keys`, :func:`manifest_markdown`.
* ``scripts/import_claude_labels.py`` — CSV ``pair_id,pid_a,pid_b,label,confidence,reason[,origin]`` →
  ``pair_labels`` con ``source='CLAUDE'`` (:func:`parse_labels_csv`, :func:`batch_origins`,
  :func:`import_labels`). Idempotente.
* ``scripts/label_agreement_report.py`` — acuerdo con juez, scorer, decisiones del build y humanos
  (:func:`binary_of`, :func:`cohen_kappa`, :func:`confidence_of`).

Nada de aquí escribe en ``docs/`` imágenes: las fotos van a ``raw_data/`` (``.gitignore``).
"""

from __future__ import annotations

import csv
import html
import io
import json
import logging
import re
import threading
import time
from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

from django.db import connection, transaction

from saturation_engine.services import labels_common as lc

log = logging.getLogger(__name__)

DESCRIPTION_MAX = 400
IMAGE_MAX_SIDE = 512
JPEG_QUALITY = 80
#: Fotos de galería por producto además de la principal (``g1.jpg``, ``g2.jpg``).
GALLERY_IMAGES = 2
MAX_THREADS = 4
RETRIES = 3
TIMEOUT_S = 20
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/128.0.0.0 Safari/537.36"
)
#: Estados HTTP que no se reintentan (el archivo no existe o no es accesible).
NO_RETRY_STATUS = (400, 401, 403, 404, 410)

LABELS = ("SAME", "VARIANT", "DIFFERENT", "UNSURE")
CONFIDENCES = ("alta", "media", "baja")
#: Mismo patrón que ``PairLabelInputSerializer.origin`` de la API.
ORIGIN_RE = re.compile(r"^[a-z0-9_:.-]{1,64}$")
CONF_RE = re.compile(r"^\[conf=(alta|media|baja)\]")
REASON_MAX = 1000
MAX_PID = 2**63 - 1

_TAG_RE = re.compile(r"<[^>]+>")
_SCRIPT_RE = re.compile(r"(?is)<(script|style)[^>]*>.*?</\1>")
_WS_RE = re.compile(r"\s+")


# =============================================================================
# Texto
# =============================================================================
def strip_html(text: str | None) -> str:
    """Texto plano: sin etiquetas, sin entidades, espacios colapsados."""
    if not text:
        return ""
    t = _SCRIPT_RE.sub(" ", str(text))
    t = _TAG_RE.sub(" ", t)
    t = html.unescape(t).replace("\xa0", " ")
    return _WS_RE.sub(" ", t).strip()


def short_description(clean: str | None, raw: str | None = None, max_len: int = DESCRIPTION_MAX) -> str:
    """``description_clean`` (higiene) o, si falta, ``description`` sin HTML; como mucho ``max_len`` caracteres."""
    text = strip_html(clean) or strip_html(raw)
    if len(text) <= max_len:
        return text
    cut = text[: max_len - 1]
    space = cut.rfind(" ")
    if space >= int(max_len * 0.6):
        cut = cut[:space]
    return cut.rstrip(" ,.;:-") + "…"


def categories_of(raw) -> list[str]:
    """Nombres de ``raw_data->'categories'`` (lista de ``{"name": ...}`` o de cadenas), sin repetir."""
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except ValueError:
            return []
    out: list[str] = []
    for c in raw if isinstance(raw, list) else []:
        name = c.get("name") if isinstance(c, dict) else c
        name = str(name).strip() if name is not None else ""
        if name and name not in out:
            out.append(name)
    return out


def load_product_extras(pids: Iterable[int]) -> dict[int, dict]:
    """``{pid: {"categories": [...], "description": str}}`` en una consulta."""
    ids = sorted({int(p) for p in pids})
    if not ids:
        return {}
    with connection.cursor() as cur:
        cur.execute(
            "SELECT product_id, description_clean, description, raw_data -> 'categories' "
            "FROM products WHERE product_id = ANY(%s)",
            [ids],
        )
        rows = cur.fetchall()
    return {int(pid): {"categories": categories_of(cats), "description": short_description(clean, raw)}
            for pid, clean, raw, cats in rows}


# =============================================================================
# Imágenes
# =============================================================================
def product_image_urls(brief: Mapping, gallery: int = GALLERY_IMAGES) -> list[tuple[str, str]]:
    """``(nombre, url)`` de un producto: ``main`` y hasta ``gallery`` fotos de galería distintas (``g1``, ``g2``).

    La principal puede repetirse en la galería con otra codificación (``%20`` frente a un espacio): se
    comparan las URLs decodificadas para no mandar la misma foto dos veces.
    """
    from urllib.parse import unquote

    seen: set[str] = set()
    out: list[tuple[str, str]] = []
    main = brief.get("image")
    if main:
        seen.add(unquote(main))
        out.append(("main", main))
    n = 0
    for url in brief.get("gallery") or []:
        if not url or unquote(url) in seen or n >= gallery:
            continue
        seen.add(unquote(url))
        n += 1
        out.append((f"g{n}", url))
    return out


def image_jobs(briefs: Mapping[int, dict], gallery: int = GALLERY_IMAGES) -> list[tuple[int, str, str]]:
    """``(pid, nombre, url)`` de todos los productos (:func:`product_image_urls`)."""
    return [(int(pid), name, url) for pid, br in sorted(briefs.items())
            for name, url in product_image_urls(br, gallery)]


def to_jpeg(data: bytes, max_side: int = IMAGE_MAX_SIDE, quality: int = JPEG_QUALITY) -> bytes:
    """Cualquier imagen → JPEG RGB con el lado mayor ≤ ``max_side`` (transparencia sobre blanco)."""
    from PIL import Image

    with Image.open(io.BytesIO(data)) as im:
        im.load()
        if im.mode in ("RGBA", "LA") or (im.mode == "P" and "transparency" in im.info):
            rgba = im.convert("RGBA")
            img = Image.new("RGB", rgba.size, (255, 255, 255))
            img.paste(rgba, mask=rgba.split()[-1])
        else:
            img = im.convert("RGB")
    img.thumbnail((max_side, max_side), Image.LANCZOS)
    out = io.BytesIO()
    img.save(out, "JPEG", quality=quality, optimize=True)
    return out.getvalue()


@dataclass
class ImageResult:
    pid: int
    name: str
    url: str
    path: Path
    ok: bool
    cached: bool = False
    error: str | None = None
    attempts: int = 0


def _default_session_factory():
    import requests

    s = requests.Session()
    s.headers.update({"User-Agent": USER_AGENT, "Accept": "image/avif,image/webp,image/*,*/*;q=0.8"})
    return s


def url_variants(url: str) -> list[str]:
    """URLs a probar, en orden: la guardada tal cual (como la pide el navegador de la UI; ``%20`` ya
    codificado sigue valiendo) y la clave S3 codificada entera (espacios, ``#``, ``%`` literales). En
    ``mse_dev`` hay claves de los dos tipos (H-220). El dominio de relleno ``cdn.example.com`` y las rutas
    relativas cuelgan de ``IMAGE_CDN_BASE`` (H-216): :func:`image_urls.image_url_candidates`."""
    from saturation_engine.services.image_urls import image_url_candidates

    return image_url_candidates(url) or ([url] if url else [])


def fetch_image(url: str, dest: Path, session, *, max_side: int = IMAGE_MAX_SIDE, quality: int = JPEG_QUALITY,
                retries: int = RETRIES, timeout: float = TIMEOUT_S,
                sleep: Callable[[float], None] = time.sleep) -> tuple[bool, str | None, int]:
    """Descarga ``url``, la reduce y la escribe en ``dest`` (atómico). ``(ok, error, intentos)``.

    Hasta ``retries`` intentos por variante de URL ante errores de red, 429 o 5xx; un 4xx pasa a la
    variante siguiente sin reintentar.
    """
    errors = []
    attempts = 0
    for fetch_url in url_variants(url):
        error = None
        for attempt in range(1, retries + 1):
            attempts += 1
            try:
                r = session.get(fetch_url, timeout=timeout)
                if r.status_code == 200 and r.content:
                    data = to_jpeg(r.content, max_side, quality)
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    tmp = dest.with_name(dest.name + ".part")
                    tmp.write_bytes(data)
                    tmp.replace(dest)
                    return True, None, attempts
                error = f"HTTP {r.status_code}"
                if r.status_code in NO_RETRY_STATUS:
                    break
            except Exception as exc:  # red, timeout o imagen ilegible: se registra, no aborta
                error = f"{type(exc).__name__}: {exc}"[:300]
            if attempt < retries:
                sleep(min(0.5 * 2**attempt, 4.0))
        errors.append(error)
    return False, " / ".join(dict.fromkeys(e for e in errors if e)) or "sin respuesta", attempts


def download_images(jobs: Sequence[tuple[int, str, str]], cache_dir: Path, *, threads: int = MAX_THREADS,
                    max_side: int = IMAGE_MAX_SIDE, quality: int = JPEG_QUALITY,
                    session_factory: Callable[[], object] = _default_session_factory,
                    sleep: Callable[[float], None] = time.sleep,
                    progress: Callable[[str], None] | None = None) -> list[ImageResult]:
    """Descarga los trabajos a ``cache_dir/<pid>/<nombre>.jpg`` con ≤ 4 hilos.

    Caché: un archivo que ya existe y salió de la misma URL (``<nombre>.jpg.url``) no se vuelve a bajar.
    """
    cache_dir = Path(cache_dir)
    local = threading.local()

    def session():
        if not hasattr(local, "s"):
            local.s = session_factory()
        return local.s

    def one(job) -> ImageResult:
        pid, name, url = job
        dest = cache_dir / str(pid) / f"{name}.jpg"
        src = dest.with_name(dest.name + ".url")  # de qué URL salió el archivo (si cambia, se vuelve a bajar)
        try:
            same_src = src.read_text(encoding="utf-8").strip() == url
        except OSError:
            same_src = False
        if dest.exists() and dest.stat().st_size > 0 and same_src:
            return ImageResult(pid, name, url, dest, True, cached=True)
        ok, err, n = fetch_image(url, dest, session(), max_side=max_side, quality=quality, sleep=sleep)
        if ok:
            src.write_text(url, encoding="utf-8")
        else:
            log.warning("imagen %s/%s no descargada (%s): %s", pid, name, err, url)
        return ImageResult(pid, name, url, dest, ok, error=err, attempts=n)

    results: list[ImageResult] = []
    workers = max(1, min(int(threads), MAX_THREADS))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for i, res in enumerate(pool.map(one, jobs), start=1):
            results.append(res)
            if progress and (i % 50 == 0 or i == len(jobs)):
                progress(f"imágenes {i}/{len(jobs)}")
    return results


# =============================================================================
# Registro de un par del lote
# =============================================================================
def _fused(signals: Mapping, ctx: Mapping) -> float | None:
    if ctx.get("fused") is not None:
        return float(ctx["fused"])
    v, t = signals.get("visual_cos"), signals.get("title_cos_minilm")
    if v is None and t is None:
        return None
    from saturation_engine.services.clustering_v2.config import BANDS_V1

    if v is None:
        return round(float(t), 4)
    return round(BANDS_V1["w_visual"] * float(v) + BANDS_V1["w_title"] * float(t or 0.0), 4)


def pair_record(p: Mapping, queue: str, extras: Mapping[int, dict],
                image_paths: Mapping[int, list[str]]) -> dict:
    """Un par enriquecido (``enrich_pairs``) → registro de ``pairs.json``. Puro.

    No lleva veredictos del juez ni ``p_same`` del scorer (D-193): el anotador decide por fotos y
    títulos, y el acuerdo con juez y scorer se mide después sin que los haya visto.
    """
    a, b = int(p["pid_a"]), int(p["pid_b"])

    def side(br: Mapping) -> dict:
        pid = int(br["id"])
        ex = extras.get(pid) or {}
        return {
            "pid": pid,
            "title": br.get("title") or "",
            "title_core": br.get("title_core"),
            "price": br.get("price"),
            "supplier_id": br.get("supplier_id"),
            "supplier_name": br.get("supplier"),
            "categories": ex.get("categories", []),
            "description": ex.get("description", ""),
            "image_paths": list(image_paths.get(pid, [])),
            "image_urls": [u for _name, u in product_image_urls(br)],
        }

    sig = dict(p.get("signals") or {})
    ctx = dict(p.get("context") or {})
    signals = {
        **sig,
        "title_cos": sig.get("title_cos_minilm"),
        "phash_hamming": sig.get("phash_min_hamming"),
        "fused": _fused(sig, ctx),
    }
    context = {
        "band": ctx.get("band"),
        "judge_priority": ctx.get("judge_priority"),
        "winner_rank": ctx.get("winner_rank"),
        "winner_cluster_id": ctx.get("winner_cluster_id"),
        "winner_cluster_title": ctx.get("winner_cluster_title"),
        "share_cluster": bool(ctx.get("same_cluster")),
        "cluster_a": ctx.get("cluster_a"),
        "cluster_b": ctx.get("cluster_b"),
        "relation": ctx.get("relation"),
    }
    return {
        "pair_id": f"{a}-{b}",
        "origin": p.get("origin"),
        "queue": queue,
        "pid_a": a,
        "pid_b": b,
        "a": side(p["a"]),
        "b": side(p["b"]),
        "signals": signals,
        "context": context,
    }


def exported_pair_keys(out_dir: Path, exclude_batch: str | None = None) -> set[tuple[int, int]]:
    """Pares de los lotes ya exportados en ``out_dir`` (``*/pairs.json``), salvo ``exclude_batch``."""
    keys: set[tuple[int, int]] = set()
    for f in sorted(Path(out_dir).glob("*/pairs.json")):
        if exclude_batch and f.parent.name == exclude_batch:
            continue
        try:
            for rec in json.loads(f.read_text(encoding="utf-8")):
                a, b = int(rec["pid_a"]), int(rec["pid_b"])
                keys.add((a, b) if a < b else (b, a))
        except (ValueError, KeyError, TypeError) as exc:
            log.warning("lote ilegible %s: %s", f, exc)
    return keys


def manifest_markdown(meta: Mapping, records: Sequence[Mapping], images: Sequence[ImageResult]) -> str:
    """``manifest.md`` legible de un lote."""
    by_queue = Counter(r["queue"] for r in records)
    by_origin = Counter(r["origin"] for r in records)
    ok = sum(1 for i in images if i.ok)
    cached = sum(1 for i in images if i.cached)
    failed = [i for i in images if not i.ok]
    no_img = [r["pair_id"] for r in records if not r["a"]["image_paths"] or not r["b"]["image_paths"]]
    lines = [
        f"# Lote `{meta['batch_id']}` para el anotador Claude",
        "",
        f"- Generado: {meta['created_at']} · BD `{meta['database']}` · build `{meta['build']}`",
        f"- Comando: `{meta['command']}`",
        f"- Excluye pares con etiqueta de: {', '.join(meta['excluded_sources']) or '(ninguna fuente)'}; "
        f"pares de otros lotes: {'sí' if meta['skip_exported'] else 'no'} ({meta['n_skipped_exported']} pares)",
        f"- Pares: **{len(records)}** · imágenes: {ok} disponibles ({cached} de caché, {ok - cached} descargadas), "
        f"{len(failed)} fallidas · pares con algún lado sin foto: {len(no_img)}",
        "- Protocolo: `docs/etiquetas-claude.md`. Salida esperada: `labels.csv` con "
        "`pair_id,pid_a,pid_b,label,confidence,reason`.",
        "",
        "## Pares por cola",
        "",
        "| cola | pedidos | obtenidos | fuente de la cola | respaldo |",
        "|---|---:|---:|---|---|",
    ]
    for q in meta["queues"]:
        info = meta["queue_info"].get(q, {})
        lines.append(f"| {q} | {info.get('requested', meta['per_queue'])} | {by_queue.get(q, 0)} | "
                     f"{info.get('source', '—')} | {'sí' if info.get('fallback') else 'no'} |")
    lines += ["", "## Pares por origen (lo que se guarda en `pair_labels.origin`)", "",
              "| origen | pares |", "|---|---:|"]
    lines += [f"| `{o}` | {n} |" for o, n in sorted(by_origin.items())]
    for q, info in meta["queue_info"].items():
        if info.get("verif"):
            lines += verif_manifest_lines(info["verif"], [r for r in records if r["queue"] == q])
    rules = [(q, info["rule"]) for q, info in meta["queue_info"].items() if info.get("rule")]
    if rules:
        lines += rule_manifest_lines(rules, by_queue)
    for q, info in meta["queue_info"].items():
        if info.get("csv"):
            lines += csv_manifest_lines(q, info["csv"], by_queue.get(q, 0))
    notes = [f"- {q}: {i['note']}" for q, i in meta["queue_info"].items() if i.get("note")]
    if notes:
        lines += ["", "## Notas de las colas", "", *notes]
    if failed:
        lines += ["", f"## Imágenes fallidas ({len(failed)})", "", "| producto | foto | error |", "|---|---|---|"]
        lines += [f"| {i.pid} | {i.name} | {i.error} |" for i in failed[:50]]
        if len(failed) > 50:
            lines.append(f"| … | … | {len(failed) - 50} más |")
    if no_img:
        lines += ["", "Pares con algún lado sin ninguna foto (etiquetar solo por texto o UNSURE): "
                  + ", ".join(f"`{k}`" for k in no_img[:40]) + (" …" if len(no_img) > 40 else "")]
    return "\n".join(lines) + "\n"


def _md_cell(text) -> str:
    return " ".join(str(text if text is not None else "—").replace("|", "/").split())


def csv_manifest_lines(queue: str, c: Mapping, n_batch: int) -> list[str]:
    """Sección de una cola de CSV (``dropi``, D-585): el embudo de las filas del CSV hasta los pares del lote."""
    lines = [
        "",
        f"## Cola `{queue}` (pares de un CSV)",
        "",
        f"- CSV: `{c.get('path')}`; el orden del lote es el del CSV.",
        "",
        "| paso | pares |",
        "|---|---:|",
        f"| filas del CSV | {c.get('rows', 0)} |",
        f"| inválidas | {c.get('invalid', 0)} |",
        f"| repetidas | {c.get('duplicates', 0)} |",
        f"| con etiqueta | {c.get('excluded_labeled', 0)} |",
        f"| en otro lote | {c.get('excluded_other_batch', 0)} |",
        f"| con un lado fuera de `products` | {c.get('missing_product', 0)} |",
        f"| con un lado no vendible | {c.get('not_sellable', 0)} |",
        f"| misma cuenta | {c.get('same_supplier', 0)} |",
        f"| sin ficha al enriquecer | {c.get('dropped_without_brief', 0)} |",
        f"| **en el lote** | **{n_batch}** |",
    ]
    if c.get("invalid_examples"):
        lines += ["", "Filas inválidas (línea: motivo): "
                  + "; ".join(f"{line}: {why}" for line, why in c["invalid_examples"])]
    return lines


def rule_manifest_lines(rules: Sequence[tuple[str, Mapping]], by_queue: Mapping[str, int]) -> list[str]:
    """Sección de las colas ``rule:<MOTIVO>`` (D-314): un estrato por regla con su población, para ponderar."""
    seed = next((r.get("options", {}).get("seed") for _, r in rules), None)
    lines = ["", "## Colas por regla (estratos de `pair_decisions.reason`, D-314)", "",
             f"Muestra aleatoria por `md5(semilla:pid_a:pid_b)`, semilla `{seed}`. «población» = pares del build con ese "
             "motivo, entre proveedores distintos, con los dos listados vendibles hoy y los filtros de la regla; "
             "«abiertos» = de ellos, sin etiqueta de las fuentes excluidas ni en otro lote. Peso de un par del lote = "
             "abiertos / pares del lote.", "",
             "| cola | origen | pares en el lote | población | abiertos | peso | filtros |",
             "|---|---|---:|---:|---:|---:|---|"]
    for q, r in rules:
        n = by_queue.get(q, 0)
        filt = json.dumps(r.get("filters") or {}, ensure_ascii=False) if r.get("filters") else "—"
        lines.append(f"| {q} | `{r.get('origin')}` | {n} | {r.get('n_rule', 0):,} | {r.get('n_open', 0):,} | "
                     f"{(r.get('n_open', 0) / n):,.1f} | {_md_cell(filt)} |" if n else
                     f"| {q} | `{r.get('origin')}` | 0 | {r.get('n_rule', 0):,} | {r.get('n_open', 0):,} | — | "
                     f"{_md_cell(filt)} |")
    return lines


def verif_manifest_lines(v: Mapping, records: Sequence[Mapping]) -> list[str]:
    """Sección de la cola ``verif`` del manifiesto: candidatos, pares por origen y por candidato (D-320)."""
    st = v.get("stats") or {}
    opts = v.get("options") or {}
    photos_both = sum(1 for r in records if r["a"]["image_paths"] and r["b"]["image_paths"])
    per_cand: dict = {}
    for r in records:
        ctx = r.get("context") or {}
        key = (ctx.get("winner_rank"), ctx.get("winner_cluster_id"))
        row = per_cand.setdefault(key, {"title": ctx.get("winner_cluster_title"), "verif:top": 0, "verif:text": 0})
        row[r["origin"]] = row.get(r["origin"], 0) + 1
    by_origin = Counter(r["origin"] for r in records)
    lines = [
        "", "## Cola `verif` (verificación de la cabeza, D-282 / D-320)", "",
        f"- Candidatos: **{v.get('n_candidates_found', 0)}** de los {v.get('n_candidates_requested', 0)} pedidos, "
        f"orden `{v.get('order')}`; con al menos un par: **{len(per_cand)}**; sin ningún par que revisar: "
        f"{int(v.get('n_candidates_found', 0)) - len(per_cand)}.",
        f"- Pares: **{len(records)}** (`verif:top` {by_origin.get('verif:top', 0)}, `verif:text` "
        f"{by_origin.get('verif:text', 0)}); con foto en los dos lados: {photos_both}.",
        f"- Identidad de proveedor: `{v.get('identity_version') or 'cuentas'}`. Topes: {opts.get('per_candidate')} por "
        f"candidato (texto ≤ {opts.get('text_k')}, uno por identidad), {opts.get('total')} en total; REJECT solo con "
        f"visual o título ≥ {opts.get('strong_cos')}; kNN `{opts.get('text_model')}` con coseno ≥ {opts.get('text_min')} "
        f"y visual < {opts.get('strong_cos')} o desconocido.",
        f"- Candidatos recortados por el tope por candidato: {st.get('candidates_capped', 0)}; tope total alcanzado: "
        f"{'sí' if st.get('total_cap_hit') else 'no'}; pares excluidos por etiqueta u otro lote: "
        f"{st.get('excluded_labeled_or_exported', 0)}; repetidos con un candidato mejor: "
        f"{st.get('duplicates_other_candidate', 0)}; vecinos de texto descartados por tener par visual: "
        f"{st.get('text_with_visual_pair', 0)}.",
        f"- `verif:text`: {st.get('text_in_candidate_pairs', 0)} ya eran pares candidatos; "
        f"{st.get('text_other_outside_build', 0)} con el otro listado fuera del build (cargado después del corte).",
        f"- Cola más estrecha (D-455): tope por identidad {opts.get('max_per_identity')} (0 = sin tope), piso de "
        f"título {opts.get('min_title')}, piso de visual {opts.get('min_visual')} (0.0 = sin piso); pares "
        f"descartados por el tope de identidad: {st.get('dropped_by_identity_cap', 0)}; por los pisos: "
        f"{st.get('dropped_by_floor', 0)}.",
    ]
    if v.get("dropped_without_brief"):
        lines.append(f"- Pares sin ficha de producto (no exportados): {v['dropped_without_brief']}.")
    lines += ["", "| banda del par (`verif:top`) | pares |", "|---|---:|"]
    lines += [f"| {b} | {n} |" for b, n in (st.get("by_band") or {}).items()]
    lines += ["", "| motivo de la banda (`verif:top`) | pares |", "|---|---:|"]
    lines += [f"| `{b}` | {n} |" for b, n in (st.get("by_reason") or {}).items()]
    lines += ["", "| banda del par en el build (`verif:text`; None = no es par del build) | pares |", "|---|---:|"]
    lines += [f"| {b} | {n} |" for b, n in (st.get("text_band") or {}).items()]
    lines += ["", "| pares por candidato | candidatos |", "|---:|---:|"]
    lines += [f"| {n} | {c} |" for n, c in (st.get("pairs_per_candidate") or {}).items()]
    lines += ["", "### Pares por candidato", "", "| rango | clúster | título | `verif:top` | `verif:text` |",
              "|---:|---:|---|---:|---:|"]
    for (rank, cid), row in sorted(per_cand.items(), key=lambda kv: (kv[0][0] is None, kv[0][0] or 0, kv[0][1] or 0)):
        lines.append(f"| {rank} | {cid} | {_md_cell(row['title'])} | {row.get('verif:top', 0)} | "
                     f"{row.get('verif:text', 0)} |")
    return lines


# =============================================================================
# Importación de etiquetas
# =============================================================================
@dataclass
class LabelRow:
    line: int
    pid_a: int
    pid_b: int
    label: str
    confidence: str
    reason: str
    origin: str | None = None

    @property
    def key(self) -> tuple[int, int]:
        return (self.pid_a, self.pid_b) if self.pid_a < self.pid_b else (self.pid_b, self.pid_a)

    @property
    def notes(self) -> str:
        return f"[conf={self.confidence}] {self.reason}".strip()


def _int(value) -> int | None:
    try:
        v = int(str(value).strip())
    except (TypeError, ValueError):
        return None
    return v if 1 <= v <= MAX_PID else None


def parse_labels_csv(text: str) -> tuple[list[LabelRow], list[tuple[int, str]]]:
    """Filas válidas en formato y rechazos ``(línea, motivo)``. No toca la BD.

    Columnas: ``pair_id,pid_a,pid_b,label,confidence,reason`` y, opcional, ``origin``. Si faltan
    ``pid_a``/``pid_b`` se leen de ``pair_id`` (``"a-b"``); si están los tres deben coincidir.
    """
    reader = csv.DictReader(io.StringIO(text.lstrip("﻿")))
    cols = {c.strip().lower() for c in (reader.fieldnames or []) if c}
    missing = {"label", "confidence", "reason"} - cols
    if missing or not ({"pid_a", "pid_b"} <= cols or "pair_id" in cols):
        need = sorted(missing | ({"pid_a", "pid_b"} if "pair_id" not in cols else set()))
        return [], [(1, f"faltan columnas {need}; se esperan pair_id,pid_a,pid_b,label,confidence,reason")]
    rows: list[LabelRow] = []
    rejects: list[tuple[int, str]] = []
    for n, raw in enumerate(reader, start=2):
        r = {(k or "").strip().lower(): (v or "").strip() for k, v in raw.items() if k is not None}
        if not any(r.values()):
            continue
        a, b = _int(r.get("pid_a")), _int(r.get("pid_b"))
        pair_id = r.get("pair_id", "")
        if pair_id:
            pa, _, pb = pair_id.replace(":", "-").partition("-")
            ka, kb = _int(pa), _int(pb)
            if ka is None or kb is None:
                rejects.append((n, f"pair_id ilegible {pair_id!r}"))
                continue
            if a is None and b is None and not r.get("pid_a") and not r.get("pid_b"):
                a, b = ka, kb
            elif {a, b} != {ka, kb}:
                rejects.append((n, f"pair_id {pair_id!r} no coincide con pid_a={r.get('pid_a')} pid_b={r.get('pid_b')}"))
                continue
        if a is None or b is None:
            rejects.append((n, f"pid_a/pid_b inválidos ({r.get('pid_a')!r}, {r.get('pid_b')!r})"))
            continue
        if a == b:
            rejects.append((n, "pid_a y pid_b son el mismo producto"))
            continue
        label = r.get("label", "").upper()
        if label not in LABELS:
            rejects.append((n, f"etiqueta {r.get('label')!r} fuera de {list(LABELS)}"))
            continue
        conf = r.get("confidence", "").lower()
        if conf not in CONFIDENCES:
            rejects.append((n, f"confianza {r.get('confidence')!r} fuera de {list(CONFIDENCES)}"))
            continue
        origin = r.get("origin") or None
        if origin and not ORIGIN_RE.match(origin):
            rejects.append((n, f"origin inválido {origin!r}"))
            continue
        reason = _WS_RE.sub(" ", r.get("reason", ""))[:REASON_MAX]
        rows.append(LabelRow(n, a, b, label, conf, reason, origin))
    return rows, rejects


def batch_origins(batch_dirs: Iterable[Path]) -> dict[tuple[int, int], str]:
    """``{par: origin}`` leído de los ``pairs.json`` de los lotes (el último lote gana)."""
    out: dict[tuple[int, int], str] = {}
    for d in batch_dirs:
        f = Path(d) / "pairs.json" if Path(d).is_dir() else Path(d)
        for rec in json.loads(f.read_text(encoding="utf-8")):
            a, b = int(rec["pid_a"]), int(rec["pid_b"])
            if rec.get("origin"):
                out[(a, b) if a < b else (b, a)] = rec["origin"]
    return out


def import_labels(rows: Sequence[LabelRow], *, origins: Mapping[tuple[int, int], str] | None = None,
                  labeled_by: str = lc.CLAUDE_LABELER, dry_run: bool = False) -> dict:
    """``update_or_create`` de las filas en ``pair_labels`` con ``source='CLAUDE'``. Idempotente.

    Una fila idéntica a la guardada (etiqueta, notas y origen) no se reescribe (``sin_cambios``). Si
    el CSV repite un par, gana la última fila. El origen: columna ``origin`` del CSV, si no el del
    lote; si no hay, se conserva el que tuviera la etiqueta (como la API).
    """
    from saturation_engine.models import PairLabel, Product

    origins = origins or {}
    summary = {"leidas": len(rows), "creadas": 0, "actualizadas": 0, "sin_cambios": 0, "rechazadas": 0,
               "rechazos": [], "duplicadas": 0, "sin_origen": 0, "por_etiqueta": Counter(),
               "por_confianza": Counter(), "por_origen": Counter(), "dry_run": dry_run, "labeled_by": labeled_by}
    last: dict[tuple[int, int], LabelRow] = {}
    for r in rows:
        if r.key in last:
            summary["duplicadas"] += 1
        last[r.key] = r
    pids = {p for k in last for p in k}
    found = set(Product.objects.filter(product_id__in=pids).values_list("product_id", flat=True)) if pids else set()
    existing = {
        (lab.pid_a, lab.pid_b): lab
        for lab in PairLabel.objects.filter(source=PairLabel.SOURCE_CLAUDE, labeled_by=labeled_by,
                                            pid_a__in=[k[0] for k in last], pid_b__in=[k[1] for k in last])
    }
    todo = []
    for key, r in last.items():
        missing = sorted(set(key) - found)
        if missing:
            summary["rechazos"].append((r.line, f"producto(s) inexistente(s) {missing}"))
            continue
        origin = r.origin or origins.get(key)
        old = existing.get(key)
        if origin is None and old is not None:
            origin = old.origin
        if origin is None:
            summary["sin_origen"] += 1
        todo.append((key, r, origin, old))
        summary["por_etiqueta"][r.label] += 1
        summary["por_confianza"][r.confidence] += 1
        summary["por_origen"][origin or "desconocido"] += 1
    summary["rechazadas"] = len(summary["rechazos"])
    summary["aceptadas"] = len(todo)

    with transaction.atomic():
        for key, r, origin, old in todo:
            if old is not None and (old.label, old.notes or "", old.origin) == (r.label, r.notes, origin):
                summary["sin_cambios"] += 1
                continue
            summary["actualizadas" if old is not None else "creadas"] += 1
            if dry_run:
                continue
            PairLabel.objects.update_or_create(
                pid_a=key[0], pid_b=key[1], source=PairLabel.SOURCE_CLAUDE, labeled_by=labeled_by,
                defaults={"label": r.label, "notes": r.notes, "origin": origin},
            )
    for k in ("por_etiqueta", "por_confianza", "por_origen"):
        summary[k] = dict(sorted(summary[k].items()))
    return summary


# =============================================================================
# Acuerdo
# =============================================================================
#: Relaciones del juez (``pair_judgments.relation``) y etiquetas → positivo (1) / negativo (0).
POSITIVE = frozenset({"SAME", "VARIANT"})
NEGATIVE = frozenset({"DIFFERENT", "DIFFERENT_MODEL"})


def binary_of(label: str | None) -> int | None:
    """SAME/VARIANT → 1; DIFFERENT/DIFFERENT_MODEL → 0; UNSURE u otra → ``None``."""
    lab = (label or "").upper()
    return 1 if lab in POSITIVE else 0 if lab in NEGATIVE else None


def confidence_of(notes: str | None) -> str | None:
    """``alta``/``media``/``baja`` del prefijo ``[conf=…]`` de las notas de una etiqueta CLAUDE."""
    m = CONF_RE.match(notes or "")
    return m.group(1) if m else None


def cohen_kappa(pairs: Sequence[tuple[object, object]]) -> float | None:
    """κ de Cohen de dos anotadores sobre los mismos ítems; ``None`` sin ítems o con acuerdo esperado 1."""
    n = len(pairs)
    if not n:
        return None
    cats = sorted({x for p in pairs for x in p}, key=str)
    po = sum(1 for x, y in pairs if x == y) / n
    ra = Counter(x for x, _ in pairs)
    rb = Counter(y for _, y in pairs)
    pe = sum((ra[c] / n) * (rb[c] / n) for c in cats)
    if pe >= 1.0:
        return None
    return (po - pe) / (1.0 - pe)


@dataclass
class Agreement:
    """Resumen de acuerdo binario (positivo/negativo) entre dos fuentes."""

    n: int = 0
    agree: int = 0
    tp: int = 0  # ambos positivos
    tn: int = 0
    fp: int = 0  # A negativo, B positivo
    fn: int = 0  # A positivo, B negativo
    extra: dict = field(default_factory=dict)

    @property
    def rate(self) -> float | None:
        return self.agree / self.n if self.n else None


def binary_agreement(pairs: Iterable[tuple[int | None, int | None]]) -> Agreement:
    """Acuerdo sobre los ítems con los dos valores decididos (A = etiqueta, B = el otro)."""
    ag = Agreement()
    for x, y in pairs:
        if x is None or y is None:
            continue
        ag.n += 1
        ag.agree += int(x == y)
        ag.tp += int(x == 1 and y == 1)
        ag.tn += int(x == 0 and y == 0)
        ag.fp += int(x == 0 and y == 1)
        ag.fn += int(x == 1 and y == 0)
    return ag
