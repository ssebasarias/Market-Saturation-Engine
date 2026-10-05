"""Buscar competidores de un producto, guardarlos y leerlos para la API (``comp-v0``).

Flujo por producto (``scan_product``):

1. Consultas (:func:`build_queries`): el título corto + «contra entrega» y el concepto (o el título) + «envio gratis
   colombia», en DuckDuckGo HTML con región ``co-es`` (o Brave con ``country=CO``).
2. URLs sin marketplaces, redes ni Dropi (``config.EXCLUDED_DOMAINS``); un dominio se visita una vez por producto,
   prefiriendo una URL de producto (``/products/…``); a lo sumo ``max_stores_per_product`` dominios.
3. Cada tienda: :meth:`stores.StoreFetcher.inspect` (Shopify por ``.js`` / ``products.json`` / ``meta.json``; otras
   plataformas por JSON-LD u Open Graph).
4. Coincidencia (:mod:`.matching`): coseno bge-m3 de títulos y, en la franja dudosa, pHash de la foto.
5. ``n_competitors`` = dominios con algún producto ``mismo`` con precio en COP; el precio de un dominio es el de su
   producto más parecido.

La API (:func:`market_blocks`) arma el bloque ``market`` con los competidores ``mismo`` y aplica la economía de
:mod:`.economics` con el costo actual del proveedor. Informativo: no cambia el orden ni los filtros.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from statistics import median
from urllib.parse import urlparse

from django.db import transaction
from django.utils import timezone

from . import economics as econ
from .config import COMP_V0
from .matching import CachedEmbedder, brand_hit, classify, image_phash, min_hamming
from .search import Blocked, SearchError
from .stores import StoreFetcher, content_words, is_excluded, registrable_domain, shopify_handle

_CONNECTORS = frozenset("de del la las el los y o e en con para por sin un una al a x su sus".split())
_UNITS = frozenset("caps capsulas cápsulas tabletas unidades uni und u ml gr g mg kg cm mm pcs piezas sobres".split())
_NOISE = re.compile(r"^(x?\d+([.,]\d+)?(ml|gr|g|mg|kg|cm|mm|u|uds?|und|caps|pcs|%)?|x)$", re.I)


def short_title(title: str, max_words: int = 6) -> str:
    """Título para buscar: sin cantidades, medidas ni códigos con dígitos; hasta ``max_words`` palabras de contenido
    (los conectores «de», «y», «para» no cuentan y no quedan al final)."""
    text = re.sub(r"\d+\s*en\s*\d+", " ", (title or "").strip())  # «3 en 1»
    words, n_content, after_number = [], 0, False
    for w in re.split(r"\s+", text):
        w2 = w.strip(".,;:()[]|/+")
        if not w2 or _NOISE.match(w2) or (any(ch.isdigit() for ch in w2) and len(w2) <= 6):
            after_number = bool(w2)
            continue
        if after_number and w2.lower() in _UNITS:  # «90 caps», «60 capsulas», «120 u»
            after_number = False
            continue
        after_number = False
        if n_content >= max_words:
            break
        words.append(w2)
        n_content += w2.lower() not in _CONNECTORS
    while words and words[-1].lower() in _CONNECTORS:
        words.pop()
    return " ".join(words)


def build_queries(title: str, concept: str | None, cfg: Mapping = COMP_V0) -> list[str]:
    q = short_title(title, cfg["max_title_words"])
    c = (concept or "").strip() or q
    out = []
    for tpl in cfg["query_templates"]:
        s = re.sub(r"\s+", " ", tpl.format(q=q, c=c)).strip()
        if s and s not in out:
            out.append(s)
    return out


def is_cop(currency: str | None, country: str | None, domain: str, price: float | None, cfg: Mapping) -> bool:
    if price is None or not cfg["min_price_cop"] <= price <= cfg["max_price_cop"]:
        return False
    if currency:
        return currency.upper() == "COP"
    return country == "CO" or domain.endswith(".co")


def pick_store_urls(serp: Sequence[Mapping], max_stores: int) -> list[tuple[str, str]]:
    """(url, consulta) a visitar: un dominio por producto, la URL de producto si hay, en el orden del buscador."""
    by_domain: dict[str, tuple[str, str]] = {}
    order: list[str] = []
    for block in serp:
        for r in block.get("results") or []:
            url = r.get("url") or ""
            if is_excluded(url):
                continue
            dom = registrable_domain(urlparse(url).hostname or "")
            if dom not in by_domain:
                by_domain[dom] = (url, block.get("query"))
                order.append(dom)
            elif shopify_handle(url) and not shopify_handle(by_domain[dom][0]):
                by_domain[dom] = (url, block.get("query"))
    return [by_domain[d] for d in order[:max_stores]]


def scan_product(cand: Mapping, search, fetcher: StoreFetcher, embedder: CachedEmbedder,
                 cfg: Mapping = COMP_V0, log: Callable[[str], None] = lambda m: None) -> tuple[dict, list[dict]]:
    """Busca y lee las tiendas de un candidato. ``cand``: product_id, cluster_id, build_version, title, concept,
    cost, cluster_hashes. Lanza :class:`Blocked` si el buscador bloquea (el que llama decide si para)."""
    title = cand["title"] or ""
    queries = build_queries(title, cand.get("concept"), cfg)
    n0s, n0f = search.n_requests, fetcher.n_requests
    serp = []
    for q in queries:
        try:
            res = search.search(q, cfg["max_results_per_query"])
            serp.append({"query": q, "results": res, "error": None})
            log(f"  «{q}»: {len(res)} resultados")
        except Blocked:
            raise
        except SearchError as e:
            serp.append({"query": q, "results": [], "error": str(e)[:300]})
            log(f"  «{q}»: error {e}")
    if serp and all(b["error"] for b in serp):
        # ninguna consulta respondió: no es «sin competidores», es no medido (H-689)
        raise SearchError("todas las consultas fallaron: " + "; ".join(b["error"] for b in serp)[:300])
    urls = {r["url"] for b in serp for r in b["results"]}
    targets = pick_store_urls(serp, cfg["max_stores_per_product"])
    qwords = content_words(" ".join([short_title(title, 10), cand.get("concept") or ""]))
    comps: list[dict] = []
    stores: list[dict] = []
    for url, q in targets:
        info = fetcher.inspect(url, qwords)
        prods = info["products"]
        px = info.get("pixels")
        stores.append({"domain": info["domain"], "url": url, "platform": info.get("platform"),
                       "status": info.get("status") or ("ok" if prods else "error"), "error": info.get("error"),
                       "meta": px["meta"] if px else None, "tiktok": px["tiktok"] if px else None,
                       "n_products": len(prods)})
        if info.get("error") and not prods:
            log(f"  {info['domain']}: {info['error']}")
        if not prods:
            continue
        embedder.vectors([title] + [p["title"] for p in prods])
        for p in prods:
            cos = embedder.cos(title, p["title"])
            ham = None
            if cos is not None and cfg["tau_photo"] <= cos < cfg["tau_same"] and cand.get("cluster_hashes"):
                ham = min_hamming(image_phash(fetcher.get_image(p.get("image")) or b""), cand["cluster_hashes"])
            currency = info.get("currency") or p.get("currency")
            comps.append({
                "url": p.get("url") or url, "domain": info["domain"], "platform": info["platform"],
                "is_shopify": info["platform"] == "shopify", "country": info.get("country"), "currency": currency,
                "title": (p.get("title") or "")[:500], "price": p.get("price"), "compare_at": p.get("compare_at"),
                "available": p.get("available"), "image_url": p.get("image"),
                "title_cos": round(cos, 4) if cos is not None else None, "phash_hamming": ham,
                "match": classify(cos, ham, cfg, brand_hit(cand.get("brand"), p.get("title"))),
                "via": info.get("via"), "source_query": q,
                "has_meta_pixel": px["meta"] if px else None, "has_tiktok_pixel": px["tiktok"] if px else None,
                "pixel_ids": {"meta": px["meta_ids"], "tiktok": px["tiktok_ids"]} if px else None,
            })
        best = max((c for c in comps if c["domain"] == info["domain"]), key=lambda c: c["title_cos"] or 0,
                   default=None)
        if best:
            log(f"  {info['domain']} [{info['platform']}] {best['match']} cos={best['title_cos']} "
                f"${best['price']} «{best['title'][:50]}»")
    # dedupe por URL (el mismo producto puede llegar por .js y por products.json)
    seen, uniq = set(), []
    for c in sorted(comps, key=lambda c: -(c["title_cos"] or 0)):
        if c["url"] not in seen:
            seen.add(c["url"])
            uniq.append(c)
    summary = summarize(uniq, cfg)
    scan = {
        "product_id": cand["product_id"], "version": cfg["version"], "cluster_id": cand.get("cluster_id"),
        "build_version": cand.get("build_version"), "engine": getattr(search, "name", "?"), "status": "ok",
        "error": None, "title": title, "cost": cand.get("cost"), "queries": queries, "serp": serp,
        "n_results": len(urls), "n_candidates": len(targets), "n_stores_checked": len(targets),
        "n_competitors": summary["n_competitors"], "n_shopify": summary["n_shopify"],
        "n_meta_pixel": summary["n_meta_pixel"], "n_tiktok_pixel": summary["n_tiktok_pixel"], "stores": stores,
        "n_requests": (search.n_requests - n0s) + (fetcher.n_requests - n0f),
    }
    return scan, uniq


def best_per_domain(comps: Iterable[Mapping], cfg: Mapping = COMP_V0) -> list[Mapping]:
    """El producto ``mismo`` en COP más parecido de cada dominio."""
    best: dict[str, Mapping] = {}
    for c in comps:
        if c.get("match") != "mismo" or not is_cop(c.get("currency"), c.get("country"), c.get("domain") or "",
                                                   c.get("price"), cfg):
            continue
        cur = best.get(c["domain"])
        if cur is None or (c.get("title_cos") or 0) > (cur.get("title_cos") or 0):
            best[c["domain"]] = c
    return sorted(best.values(), key=lambda c: c["price"])


def summarize(comps: Iterable[Mapping], cfg: Mapping = COMP_V0) -> dict:
    comps = list(comps)
    best = best_per_domain(comps, cfg)
    prices = [c["price"] for c in best]
    similar = {c["domain"] for c in comps if c.get("match") == "parecido"} - {c["domain"] for c in best}
    return {
        "n_competitors": len(best), "n_shopify": sum(1 for c in best if c.get("is_shopify")),
        "n_meta_pixel": sum(1 for c in best if c.get("has_meta_pixel")),
        "n_tiktok_pixel": sum(1 for c in best if c.get("has_tiktok_pixel")),
        "n_similar": len(similar),
        "price_min": min(prices) if prices else None, "price_median": median(prices) if prices else None,
        "price_max": max(prices) if prices else None, "best": best,
    }


@transaction.atomic
def persist(scan: Mapping, comps: Sequence[Mapping]) -> int:
    from saturation_engine.models import MarketCompetitor, MarketScan

    fields = {k: v for k, v in scan.items() if k not in ("product_id", "version")}
    fields["fetched_at"] = timezone.now()
    row, _ = MarketScan.objects.update_or_create(product_id=scan["product_id"], version=scan["version"],
                                                 defaults=fields)
    MarketCompetitor.objects.filter(scan=row).delete()
    MarketCompetitor.objects.bulk_create([
        MarketCompetitor(scan=row, product_id=scan["product_id"], version=scan["version"], **c) for c in comps])
    return row.pk


def persist_failure(cand: Mapping, status: str, error: str, engine: str, cfg: Mapping = COMP_V0) -> None:
    """Guarda un intento bloqueado o fallido sin pisar una búsqueda ``ok`` anterior."""
    from saturation_engine.models import MarketScan

    if MarketScan.objects.filter(product_id=cand["product_id"], version=cfg["version"], status="ok").exists():
        return
    MarketScan.objects.update_or_create(
        product_id=cand["product_id"], version=cfg["version"],
        defaults={"cluster_id": cand.get("cluster_id"), "build_version": cand.get("build_version"),
                  "engine": engine, "status": status, "error": error[:1000], "title": cand.get("title"),
                  "cost": cand.get("cost"), "fetched_at": timezone.now()})


def fresh_product_ids(product_ids: Iterable[int], cfg: Mapping = COMP_V0, max_age_days: float | None = None) -> set:
    from saturation_engine.models import MarketScan

    days = cfg["max_age_days"] if max_age_days is None else max_age_days
    since = timezone.now() - timezone.timedelta(days=days)
    return set(MarketScan.objects.filter(product_id__in=list(product_ids), version=cfg["version"], status="ok",
                                         fetched_at__gte=since).values_list("product_id", flat=True))


# ── lectura para la API ─────────────────────────────────────────────────────────
def market_block(scan, comps: Sequence[Mapping], cost: float | None, cfg: Mapping = COMP_V0,
                 econ_params: Mapping = econ.ECON_V0) -> dict | None:
    """Bloque ``market`` de una tarjeta. ``scan``: fila de ``MarketScan`` (o dict). None si nunca se buscó o el último
    intento no fue ``ok`` (bloqueado o fallido = no medido)."""
    if scan is None:
        return None
    get = scan.get if isinstance(scan, Mapping) else (lambda k, d=None: getattr(scan, k, d))
    if get("status") != "ok":
        return None
    s = summarize(comps, cfg)
    use_cost = cost if cost else get("cost")
    pricing = econ.suggest(use_cost, [c["price"] for c in s["best"]], econ_params)
    return {
        "version": get("version"), "engine": get("engine"), "fetched_at": get("fetched_at"),
        "n_competitors": s["n_competitors"], "n_shopify": s["n_shopify"], "n_similar": s["n_similar"],
        # señal automática de pauta (D-667): competidores con píxel de Meta / TikTok en su HTML público
        "n_meta_pixel": s["n_meta_pixel"], "n_tiktok_pixel": s["n_tiktok_pixel"],
        # tiendas halladas que ya cerraron (Shopify 402) o cuyo dominio no resuelve: competencia que no aguantó
        "n_closed_stores": sum(1 for x in (get("stores") or []) if x.get("status") in ("cerrada", "sin_dns")),
        "no_competitors": s["n_competitors"] == 0,
        "price_min": s["price_min"], "price_median": s["price_median"], "price_max": s["price_max"],
        "competitors": [{k: c.get(k) for k in ("domain", "price", "compare_at", "url", "title", "platform",
                                                "is_shopify", "title_cos", "phash_hamming", "has_meta_pixel",
                                                "has_tiktok_pixel")}
                        for c in s["best"][:5]],
        "pricing": pricing,
        "queries": list(get("queries") or []),
    }


def market_blocks(product_costs: Mapping[int, float | None], cfg: Mapping = COMP_V0) -> dict[int, dict | None]:
    """Bloques por producto representativo con dos consultas (búsquedas y competidores)."""
    from saturation_engine.models import MarketCompetitor, MarketScan

    pids = [p for p in product_costs if p is not None]
    if not pids:
        return {}
    scans = {s.product_id: s for s in MarketScan.objects.filter(product_id__in=pids, version=cfg["version"])
             .defer("serp")}
    comps: dict[int, list[dict]] = {}
    ok_ids = [s.pk for s in scans.values() if s.status == "ok"]
    if ok_ids:
        for c in MarketCompetitor.objects.filter(scan_id__in=ok_ids, match="mismo").values(
                "product_id", "domain", "price", "compare_at", "url", "title", "platform", "is_shopify",
                "title_cos", "phash_hamming", "match", "currency", "country", "has_meta_pixel", "has_tiktok_pixel"):
            comps.setdefault(c["product_id"], []).append(c)
        # «parecido» solo cuenta cuántos dominios hay: una consulta agregada basta
        for pid, dom in MarketCompetitor.objects.filter(scan_id__in=ok_ids, match="parecido").values_list(
                "product_id", "domain").distinct():
            comps.setdefault(pid, []).append({"domain": dom, "match": "parecido"})
    return {pid: market_block(scans.get(pid), comps.get(pid, []), product_costs.get(pid), cfg) for pid in pids}


def market_line(block: Mapping | None) -> str | None:
    """Una línea en español para la tarjeta (la UI hace lo mismo en JSX)."""
    if not block:
        return None
    p = block.get("pricing") or {}
    if block["no_competitors"]:
        head = "Sin competidores hallados"
    else:
        head = (f"{block['n_competitors']} tiendas ({block['n_shopify']} Shopify) a "
                f"${block['price_min']:,.0f}–${block['price_max']:,.0f}")
    if block.get("n_meta_pixel") or block.get("n_tiktok_pixel"):
        head += f" · píxel Meta {block.get('n_meta_pixel', 0)}, TikTok {block.get('n_tiktok_pixel', 0)}"
    if p:
        head += f" · sugerido ${p['suggested_price']:,.0f} (margen {p['margin_pct'] * 100:.0f} %)"
    return head.replace(",", ".")


def refine_photos(cands: Sequence[Mapping], fetcher: StoreFetcher, cfg: Mapping = COMP_V0,
                  log: Callable[[str], None] = lambda m: None) -> int:
    """Compara la foto (y la marca) de los competidores ya guardados con coseno en ``[tau_photo, tau_same)`` y sin pHash (filas de
    una corrida con umbrales anteriores) y reclasifica todas las filas con la configuración actual. Sin buscador: solo
    descarga esas fotos. Devuelve las filas cambiadas."""
    from saturation_engine.models import MarketCompetitor, MarketScan

    changed = 0
    for cand in cands:
        rows = list(MarketCompetitor.objects.filter(product_id=cand["product_id"], version=cfg["version"]))
        if not rows:
            continue
        for r in rows:
            ham = r.phash_hamming
            if (ham is None and r.title_cos is not None and cfg["tau_photo"] <= r.title_cos < cfg["tau_same"]
                    and cand.get("cluster_hashes") and r.image_url):
                ham = min_hamming(image_phash(fetcher.get_image(r.image_url) or b""), cand["cluster_hashes"])
            m = classify(r.title_cos, ham, cfg, brand_hit(cand.get("brand"), r.title))
            if m != r.match or ham != r.phash_hamming:
                log(f"  {r.domain}: {r.match} → {m} (cos {r.title_cos}, pHash {ham}) «{(r.title or '')[:50]}»")
                r.match, r.phash_hamming = m, ham
                r.save(update_fields=["match", "phash_hamming"])
                changed += 1
        comps = list(MarketCompetitor.objects.filter(product_id=cand["product_id"], version=cfg["version"]).values())
        s = summarize(comps, cfg)
        MarketScan.objects.filter(product_id=cand["product_id"], version=cfg["version"]).update(
            n_competitors=s["n_competitors"], n_shopify=s["n_shopify"], n_meta_pixel=s["n_meta_pixel"],
            n_tiktok_pixel=s["n_tiktok_pixel"])
    return changed
