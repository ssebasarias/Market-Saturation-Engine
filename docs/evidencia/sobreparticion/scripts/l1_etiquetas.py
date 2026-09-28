"""Etiquetas CLAUDE/HUMAN existentes con las señales del par: candidate_pairs rv2.3 (cosenos, puestos por carril,
carriles), decisión de cv2.8 (band_initial = solo señales, band final, motivo, p_same ps2) y pair_scores ps2.
Salida: etiquetas.json (una fila por par; si hay varias etiquetas del par gana la más reciente de mayor prioridad
HUMAN > CLAUDE). Solo lectura.
Uso: py l1_etiquetas.py <carpeta>
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from db import BUILD, PAIRS, SCORER, connect  # noqa: E402

WORK = Path(sys.argv[1])
conn = connect(timeout_s=300)
cur = conn.cursor()
cur.execute(
    """SELECT DISTINCT ON (LEAST(pid_a, pid_b), GREATEST(pid_a, pid_b))
              LEAST(pid_a, pid_b), GREATEST(pid_a, pid_b), label, source, labeled_by, origin, notes, created_at
       FROM pair_labels
       ORDER BY LEAST(pid_a, pid_b), GREATEST(pid_a, pid_b), (source = 'HUMAN') DESC, created_at DESC"""
)
labs = cur.fetchall()
A = [r[0] for r in labs]
B = [r[1] for r in labs]
cur.execute(
    """SELECT c.pid_a, c.pid_b, c.visual_cos, c.visual_max_img, c.title_cos_minilm, c.title_cos_bge,
              c.title_core_equal, c.token_jaccard, c.price_ratio, c.phash_min_hamming, c.lanes, c.lane_ranks,
              c.rank_visual, c.rank_title, c.mutual_visual, c.mutual_title, c.same_supplier
       FROM unnest(%s::bigint[], %s::bigint[]) AS u(a, b)
       JOIN candidate_pairs c ON c.pid_a = u.a AND c.pid_b = u.b AND c.build_version = %s""",
    [A, B, PAIRS],
)
cols = [d[0] for d in cur.description]
cp = {(r[0], r[1]): dict(zip(cols, r)) for r in cur.fetchall()}
cur.execute(
    """SELECT d.pid_a, d.pid_b, d.band_initial, d.band, d.reason, d.band_source, d.p_same
       FROM unnest(%s::bigint[], %s::bigint[]) AS u(a, b)
       JOIN pair_decisions d ON d.pid_a = u.a AND d.pid_b = u.b AND d.build_version = %s""",
    [A, B, BUILD],
)
pdx = {(r[0], r[1]): {"band_initial": r[2], "band": r[3], "reason": r[4], "band_source": r[5], "p_same_dec": r[6]}
       for r in cur.fetchall()}
cur.execute(
    """SELECT s.pid_a, s.pid_b, s.p_same FROM unnest(%s::bigint[], %s::bigint[]) AS u(a, b)
       JOIN pair_scores s ON s.pid_a = u.a AND s.pid_b = u.b AND s.model_version = %s""",
    [A, B, SCORER],
)
ps = {(r[0], r[1]): r[2] for r in cur.fetchall()}
conn.rollback()
out = []
for a, b, label, source, by, origin, notes, created in labs:
    k = (a, b)
    row = {"pid_a": a, "pid_b": b, "label": label, "source": source, "labeled_by": by, "origin": origin,
           "created_at": created.isoformat(), "in_cp": k in cp, "p_same_ps2": ps.get(k)}
    if k in cp:
        c = dict(cp[k])
        c.pop("pid_a"), c.pop("pid_b")
        row.update(c)
    row.update(pdx.get(k, {}))
    out.append(row)
(WORK / "etiquetas.json").write_text(json.dumps(out, ensure_ascii=False, default=str), encoding="utf-8")
from collections import Counter  # noqa: E402

print(len(out), "pares etiquetados;", sum(r["in_cp"] for r in out), "en", PAIRS, ";",
      sum(1 for r in out if "band" in r), "con decisión", BUILD)
print(Counter(r["label"] for r in out))
