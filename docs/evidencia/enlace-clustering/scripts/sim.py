"""Re-simulación en memoria de la partición PRODUCT de cv2.8 con el código del build (``products.cluster_products``),
sin reconstruir nada: las decisiones de ``pair_decisions`` (bandas tras reglas, etiquetas, juez y scorer) se cargan con
``c1_cargar.py`` y aquí se vuelven a agrupar con otra configuración de enlace.

- ``decisions(...)`` arma un ``bands.Decisions`` con las aristas, los vetos y (si la variante los necesita) los pares
  REJECT / GRAY observados. ``revert`` = máscara de pares etiquetados que se apartan: vuelven a la banda que tendrían
  sin etiqueta (``band_initial`` de las señales; si era GRAY, la del scorer ``ps2 · psb-v2`` con su ``p_same``: >= 0.50
  ACCEPT, < 0.005 REJECT) y pierden su veto. Aproximaciones (dichas en la evidencia): no se re-aplica la caché del juez
  a esos pares ni la guarda ``scorer_no_accept``; un ACCEPT de reglas revertido lleva el motivo ``REVERTED_ACCEPT`` (no
  cuenta como fuerte para ``attach_accepted``); los pares que solo existían por la etiqueta (sin señales) desaparecen.
- ``run(cfg_cluster, bands_cfg, ...)`` devuelve las etiquetas de clúster por nodo (orden = ``product_id``, el de
  ``data.load_catalog``) y el diagnóstico de la partición.
"""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")
WT = Path(__file__).resolve().parents[4]  # raíz del worktree (código de la rama)
sys.path.insert(0, str(WT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
import django  # noqa: E402

django.setup()
import numpy as np  # noqa: E402

from saturation_engine.services.clustering_v2 import bands as bd  # noqa: E402
from saturation_engine.services.clustering_v2.products import Graph, cluster_products  # noqa: E402

BANDS = np.array(["ACCEPT", "GRAY", "REJECT", "SAME_SUPPLIER"], dtype=object)
SOURCES = [None, "RULES", "HUMAN", "CLAUDE", "JUDGE", "SCORER"]
SCORER_ACCEPT, SCORER_REJECT, FLOOR = 0.50, 0.005, 0.88


class Cat:
    """Lo que ``cluster_products`` lee del catálogo: el número de nodos y la cuenta de proveedor de cada uno."""

    def __init__(self, suppliers):
        self.suppliers = suppliers

    def __len__(self):
        return len(self.suppliers)


class Data:
    def __init__(self, W: Path, with_observed: bool = True):
        t0 = time.time()
        z = np.load(W / "nodos.npz")
        self.pids, self.cluster0, self.supplier, self.ident = z["pids"], z["cluster"], z["supplier"], z["ident"]
        _, self.lab0 = np.unique(self.cluster0, return_inverse=True)
        z = np.load(W / "decisiones.npz", allow_pickle=True)
        self.d = {k: z[k] for k in z.files if k != "reasons"}
        self.reasons = np.array(list(z["reasons"]), dtype=object)
        self.d["reason_s"] = self.reasons[self.d["reason"]]
        self.d["band_s"] = BANDS[self.d["band"]]
        self.d["band_initial_s"] = BANDS[np.clip(self.d["band_initial"], 0, 3)]
        src = np.array(SOURCES, dtype=object)
        self.d["source_s"] = src[self.d["source"]]
        self.label_mask = np.isin(self.d["source_s"], ["HUMAN", "CLAUDE"])
        self.obs = None
        if with_observed:
            z = np.load(W / "observados.npz", allow_pickle=True)
            self.obs = {k: z[k] for k in z.files if k != "reasons"}
            self.obs_reasons = np.array(list(z["reasons"]), dtype=object)
        self.cat = Cat(self.supplier)
        print(f"[sim] datos cargados en {time.time() - t0:.0f} s: {len(self.pids):,} nodos, "
              f"{len(self.d['na']):,} decisiones, {0 if self.obs is None else len(self.obs['na']):,} observados",
              flush=True)

    def node(self, ids):
        ids = np.asarray(ids, dtype=np.int64)
        pos = np.clip(np.searchsorted(self.pids, ids), 0, len(self.pids) - 1)
        return np.where(self.pids[pos] == ids, pos, -1)

    def decisions(self, bands_cfg: dict, revert: np.ndarray | None = None, observed_bands=None):
        """``bands.Decisions`` + ``Graph`` para ``cluster_products``. ``observed_bands``: añade los pares REJECT/GRAY
        observados (sin peso) que pide una variante ``linkage.denominator = "observed"``."""
        d = self.d
        band = d["band_s"].copy()
        reason = d["reason_s"].copy()
        weight = d["weight"].copy()
        veto = d["veto"].copy()
        fused = d["fused"].copy()
        na, nb = d["na"].copy(), d["nb"].copy()
        if revert is not None and revert.any():
            r = np.flatnonzero(revert)
            b0 = d["band_initial_s"][r]
            ps = d["p_same"][r]
            no_signal = np.isnan(fused[r])
            nb_, nr_, nw_ = b0.copy(), np.full(len(r), "REVERTED", dtype=object), np.zeros(len(r))
            acc = b0 == "ACCEPT"
            nr_[acc], nw_[acc] = "REVERTED_ACCEPT", np.maximum(np.nan_to_num(fused[r][acc]), FLOOR)
            gray = b0 == "GRAY"
            sa = gray & (np.nan_to_num(ps, nan=-1) >= SCORER_ACCEPT)
            sr = gray & (np.nan_to_num(ps, nan=2) < SCORER_REJECT)
            nb_[sa], nr_[sa], nw_[sa] = "ACCEPT", "SCORER_ACCEPT", np.maximum(np.nan_to_num(fused[r][sa]), FLOOR)
            nb_[sr], nr_[sr] = "REJECT", "SCORER_REJECT"
            nr_[gray & ~sa & ~sr] = "GRAY_VISUAL"
            nr_[b0 == "REJECT"] = "REVERTED_REJECT"
            ss = b0 == "SAME_SUPPLIER"
            nw_[ss] = np.clip(np.nan_to_num(fused[r][ss]), 0, None) * 0.5
            nb_[no_signal], nr_[no_signal], nw_[no_signal] = "NONE", "LABEL_ONLY", 0.0  # no existía sin la etiqueta
            band[r], reason[r], weight[r], veto[r] = nb_, nr_, nw_, False
        same = d["same_supplier"].copy()
        if observed_bands and self.obs is not None:
            o = self.obs
            keep = np.isin(BANDS[o["band"]], list(observed_bands))
            # only the pairs that can ever enter a link (same connected component of the edges): the linkage drops
            # the others anyway (agglomerative.observed_pairs_in_reach); filtering here keeps the sim small
            from scipy.sparse import coo_matrix
            from scipy.sparse.csgraph import connected_components

            e = np.isin(band, ["ACCEPT", "SAME_SUPPLIER"]) & (weight > 0) & (na >= 0) & (nb >= 0)
            n = len(self.pids)
            _, comp = connected_components(coo_matrix((np.ones(int(e.sum())), (na[e], nb[e])), shape=(n, n)),
                                           directed=False)
            keep &= comp[o["na"]] == comp[o["nb"]]
            band = np.r_[band, BANDS[o["band"]][keep]]
            reason = np.r_[reason, self.obs_reasons[o["reason"]][keep]]
            weight = np.r_[weight, np.zeros(int(keep.sum()))]
            veto = np.r_[veto, np.zeros(int(keep.sum()), dtype=bool)]
            fused = np.r_[fused, np.full(int(keep.sum()), np.nan)]
            same = np.r_[same, o["same_supplier"][keep]]
            na = np.r_[na, o["na"][keep].astype(np.int64)]
            nb = np.r_[nb, o["nb"][keep].astype(np.int64)]
        n = len(band)
        dec = bd.Decisions(band=band, band_initial=band.copy(), reason=reason, fused=fused,
                           no_visual=np.zeros(n, dtype=bool), weight=weight, join_method=np.full(n, None, dtype=object),
                           veto=veto, same_supplier=same, cfg=dict(bands_cfg), band_source=np.full(n, None, dtype=object))
        return dec, Graph(na.astype(np.int64), nb.astype(np.int64))

    def run(self, cluster_cfg: dict, bands_cfg: dict, revert=None):
        lk = cluster_cfg.get("linkage") or {}
        obs_bands = lk.get("observed_bands", ["REJECT", "GRAY"]) if lk.get("denominator", "all") != "all" else None
        t0 = time.time()
        dec, g = self.decisions(bands_cfg, revert=revert, observed_bands=obs_bands)
        part = cluster_products(self.cat, None, dec, g, cluster_cfg)
        return part.labels, {**part.diag, "seconds": round(time.time() - t0, 1)}


def same_partition(a: np.ndarray, b: np.ndarray) -> bool:
    """Dos particiones iguales salvo el nombre de las etiquetas."""
    pairs = np.unique(np.c_[a, b], axis=0)
    return len(pairs) == len(np.unique(a)) == len(np.unique(b))
