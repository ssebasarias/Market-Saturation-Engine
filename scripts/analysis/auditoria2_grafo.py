"""Auditoría 2 · el grafo de ACCEPT de ``cv2.5``: componentes, puentes y candidatos absorbidos (agente-arquitectura).

    py scripts/analysis/auditoria2_grafo.py

Solo lectura. Escribe ``docs/evidencia/auditoria-pipeline-2/grafo-accept.md`` y ``.json``.

Qué mide (propuesta (d): cierre transitivo controlado y detección de puentes):

1. Componentes conexas del grafo de aristas ACCEPT entre proveedores de ``pair_decisions`` de ``cv2.5``, con todas
   las aristas y solo con las de **alta precisión** en las etiquetas (``VISUAL_HIGH`` 28/29, ``PHASH`` 5/6,
   ``HUMAN_SAME``, ``JUDGE_SAME``, ``SCORER_ACCEPT`` 17/17 fuera de fold; ``TITLE_EXACT`` con guardas): tamaño,
   identidades y cuántos candidatos a ganador quedarían en una componente con ≥ 3 identidades (cota superior de lo que
   un cierre transitivo sin control «des-ganaría»).
2. Puentes: aristas cuya eliminación separa la componente (``networkx.bridges``) en las componentes grandes, y
   cuántas son ``VISUAL_TITLE`` (la regla que acierta 5/10 en la muestra, H-242).
"""

from __future__ import annotations

import sys
from collections import Counter, defaultdict

from auditoria2_common import BUILD, IDENTITY_VERSION, Report, q  # noqa: E402

HIGH = {"VISUAL_HIGH", "PHASH", "HUMAN_SAME", "JUDGE_SAME", "SCORER_ACCEPT", "TITLE_EXACT"}


class DSU:
    def __init__(self):
        self.p = {}

    def find(self, x):
        p = self.p
        p.setdefault(x, x)
        while p[x] != x:
            p[x] = p[p[x]]
            x = p[x]
        return x

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.p[ra] = rb


def main() -> int:
    rep = Report("grafo-accept", "Auditoría 2 · grafo de ACCEPT de `cv2.5`: componentes, puentes y candidatos",
                 "py scripts/analysis/auditoria2_grafo.py")
    D = rep.data
    edges = q(f"""SELECT pid_a, pid_b, reason FROM pair_decisions
                  WHERE build_version = '{BUILD}' AND NOT same_supplier AND band = 'ACCEPT'""")
    ident = dict(q(f"""SELECT p.product_id, COALESCE(g.group_id, p.supplier_id)
                       FROM cluster_membership_v2 m JOIN products p ON p.product_id = m.product_id
                       LEFT JOIN supplier_groups g ON g.supplier_id = p.supplier_id AND g.version = '{IDENTITY_VERSION}'
                       WHERE m.build_version = '{BUILD}' AND m.level = 'PRODUCT'"""))
    cand = {int(p): int(c) for p, c in q(
        f"""SELECT m.product_id, m.cluster_id FROM cluster_membership_v2 m
            JOIN winners_v2 w ON w.cluster_id = m.cluster_id AND w.build_version = '{BUILD}' AND w.is_candidate
            WHERE m.build_version = '{BUILD}' AND m.level = 'PRODUCT'""")}
    deliv = {int(c) for (c,) in q(f"SELECT cluster_id FROM winners_v2 WHERE build_version = '{BUILD}' AND is_deliverable")}
    D["n_accept_edges"] = len(edges)
    D["by_reason"] = dict(Counter(r for _, _, r in edges))

    tab = []
    comps_all = None
    for label, keep in [("todas las ACCEPT", None), ("solo alta precisión (sin `VISUAL_TITLE`, `VISUAL_JACCARD`, `TEXT_ONLY`)", HIGH)]:
        dsu = DSU()
        for a, b, r in edges:
            if keep is None or r in keep:
                dsu.union(int(a), int(b))
        comp = defaultdict(list)
        for x in list(dsu.p):
            comp[dsu.find(x)].append(x)
        sizes = sorted((len(v) for v in comp.values()), reverse=True)
        ids_of = {k: {ident.get(x) for x in v} for k, v in comp.items()}
        cand_clusters_in_ge3 = set()
        for k, v in comp.items():
            if len(ids_of[k]) >= 3:
                for x in v:
                    if x in cand:
                        cand_clusters_in_ge3.add(cand[x])
        row = {"components": len(comp), "max": sizes[0] if sizes else 0,
               "ge50": sum(1 for s in sizes if s >= 50), "ge200": sum(1 for s in sizes if s >= 200),
               "candidates_in_ge3_identities": len(cand_clusters_in_ge3),
               "deliverables_in_ge3_identities": len(cand_clusters_in_ge3 & deliv)}
        D[label] = row
        tab.append([label, row["components"], row["max"], row["ge50"], row["ge200"],
                    row["candidates_in_ge3_identities"], row["deliverables_in_ge3_identities"]])
        if keep is None:
            comps_all = comp
    rep.w("## 1. Componentes conexas del grafo de ACCEPT (lo que haría un cierre transitivo sin control)")
    rep.w("")
    rep.w(f"{len(edges):,} aristas ACCEPT entre proveedores. Una componente con ≥ 3 identidades que contiene un candidato "
          "significa que el cierre transitivo lo sacaría de la lista.")
    rep.w("")
    rep.table(["aristas", "componentes", "mayor", "≥ 50 listados", "≥ 200", "candidatos en componente con ≥ 3 identidades",
               "entregables"], tab)

    # bridges in the largest components (all edges)
    try:
        import networkx as nx
    except ImportError:  # pragma: no cover
        nx = None
    if nx is not None and comps_all:
        big = sorted(comps_all.values(), key=len, reverse=True)[:20]
        nodes = set().union(*[set(v) for v in big])
        G = nx.Graph()
        for a, b, r in edges:
            a, b = int(a), int(b)
            if a in nodes and b in nodes:
                G.add_edge(a, b, reason=r)
        br = list(nx.bridges(G))
        rc = Counter(G.edges[e]["reason"] for e in br)
        tot = Counter(G.edges[e]["reason"] for e in G.edges)
        D["bridges_top20"] = {"n_nodes": G.number_of_nodes(), "n_edges": G.number_of_edges(), "n_bridges": len(br),
                              "bridges_by_reason": dict(rc), "edges_by_reason": dict(tot)}
        rep.w("## 2. Puentes en las 20 componentes mayores (todas las aristas)")
        rep.w("")
        rep.w(f"{G.number_of_nodes():,} listados, {G.number_of_edges():,} aristas, **{len(br):,} puentes** (aristas cuya "
              "eliminación parte la componente).")
        rep.w("")
        rep.table(["motivo", "aristas", "puentes", "% de sus aristas que son puente"],
                  [[k, tot[k], rc.get(k, 0), f"{100 * rc.get(k, 0) / tot[k]:.1f} %"] for k in sorted(tot, key=lambda x: -tot[x])])
    md, js = rep.save()
    print(f"escrito {md} y {js}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
