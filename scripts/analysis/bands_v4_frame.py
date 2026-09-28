"""Tabla de los pares con etiqueta CLAUDE y todas sus señales, para el diagnóstico de ``bands-v4`` (agente-bandas-2).

    py scripts/analysis/bands_v4_frame.py --build cv2.7 --out docs/evidencia/bands-v4/etiquetas-senales.csv

Solo lectura (sesión ``READ ONLY``). Una fila por par etiquetado (la etiqueta CLAUDE más reciente) con:

* señales de ``candidate_pairs`` (visual, ``visual_max_img``, MiniLM, bge-m3, Jaccard, pHash, precio, mutualidad,
  rangos, carriles);
* decisión del build (banda, motivo, fuente, ``p_same`` guardado) y ``p_same`` de ``ps2`` en ``pair_scores``;
* ``p_eval``: el ``p_same`` de ``ps2`` que se puede usar para medir sin circularidad: el **fuera de fold** de
  ``docs/evidencia/calibracion/scorer-cv-oof.csv`` (columna ``p_ps2-w1``) para b01–b02 (``ps2`` se entrenó con ellas)
  y el guardado para b03–b06 (``ps2`` no las vio: se creó el 2026-09-25 08:59);
* producto: títulos, ``title_core``, precios, proveedor, categorías del marketplace, concepto (``product_concepts``:
  dominio, tipo de objeto, concepto, combo);
* contexto de catálogo de las bandas: frecuencia del ``title_core``, conflicto de códigos de modelo, señal de paquete,
  foto principal marcador (``image_duplicates.placeholder_main_images``, sin la regla de 3 KB) y el pHash de la foto
  principal de cada lado;
* regla de las señales con ``bands-v1`` (como el informe de precisión), ``bands-v3`` (la vigente) y ``bands-v4``
  (propuesta D-380; señales de combo y réplica de ``bands.combo_signal`` / ``replica_signal``).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
import django  # noqa: E402

django.setup()
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from django.db import connection  # noqa: E402

from saturation_engine.services import image_duplicates as dup  # noqa: E402
from saturation_engine.services import label_calibration as lcal  # noqa: E402
from saturation_engine.services.claude_labels import categories_of  # noqa: E402
from saturation_engine.services.clustering_v2 import bands as bd  # noqa: E402
from saturation_engine.services.clustering_v2.config import BANDS_V1, BANDS_V3, BANDS_V4  # noqa: E402

BATCHES = ROOT / "docs" / "evidencia" / "etiquetas-claude" / "batches"
OOF = ROOT / "docs" / "evidencia" / "calibracion" / "scorer-cv-oof.csv"


def q(sql: str, params=None) -> list[tuple]:
    with connection.cursor() as cur:
        cur.execute(sql, params or [])
        return cur.fetchall()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--build", default="cv2.7")
    ap.add_argument("--scorer", default="ps2")
    ap.add_argument("--out", default=str(ROOT / "docs" / "evidencia" / "bands-v4" / "etiquetas-senales.csv"))
    args = ap.parse_args()
    with connection.cursor() as cur:
        cur.execute("SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY")

    df = lcal.load_full_frame(args.build, [args.scorer], batches_dir=BATCHES)
    pcol = f"p_{args.scorer}"
    # extra candidate_pairs columns (the frame of label_calibration has the band signals only)
    rows = q(
        """SELECT c.pid_a, c.pid_b, c.visual_max_img, c.mutual_visual, c.mutual_title, c.rank_visual, c.rank_title,
                  jsonb_array_length(COALESCE(c.lanes, '[]'::jsonb))
           FROM unnest(%s::bigint[], %s::bigint[]) AS s(a, b)
           JOIN candidate_pairs c ON c.pid_a = s.a AND c.pid_b = s.b""",
        [df["pid_a"].astype("int64").tolist(), df["pid_b"].astype("int64").tolist()],
    )
    extra = pd.DataFrame(rows, columns=["pid_a", "pid_b", "visual_max_img", "mutual_visual", "mutual_title",
                                        "rank_visual", "rank_title", "n_lanes"])
    df = df.merge(extra, on=["pid_a", "pid_b"], how="left")

    # out-of-fold p of ps2 for b01-b02 (ps2 was trained on them)
    oof = pd.read_csv(OOF)[["pid_a", "pid_b", "p_ps2-w1"]].rename(columns={"p_ps2-w1": "p_oof"})
    df = df.merge(oof, on=["pid_a", "pid_b"], how="left")
    df["p_eval"] = np.where(df["p_oof"].notna(), df["p_oof"], df[pcol])
    df["p_eval_src"] = np.where(df["p_oof"].notna(), "oof", np.where(df[pcol].notna(), "guardado", "sin_p"))

    # products: categories, concepts, title_core frequency, main photo pHash
    pids = sorted(set(df["pid_a"].astype(int)) | set(df["pid_b"].astype(int)))
    cats = {int(p): categories_of(c) for p, c in q(
        "SELECT product_id, raw_data -> 'categories' FROM products WHERE product_id = ANY(%s)", [pids])}
    conc = {int(r[0]): r[1:] for r in q(
        """SELECT product_id, dominio_uso, tipo_objeto, concepto, es_combo, concept_key
           FROM product_concepts WHERE product_id = ANY(%s)""", [pids])}
    cores = sorted({c for c in pd.concat([df["title_core_a"], df["title_core_b"]]).dropna() if c})
    freq = dict(q("""SELECT title_core, count(*) FROM products
                     WHERE title_core = ANY(%s) AND is_active AND listing_kind = 'PRODUCT' GROUP BY 1""", [cores]))
    mains = {int(r[0]): r[1:] for r in q(
        """SELECT DISTINCT ON (pi.product_id) pi.product_id, pi.url, ih.phash
           FROM product_images pi LEFT JOIN image_hashes ih ON ih.image_id = pi.id AND ih.status = 'OK'
           WHERE pi.product_id = ANY(%s) ORDER BY pi.product_id, pi.is_main DESC, pi.position""", [pids])}
    marker = dup.placeholder_main_images(pids, small_files=False)
    for s in ("a", "b"):
        p = df[f"pid_{s}"].astype(int)
        df[f"cats_{s}"] = [json.dumps(cats.get(x, []), ensure_ascii=False) for x in p]
        df[f"dominio_{s}"] = [conc.get(x, (None,) * 5)[0] for x in p]
        df[f"tipo_{s}"] = [conc.get(x, (None,) * 5)[1] for x in p]
        df[f"concepto_{s}"] = [conc.get(x, (None,) * 5)[2] for x in p]
        df[f"combo_{s}"] = [conc.get(x, (None,) * 5)[3] for x in p]
        df[f"concept_key_{s}"] = [conc.get(x, (None,) * 5)[4] for x in p]
        df[f"core_freq_{s}"] = [freq.get(c, 0) if c else 0 for c in df[f"title_core_{s}"]]
        df[f"main_url_{s}"] = [mains.get(x, (None, None))[0] for x in p]
        df[f"main_phash_{s}"] = [mains.get(x, (None, None))[1] for x in p]
        df[f"marker_{s}"] = [marker.get(x) for x in p]
        df[f"pack_{s}"] = [bd.pack_signal(t) for t in df[f"title_{s}"]]
        df[f"combo_{s}_sig"] = [bd.combo_signal(t) for t in df[f"title_{s}"]]
        df[f"replica_{s}_sig"] = [bd.replica_signal(t) for t in df[f"title_{s}"]]
    ca = [set(json.loads(x)) for x in df["cats_a"]]
    cb = [set(json.loads(x)) for x in df["cats_b"]]
    df["cat_overlap"] = [len(a & b) / len(a | b) if (a | b) else np.nan for a, b in zip(ca, cb)]
    df["cat_first_equal"] = [
        (json.loads(x)[:1] == json.loads(y)[:1]) if json.loads(x) and json.loads(y) else np.nan
        for x, y in zip(df["cats_a"], df["cats_b"])]
    df["dominio_equal"] = np.where(df["dominio_a"].notna() & df["dominio_b"].notna(),
                                   df["dominio_a"] == df["dominio_b"], np.nan)
    df["concept_key_equal"] = np.where(df["concept_key_a"].notna() & df["concept_key_b"].notna(),
                                       df["concept_key_a"] == df["concept_key_b"], np.nan)
    df["title_core_freq"] = np.maximum(df["core_freq_a"], df["core_freq_b"])
    df["both_have_image"] = (df["has_image_a"] & df["has_image_b"]).astype(int)
    df["model_conflict"] = [bd.codes_conflict(bd.model_codes(a), bd.model_codes(b))
                            for a, b in zip(df["title_a"], df["title_b"])]
    df["pack_signal"] = df["pack_a"] | df["pack_b"]
    df["combo_signal"] = df["combo_a_sig"] | df["combo_b_sig"]  # bands-v4 (D-380)
    df["replica_signal"] = df["replica_a_sig"] | df["replica_b_sig"]
    df["placeholder_photo"] = (df["marker_a"].notna() | df["marker_b"].notna()).astype(int)

    # rule bands (signals only): bands-v1 as the precision report, bands-v3 as the build
    ok = df["in_candidates"].fillna(False).to_numpy(dtype=bool)
    for name, cfg in (("v1", BANDS_V1), ("v3", BANDS_V3), ("v4", BANDS_V4)):
        band = np.full(len(df), None, dtype=object)
        reason = np.full(len(df), None, dtype=object)
        if ok.any():
            b, r = lcal.rule_bands(df[ok], cfg)
            band[ok], reason[ok] = b, r
        df[f"rule_band_{name}"], df[f"rule_reason_{name}"] = band, reason

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    keep = [c for c in df.columns if c not in ("notes",)] + ["notes"]
    df[keep].to_csv(out, index=False, encoding="utf-8")
    print(f"{len(df)} pares -> {out}")
    print("lotes:", df["batch"].value_counts().sort_index().to_dict())
    print("regla v1:", df["rule_reason_v1"].value_counts().to_dict())
    print("p_eval:", df["p_eval_src"].value_counts().to_dict())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
