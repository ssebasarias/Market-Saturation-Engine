"""
cluster_builder.py — Etapa 3 del clusterizer nuevo: agrupamiento por transitividad.

ClusterBuilder.build_clusters(pair_decisions) toma los pares que el Decider (o
el arbiter Ollama) marco como MATCH y los agrupa en componentes conexas: si
A-B es match y B-C es match, entonces {A, B, C} es un cluster, aunque A-C nunca
se haya comparado directamente.

Algoritmo: connected_components sobre un grafo no dirigido donde los nodos son
product_id y las aristas son los pares MATCH. Implementacion principal con
`scipy.sparse.csgraph.connected_components` (decision resuelta del plan, NO
Louvain: queremos identidad de producto, no comunidades). Fallback en Python
puro (union-find) si scipy no esta instalado, para que el worker nunca se caiga
por una dependencia.

Decision connected_components vs community detection (Louvain):
  - El problema es Entity Resolution: cada cluster = UNA identidad de producto
    fisico. La transitividad de "es el mismo SKU" es exactamente lo que modelan
    las componentes conexas. Louvain/Leiden buscan comunidades densas y pueden
    PARTIR un cluster legitimo o FUSIONAR dos productos distintos conectados por
    un puente debil; ademas exigen tunear resolucion. connected_components es
    deterministico, sin hiperparametros y O(V+E).
  - El precio de connected_components es que un solo falso-positivo del Decider
    puede fusionar dos clusters (efecto cadena). Mitigacion: el umbral MATCH es
    alto (>=0.85) y la zona gris va a Ollama; ademas el blocking acota el grafo.

Entrada `pair_decisions`: iterable de tuplas (pid_a, pid_b) que son MATCH.
Nodos aislados (productos sin ningun match) NO aparecen aqui: el caller los
maneja como clusters de 1 miembro (orphans).

Salida: lista de set[product_id], una por componente conexa con >= 2 miembros.
"""
from __future__ import annotations

import logging
from typing import Iterable, List, Set, Tuple

logger = logging.getLogger("clusterizer.builder")


class ClusterBuilder:
    """Agrupa pares MATCH en componentes conexas (clusters de identidad)."""

    def __init__(self, *, prefer_scipy: bool = True):
        self.prefer_scipy = prefer_scipy
        # Se setea en build_clusters para que el caller sepa que motor corrio.
        self.last_engine: str = ""

    def build_clusters(
        self, pair_decisions: Iterable[Tuple[int, int]]
    ) -> List[Set[int]]:
        """
        pair_decisions: iterable de (pid_a, pid_b) tomados como MATCH.
        Devuelve lista de componentes conexas (cada una un set de product_id),
        solo las de tamano >= 2. Los pares con pid_a == pid_b se ignoran.
        """
        edges: List[Tuple[int, int]] = []
        nodes: Set[int] = set()
        for a, b in pair_decisions:
            if a is None or b is None or a == b:
                continue
            edges.append((a, b))
            nodes.add(a)
            nodes.add(b)

        if not edges:
            self.last_engine = "none"
            return []

        if self.prefer_scipy:
            try:
                comps = self._build_scipy(nodes, edges)
                self.last_engine = "scipy"
                return comps
            except ImportError:
                logger.warning(
                    "scipy no disponible -> fallback union-find (Python puro). "
                    "Agregar scipy a requirements para la ruta optima."
                )
            except Exception as e:
                logger.warning("connected_components scipy fallo (%s) -> union-find.", e)

        comps = self._build_union_find(nodes, edges)
        self.last_engine = "union_find"
        return comps

    # ------------------------------------------------------------------
    # Motor 1: scipy.sparse.csgraph.connected_components
    # ------------------------------------------------------------------
    def _build_scipy(
        self, nodes: Set[int], edges: List[Tuple[int, int]]
    ) -> List[Set[int]]:
        import numpy as np
        from scipy.sparse import coo_matrix
        from scipy.sparse.csgraph import connected_components

        # Mapear product_id (arbitrarios) a indices densos 0..N-1.
        node_list = sorted(nodes)
        index_of = {pid: i for i, pid in enumerate(node_list)}
        n = len(node_list)

        rows = []
        cols = []
        for a, b in edges:
            ia, ib = index_of[a], index_of[b]
            rows.append(ia)
            cols.append(ib)
        data = np.ones(len(rows), dtype=np.int8)
        # Grafo no dirigido: directed=False maneja la simetria internamente.
        graph = coo_matrix((data, (rows, cols)), shape=(n, n))

        n_comp, labels = connected_components(
            csgraph=graph, directed=False, return_labels=True
        )

        buckets: dict = {}
        for i, label in enumerate(labels):
            buckets.setdefault(int(label), set()).add(node_list[i])

        return [members for members in buckets.values() if len(members) >= 2]

    # ------------------------------------------------------------------
    # Motor 2: union-find (Python puro, sin dependencias)
    # ------------------------------------------------------------------
    def _build_union_find(
        self, nodes: Set[int], edges: List[Tuple[int, int]]
    ) -> List[Set[int]]:
        parent = {pid: pid for pid in nodes}

        def find(x):
            # Path compression iterativa.
            root = x
            while parent[root] != root:
                root = parent[root]
            while parent[x] != root:
                parent[x], x = root, parent[x]
            return root

        def union(a, b):
            ra, rb = find(a), find(b)
            if ra != rb:
                parent[rb] = ra

        for a, b in edges:
            union(a, b)

        buckets: dict = {}
        for pid in nodes:
            root = find(pid)
            buckets.setdefault(root, set()).add(pid)

        return [members for members in buckets.values() if len(members) >= 2]
