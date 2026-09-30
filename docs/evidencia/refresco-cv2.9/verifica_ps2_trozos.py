"""Comprueba que las filas ps2 escritas por `score_candidate_pairs --chunk` (rama fix/refresco-scorer-memoria, H-621)
son las de una sola llamada a `score_pairs`: toma una muestra al azar de pares entre proveedores de rv2.4, los puntúa
de una vez con el modelo del checkout principal y compara `p_same` y `features_hash` con `pair_scores`. Solo lectura.

Se corre desde el worktree de la rama (su `load_pair_frame` lee por cursor de servidor):
    cd C:/Users/guerr/Documents/mse-wt-refresco-cv29 && py C:/Users/guerr/Documents/market-saturation-engine/docs/evidencia/refresco-cv2.9/verifica_ps2_trozos.py
"""
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.getcwd())
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
import django  # noqa: E402

django.setup()
from django.db import connection  # noqa: E402

from saturation_engine.services.pair_scorer import features as F  # noqa: E402
from saturation_engine.services.pair_scorer import predict as P  # noqa: E402

N = int(os.environ.get("N_MUESTRA", "200000"))
t0 = time.time()
scorer = P.Scorer.load("C:/Users/guerr/Documents/market-saturation-engine/models/pair_scorer/ps2")
pairs = F.load_pair_frame("rv2.4")
cross = np.flatnonzero(~pairs["same_supplier"].to_numpy(dtype=bool))
rng = np.random.default_rng(20260930)
idx = np.sort(rng.choice(cross, size=min(N, len(cross)), replace=False))
sub = pairs.iloc[idx].reset_index(drop=True)
del pairs
one = P.score_pairs(sub, F.load_product_table(), scorer)
with connection.cursor() as cur:
    cur.execute("""SELECT s.pid_a, s.pid_b, s.p_same, s.features_hash, s.pairs_build_version, s.model_sha1
                   FROM pair_scores s JOIN unnest(%s::bigint[], %s::bigint[]) AS u(a, b) ON s.pid_a = u.a AND s.pid_b = u.b
                   WHERE s.model_version = 'ps2'""", [one["pid_a"].tolist(), one["pid_b"].tolist()])
    rows = {(a, b): (p, h, pb, sha) for a, b, p, h, pb, sha in cur.fetchall()}
miss = 0
dmax = 0.0
hdiff = 0
for a, b, p, h in zip(one["pid_a"], one["pid_b"], one["p_same"], one["features_hash"]):
    r = rows.get((int(a), int(b)))
    if r is None:
        miss += 1
        continue
    dmax = max(dmax, abs(float(r[0]) - float(p)))
    hdiff += r[1] != h
builds = {r[2] for r in rows.values()}
shas = {r[3] for r in rows.values()}
print(f"muestra={len(one):,} de {len(cross):,} pares entre proveedores; en pair_scores={len(rows):,}; faltan={miss}")
print(f"max |p_same(BD) - p_same(una llamada)| = {dmax:.3e}; features_hash distintos = {hdiff}")
print(f"pairs_build_version={builds}; model_sha1={shas}; scorer.model_sha1={scorer.model_sha1}")
print(f"{time.time() - t0:.0f} s")
