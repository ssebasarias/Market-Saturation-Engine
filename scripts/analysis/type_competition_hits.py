"""Vecinos de tipo con título **y** foto (agente-competencia-tipo, D-472 (c)): para cada entregable de las vistas del
explorador de un build, todos los listados vendibles del build con coseno bge-m3 de título ≥ ``--floor`` al centroide
de títulos del clúster, con su coseno visual (SigLIP, ``product_embeddings``) al centroide visual del clúster. Solo
lectura; guarda un ``.npz`` para analizar reglas (título solo, título + foto, fusionado) sin volver a la BD.

    py scripts/analysis/type_competition_hits.py --build cv2.7 --out <scratch>/hits-cv2.7.npz
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

from saturation_engine.services.retrieval import fetch_vectors  # noqa: E402
from saturation_engine.services.winners_v2 import type_competition as tc  # noqa: E402


def fetch(table_col: str, pids: np.ndarray, dim: int) -> tuple[np.ndarray, np.ndarray]:
    table, col = table_col.split(".")
    ids, mat = fetch_vectors(f"SELECT product_id, {col} FROM {table} WHERE {col} IS NOT NULL AND product_id = ANY(%s) "
                             "ORDER BY product_id", [[int(x) for x in pids]], dim)
    return ids, tc.l2_normalize(mat) if len(ids) else mat


def aligned(want: np.ndarray, ids: np.ndarray, mat: np.ndarray, dim: int, dtype=np.float32) -> tuple[np.ndarray, np.ndarray]:
    out = np.zeros((len(want), dim), dtype=dtype)
    ok = np.zeros(len(want), dtype=bool)
    if len(ids):
        pos = np.searchsorted(want, ids)
        out[pos] = mat
        ok[pos] = True
    return out, ok


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", default="cv2.7")
    ap.add_argument("--out", required=True)
    ap.add_argument("--floor", type=float, default=0.62)
    ap.add_argument("--scope", choices=["deliverable", "views"], default="deliverable")
    ap.add_argument("--chunk", type=int, default=8192)
    a = ap.parse_args()
    t0 = time.monotonic()
    cond = "w.sat_view_m IS NOT NULL" + (" AND w.gate_passed" if a.scope == "deliverable" else "")
    rows = tc._rows(f"SELECT w.cluster_id FROM winners_v2 w JOIN clusters_v2 c ON c.cluster_id = w.cluster_id "
                    f"WHERE c.build_version = %s AND {cond} ORDER BY w.cluster_id", [a.build])
    cids = np.array([r[0] for r in rows], dtype=np.int64)
    ver = tc.default_identity_version(a.build)
    uni = tc.load_universe(a.build, ver)
    print(f"{len(cids):,} consultas; universo {uni.group_info}", flush=True)
    row_of = {int(c): i for i, c in enumerate(cids.tolist())}
    member = np.array([row_of.get(int(c), -1) for c in uni.clusters.tolist()], dtype=np.int64)
    is_m = member >= 0
    n = len(cids)
    mem_pids, mem_q = uni.pids[is_m], member[is_m]
    qt = np.zeros((n, 1024), dtype=np.float32)
    qv = np.zeros((n, 1152), dtype=np.float32)
    for s in range(0, len(mem_pids), a.chunk):
        want = mem_pids[s:s + a.chunk]
        for store, (tcname, dim) in ((qt, ("product_title_embeddings.emb_bge", 1024)),
                                     (qv, ("product_embeddings.embedding_visual", 1152))):
            ids, mat = fetch(tcname, want, dim)
            if len(ids):
                pos = s + np.searchsorted(want, ids)
                np.add.at(store, mem_q[pos], mat)
    has_t = np.linalg.norm(qt, axis=1) > 0
    has_v = np.linalg.norm(qv, axis=1) > 0
    qt, qv = tc.l2_normalize(qt), tc.l2_normalize(qv)
    print(f"centroides: título {int(has_t.sum()):,}, foto {int(has_v.sum()):,} ({time.monotonic() - t0:.0f} s)", flush=True)
    H_q, H_pid, H_id, H_st, H_sv = [], [], [], [], []
    for s in range(0, len(uni.pids), a.chunk):
        want = uni.pids[s:s + a.chunk]
        idents = uni.identities[s:s + a.chunk]
        ids, mat = fetch("product_title_embeddings.emb_bge", want, 1024)
        bt, ok_t = aligned(want, ids, mat, 1024)
        ids, mat = fetch("product_embeddings.embedding_visual", want, 1152)
        bv, ok_v = aligned(want, ids, mat, 1152)
        del ids, mat
        btT = np.ascontiguousarray(bt.T)
        for q0 in range(0, n, 1024):
            sim = qt[q0:q0 + 1024] @ btT
            sim[~has_t[q0:q0 + 1024]] = -1
            sim[:, ~ok_t] = -1
            qi, bj = np.nonzero(sim >= a.floor)
            if not len(qi):
                continue
            st = sim[qi, bj]
            q = qi + q0
            sv = np.einsum("ij,ij->i", qv[q], bv[bj])
            sv[~(has_v[q] & ok_v[bj])] = np.nan
            H_q.append(q.astype(np.int32)); H_pid.append(want[bj].astype(np.int32)); H_id.append(idents[bj].astype(np.int32))
            H_st.append(st.astype(np.float32)); H_sv.append(sv.astype(np.float32))
        print(f"{min(s + a.chunk, len(uni.pids)):,}/{len(uni.pids):,} ({sum(len(x) for x in H_q):,} vecinos, "
              f"{time.monotonic() - t0:.0f} s)", flush=True)
    np.savez_compressed(a.out, cids=cids, q=np.concatenate(H_q), pid=np.concatenate(H_pid), ident=np.concatenate(H_id),
                        st=np.concatenate(H_st), sv=np.concatenate(H_sv), mem_q=mem_q.astype(np.int32),
                        mem_ident=uni.identities[is_m].astype(np.int32), mem_pid=mem_pids.astype(np.int32),
                        has_t=has_t, has_v=has_v, identity_version=np.array(ver or ""),
                        universe=np.array([uni.group_info["listings"], uni.group_info["identities"]]))
    print(f"listo en {time.monotonic() - t0:.0f} s -> {a.out}", flush=True)


if __name__ == "__main__":
    main()
