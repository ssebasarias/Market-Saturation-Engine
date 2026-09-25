"""sg-v1 materializada (D-220) frente a la medición de la calibración (D-214, commit 719a013) sobre las mismas cuentas.

    py docs/evidencia/supplier-identity/compare_calibracion.py > docs/evidencia/supplier-identity/compare-calibracion.md

Solo lectura. Carga el módulo de la calibración con `git show 719a013:...` y agrupa las cuentas actuales de `suppliers`
con los dos; lista las cuentas que cambian de grupo y por qué (tipo de enlace de cada lado).
"""

from __future__ import annotations

import os
import subprocess
import sys
import types
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
import django  # noqa: E402

django.setup()
from saturation_engine.console import utf8_stdio  # noqa: E402
from saturation_engine.services import supplier_identity as new  # noqa: E402

utf8_stdio()
src = subprocess.run(["git", "-C", str(ROOT), "show", "719a013:saturation_engine/services/supplier_identity.py"],
                     capture_output=True, check=True).stdout.decode("utf-8")
old = types.ModuleType("supplier_identity_calibracion")
sys.modules[old.__name__] = old  # dataclasses need the module registered
exec(compile(src, old.__name__, "exec"), old.__dict__)

recs, meta = new.load_supplier_records()
g_new = new.group_suppliers(recs, new.GROUPINGS["sg-v1"])
g_old = old.group_suppliers([old.SupplierRecord(r.supplier_id, r.store_name, r.person_name, r.phone, r.url, r.cities)
                             for r in recs], old.GROUPING_V1)


def partner_sets(g):
    mem = g.members()
    return {s: frozenset(mem[g.group_of[s]]) for s in g.group_of}


pn, po = partner_sets(g_new), partner_sets(g_old)
kinds_new, kinds_old = {}, {}
for g, out in ((g_new, kinds_new), (g_old, kinds_old)):
    for a, b, kind, key in g.links:
        out.setdefault(a, set()).add(kind)
        out.setdefault(b, set()).add(kind)
changed = sorted(s for s in pn if pn[s] != po[s])
print("# sg-v1 materializada frente a la medición de la calibración")
print()
print(f"- Generado: {datetime.now():%Y-%m-%d %H:%M} · {len(recs):,} cuentas de `suppliers` · comando: "
      "`py docs/evidencia/supplier-identity/compare_calibracion.py`")
print()
print("| reglas | identidades | grupos con ≥ 2 cuentas | cuentas en esos grupos | cuentas sobrantes |")
print("|---|---:|---:|---:|---:|")
for name, g in (("calibración (719a013, D-214)", g_old), ("sg-v1 materializada (D-220)", g_new)):
    c = g.counts
    print(f"| {name} | {c['groups']:,} | {c['multi_groups']:,} | {c['accounts_in_multi']:,} | {c['redundant_accounts']:,} |")
print()
print(f"Cuentas cuyo grupo cambia: {len(changed)}")
print()
print("| cuenta | «tienda» | grupo calibración (enlaces) | grupo sg-v1 (enlaces) |")
print("|---|---|---|---|")
for s in changed:
    fmt = lambda ps, k: " · ".join(str(x) for x in sorted(ps)) + (f" ({'+'.join(sorted(k.get(s, [])))})" if k.get(s) else "")  # noqa: E731
    print(f"| {s} | {meta[s]['store'][:28]} | {fmt(po[s], kinds_old)} | {fmt(pn[s], kinds_new)} |")
