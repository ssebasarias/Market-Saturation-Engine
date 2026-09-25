# Estado actual (se sobreescribe)

**Última actualización:** 2026-09-24 22:15 — orquestador

## Funciona (con evidencia)
- Ingesta → loader → vectorizador (SigLIP 1152-d + MiniLM 384-d): 3000/3000 productos con ambos embeddings en la BD seed.

## No funciona / dudoso
- Clasificador LLM: 0/3000 productos con `taxonomy_concept` (H-001).
- Clusterizador: 296 clústeres; tier siempre LOW (H-002).
- Ganadores: por lo anterior, la lista de "ganadores" no es confiable.
- Scraper con login a Dropi: eliminado del repo por seguridad; existe en DropTools.

## En curso
- Auditoría profunda del código (agente).
- Exploración del login/scraper de DropTools (agente).
- Investigación bibliográfica en 4 frentes (agentes).
