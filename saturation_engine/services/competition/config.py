"""Configuración de ``comp-v0`` (agente-competencia, 2026-10-05; H-680…H-689, D-660…D-669, propuestas).

Un diccionario, como ``TRENDS_V1``: la versión se guarda en cada fila de ``market_scans`` / ``market_competitors``; un
cambio de consultas, umbrales de coincidencia o fuentes exige una versión nueva. La **economía** (flete, CPA, entrega)
no se guarda en las filas: la API la aplica al leer (``economics.py``), así cambiar un supuesto no obliga a volver a
buscar. Evidencia: ``docs/evidencia/2026-10-05-competencia.md``.
"""

from __future__ import annotations

COMP_VERSION = "comp-v0"

#: User-Agent honesto (regla del dueño: nada de hacerse pasar por un navegador). DuckDuckGo responde la versión HTML
#: por GET con este agente; por POST y en ``lite`` devuelve el reto «bots use DuckDuckGo too» (sonda de las 13:12–13:14
#: del 2026-10-05, evidencia §1).
USER_AGENT = "MSE-competencia/0.1 (investigacion de mercado de bajo volumen, Colombia; python-requests)"

COMP_V0: dict = {
    "version": COMP_VERSION,
    # ── búsqueda ──────────────────────────────────────────────────────────────────────────────────────────────
    "engine": "ddg",  # ddg (html.duckduckgo.com por GET, sin clave) | brave (BRAVE_SEARCH_API_KEY, pendiente del dueño)
    "region": "co-es",  # DuckDuckGo ``kl``: resultados de Colombia en español
    # Consultas por producto (D-662): el título corto con la frase de compra del contraentrega, y el concepto (o el
    # título) con «envío gratis Colombia». ``{q}`` = título corto; ``{c}`` = concepto (o el título si no hay).
    "query_templates": ("{q} contra entrega colombia", "{c} envio gratis colombia"),
    "max_title_words": 6,  # palabras de contenido del título corto
    "search_pause_s": (8.0, 12.0),  # ≥ 5–10 s entre búsquedas (pedido del dueño)
    "store_pause_s": (2.0, 4.0),  # entre peticiones a las tiendas (hosts distintos casi siempre)
    "max_blocks_in_row": 2,  # dos bloqueos seguidos del buscador → la corrida se detiene
    "max_results_per_query": 15,
    "max_stores_per_product": 8,  # dominios candidatos visitados por producto (tras quitar marketplaces)
    "timeout": (8.0, 20.0),
    "max_age_days": 14,  # un producto ya escaneado (ok) no se vuelve a buscar antes
    # ── coincidencia (D-663) ────────────────────────────────────────────────────────────────────────────────────
    # Título: coseno bge-m3 (Ollama) entre el título canónico del clúster y el del competidor.
    "tau_same": 0.80,  # ≥ τ_same: el mismo producto por título
    "tau_maybe": 0.68,  # [τ_maybe, τ_same) sin foto que lo confirme: «parecido»
    # Desde τ_photo se compara la foto: el dropshipper suele subir la foto del proveedor, así que una foto igual
    # (pHash) confirma el mismo producto aunque el título se escriba distinto («alma box» / «alma serum kit»).
    "tau_photo": 0.55,
    "phash_max": 12,  # distancia Hamming del pHash 64 bits con alguna foto del clúster (image_hashes)
    "lexical_top": 4,  # productos de un catálogo /products.json que se embeben (los de más palabras en común)
    # ── precios ─────────────────────────────────────────────────────────────────────────────────────────────────
    "min_price_cop": 5000.0,  # un precio menor no es COP de un producto (centavos mal leídos, muestra gratis)
    "max_price_cop": 3_000_000.0,
}

#: Dominios que no son una tienda competidora directa: marketplaces, grandes superficies, redes, buscadores, Dropi y
#: sus proveedores. Se comparan con el dominio registrable y sus subdominios.
EXCLUDED_DOMAINS = frozenset("""
mercadolibre.com.co mercadolibre.com mercadolibre.com.ar mercadolibre.com.mx mercadolivre.com.br listado.mercadolibre.com.co
falabella.com.co falabella.com homecenter.com.co exito.com alkosto.com ktronix.com olimpica.com linio.com.co
linio.com amazon.com amazon.es aliexpress.com aliexpress.us temu.com shein.com shein.com.co ebay.com walmart.com
olx.com.co dafiti.com.co tiendasjumbo.co jumbo.com.co carulla.com pricesmart.com panamericana.com.co
locatelcolombia.com farmatodo.com.co cruzverde.com.co larebajavirtual.com drogueriasalemana.com colsubsidio.com
facebook.com instagram.com tiktok.com youtube.com pinterest.com twitter.com x.com reddit.com wikipedia.org
linkedin.com whatsapp.com wa.me threads.net
google.com google.com.co bing.com duckduckgo.com yahoo.com
dropi.co dropi.com.co dropi.ar dropi.cl dropi.mx app.dropi.co
""".split())
