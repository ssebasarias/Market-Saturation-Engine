"""Competencia real en el mercado ``comp-v0`` (fase 2, agente-competencia; H-680…H-689, D-660…D-669, propuestas).

Tiendas (sobre todo Shopify) que ya venden en Colombia el producto de un ganador, su precio y un precio sugerido con
margen real de contraentrega. Módulos: ``config`` (versión, ritmo, umbrales), ``search`` (DuckDuckGo HTML / Brave),
``stores`` (leer una tienda), ``matching`` (bge-m3 + pHash), ``economics`` (piso, sugerido, margen) y ``service``
(buscar, guardar en ``market_scans`` / ``market_competitors`` y armar el bloque ``market`` de la API).
"""
