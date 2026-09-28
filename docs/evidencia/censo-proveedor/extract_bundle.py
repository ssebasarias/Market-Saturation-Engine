"""Extrae del bundle público de Dropi (copia del 2026-09-25) los fragmentos que
definen el filtro por proveedor de v4/index y la lista de proveedores."""
import re, sys
from pathlib import Path
BASE = Path(sys.argv[1])
TARGETS = [
    ("chunks/6559.js", r"supplier_id:Number\(this\.supplierId\)", 700, 900, "Cajón «productos del proveedor»: body, pageSize y paginación"),
    ("chunks/6559.js", r"getParams\(\)\{return\{pageSize:this\.pageSize,startData:this\.startData,supplier_id:this\.id", 0, 1300, "Página /dashboard/provider/:id: getParams()"),
    ("chunks/6559.js", r"this\.orderList=\[\{name:\"Aleatorio\"", 0, 260, "Orden por defecto de la página del proveedor"),
    ("main.js", r"getDataProductsSuplier\(G,U,K", 0, 330, "Servicio: GET /users/getDataProductsSuplier"),
    ("chunks/6559.js", r"getSuppliersByFilter\(e\)\{", 0, 520, "Servicio: POST /users/getDataProductsSuplierFilter"),
    ("chunks/6559.js", r"getDataSupplierFilter\(Gi\)\{", 0, 520, "/dashboard/providers: cuerpo de la lista"),
    ("main.js", r"getProductListCatalogoGo\(\w+\)\{", 0, 200, "Catálogo nuevo (Go): endpoint"),
    ("main.js", r"countriesAllowedGoPath=", 0, 60, "Catálogo nuevo (Go): países"),
    ("chunks/6559.js", r"vi\.seed=this\.productstService\.getProductsSeed\(\)", 60, 260, "Catálogo nuevo (Go): semilla del orden aleatorio"),
]
for rel, pat, before, after, label in TARGETS:
    s = (BASE / rel).read_text(encoding="utf-8", errors="replace")
    m = re.search(pat, s)
    if not m:
        print(f"## {label}\n{rel}: NO ENCONTRADO ({pat})\n"); continue
    a, b = max(0, m.start() - before), min(len(s), m.end() + after)
    print(f"## {label}\n{rel} offset {m.start()} (ventana {a}-{b})\n{s[a:b]}\n")
