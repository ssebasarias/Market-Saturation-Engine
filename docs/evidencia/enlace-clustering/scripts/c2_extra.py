"""Datos extra para medir las variantes (solo lectura): títulos del universo de cv2.8, entregables y candidatos de
winners_v2 de cv2.8 (su clúster, rank, entregable, listado representativo) y etiquetas de pair_labels (valor SAME /
VARIANT / DIFFERENT de las CLAUDE que cv2.8 usó).

Uso: py c2_extra.py <W>   → <W>/titulos.npz, <W>/ganadores.json, <W>/etiquetas.json
"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from db import BUILD, connect  # noqa: E402

W = Path(sys.argv[1])
z = np.load(W / "nodos.npz")
pids = z["pids"]
conn = connect(timeout_s=900)
cur = conn.cursor()
cur.execute("SELECT product_id, coalesce(title_clean, title, '') FROM products WHERE product_id = ANY(%s) "
            "ORDER BY product_id", [pids.tolist()])
rows = dict(cur.fetchall())
titles = np.array([rows.get(int(p), "") for p in pids.tolist()], dtype=object)
np.savez(W / "titulos.npz", titles=titles)
cur.execute(
    """SELECT w.cluster_id, w.rank_v2, w.is_deliverable, c.representative_product_id, c.n_suppliers, w.is_candidate
       FROM winners_v2 w JOIN clusters_v2 c ON c.cluster_id = w.cluster_id WHERE c.build_version = %s""", [BUILD])
cols = ["cluster_id", "rank_v2", "is_deliverable", "rep_pid", "n_suppliers", "is_candidate"]
win = [dict(zip(cols, r)) for r in cur.fetchall()]
(W / "ganadores.json").write_text(json.dumps(win, default=str), encoding="utf-8")
cur.execute("""SELECT pid_a, pid_b, label, source, labeled_by, created_at FROM pair_labels
               WHERE source IN ('HUMAN', 'CLAUDE') ORDER BY created_at""")
labs = [{"pid_a": r[0], "pid_b": r[1], "label": r[2], "source": r[3], "labeled_by": r[4], "created_at": str(r[5])}
        for r in cur.fetchall()]
(W / "etiquetas.json").write_text(json.dumps(labs), encoding="utf-8")
conn.rollback()
print(f"títulos {len(titles):,}; ganadores {len(win):,} (entregables {sum(1 for w in win if w['is_deliverable']):,});"
      f" etiquetas {len(labs):,}")
