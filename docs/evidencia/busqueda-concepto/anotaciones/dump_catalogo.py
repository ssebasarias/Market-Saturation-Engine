"""Copia del catálogo activo para los anotadores y la exploración (solo lectura): títulos, identidad sg-v2, clúster en
cv2.7 / cv2.8. Escribe ``catalog.pkl`` junto a este archivo (≈ 30 MB; no se versiona). ``buscar.py`` y
``../bge_separacion.py`` lo leen. La copia de la validación es la de las 11:10 del 28-09 (225,747 listados)."""
import os, sys, pickle, time
from pathlib import Path

WT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(WT))
os.chdir(WT)
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
import django
django.setup()
from django.db import connection

OUT = Path(__file__).with_name("catalog.pkl")
t0 = time.time()
with connection.cursor() as cur:
    cur.execute("""
      SELECT p.product_id, p.supplier_id, COALESCE(g.group_id, p.supplier_id) ident, p.title, p.title_clean, p.title_core,
             p.sale_price, m7.cluster_id c7, m8.cluster_id c8
      FROM products p
      LEFT JOIN supplier_groups g ON g.supplier_id = p.supplier_id AND g.version = 'sg-v2'
      LEFT JOIN cluster_membership_v2 m7 ON m7.product_id = p.product_id AND m7.build_version = 'cv2.7' AND m7.level = 'PRODUCT'
      LEFT JOIN cluster_membership_v2 m8 ON m8.product_id = p.product_id AND m8.build_version = 'cv2.8' AND m8.level = 'PRODUCT'
      WHERE p.is_active AND p.listing_kind = 'PRODUCT' AND p.supplier_id IS NOT NULL
      ORDER BY p.product_id""")
    rows = cur.fetchall()
print(len(rows), round(time.time() - t0, 1), "s")
with open(OUT, "wb") as f:
    pickle.dump(rows, f, protocol=5)
print("ok", OUT)
