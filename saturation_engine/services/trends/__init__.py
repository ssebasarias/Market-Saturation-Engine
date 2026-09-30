"""Google Trends ``tr-v1`` (agente-tendencias, 2026-09-30; H-640…H-644, D-620…D-624;
``docs/evidencia/2026-09-30-tendencias.md``).

¿La gente en Colombia busca el producto o el problema que resuelve, y ese interés sube? Por consulta de concepto de
un candidato: interés frente a un término ancla fijo, pendiente de 3 meses, crecimiento anual, estacionalidad de 5
años y consultas relacionadas en ascenso clasificadas en necesidad / producto o marca / precio / dónde comprar.

- :mod:`.client`: endpoints públicos de la web de Trends, sin credenciales, con ritmo y reintentos.
- :mod:`.metrics`: métricas puras sobre las series.
- :mod:`.needs`: reglas de clasificación de las consultas relacionadas.
- :mod:`.queries`: qué consulta representa a un ganador y selección de candidatos desde la API v2.
- :mod:`.service`: pedir, guardar en ``concept_trends`` y leer para la API (bloque ``trends`` del ganador).

Solo informa: no cambia el orden ni el nivel de la lista (D-623, propuesta).
"""
