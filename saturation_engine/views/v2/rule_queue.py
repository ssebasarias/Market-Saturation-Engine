"""Cola ``rule:<REASON>``: muestra aleatoria con semilla de los pares que una regla de bandas decidió (D-314, D-283).

Estratifica por el motivo (``pair_decisions.reason``) del build: cada cola ``rule:VISUAL_HIGH``, ``rule:VISUAL_TITLE``,
``rule:LOW_SIGNAL``, ``rule:PRICE_GAP``… es un estrato y el lote trae, por estrato, los pares sorteados y cuántos había
(población del estrato con sus filtros, y cuántos quedaban sin etiqueta ni lote), para medir la precisión de cada regla
con pesos conocidos. Sin juez ni ``p_same`` a la vista (D-193): el anotador ve lo mismo que en las otras colas.

* Solo pares entre proveedores distintos (``NOT same_supplier``) con los dos listados vendibles hoy (``PRODUCT``
  activo), como las demás colas.
* Filtros por regla (``RuleOptions``): ``LOW_SIGNAL`` con ``visual_cos ≥ low_signal_visual_min`` y
  ``title_cos_minilm ≥ low_signal_title_min`` si se dan (H-347: ahí se esconden duplicados de ganadores);
  ``PRICE_GAP`` con la misma foto — ``visual_cos ≥ price_gap_visual_min`` **o** ``phash_min_hamming ≤
  price_gap_phash_max`` (0.93 / 2, los umbrales de ``bands-v3``, D-330) — para medir el rescate de D-283. Las demás
  reglas, sin filtro.
* Orden aleatorio reproducible: ``md5(semilla:pid_a:pid_b)``; misma semilla y mismos datos → mismos pares.
* Excluye los pares con etiqueta de ``label_sources`` y los de ``skip`` (otros lotes), como las demás colas.
* ``origin`` = ``rule:<reason>`` en minúsculas (el patrón de ``pair_labels.origin`` es ``[a-z0-9_:.-]``).

Coste: recorre las decisiones del build con ese motivo (sin índice por ``reason``): ``LOW_SIGNAL`` son 4.25 M pares en
``cv2.7``. Es para el script de exportación; la API no la ofrece.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass

from saturation_engine.services import labels_common

from .common import OptionalTables, fetch_dicts

PREFIX = "rule:"
REASON_RE = re.compile(r"^[A-Z][A-Z0-9_]{1,40}$")
LOW_SIGNAL = "LOW_SIGNAL"
PRICE_GAP = "PRICE_GAP"


@dataclass(frozen=True)
class RuleOptions:
    seed: str = "d314"
    low_signal_visual_min: float | None = None  # --rule-visual-min
    low_signal_title_min: float | None = None  # --rule-title-min
    price_gap_visual_min: float = 0.93  # misma foto (bands-v3, D-330) ...
    price_gap_phash_max: int = 2  # ... o pHash casi idéntico

    def validate(self) -> None:
        for v in (self.low_signal_visual_min, self.low_signal_title_min, self.price_gap_visual_min):
            if v is not None and not 0.0 <= v <= 1.0:
                raise ValueError("los umbrales de coseno deben estar en [0, 1]")
        if not 0 <= self.price_gap_phash_max <= 64:
            raise ValueError("price_gap_phash_max debe estar entre 0 y 64")


def is_rule_queue(name: str) -> bool:
    return name.lower().startswith(PREFIX)


def normalize(name: str) -> str:
    """``rule:visual_high`` → ``rule:VISUAL_HIGH``; ``ValueError`` si el motivo no es un nombre de regla."""
    reason = name[len(PREFIX):].strip().upper() if is_rule_queue(name) else ""
    if not REASON_RE.match(reason):
        raise ValueError(f"cola de regla inválida {name!r}: use rule:<MOTIVO>, p. ej. rule:VISUAL_HIGH")
    return PREFIX + reason


def reason_of(name: str) -> str:
    return normalize(name)[len(PREFIX):]


def origin_of(name: str) -> str:
    return normalize(name).lower()


def rule_filters(reason: str, opts: RuleOptions, cols: set[str]) -> tuple[list[str], list, dict]:
    """(condiciones SQL sobre ``cp``, parámetros, descripción) de la regla. Pura."""
    where, params, desc = [], [], {}
    if reason == LOW_SIGNAL:
        if opts.low_signal_visual_min is not None:
            where.append("cp.visual_cos >= %s")
            params.append(float(opts.low_signal_visual_min))
            desc["visual_cos_min"] = opts.low_signal_visual_min
        if opts.low_signal_title_min is not None:
            where.append("cp.title_cos_minilm >= %s")
            params.append(float(opts.low_signal_title_min))
            desc["title_cos_minilm_min"] = opts.low_signal_title_min
    elif reason == PRICE_GAP:
        same = ["cp.visual_cos >= %s"]
        params.append(float(opts.price_gap_visual_min))
        if "phash_min_hamming" in cols:
            same.append("cp.phash_min_hamming <= %s")
            params.append(int(opts.price_gap_phash_max))
        where.append("(" + " OR ".join(same) + ")")
        desc["misma_foto"] = {"visual_cos_min": opts.price_gap_visual_min,
                              "phash_min_hamming_max": opts.price_gap_phash_max if "phash_min_hamming" in cols else None}
    return where, params, desc


def rule_pairs(ot: OptionalTables, build: str | None, name: str, limit: int, skip, opts: RuleOptions | None = None,
               *, label_sources=labels_common.TRUSTED_LABEL_SOURCES) -> tuple[list[dict], str, dict]:
    """``(raw, source, info)`` de la cola ``name`` (``rule:<REASON>``): los ``limit`` primeros pares por
    ``md5(semilla:pid_a:pid_b)`` entre los que la regla decidió en ``build`` y siguen abiertos (sin etiqueta de
    ``label_sources`` ni en ``skip``). ``info`` trae la población del estrato (``n_rule``: con los filtros;
    ``n_open``: sin etiqueta ni lote) para ponderar."""
    from .review import _not_labeled, _not_skipped, _sellable, _skip_params  # evita el import circular

    opts = opts or RuleOptions()
    reason = reason_of(name)
    info = {"queue": normalize(name), "reason": reason, "origin": origin_of(name), "build": build,
            "options": asdict(opts), "filters": {}, "n_rule": 0, "n_open": 0, "n": 0}
    if not build or not ot.has("pair_decisions", "pid_a", "pid_b", "reason", "build_version", "same_supplier"):
        info["note"] = "sin pair_decisions del build: la cola de regla necesita las decisiones"
        return [], "none", info
    cols = ot.columns("candidate_pairs") if ot.has("candidate_pairs", "pid_a", "pid_b") else set()
    where, fparams, info["filters"] = rule_filters(reason, opts, cols)
    if where and not {"visual_cos", "title_cos_minilm"} & cols:
        info["note"] = "candidate_pairs sin señales: no se pueden aplicar los filtros de la regla"
        return [], "none", info
    join_cp = "LEFT JOIN candidate_pairs cp ON cp.pid_a = d.pid_a AND cp.pid_b = d.pid_b" if cols else ""
    sig = ", ".join(f"cp.{c}" if c in cols else f"NULL AS {c}"
                    for c in ("visual_cos", "title_cos_minilm", "phash_min_hamming"))
    open_sql = f"({_not_labeled('d.pid_a', 'd.pid_b', label_sources)} AND {_not_skipped('d.pid_a', 'd.pid_b')})"
    rows = fetch_dicts(
        f"""
        WITH r AS (
            SELECT d.pid_a, d.pid_b, d.band, d.band_initial, d.reason, d.fused, {sig}, {open_sql} AS is_open
            FROM pair_decisions d
            {join_cp}
            JOIN products pa ON pa.product_id = d.pid_a
            JOIN products pb ON pb.product_id = d.pid_b
            WHERE d.build_version = %s AND d.reason = %s AND NOT d.same_supplier
              AND {_sellable('pa')} AND {_sellable('pb')}
              {''.join(' AND ' + w for w in where)}
        )
        SELECT r.*, count(*) OVER () AS n_rule, count(*) FILTER (WHERE r.is_open) OVER () AS n_open
        FROM r
        ORDER BY r.is_open DESC, md5(%s || ':' || r.pid_a::text || ':' || r.pid_b::text)
        LIMIT %s
        """,
        [*_skip_params(skip), build, reason, *fparams, str(opts.seed), int(limit)],
        jit=False,
    )
    if rows:
        info["n_rule"], info["n_open"] = int(rows[0]["n_rule"]), int(rows[0]["n_open"])
    raw = [{"pid_a": r["pid_a"], "pid_b": r["pid_b"], "origin": info["origin"], "relation": "rule_sample",
            "band": r["band"], "fused": r["fused"]} for r in rows if r["is_open"]]
    info["n"] = len(raw)
    if not rows:
        info["note"] = f"ningún par con motivo {reason} en {build} con esos filtros"
    return raw, "pair_decisions", info
