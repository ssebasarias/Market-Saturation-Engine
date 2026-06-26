"""Componentes del loader de Winner Products.

Split del loader en módulos por responsabilidad. El archivo `loader.py`
orquesta estos componentes.

Módulos:
    db_intel             - consultas read-only a la BD propia (recently_seen,
                           cluster saturado, supplier mass).
    saturation_filter    - decide si un producto del JSONL se ingesta o no
                           usando las señales de db_intel.
"""

from .db_intel import LoaderIntel
from .saturation_filter import LoaderSaturationFilter

__all__ = ["LoaderIntel", "LoaderSaturationFilter"]
