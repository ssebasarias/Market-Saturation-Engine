"""Qué scorer de pares (versión de ``pair_scores`` y umbrales) usó un build (H-278).

Los informes que puntúan un build o comparan etiquetas con ``pair_scores`` deben usar el scorer **del build**,
no el defecto del código: tras el refresco `cv2.5`, ``supplier_identity_report.py`` puntuó con ``ps1`` (las
701,545 filas de la noche, de otros pares) y ``label_agreement_report.py`` rotuló los umbrales de ``psb-v1``
(0.90 / 0.00378) sobre ``ps2``, cuyos umbrales de build son ``psb-v2`` (0.50 / 0.005).

Orden de resolución:

1. lo que se fuerce por opción (``version``, ``accept``, ``reject``): ``source = "opción"``;
2. ``build_registry.summary`` del build:

   * ``winners.pair_scores.model_version``: lo que leyó ``score_winners_v2`` (``prefer="winners"``);
   * ``clusters.options.scorer_version``: lo que usó ``build_clusters_v2`` para decidir los grises
     (``prefer="clusters"``); si falta la preferida se usa la otra;
   * umbrales: ``clusters.scorer_config`` (lo registra ``build_clusters_v2`` desde esta rama) y, si no,
     ``SCORER_CONFIGS[versión]`` del código;

3. el defecto del código (``SCORER_V1`` / ``WINNERS_V1``), con ``source = "defecto"`` para que el informe lo
   diga.
"""

from __future__ import annotations

from dataclasses import dataclass

from saturation_engine.services.clustering_v2.config import SCORER_CONFIGS, SCORER_V1

PREFER_WINNERS = "winners"
PREFER_CLUSTERS = "clusters"


@dataclass(frozen=True)
class BuildScorer:
    build: str | None
    version: str
    accept: float
    reject: float
    bands_version: str | None
    features_version: str | None
    source: str  # de dónde salió la versión
    thresholds_source: str  # de dónde salieron los umbrales

    def describe(self) -> str:
        bands = f"`{self.bands_version}` " if self.bands_version else ""
        return (f"scorer `{self.version}` ({self.source}); umbrales {bands}ACCEPT p ≥ {self.accept:g}, "
                f"REJECT p < {self.reject:g} ({self.thresholds_source})")


def _registry_summary(build: str | None) -> dict:
    if not build:
        return {}
    from saturation_engine.services import build_registry

    row = build_registry.get(build)
    return dict(row.summary or {}) if row is not None else {}


def _get(d: dict, *path):
    for key in path:
        if not isinstance(d, dict):
            return None
        d = d.get(key)
    return d


def resolve(build: str | None, *, prefer: str = PREFER_CLUSTERS, version: str | None = None,
            accept: float | None = None, reject: float | None = None,
            default_version: str | None = None, summary: dict | None = None) -> BuildScorer:
    """Scorer de ``build`` según ``build_registry`` (``summary`` lo sustituye en las pruebas).

    ``default_version`` es la versión cuando el build no registra ninguna (defecto: la de ``SCORER_V1``;
    los ganadores pasan la de ``WINNERS_V1``)."""
    s = _registry_summary(build) if summary is None else summary
    from_winners = _get(s, "winners", "pair_scores", "model_version")
    from_clusters = _get(s, "clusters", "options", "scorer_version")
    if version:
        ver, source = version, "opción"
    else:
        order = ((from_winners, "ganadores"), (from_clusters, "clústeres"))
        if prefer == PREFER_CLUSTERS:
            order = order[::-1]
        ver, source = next(((v, f"build_registry de `{build}`: {where}") for v, where in order if v),
                           (default_version or SCORER_V1["model_version"], "defecto: el build no registra scorer"))
    recorded = _get(s, "clusters", "scorer_config")
    if isinstance(recorded, dict) and recorded.get("model_version") == ver and "accept" in recorded:
        cfg, t_source = recorded, f"registrados por el build `{build}`"
    elif ver in SCORER_CONFIGS:
        cfg, t_source = SCORER_CONFIGS[ver], f"config del código para `{ver}`"
    else:
        cfg, t_source = SCORER_V1, f"`{ver}` sin config en el código: los de `{SCORER_V1['model_version']}`"
    if accept is not None or reject is not None:
        t_source = "opción" + (f"; el resto, {t_source}" if accept is None or reject is None else "")
    bands_version = cfg.get("bands_version") if cfg.get("model_version") == ver else None
    if accept is not None or reject is not None:
        bands_version = None  # umbrales a mano: ya no son una banda con nombre
    return BuildScorer(
        build=build, version=ver,
        accept=float(cfg["accept"] if accept is None else accept),
        reject=float(cfg["reject"] if reject is None else reject),
        bands_version=bands_version, features_version=cfg.get("features_version"),
        source=source, thresholds_source=t_source,
    )
