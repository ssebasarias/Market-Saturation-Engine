"""Configuración de ``tr-v1`` (agente-tendencias, D-620…D-624; ``docs/evidencia/2026-09-30-tendencias.md``).

Un diccionario, como ``CONCEPT_V1``: la versión se guarda en cada fila de ``concept_trends`` y un cambio de ancla,
ventanas o umbrales exige una versión nueva (las filas viejas no se mezclan con las nuevas).
"""

from __future__ import annotations

TRENDS_V1: dict = {
    "version": "tr-v1",
    "geo": "CO",
    "hl": "es-CO",
    "tz": 300,  # minutos al oeste de UTC (Bogotá, UTC−5), como la página web
    # Término ancla fijo: cada consulta se compara con él en la misma petición (Trends normaliza cada petición a 0–100,
    # así que dos consultas pedidas por separado no se pueden comparar). «humidificador»: serie plana en Colombia
    # (media 8, máx. 11 frente a «termo» = 100) y del orden de los conceptos candidatos (≈ 2.3 × «balaclava»,
    # ≈ 5 × «carillas dentales»); «lonchera» se descartó por estacional (enero–febrero) y 2 × más grande
    # (sonda de las 16:24 del 2026-09-30, docs/evidencia/tendencias/sonda-ancla.txt).
    "anchor": "humidificador",
    "timeframe_12m": "today 12-m",
    "timeframe_5y": "today 5-y",
    # Ritmo respetuoso: pausa aleatoria entre peticiones y espera creciente ante 429 / 5xx. Con 4–7 s el primer 429
    # llegó tras ≈ 35 peticiones en 3.5 min y luego cada ≈ 8 (corrida de las 16:31, H-641): 10–16 s ≈ 4–5 por minuto.
    "pause_s": (10.0, 16.0),
    "retry_waits_s": (60, 180, 420),
    "cooldown_after_failures": 3,  # conceptos seguidos fallidos por 429 antes de una pausa larga
    "cooldown_s": 900,
    "max_cooldowns": 2,  # tras esto la corrida se detiene y deja el resto sin pedir
    # Métricas
    "recent_weeks": 13,  # «últimos 3 meses»
    "year_weeks": 52,
    "sparse_nonzero_share": 0.5,  # < 50 % de semanas con dato: serie escasa (pendiente poco fiable)
    "season_peak_index": 1.25,  # mes con ≥ 1.25 × el promedio anual: mes pico
    "season_strong_index": 1.6,  # pico ≥ 1.6 × el promedio y repetido en la mitad de los años: estacional
    "max_age_days": 7,  # una fila «ok» más reciente no se vuelve a pedir
}
