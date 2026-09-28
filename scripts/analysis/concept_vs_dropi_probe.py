"""``concepto-v1`` frente a las sondas reales del buscador de Dropi (orquestador, 28-09 13:10–13:35): para cada
candidato de ``docs/evidencia/sonda-dropi-28/cruce-cv2.7.json`` (44 consultas sobre 30 héroes de la cabeza, modos
«Clásica» = frase y «IA» = semántico), la medida del clúster del candidato en ``cv2.7`` (``winners_v2.concept_*``, o
calculada con las mismas reglas si el clúster no está en ninguna vista) junto a las identidades ``sg-v2`` que devolvió
Dropi. Solo lectura.

    py scripts/analysis/concept_vs_dropi_probe.py --probe-dir <checkout>/docs/evidencia/sonda-dropi-28 \
        --out docs/evidencia/busqueda-concepto/sonda-dropi-cv2.7.md
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

from django.db import connection  # noqa: E402

from saturation_engine.models import WinnerV2  # noqa: E402
from saturation_engine.services.winners_v2 import concept_search as cs  # noqa: E402

#: Referencia del orquestador (mensaje de las ≈ 13:40): identidades del concepto según la sonda.
REFERENCE = {  # q de la sonda → (identidades de referencia, nota)
    "rainbow light": (9, "Clásica"), "truly": (28, "Clásica"), "ceelike": (6, "Clásica"),
    "love bombed": (5, "Clásica"), "medias termicas": (24, "Clásica"), "chao canas": (7, "Clásica"),
    "extractor de golpes": (4, "Clásica"), "shampoo en barra": (4, "Clásica"),
    "mammoth": (1, "único (2 cuentas Unmerco)"), "colla smile": (1, "único"), "esqueleto humano": (1, "único"),
    "spray de algas": (1, "único"), "cortador de ceramica": (1, "único"),
    "lector de codigo de barras": (1, "único"), "hostas": (1, "único (16 publicaciones)"),
    "arepera": (1, "único (ALUCASA, 2 cuentas)"),
    "brasier reafirmante sin varilla": (5, "IA: 5 con el mismo título"),
}
TOL = 0.30


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--probe-dir", required=True)
    ap.add_argument("--build", default="cv2.7")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    probes = json.loads((Path(a.probe_dir) / "cruce-cv2.7.json").read_text(encoding="utf-8"))
    pids = sorted({int(p["pid"]) for p in probes})
    with connection.cursor() as cur:
        cur.execute("SELECT m.product_id, m.cluster_id, c.canonical_title FROM cluster_membership_v2 m JOIN clusters_v2 c "
                    "ON c.cluster_id = m.cluster_id WHERE m.build_version = %s AND m.level = 'PRODUCT' "
                    "AND m.product_id = ANY(%s)", [a.build, pids])
        cl = {int(p): (int(c), t) for p, c, t in cur.fetchall()}
        cids = [c for c, _ in cl.values()]
        cur.execute("SELECT cluster_id, product_id FROM cluster_membership_v2 WHERE build_version = %s AND level = "
                    "'PRODUCT' AND cluster_id = ANY(%s)", [a.build, cids])
        members: dict[int, list[int]] = {}
        for c, p in cur.fetchall():
            members.setdefault(int(c), []).append(int(p))
    ws = {w.cluster_id: w for w in WinnerV2.objects.filter(build_version=a.build, cluster_id__in=cids)}
    idx = vec = None
    measure = {}
    for pid in pids:
        if pid not in cl:
            measure[pid] = None
            continue
        cid, title = cl[pid]
        w = ws.get(cid)
        if w is not None and w.concept_version:
            measure[pid] = {"cluster_id": cid, "title": title, "n": w.concept_suppliers, "level": w.concept_level,
                            "q": (w.concept_queries or [""])[0], "kind": (w.concept_breakdown or {}).get("kind"),
                            "source": "winners_v2"}
            continue
        if idx is None:
            idx = cs.load_index("sg-v2")
            vec = cs.load_vectors(idx)
            rows_of = {int(p): i for i, p in enumerate(idx.pids.tolist())}
        own = [rows_of[p] for p in members.get(cid, []) if p in rows_of]
        c = cs.derive_concept([title or ""] + [idx.titles[r] for r in own], idx)
        n = cs.count_concept(c, idx, own, vectors=vec, tau_sem=cs.CONCEPT_V1["tau_sem"])
        measure[pid] = {"cluster_id": cid, "title": title, "n": n.suppliers, "level": cs.concept_level_for(n.suppliers, c),
                        "q": (c.queries or [""])[0], "kind": c.kind, "source": "calculado (fuera de las vistas)"}
    lines = [f"# `concepto-v1` frente a las sondas del buscador de Dropi (`{a.build}`)", "",
             "Sondas del orquestador (28-09, 13:10–13:35; `sonda-dropi-28/`): «cls» = búsqueda Clásica por frase, «sem» = IA "
             "semántica (hasta 60 resultados). «Identidades Dropi» = identidades `sg-v2` de las cuentas devueltas. "
             "Acierto = medida dentro de ±30 % de la referencia, o mismo nivel (≤ 3 / 4–6 / 7–12 / > 12).", "",
             "| candidato | clúster | título en `cv2.7` | búsqueda de la medida | medida | nivel | tipo | sonda (modo) | ident. Dropi | referencia | ±30 % | mismo nivel |",
             "|---:|---:|---|---|---:|---|---|---|---:|---:|:-:|:-:|"]
    hits = lvl_hits = n_ref = 0
    for p in probes:
        pid = int(p["pid"])
        m = measure.get(pid)
        ref = REFERENCE.get(p["q"])
        ok = lv = ""
        if m and ref:
            n_ref += 1
            within = abs(m["n"] - ref[0]) <= TOL * ref[0] + 1e-9
            same = (m["level"] or "sin det.") == cs.level_of(ref[0])
            hits += within
            lvl_hits += same
            ok, lv = ("sí" if within else "no"), ("sí" if same else "no")
        lines.append(f"| {pid} | {m['cluster_id'] if m else '—'} | {(m['title'] or '')[:36] if m else '—'} | "
                     f"«{m['q'] if m else ''}» | {m['n'] if m else '—'} | {(m['level'] or 'sin det.') if m else '—'} | "
                     f"{m['kind'] if m else ''} | {p['q']} ({p['mode']}) | {p['identidades']} | "
                     f"{'' if not ref else f'{ref[0]} ({ref[1]})'} | {ok} | {lv} |")
    lines += ["", f"Con referencia: {n_ref} consultas; medida dentro de ±30 %: **{hits}/{n_ref}**; mismo nivel: "
                  f"**{lvl_hits}/{n_ref}**."]
    txt = "\n".join(lines) + "\n"
    if a.out:
        Path(a.out).write_text(txt, encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    print(txt)


if __name__ == "__main__":
    main()
