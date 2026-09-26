"""Aristas ACCEPT de ``cv2.5`` por ``PHASH`` / ``VISUAL_HIGH`` con foto principal marcador: ¿en un lado o en los dos, y
el lado marcador tiene más fotos? (agente-bandas, H-363). Solo lectura (sesión ``READ ONLY``).

    py scripts/analysis/bandas_marcador_lados.py --build cv2.5 [--sample-out docs/evidencia/bands-v3/marcador-un-lado.csv]
"""

from __future__ import annotations

import argparse
import os
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
import django  # noqa: E402

django.setup()
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from django.db import connection  # noqa: E402

from saturation_engine.services.clustering_v2 import data  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", default="cv2.5")
    ap.add_argument("--created-before", default="2026-09-25T15:00:00-05:00")
    ap.add_argument("--sample-out", default=None)
    args = ap.parse_args()
    with connection.cursor() as cur:
        cur.execute("SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY")
    cat = data.load_catalog(created_before=datetime.fromisoformat(args.created_before))
    data.attach_placeholder_images(cat)
    with connection.cursor() as cur:
        cur.execute("""SELECT d.pid_a, d.pid_b, d.reason, d.p_same, c.visual_cos, c.phash_min_hamming
                       FROM pair_decisions d JOIN candidate_pairs c ON c.pid_a = d.pid_a AND c.pid_b = d.pid_b
                       WHERE d.build_version = %s AND d.band = 'ACCEPT' AND NOT d.same_supplier
                         AND d.reason IN ('PHASH', 'VISUAL_HIGH') AND d.band_source = 'RULES'""", [args.build])
        df = pd.DataFrame(cur.fetchall(), columns=["pid_a", "pid_b", "reason", "p_same", "visual_cos", "phash"])
    na, nb = cat.node_of(df["pid_a"].to_numpy()), cat.node_of(df["pid_b"].to_numpy())
    ok = (na >= 0) & (nb >= 0)
    df, na, nb = df[ok].reset_index(drop=True), na[ok], nb[ok]
    ma, mb = cat.placeholder_image[na], cat.placeholder_image[nb]
    df["marker_a"], df["marker_b"] = ma, mb
    df["n_img_a"], df["n_img_b"] = cat.n_images[na], cat.n_images[nb]
    both = ma & mb
    one = ma ^ mb
    print(f"aristas PHASH/VISUAL_HIGH de reglas: {len(df):,}; con marcador en los dos lados: {int(both.sum()):,}; "
          f"en un lado: {int(one.sum()):,}")
    for reason, g in df[both | one].groupby("reason"):
        b = (g["marker_a"] & g["marker_b"]).sum()
        print(f"  {reason}: dos lados {int(b):,}, un lado {len(g) - int(b):,}")
    m_img = np.where(ma & ~mb, df["n_img_a"], np.where(mb & ~ma, df["n_img_b"], -1))
    print("un lado: fotos del lado marcador", dict(sorted(Counter(np.clip(m_img[one], 0, 5).tolist()).items())),
          "(5 = 5 o más)")
    if args.sample_out:
        sub = df[one].sample(n=min(24, int(one.sum())), random_state=3)
        sub.to_csv(args.sample_out, index=False)
        print(f"muestra -> {args.sample_out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
