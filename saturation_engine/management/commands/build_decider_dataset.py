"""
build_decider_dataset.py — Management command para construir el dataset del Decider.

Uso:
    docker exec mse_backend python backend/manage.py build_decider_dataset
    docker exec mse_backend python backend/manage.py build_decider_dataset \\
        --output /app/datasets/decider_dataset_v1.parquet \\
        --max-pairs 10000

Descripción:
    1. Carga todos los datos relevantes de BD en bulk (sin N+1 queries):
       - Products (todos los activos con supplier)
       - ProductEmbedding (visual centroide) → dict product_id → vector
       - ImageEmbedding (por imagen) → dict product_id → lista de vectores
       - ProductCategory (categorías) → dict product_id → set de category_ids
       - (texto embeddings: no disponibles aún — se pasan vacíos, features = 0.0)
    2. Llama a `assemble_dataset` de `dataset_builder.py`.
    3. Escribe el resultado en parquet (preferido) o CSV (fallback si no hay pyarrow).

Flags:
    --output     Ruta de salida. Default: /app/datasets/decider_dataset_v1.parquet
    --max-pairs  Límite máximo de pares. Default: 50000
    --format     'parquet' (default) o 'csv' (forzar CSV)
"""
from __future__ import annotations

import os
import sys
import logging
from collections import defaultdict
from datetime import datetime, timezone

from django.core.management.base import BaseCommand, CommandError

logger = logging.getLogger(__name__)

DEFAULT_OUTPUT = "/app/datasets/decider_dataset_v1.parquet"
DEFAULT_MAX_PAIRS = 50_000


class Command(BaseCommand):
    help = "Construye el dataset del Decider (features + etiquetas) y lo escribe en parquet/CSV."

    def add_arguments(self, parser):
        parser.add_argument(
            "--output",
            type=str,
            default=DEFAULT_OUTPUT,
            help=f"Ruta de salida del dataset. Default: {DEFAULT_OUTPUT}",
        )
        parser.add_argument(
            "--max-pairs",
            type=int,
            default=DEFAULT_MAX_PAIRS,
            help=f"Número máximo de pares. Default: {DEFAULT_MAX_PAIRS}",
        )
        parser.add_argument(
            "--format",
            type=str,
            choices=["parquet", "csv"],
            default="parquet",
            help="Formato de salida: parquet (default) o csv.",
        )

    def handle(self, *args, **options):
        output_path = options["output"]
        max_pairs = options["max_pairs"]
        fmt = options["format"]

        self.stdout.write(f"[build_decider_dataset] Iniciando — max_pairs={max_pairs}, output={output_path}")

        # ------------------------------------------------------------------
        # 1. Crear directorio de salida si no existe
        # ------------------------------------------------------------------
        out_dir = os.path.dirname(output_path)
        if out_dir and not os.path.exists(out_dir):
            os.makedirs(out_dir, exist_ok=True)
            self.stdout.write(f"  Directorio creado: {out_dir}")

        # ------------------------------------------------------------------
        # 2. Cargar datos de BD en bulk (sin N+1)
        # ------------------------------------------------------------------
        self.stdout.write("  Cargando productos de BD...")
        products = self._load_products()
        self.stdout.write(f"  Productos cargados: {len(products)}")

        self.stdout.write("  Cargando embeddings visuales (centroide)...")
        visual_embeddings = self._load_visual_embeddings()
        self.stdout.write(f"  Embeddings visuales: {len(visual_embeddings)}")

        self.stdout.write("  Cargando embeddings por imagen...")
        image_embeddings = self._load_image_embeddings()
        self.stdout.write(f"  Productos con image embeddings: {len(image_embeddings)}")

        self.stdout.write("  Cargando categorías...")
        category_ids = self._load_category_ids()
        self.stdout.write(f"  Productos con categorías: {len(category_ids)}")

        # Texto embeddings: no disponibles aún en la BD (0 filas)
        # Se pasan vacíos — text_embedding_cosine saldrá 0.0 para todos los pares
        text_embeddings = {}
        self.stdout.write("  Texto embeddings: no disponibles (feature text_embedding_cosine = 0.0 para todos los pares)")

        # ------------------------------------------------------------------
        # 3. Ensamblar dataset
        # ------------------------------------------------------------------
        self.stdout.write("  Ensamblando dataset...")
        from saturation_engine.services.dataset_builder import assemble_dataset

        rows = assemble_dataset(
            products=products,
            visual_embeddings=visual_embeddings,
            text_embeddings=text_embeddings,
            category_ids=category_ids,
            image_embeddings=image_embeddings,
            max_pairs=max_pairs,
        )
        self.stdout.write(f"  Pares generados: {len(rows)}")

        if not rows:
            self.stdout.write(self.style.WARNING("  WARNING: 0 pares generados. Dataset vacío."))
            return

        # ------------------------------------------------------------------
        # 4. Reportar distribución
        # ------------------------------------------------------------------
        from collections import Counter
        label_counts = Counter(r["is_match"] for r in rows)
        source_counts = Counter(r["source"] for r in rows)
        self.stdout.write(f"  is_match:  {dict(label_counts)}")
        self.stdout.write(f"  source:    {dict(source_counts)}")

        # ------------------------------------------------------------------
        # 5. Escribir dataset
        # ------------------------------------------------------------------
        # Intentar parquet si se solicitó
        if fmt == "parquet":
            wrote_parquet = self._write_parquet(rows, output_path)
            if not wrote_parquet:
                # Fallback a CSV
                csv_path = output_path.replace(".parquet", ".csv")
                if not output_path.endswith(".parquet"):
                    csv_path = output_path + ".csv"
                self.stdout.write(
                    self.style.WARNING(f"  pyarrow no disponible — fallback a CSV: {csv_path}")
                )
                self._write_csv(rows, csv_path)
                self.stdout.write(self.style.SUCCESS(f"  Dataset escrito en CSV: {csv_path}"))
            else:
                self.stdout.write(self.style.SUCCESS(f"  Dataset escrito en parquet: {output_path}"))
        else:
            # CSV explícito
            csv_path = output_path if output_path.endswith(".csv") else output_path + ".csv"
            self._write_csv(rows, csv_path)
            self.stdout.write(self.style.SUCCESS(f"  Dataset escrito en CSV: {csv_path}"))

        self.stdout.write(self.style.SUCCESS(
            f"[build_decider_dataset] DONE — {len(rows)} pares | "
            f"positivos={label_counts.get(1, 0)} | negativos={label_counts.get(0, 0)}"
        ))

    # ------------------------------------------------------------------
    # Loaders de BD (bulk, sin N+1)
    # ------------------------------------------------------------------

    def _load_products(self):
        """
        Carga todos los productos activos que tienen supplier_id.
        Retorna lista de instancias Product (accedemos a los campos del modelo).
        """
        from saturation_engine.models import Product
        # select_related supplier para acceder a supplier_id sin query extra
        qs = (
            Product.objects
            .filter(is_active=True)
            .exclude(supplier__isnull=True)
            .select_related("supplier")
            .only(
                "product_id", "title", "sku",
                "suggested_price", "product_type",
                "weight", "length", "width", "height",
                "bar_code", "external_code",
                "taxonomy_concept", "taxonomy_industry",
                "variations", "attributes", "shared_warehouses",
                "supplier",
            )
        )
        # Añadir supplier_id como atributo accesible (es campo FK de Django)
        products = list(qs)
        # supplier_id ya está en el modelo como campo directo (FK_id)
        # Aseguramos que sea accesible vía p.supplier_id
        for p in products:
            if not hasattr(p, "supplier_id"):
                p.supplier_id = p.supplier.supplier_id if p.supplier else None
        return products

    def _load_visual_embeddings(self) -> dict:
        """
        Carga embeddings visuales centroide.
        Retorna dict: product_id → list[float] (1152-d, L2-norm).
        """
        from saturation_engine.models import ProductEmbedding
        result = {}
        qs = ProductEmbedding.objects.exclude(embedding_visual__isnull=True).only(
            "product_id", "embedding_visual"
        )
        for pe in qs:
            v = pe.embedding_visual
            if v is not None:
                # pgvector devuelve el vector como lista o array según el driver
                result[pe.product_id] = list(v)
        return result

    def _load_image_embeddings(self) -> dict:
        """
        Carga embeddings por imagen individual.
        Retorna dict: product_id → list[list[float]] (lista de vectores 1152-d).
        """
        from saturation_engine.models.product import ImageEmbedding
        result = defaultdict(list)
        qs = ImageEmbedding.objects.exclude(embedding_visual__isnull=True).only(
            "product_id", "embedding_visual"
        )
        for ie in qs:
            v = ie.embedding_visual
            if v is not None:
                result[ie.product_id].append(list(v))
        return dict(result)

    def _load_category_ids(self) -> dict:
        """
        Carga las categorías por producto.
        Retorna dict: product_id → set[int] (category_ids).
        """
        from saturation_engine.models.product import ProductCategory
        result = defaultdict(set)
        qs = ProductCategory.objects.only("product_id", "category_id")
        for pc in qs:
            result[pc.product_id].add(pc.category_id)
        return dict(result)

    # ------------------------------------------------------------------
    # Writers
    # ------------------------------------------------------------------

    def _write_parquet(self, rows: list, path: str) -> bool:
        """
        Intenta escribir el dataset en formato parquet.
        Retorna True si tuvo éxito, False si pyarrow no está disponible.
        """
        try:
            import pandas as pd
            import pyarrow as pa
            import pyarrow.parquet as pq
        except ImportError:
            return False

        df = pd.DataFrame(rows)
        table = pa.Table.from_pandas(df, preserve_index=False)
        pq.write_table(table, path, compression="snappy")
        return True

    def _write_csv(self, rows: list, path: str) -> None:
        """Escribe el dataset en CSV usando pandas."""
        import pandas as pd
        df = pd.DataFrame(rows)
        df.to_csv(path, index=False)

    def _read_and_verify(self, path: str) -> None:
        """
        Lee el archivo de vuelta y verifica las columnas esperadas.
        Usado en modo verbose o debug.
        """
        import pandas as pd
        if path.endswith(".parquet"):
            try:
                import pyarrow.parquet as pq
                df = pq.read_table(path).to_pandas()
            except ImportError:
                df = pd.read_csv(path.replace(".parquet", ".csv"))
        else:
            df = pd.read_csv(path)

        self.stdout.write(f"  Verificación: {len(df)} filas, {len(df.columns)} columnas")
        self.stdout.write(f"  Columnas: {list(df.columns)}")
