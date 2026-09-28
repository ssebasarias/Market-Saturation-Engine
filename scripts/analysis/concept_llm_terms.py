"""Términos de concepto con el LLM local para ``concepto-v1`` (D-535, agente-concepto): para cada clúster, qwen3:8b
(o un modelo de visión con la foto) dice qué es el producto, su sustantivo, sinónimos, gancho y marca
(``concept_search.LLM_SCHEMA``). Guarda ``{cluster_id: términos}`` para ``score_concept_competition --llm-terms`` y
para ``concept_eval.py --llm``. Solo lectura de la BD; escribe solo el JSON de salida (incremental: se puede cortar y
reanudar).

    py scripts/analysis/concept_llm_terms.py --clusters 531573,510720 --out terms.json
    py scripts/analysis/concept_llm_terms.py --clusters-file ids.txt --build cv2.7 --out terms.json
    py scripts/analysis/concept_llm_terms.py --clusters-file ids.txt --model qwen2.5vl:7b --image --out terms-vl.json

Antes de correrlo: Ollama sin otro modelo cargado (``curl -s localhost:11434/api/ps``), GPU sin el vectorizador y
memoria comprometida holgada (qwen3:8b deja ≈ 6.6 GB privados en ``llama-server``, H-432). Al terminar descarga el
modelo (``keep_alive: 0``).
"""

from __future__ import annotations

import argparse
import io
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

from django.db import connection  # noqa: E402

from saturation_engine.services.winners_v2 import concept_search as cs  # noqa: E402


def cluster_titles(build: str, ids: list[int]) -> dict[int, list[str]]:
    with connection.cursor() as cur:
        cur.execute("""SELECT c.cluster_id, c.canonical_title, p.title FROM clusters_v2 c
                       LEFT JOIN products p ON p.product_id = c.representative_product_id
                       WHERE c.cluster_id = ANY(%s)""", [ids])
        out = {int(c): [t for t in (ct, rt) if t] for c, ct, rt in cur.fetchall()}
        cur.execute("""SELECT m.cluster_id, p.title FROM cluster_membership_v2 m JOIN products p
                       ON p.product_id = m.product_id WHERE m.build_version = %s AND m.level = 'PRODUCT'
                       AND m.cluster_id = ANY(%s) ORDER BY m.cluster_id, p.product_id""", [build, ids])
        for c, t in cur.fetchall():
            if t:
                out.setdefault(int(c), []).append(t)
    return out


def photo(cluster_id: int) -> bytes | None:
    with connection.cursor() as cur:
        cur.execute("""SELECT i.url FROM clusters_v2 c JOIN product_images i ON i.product_id = c.representative_product_id
                       WHERE c.cluster_id = %s ORDER BY i.is_main DESC, i.position LIMIT 1""", [cluster_id])
        row = cur.fetchone()
    if not row:
        return None
    try:
        from PIL import Image

        req = urllib.request.Request(urllib.parse.quote(row[0], safe=":/%?=&"), headers={"User-Agent": "Mozilla/5.0"})
        im = Image.open(io.BytesIO(urllib.request.urlopen(req, timeout=30).read())).convert("RGB")
        im.thumbnail((512, 512))
        buf = io.BytesIO()
        im.save(buf, format="JPEG", quality=85)
        return buf.getvalue()
    except Exception:  # noqa: BLE001 - a missing photo is not fatal: the model sees the title
        return None


def unload(model: str) -> None:
    try:
        req = urllib.request.Request("http://localhost:11434/api/generate", method="POST",
                                     data=json.dumps({"model": model, "keep_alive": 0}).encode())
        urllib.request.urlopen(req, timeout=60).read()
    except Exception:  # noqa: BLE001
        pass


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", default="cv2.7")
    ap.add_argument("--clusters", default="")
    ap.add_argument("--clusters-file", default=None)
    ap.add_argument("--model", default="qwen3:8b")
    ap.add_argument("--image", action="store_true", help="manda la foto del listado representativo (modelo de visión)")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    ids = [int(x) for x in a.clusters.split(",") if x.strip()]
    if a.clusters_file:
        ids += [int(x) for x in Path(a.clusters_file).read_text().split() if x.strip()]
    out_p = Path(a.out)
    done = json.loads(out_p.read_text(encoding="utf-8")) if out_p.exists() else {}
    todo = [c for c in dict.fromkeys(ids) if str(c) not in done]
    titles = cluster_titles(a.build, todo)
    lat = []
    t0 = time.monotonic()
    try:
        for i, cid in enumerate(todo, 1):
            img = photo(cid) if a.image else None
            terms, timing = cs.llm_terms(titles.get(cid, []), model=a.model, image=img)
            done[str(cid)] = {**(terms or {"sustantivo": None}), "_timing": timing, "_image": bool(img)}
            lat.append(timing["latency_s"])
            if i % 5 == 0 or i == len(todo):
                out_p.write_text(json.dumps(done, ensure_ascii=False, indent=1), encoding="utf-8")
                print(f"{i}/{len(todo)} · mediana {sorted(lat)[len(lat) // 2]:.2f} s/producto", flush=True)
    finally:
        out_p.write_text(json.dumps(done, ensure_ascii=False, indent=1), encoding="utf-8")
        unload(a.model)
    total = time.monotonic() - t0
    print(json.dumps({"n": len(todo), "total_s": round(total, 1), "per_product_s": round(total / max(len(todo), 1), 2),
                      "latency_median_s": sorted(lat)[len(lat) // 2] if lat else None, "model": a.model,
                      "image": a.image}, ensure_ascii=False))


if __name__ == "__main__":
    main()
