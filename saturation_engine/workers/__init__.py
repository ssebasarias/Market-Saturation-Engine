"""
Workers del dominio Winner Products.

Cada worker se importa de forma perezosa por `unified_product_winner.py`
según el `--stage` recibido. NO importes desde aquí re-exports porque eso
arrastra dependencias pesadas (torch, transformers, langchain) en stages
que no las necesitan.
"""
