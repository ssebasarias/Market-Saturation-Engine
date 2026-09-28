"""Carga en memoria (y en .npz) lo que el enlace de cv2.8 necesita, sin reconstruir nada: el universo del build (su
membresía PRODUCT), las decisiones de pair_decisions que son aristas, vetos o etiquetas, y los demás pares observados
(REJECT / GRAY), que solo usan las variantes de enlace sobre aristas observadas. Solo lectura.

Uso: py c1_cargar.py <carpeta de trabajo>
Salida: <W>/nodos.npz, <W>/decisiones.npz, <W>/observados.npz, <W>/carga.json
"""
import json
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from db import BUILD, SG, connect  # noqa: E402

W = Path(sys.argv[1])
W.mkdir(parents=True, exist_ok=True)
t0 = time.time()
BANDS = ["ACCEPT", "GRAY", "REJECT", "SAME_SUPPLIER"]
SOURCES = [None, "RULES", "HUMAN", "CLAUDE", "JUDGE", "SCORER"]

conn = connect(timeout_s=1800)
cur = conn.cursor()
cur.execute(
    """SELECT m.product_id, m.cluster_id, p.supplier_id, COALESCE(g.group_id, p.supplier_id)
       FROM cluster_membership_v2 m JOIN products p USING (product_id)
       LEFT JOIN supplier_groups g ON g.supplier_id = p.supplier_id AND g.version = %s
       WHERE m.build_version = %s AND m.level = 'PRODUCT' ORDER BY m.product_id""", [SG, BUILD])
rows = cur.fetchall()
pids = np.array([r[0] for r in rows], dtype=np.int64)
cluster = np.array([r[1] for r in rows], dtype=np.int64)
supplier = np.array([-1 if r[2] is None else r[2] for r in rows], dtype=np.int64)
ident = np.array([-1 if r[3] is None else r[3] for r in rows], dtype=np.int64)
del rows
np.savez(W / "nodos.npz", pids=pids, cluster=cluster, supplier=supplier, ident=ident)
print(f"nodos {len(pids):,} ({time.time() - t0:.0f} s)", flush=True)


def node(ids):
    ids = np.asarray(ids, dtype=np.int64)
    pos = np.clip(np.searchsorted(pids, ids), 0, len(pids) - 1)
    return np.where(pids[pos] == ids, pos, -1)


def fetch(sql, params, conv, chunk=500_000):
    """Cursor de servidor por trozos: nunca más de ``chunk`` tuplas en memoria."""
    c = conn.cursor(name=f"c{int(time.time() * 1000)}")
    c.itersize = chunk
    c.execute(sql, params)
    parts = []
    while True:
        rows = c.fetchmany(chunk)
        if not rows:
            break
        parts.append(conv(rows))
        print(f"  … {sum(len(p[0]) for p in parts):,} filas ({time.time() - t0:.0f} s)", flush=True)
    c.close()
    if not parts:
        return None
    return [np.concatenate([p[i] for p in parts]) for i in range(len(parts[0]))]


def enc(values, vocab):
    idx = {v: i for i, v in enumerate(vocab)}
    return np.array([idx.get(v, -1) for v in values], dtype=np.int16)


# --- aristas (ACCEPT, SAME_SUPPLIER), vetos y pares etiquetados ----------------------------------------------------
REASONS: list = []


def conv_dec(rows):
    for r in rows:
        if r[4] not in REASONS:
            REASONS.append(r[4])
    return (node([r[0] for r in rows]), node([r[1] for r in rows]),
            enc([r[2] for r in rows], BANDS), enc([r[3] for r in rows], BANDS), enc([r[4] for r in rows], REASONS),
            np.array([np.nan if r[5] is None else r[5] for r in rows], dtype=np.float64),
            np.array([0.0 if r[6] is None else r[6] for r in rows], dtype=np.float64),
            np.array([bool(r[7]) for r in rows]), np.array([bool(r[8]) for r in rows]),
            np.array([np.nan if r[9] is None else r[9] for r in rows], dtype=np.float64),
            enc([r[10] for r in rows], SOURCES))


dec = fetch(
    """SELECT pid_a, pid_b, band, band_initial, reason, fused, edge_weight, veto, same_supplier, p_same, band_source
       FROM pair_decisions WHERE build_version = %s
         AND (band IN ('ACCEPT', 'SAME_SUPPLIER') OR veto OR band_source IN ('HUMAN', 'CLAUDE'))""", [BUILD], conv_dec)
names = ["na", "nb", "band", "band_initial", "reason", "fused", "weight", "veto", "same_supplier", "p_same", "source"]
np.savez(W / "decisiones.npz", **dict(zip(names, dec)), reasons=np.array(REASONS, dtype=object))
print(f"decisiones {len(dec[0]):,} ({time.time() - t0:.0f} s)", flush=True)

# --- demás pares observados (REJECT / GRAY sin veto ni etiqueta): solo para las variantes «observadas» -------------
OREASONS: list = []


def conv_obs(rows):
    for r in rows:
        if r[3] not in OREASONS:
            OREASONS.append(r[3])
    return (node([r[0] for r in rows]).astype(np.int32), node([r[1] for r in rows]).astype(np.int32),
            enc([r[2] for r in rows], BANDS), enc([r[3] for r in rows], OREASONS),
            np.array([np.nan if r[4] is None else r[4] for r in rows], dtype=np.float32),
            np.array([bool(r[5]) for r in rows]))


obs = fetch(
    """SELECT pid_a, pid_b, band, reason, p_same, same_supplier FROM pair_decisions WHERE build_version = %s
         AND band IN ('REJECT', 'GRAY') AND NOT veto AND (band_source IS NULL OR band_source NOT IN ('HUMAN', 'CLAUDE'))""",
    [BUILD], conv_obs, chunk=1_000_000)
np.savez(W / "observados.npz", na=obs[0], nb=obs[1], band=obs[2], reason=obs[3], p_same=obs[4], same_supplier=obs[5],
         reasons=np.array(OREASONS, dtype=object))
conn.rollback()
info = {"build": BUILD, "nodes": int(len(pids)), "decisions": int(len(dec[0])), "observed_other": int(len(obs[0])),
        "reasons": REASONS, "observed_reasons": OREASONS, "seconds": round(time.time() - t0, 1)}
(W / "carga.json").write_text(json.dumps(info, indent=1), encoding="utf-8")
print(json.dumps(info, indent=1))
