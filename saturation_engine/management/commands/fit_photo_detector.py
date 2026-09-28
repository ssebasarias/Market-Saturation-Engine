"""Ajusta un detector de foto válida (H-537, D-545 propuesta) y lo escribe en ``services/photo_detectors/<versión>.json``.

    .venv/Scripts/python.exe manage.py fit_photo_detector --detector foto-siglip-lr-v1 \\
        --prompts saturation_engine/services/photo_detectors/prompts/prompts-v1.json \\
        --labels docs/evidencia/foto-valida/etiquetas-imagenes.csv --sources annot,rand,strat --text-dtype bfloat16

1. Embeddings de texto SigLIP de las frases (``--prompts``: lista de ``[clase, frase]``; clase ``product`` = foto del
   producto, cualquier otra = no lo es). Necesita ``torch``/``transformers`` (el venv del vectorizador), en CPU; o
   ``--text-embeddings`` con un ``.npz`` ya calculado (``emb``, ``texts``).
2. Coseno de cada imagen etiquetada (``--labels``: CSV con ``image_id``, ``label`` P/N, ``source``) con cada frase, en
   PostgreSQL sobre ``image_embeddings`` (solo lectura).
3. Regresión logística (L2, ``--C``, clases balanceadas) sobre ``exp(logit_scale) · coseno``, validación cruzada por
   producto (``--folds``) y colapso a un vector: ``v = scale · Σ w_k t_k``, ``b`` = intercepto.

No escribe en la BD. El JSON lleva las frases, los pesos, el umbral (``--threshold``), las métricas fuera de muestra y
el vector ``direction`` (1152 números) que ``mark_photo_content`` aplica.
"""

from __future__ import annotations

import csv
import datetime as dt
import hashlib
import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import connection

from saturation_engine.services import photo_content as pc

DEFAULT_PROMPTS = pc.DETECTOR_DIR / "prompts" / "prompts-v1.json"
DEFAULT_EMBEDDING_MODEL = "siglip-so400m-patch14-384-fp16-v1"


def image_similarities(image_ids: list[int], text_emb, model_version: str) -> dict[int, tuple[int, list[float]]]:
    """``{image_id: (product_id, [cos with each text])}`` for the ids with an embedding of ``model_version``."""
    lits = [pc.vector_literal(t) for t in text_emb]
    cols = ", ".join("-(e.embedding_visual <#> %s::vector)" for _ in lits)
    out: dict[int, tuple[int, list[float]]] = {}
    with connection.cursor() as cur:
        for k in range(0, len(image_ids), 2000):
            cur.execute(f"SELECT e.image_id, e.product_id, {cols} FROM image_embeddings e "
                        f"WHERE e.image_id = ANY(%s) AND e.model_version = %s AND e.embedding_visual IS NOT NULL",
                        [*lits, image_ids[k:k + 2000], model_version])
            for r in cur.fetchall():
                out[int(r[0])] = (int(r[1]), [float(x) for x in r[2:]])
    return out


def confusion(scores, y, threshold: float) -> dict:
    tp = int(sum(1 for s, t in zip(scores, y) if s >= threshold and t))
    fp = int(sum(1 for s, t in zip(scores, y) if s >= threshold and not t))
    fn = int(sum(1 for s, t in zip(scores, y) if s < threshold and t))
    tn = len(y) - tp - fp - fn
    return {"tp": tp, "fp": fp, "fn": fn, "tn": tn,
            "precision": round(tp / (tp + fp), 4) if tp + fp else None,
            "recall": round(tp / (tp + fn), 4) if tp + fn else None}


class Command(BaseCommand):
    help = "Ajusta el detector de foto válida (SigLIP texto-imagen + regresión logística) y escribe su JSON"

    def add_arguments(self, parser):
        parser.add_argument("--detector", required=True, help="nombre del detector (p. ej. foto-siglip-lr-v1)")
        parser.add_argument("--prompts", default=str(DEFAULT_PROMPTS), help="JSON con [clase, frase]")
        parser.add_argument("--labels", required=True, help="CSV con image_id, label (P/N), source")
        parser.add_argument("--sources", default=None, help="fuentes del CSV a usar, separadas por coma (default todas)")
        parser.add_argument("--embedding-model-version", default=DEFAULT_EMBEDDING_MODEL)
        parser.add_argument("--text-dtype", choices=["float32", "bfloat16"], default="float32",
                            help="precisión de la torre de texto en CPU (float32 ≈ 1.8 GB; bfloat16 ≈ 0.9 GB)")
        parser.add_argument("--text-embeddings", default=None, help=".npz con emb/texts ya calculados (sin torch)")
        parser.add_argument("--save-text-embeddings", default=None, help="guardar los embeddings de texto aquí")
        parser.add_argument("--C", type=float, default=0.1, help="inverso de la regularización L2 (default 0.1)")
        parser.add_argument("--threshold", type=float, default=2.0, help="score >= umbral = no es foto del producto")
        parser.add_argument("--folds", type=int, default=5, help="pliegues de la validación cruzada por producto")
        parser.add_argument("--out", default=None, help="ruta del JSON (default photo_detectors/<versión>.json)")

    def handle(self, *args, **o):
        import numpy as np
        from sklearn.linear_model import LogisticRegression
        from sklearn.metrics import roc_auc_score
        from sklearn.model_selection import GroupKFold

        prompts = json.loads(Path(o["prompts"]).read_text(encoding="utf-8"))
        classes = [str(p[0]) for p in prompts]
        texts = [str(p[1]) for p in prompts]
        if "product" not in classes or all(c == "product" for c in classes):
            raise CommandError("hacen falta frases de clase 'product' y de otras clases")

        from saturation_engine.services import photo_text_encoder as te

        npz = np.load(o["text_embeddings"]) if o["text_embeddings"] else None
        if npz is not None and "scale" in npz and "bias" in npz:  # saved with the embeddings (no checkpoint needed)
            scale, bias = float(npz["scale"]), float(npz["bias"])
        else:
            scale, bias = te.logit_params()
        if npz is not None:
            if [str(t) for t in npz["texts"]] != texts:
                raise CommandError("las frases del .npz no coinciden con --prompts")
            emb = npz["emb"].astype(np.float32)
            text_dtype = str(npz["dtype"]) if "dtype" in npz else "desconocido"
        else:
            self.stdout.write(f"Codificando {len(texts)} frases con la torre de texto ({o['text_dtype']}, CPU)…")
            emb = te.encode_texts(texts, dtype=o["text_dtype"])
            text_dtype = o["text_dtype"]
        if o["save_text_embeddings"]:
            np.savez(o["save_text_embeddings"], emb=emb, texts=np.array(texts), dtype=text_dtype, scale=scale,
                     bias=bias)

        sources = {s.strip() for s in o["sources"].split(",")} if o["sources"] else None
        labels: dict[int, bool] = {}
        raw = Path(o["labels"]).read_bytes()
        for r in csv.DictReader(raw.decode("utf-8").splitlines()):
            if r["label"] not in ("P", "N") or (sources and r.get("source") not in sources):
                continue
            labels[int(r["image_id"])] = r["label"] == "N"
        sims = image_similarities(sorted(labels), emb, o["embedding_model_version"])
        ids = sorted(sims)
        if not ids:
            raise CommandError("ninguna imagen etiquetada tiene embedding")
        X = np.array([sims[i][1] for i in ids], dtype=np.float64) * scale
        y = np.array([labels[i] for i in ids])
        groups = np.array([sims[i][0] for i in ids])
        self.stdout.write(f"{len(ids)} imágenes etiquetadas con embedding ({int(y.sum())} N, {int((~y).sum())} P); "
                          f"{len(labels) - len(ids)} sin embedding")

        oof = np.zeros(len(ids))
        for tr, te_idx in GroupKFold(n_splits=o["folds"]).split(X, y, groups):
            clf = LogisticRegression(C=o["C"], max_iter=10000, class_weight="balanced").fit(X[tr], y[tr])
            oof[te_idx] = clf.decision_function(X[te_idx])
        cv = {"folds": o["folds"], "grouped_by": "product_id", "auc": round(float(roc_auc_score(y, oof)), 4),
              "at_threshold": confusion(oof, y, o["threshold"])}
        clf = LogisticRegression(C=o["C"], max_iter=10000, class_weight="balanced").fit(X, y)
        w = clf.coef_[0]
        b = float(clf.intercept_[0])
        v = scale * (emb.astype(np.float64).T @ w)
        check = np.array([sims[i][1] for i in ids]) @ (w * scale) + b
        if not np.allclose(check, clf.decision_function(X), atol=1e-6):
            raise CommandError("el vector colapsado no reproduce la regresión")
        fit = {"at_threshold": confusion(clf.decision_function(X), y, o["threshold"])}

        det = pc.PhotoDetector(
            version=o["detector"], embedding_model_version=o["embedding_model_version"],
            direction=tuple(float(x) for x in v), intercept=b, threshold=float(o["threshold"]),
            prompts=tuple((c, t, round(float(wk), 6)) for c, t, wk in zip(classes, texts, w)),
            meta={"method": "logistic regression (L2, balanced) on exp(logit_scale)*cos(image, text) of SigLIP; "
                            "score = direction . image_embedding + intercept; score >= threshold = not a product photo",
                  "model": te.DEFAULT_MODEL, "text_dtype": text_dtype, "logit_scale": round(scale, 6),
                  "logit_bias": round(bias, 6), "C": o["C"],
                  "labels": {"file": Path(o["labels"]).as_posix(), "sha256": hashlib.sha256(raw).hexdigest(),
                             "sources": sorted(sources) if sources else "all", "n": len(ids),
                             "n_not_product": int(y.sum())},
                  "cv": cv, "in_sample": fit,
                  "fitted_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")})
        out = Path(o["out"]) if o["out"] else pc.DETECTOR_DIR / f"{o['detector']}.json"
        payload = det.to_dict()
        payload["direction"] = [float(f"{x:.9g}") for x in payload["direction"]]
        out.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        self.stdout.write(self.style.SUCCESS(
            f"{out}: AUC fuera de muestra {cv['auc']}; umbral {o['threshold']:g}: {cv['at_threshold']}"))
