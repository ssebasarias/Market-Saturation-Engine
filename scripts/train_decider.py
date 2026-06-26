"""
train_decider.py — Management command que entrena el Decider (LightGBM).

Uso:
    docker exec mse_backend python backend/manage.py train_decider
    docker exec mse_backend python backend/manage.py train_decider \\
        --dataset /app/datasets/decider_dataset_v1.csv \\
        --output-dir /app/models/decider

Pipeline:
    1. Carga el dataset (CSV o parquet) y separa X (22 features) / y (is_match).
    2. Excluye pares triviales (provider_same == 1) por seguridad.
    3. Split train/val 80/20 estratificado por is_match.
    4. Entrena LightGBM con class_weight='balanced' + regularización fuerte
       (dataset chico → evitar overfit).
    5. Evalúa sobre val: F1 macro, precision@recall=0.95, matriz de confusión,
       feature_importances top-10.
    6. ENTRENA UNA VARIANTE SIN `title_lexical_similarity` (y sin
       text_embedding_cosine) para medir el poder discriminativo REAL sin la
       feature que define la etiqueta (análisis de label leakage).
    7. Persiste el .pkl (joblib) versionado y registra fila en
       DeciderModelVersion. Marca is_active=True si mejora el F1 macro previo.

Flags:
    --dataset       Ruta del dataset. Default: /app/datasets/decider_dataset_v1.csv
    --output-dir    Carpeta de artefactos .pkl. Default: /app/models/decider
    --test-size     Fracción de validación. Default: 0.2
    --seed          Semilla. Default: 42
    --no-register   No escribir en DeciderModelVersion (solo reportar).
    --no-leakage-variant  Saltar la variante sin title_lexical_similarity.
"""
from __future__ import annotations

import json
import logging
import os
from datetime import datetime, timezone

from django.core.management.base import BaseCommand, CommandError

logger = logging.getLogger(__name__)

DEFAULT_DATASET = "/app/datasets/decider_dataset_v1.csv"
DEFAULT_OUTPUT_DIR = "/app/models/decider"

# Importar el contrato de columnas desde el predictor (única fuente de verdad).
from saturation_engine.services.decider_predictor import FEATURE_COLUMNS

# Columnas que NO son features (etiqueta + metadata del par).
NON_FEATURE_COLS = {"is_match", "product_id_a", "product_id_b", "source", "generated_at"}

# Feature que define la etiqueta de los positivos title_exact → sospecha de fuga.
LEAKAGE_FEATURE = "title_lexical_similarity"
# Feature actualmente muerta (0.0 en todo el dataset por falta de upstream).
DEAD_TEXT_FEATURE = "text_embedding_cosine"


class Command(BaseCommand):
    help = "Entrena el Decider (LightGBM), evalúa, analiza leakage y registra la versión."

    def add_arguments(self, parser):
        parser.add_argument("--dataset", type=str, default=DEFAULT_DATASET)
        parser.add_argument("--output-dir", type=str, default=DEFAULT_OUTPUT_DIR)
        parser.add_argument("--test-size", type=float, default=0.2)
        parser.add_argument("--seed", type=int, default=42)
        parser.add_argument("--no-register", action="store_true")
        parser.add_argument("--no-leakage-variant", action="store_true")

    # ------------------------------------------------------------------
    def handle(self, *args, **opt):
        try:
            import numpy as np
            import pandas as pd
            import joblib
            import lightgbm as lgb
            from sklearn.model_selection import train_test_split
            from sklearn.metrics import (
                f1_score, confusion_matrix, classification_report,
                precision_recall_curve,
            )
        except ImportError as e:
            raise CommandError(
                f"Dependencia de ML faltante: {e}. Requiere lightgbm + libgomp1 "
                f"(OpenMP runtime del sistema), joblib, scikit-learn, pandas."
            )

        ds_path = opt["dataset"]
        out_dir = opt["output_dir"]
        test_size = opt["test_size"]
        seed = opt["seed"]

        self.stdout.write(f"[train_decider] dataset={ds_path} seed={seed} test_size={test_size}")

        # --- 1. Cargar dataset ---
        df = self._load_dataset(ds_path, pd)
        self.stdout.write(f"  Filas cargadas: {len(df)}  columnas: {len(df.columns)}")

        # --- 2. Excluir triviales (mismo proveedor) ---
        if "provider_same" in df.columns:
            n_before = len(df)
            df = df[df["provider_same"] != 1].copy()
            if len(df) != n_before:
                self.stdout.write(f"  Excluidos {n_before - len(df)} pares provider_same==1")

        if df.empty:
            raise CommandError("Dataset vacío tras filtrar triviales.")

        # Validar columnas de features
        missing = [c for c in FEATURE_COLUMNS if c not in df.columns]
        if missing:
            raise CommandError(f"Faltan columnas de features en el dataset: {missing}")
        if "is_match" not in df.columns:
            raise CommandError("Falta la columna 'is_match' (etiqueta).")

        y = df["is_match"].astype(int).values
        class_counts = {int(k): int(v) for k, v in zip(*np.unique(y, return_counts=True))}
        self.stdout.write(f"  Distribución de clases: {class_counts}")
        if len(class_counts) < 2:
            raise CommandError("El dataset tiene una sola clase; no se puede entrenar.")

        # --- 3. Entrenar modelo COMPLETO ---
        self.stdout.write(self.style.MIGRATE_HEADING("\n=== MODELO COMPLETO (22 features) ==="))
        full = self._train_and_eval(
            df, FEATURE_COLUMNS, y, test_size, seed,
            lgb, np, train_test_split, f1_score, confusion_matrix,
            classification_report, precision_recall_curve,
            label="full",
        )
        self._print_eval(full)

        # --- 4. Variante de control SIN la feature filtrada ---
        leakage_variant = None
        if not opt["no_leakage_variant"]:
            control_cols = [
                c for c in FEATURE_COLUMNS
                if c not in (LEAKAGE_FEATURE, DEAD_TEXT_FEATURE)
            ]
            self.stdout.write(self.style.MIGRATE_HEADING(
                f"\n=== VARIANTE CONTROL (sin '{LEAKAGE_FEATURE}' y sin '{DEAD_TEXT_FEATURE}') "
                f"— {len(control_cols)} features ==="
            ))
            leakage_variant = self._train_and_eval(
                df, control_cols, y, test_size, seed,
                lgb, np, train_test_split, f1_score, confusion_matrix,
                classification_report, precision_recall_curve,
                label="control_no_title",
            )
            self._print_eval(leakage_variant)
            self._print_leakage_analysis(full, leakage_variant)

        # --- 5. Persistir el .pkl del modelo COMPLETO (es el que sirve) ---
        os.makedirs(out_dir, exist_ok=True)
        ts = datetime.now(timezone.utc)
        version_tag = ts.strftime("%Y%m%d_%H%M%S")
        pkl_path = os.path.join(out_dir, f"decider_{version_tag}.pkl")

        payload = {
            "model": full["model"],
            "feature_columns": FEATURE_COLUMNS,
            "version_id": None,  # se setea tras registrar
            "trained_at": ts.isoformat(),
            "metadata": {
                "dataset_path": ds_path,
                "dataset_size": int(len(df)),
                "class_counts": class_counts,
                "f1_macro": full["f1_macro"],
                "precision_at_recall_95": full["precision_at_recall_95"],
            },
        }
        joblib.dump(payload, pkl_path)
        self.stdout.write(self.style.SUCCESS(f"\n  Artefacto .pkl: {pkl_path}"))

        # --- 6. Registrar en DeciderModelVersion ---
        if opt["no_register"]:
            self.stdout.write(self.style.WARNING("  --no-register: no se escribió en DeciderModelVersion."))
            return

        self._register(
            full=full,
            leakage_variant=leakage_variant,
            pkl_path=pkl_path,
            ds_path=ds_path,
            dataset_size=len(df),
            class_counts=class_counts,
            seed=seed,
            test_size=test_size,
            joblib=joblib,
        )

    # ------------------------------------------------------------------
    def _load_dataset(self, path, pd):
        if not os.path.exists(path):
            # CSV/parquet fallback cruzado
            alt = path.replace(".parquet", ".csv") if path.endswith(".parquet") else path.replace(".csv", ".parquet")
            if os.path.exists(alt):
                path = alt
            else:
                raise CommandError(f"Dataset no encontrado: {path}")
        if path.endswith(".parquet"):
            try:
                return pd.read_parquet(path)
            except Exception as e:
                csv_alt = path.replace(".parquet", ".csv")
                if os.path.exists(csv_alt):
                    self.stdout.write(self.style.WARNING(f"  parquet falló ({e}); uso CSV {csv_alt}"))
                    return pd.read_csv(csv_alt)
                raise
        return pd.read_csv(path)

    # ------------------------------------------------------------------
    def _build_model(self, lgb, seed):
        """
        LightGBM regularizado para dataset chico (~250 filas).
        Hojas pocas + min_child fuerte + subsample + L1/L2 → control de overfit.
        class_weight='balanced' por decisión de claude-council/orquestador (NO SMOTE).
        """
        return lgb.LGBMClassifier(
            objective="binary",
            n_estimators=200,
            learning_rate=0.03,
            num_leaves=8,            # árbol poco profundo (dataset chico)
            max_depth=4,
            min_child_samples=10,    # no dividir hojas con < 10 muestras
            subsample=0.8,
            subsample_freq=1,
            colsample_bytree=0.8,
            reg_alpha=0.5,           # L1
            reg_lambda=1.0,          # L2
            class_weight="balanced",
            random_state=seed,
            n_jobs=1,
            verbose=-1,
        )

    def _train_and_eval(self, df, cols, y, test_size, seed,
                        lgb, np, train_test_split, f1_score, confusion_matrix,
                        classification_report, precision_recall_curve, label):
        X = df[cols].astype(float).values

        X_tr, X_val, y_tr, y_val = train_test_split(
            X, y, test_size=test_size, random_state=seed, stratify=y,
        )

        model = self._build_model(lgb, seed)
        model.fit(X_tr, y_tr)

        proba_val = model.predict_proba(X_val)
        classes = list(model.classes_)
        pos_idx = classes.index(1) if 1 in classes else len(classes) - 1
        p_val = proba_val[:, pos_idx]
        y_pred = (p_val >= 0.5).astype(int)

        f1_macro = float(f1_score(y_val, y_pred, average="macro", zero_division=0))
        f1_per_class = f1_score(y_val, y_pred, average=None, zero_division=0).tolist()
        cm = confusion_matrix(y_val, y_pred, labels=[0, 1]).tolist()
        report = classification_report(y_val, y_pred, zero_division=0, output_dict=True)

        # precision @ recall = 0.95: el threshold más alto cuyo recall >= 0.95,
        # y la precision en ese punto.
        prec_at_95 = self._precision_at_recall(
            y_val, p_val, target_recall=0.95, precision_recall_curve=precision_recall_curve, np=np,
        )

        # Feature importances (gain) ordenadas desc.
        importances = model.booster_.feature_importance(importance_type="gain")
        fi = sorted(
            ((c, float(g)) for c, g in zip(cols, importances)),
            key=lambda kv: kv[1], reverse=True,
        )

        return {
            "label": label,
            "model": model,
            "feature_columns": cols,
            "n_train": int(len(y_tr)),
            "n_val": int(len(y_val)),
            "f1_macro": f1_macro,
            "f1_per_class": f1_per_class,
            "confusion_matrix": cm,  # [[TN, FP], [FN, TP]]
            "precision_at_recall_95": prec_at_95,
            "classification_report": report,
            "feature_importances": fi,
        }

    @staticmethod
    def _precision_at_recall(y_true, scores, target_recall, precision_recall_curve, np):
        """Precision en el threshold de mayor precision cuyo recall >= target."""
        precision, recall, _ = precision_recall_curve(y_true, scores)
        # precision/recall tienen len = n_thresholds + 1; el último punto es recall=0.
        mask = recall >= target_recall
        if not mask.any():
            return None
        return float(np.max(precision[mask]))

    # ------------------------------------------------------------------
    def _print_eval(self, ev):
        self.stdout.write(f"  [{ev['label']}] train={ev['n_train']} val={ev['n_val']}")
        self.stdout.write(f"  F1 macro: {ev['f1_macro']:.4f}  | F1 por clase [neg,pos]: "
                          f"{[round(x,4) for x in ev['f1_per_class']]}")
        p95 = ev["precision_at_recall_95"]
        self.stdout.write(f"  precision@recall>=0.95: {('%.4f' % p95) if p95 is not None else 'N/A (recall 0.95 inalcanzable)'}")
        cm = ev["confusion_matrix"]
        self.stdout.write("  Matriz de confusión (filas=real, cols=pred) [0,1]:")
        self.stdout.write(f"      real=0 → pred[0,1] = {cm[0]}   (TN={cm[0][0]}, FP={cm[0][1]})")
        self.stdout.write(f"      real=1 → pred[0,1] = {cm[1]}   (FN={cm[1][0]}, TP={cm[1][1]})")
        self.stdout.write("  Feature importances (gain) top-10:")
        for c, g in ev["feature_importances"][:10]:
            self.stdout.write(f"      {c:<34} {g:>12.2f}")

    def _print_leakage_analysis(self, full, control):
        self.stdout.write(self.style.MIGRATE_HEADING("\n=== ANÁLISIS DE LABEL LEAKAGE ==="))
        top_full = full["feature_importances"][0] if full["feature_importances"] else ("?", 0)
        total_gain = sum(g for _, g in full["feature_importances"]) or 1.0
        title_gain = dict(full["feature_importances"]).get(LEAKAGE_FEATURE, 0.0)
        share = 100.0 * title_gain / total_gain
        self.stdout.write(f"  Top feature del modelo completo: '{top_full[0]}' (gain={top_full[1]:.1f})")
        self.stdout.write(f"  '{LEAKAGE_FEATURE}' aporta {share:.1f}% del gain total del modelo completo.")
        self.stdout.write(f"  F1 macro completo:  {full['f1_macro']:.4f}")
        self.stdout.write(f"  F1 macro control:   {control['f1_macro']:.4f}  (sin la feature filtrada)")
        drop = full["f1_macro"] - control["f1_macro"]
        self.stdout.write(f"  Caída de F1 al quitar la feature: {drop:.4f}")
        if top_full[0] == LEAKAGE_FEATURE or share > 50.0:
            self.stdout.write(self.style.WARNING(
                "  → FUGA CONFIRMADA: la etiqueta se aprende vía la feature que la define."
            ))

    # ------------------------------------------------------------------
    def _register(self, full, leakage_variant, pkl_path, ds_path, dataset_size,
                  class_counts, seed, test_size, joblib):
        from saturation_engine.models import DeciderModelVersion
        from django.db import transaction

        hyperparams = full["model"].get_params()
        # Limpiar valores no serializables a JSON.
        hyperparams = {k: (v if isinstance(v, (int, float, str, bool, type(None))) else str(v))
                       for k, v in hyperparams.items()}
        hyperparams["_split"] = {"test_size": test_size, "seed": seed, "stratified_by": "is_match"}

        fi_dict = {c: g for c, g in full["feature_importances"]}

        metrics_extra = {
            "f1_per_class_neg_pos": full["f1_per_class"],
            "confusion_matrix_rows_real_cols_pred": full["confusion_matrix"],
            "n_train": full["n_train"],
            "n_val": full["n_val"],
            "class_counts": class_counts,
        }
        if leakage_variant is not None:
            total_gain = sum(g for _, g in full["feature_importances"]) or 1.0
            title_gain = fi_dict.get(LEAKAGE_FEATURE, 0.0)
            metrics_extra["leakage_analysis"] = {
                "control_feature_columns": leakage_variant["feature_columns"],
                "control_f1_macro": leakage_variant["f1_macro"],
                "control_precision_at_recall_95": leakage_variant["precision_at_recall_95"],
                "control_confusion_matrix": leakage_variant["confusion_matrix"],
                "control_feature_importances_top10": leakage_variant["feature_importances"][:10],
                "title_feature_gain_share_pct": round(100.0 * title_gain / total_gain, 2),
                "f1_drop_when_removed": round(full["f1_macro"] - leakage_variant["f1_macro"], 4),
            }

        with transaction.atomic():
            # F1 previo de la versión activa (para decidir activación).
            prev_active = (
                DeciderModelVersion.objects.filter(is_active=True)
                .order_by("-trained_at").first()
            )
            prev_f1 = prev_active.f1_macro if prev_active and prev_active.f1_macro is not None else -1.0
            should_activate = full["f1_macro"] >= prev_f1

            row = DeciderModelVersion.objects.create(
                algorithm="lightgbm",
                dataset_path=ds_path,
                dataset_size=int(dataset_size),
                f1_macro=full["f1_macro"],
                precision_at_recall_95=full["precision_at_recall_95"],
                file_path=pkl_path,
                feature_importances=fi_dict,
                hyperparams=hyperparams,
                metrics_extra=metrics_extra,
                is_active=should_activate,
                notes=(
                    "Modelo auto-etiquetado por título (title_exact). Ver "
                    "metrics_extra.leakage_analysis para el poder discriminativo real."
                ),
            )

            if should_activate and prev_active is not None and prev_active.pk != row.pk:
                DeciderModelVersion.objects.filter(is_active=True).exclude(pk=row.pk).update(is_active=False)

        # Re-grabar el .pkl con el version_id ya asignado (para trazabilidad).
        try:
            payload = joblib.load(pkl_path)
            payload["version_id"] = row.version_id
            joblib.dump(payload, pkl_path)
        except Exception as e:
            logger.warning("No se pudo re-grabar version_id en el .pkl: %s", e)

        self.stdout.write(self.style.SUCCESS(
            f"\n  Registrado DeciderModelVersion#{row.version_id} "
            f"(is_active={row.is_active}, F1m={row.f1_macro:.4f})"
        ))
        if not should_activate:
            self.stdout.write(self.style.WARNING(
                f"  No se activó: F1 {full['f1_macro']:.4f} < F1 activo previo {prev_f1:.4f}."
            ))
