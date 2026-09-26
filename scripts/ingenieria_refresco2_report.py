"""Tablas de la evidencia del agente-ingenieria (refresco 2) a partir de los JSON/CSV medidos. Sin BD.

    py scripts/ingenieria_refresco2_report.py --dir docs/evidencia/ingenieria-refresco-2 \
        --out docs/evidencia/ingenieria-refresco-2/tablas.md
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from saturation_engine.console import utf8_stdio  # noqa: E402

utf8_stdio()


def load(p: Path):
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def fmt(x, nd=2):
    if x is None:
        return "—"
    if isinstance(x, bool):
        return "sí" if x else "no"
    if isinstance(x, int):
        return f"{x:,}"
    if isinstance(x, float):
        return f"{x:,.{nd}f}"
    return str(x)


def table(header, rows):
    out = ["| " + " | ".join(header) + " |", "|" + "|".join("---" if i == 0 else "---:" for i in range(len(header))) + "|"]
    out += ["| " + " | ".join(fmt(c) for c in r) + " |" for r in rows]
    return out + [""]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--dir", default="docs/evidencia/ingenieria-refresco-2")
    ap.add_argument("--out")
    args = ap.parse_args()
    d = Path(args.dir)
    out: list[str] = ["# Tablas de la evidencia (generadas por `scripts/ingenieria_refresco2_report.py`)", ""]

    # 1. enriquecimiento
    rows = []
    for n in (5000, 20000):
        b = load(d / f"bench-pairs-{n}.json")
        if not b:
            continue
        t = b["timings"]
        rows.append([f"{n:,} productos", b["pairs"], t["old_copy"], t["old_update_visual_max_img"], t["old_update_phash"],
                     b.get("old_write_plus_enrich_s"), t["new_enrich_in_memory"], t["new_copy"],
                     b.get("new_enrich_plus_write_s"), b.get("mismatches_old_vs_new"),
                     round(b.get("old_table_bytes", 0) / 1024**2, 1), round(b.get("new_table_bytes", 0) / 1024**2, 1)])
    out += ["## Enriquecimiento: `COPY` + `UPDATE` frente a en memoria + `COPY` (tablas temporales)", ""]
    out += table(["muestra", "pares", "COPY viejo s", "UPDATE visual s", "UPDATE pHash s", "viejo total s",
                  "enriquecer en memoria s", "COPY nuevo s", "nuevo total s", "discrepancias", "tabla vieja MB",
                  "tabla nueva MB"], rows)

    # 2. kNN / pHash sintéticos
    rows = []
    for f in sorted(d.glob("bench-knn-*.json")):
        b = load(f)
        rows.append([f.stem, b["n"], b["dim"], b["chunk"], b["threads"], b["lane_estimate_old_s"],
                     b["lane_estimate_new_s"], round(b["lane_estimate_old_s"] / b["lane_estimate_new_s"], 2),
                     b["identical"]])
    out += ["## kNN exacto de un carril (sintético, sin BD)", ""]
    out += table(["archivo", "n", "dim", "chunk", "hilos", "carril viejo s (est.)", "carril nuevo s (est.)", "×",
                  "idéntico"], rows)
    rows = []
    for f in sorted(d.glob("bench-phash-*.json")):
        b = load(f)
        rows.append([f.stem, b["n"], b["pairs"], b["seconds_old"], b["seconds_new"],
                     round(b["seconds_old"] / b["seconds_new"], 2), b["identical"]])
    out += ["## Carril pHash (sintético)", ""]
    out += table(["archivo", "hashes", "pares", "viejo s", "nuevo s", "×", "idéntico"], rows)
    b = load(d / "bench-threads-40000.json")
    if b:
        out += ["## Pares sobre datos reales, código anterior frente al nuevo (misma foto de la BD)", ""]
        out += table(["productos", "pares", "carriles viejo s", "carriles nuevo s", "idénticos", "hilos"],
                     [[b["universe"], b["pairs"], b["lanes_old_s"], b["lanes_new_s"], b["identical"], b["threads"]]])

    # 2b. estimación a 240k
    cv = load(Path("docs/evidencia/refresco/pairs-stats-cv2.5.json"))
    knn = {f.stem: load(f) for f in d.glob("bench-knn-240000*.json")}
    ph = load(d / "bench-phash-100000.json")
    b20 = load(d / "bench-pairs-20000.json")
    if cv and knn and ph and b20:
        t, st = cv["timings"], cv["stats"]
        n0, n1 = st["universe"], 240_000
        p0, p1 = st["pairs"], 15_000_000  # supuesto: 13-15 M (refresco §9); se toma el alto
        h0 = st["image_hashes"]
        h1 = h0 * n1 / n0
        lin, pr = n1 / n0, p1 / p0
        old_knn = sum(k["lane_estimate_old_s"] for k in knn.values())
        new_knn = sum(k["lane_estimate_new_s"] for k in knn.values())
        ph_old = t["lane_phash"] * (h1 / h0) ** 2
        ph_new = ph["seconds_new"] * (h1 / ph["n"]) ** 2
        img_load = 39.5 * 300_000 / 161_914  # carga de image_embeddings en el enrich de cv2.5 (39.5 s, 161,914 imágenes)
        enrich_new = img_load + 12.3 * pr + b20["new_enrich"]["phash_min_hamming"]["seconds_total"] / (
            b20["new_enrich"]["phash_min_hamming"]["missing"] / 1e6) * p1 / 1e6
        copy_old = t["write"] * pr
        copy_new = copy_old * b20["timings"]["new_copy"] / b20["timings"]["old_copy"]
        update_old = 4104 * pr  # enrich_candidate_pairs de cv2.5 (4,104 s para 8,133,187 pares)
        common = t["load_universe"] * lin + t["load_vectors"] * lin + t["lane_title_core_exact"] * lin + (
            t["merge"] + t["signals"]) * pr
        rows = [
            ["carga, title_core, merge y señales", round(common), round(common), "lineal en productos / pares"],
            ["kNN visual + MiniLM + bge", round(old_knn), round(new_knn), "sintético a 240k (bench-knn-240000*)"],
            ["carril pHash", round(ph_old), round(ph_new), f"cuadrático en hashes ({h0:,} → {h1:,.0f})"],
            ["enriquecimiento", round(update_old), round(enrich_new), "viejo: UPDATE de cv2.5 × pares; nuevo: en memoria"],
            ["COPY", round(copy_old), round(copy_new), "cv2.5 × pares (+ columnas: muestra de 20k)"],
        ]
        tot_old = sum(r[1] for r in rows)
        tot_new = sum(r[2] for r in rows)
        rows.append(["**total pares + enriquecimiento**", tot_old, tot_new,
                     f"{tot_old / 60:.0f} min → {tot_new / 60:.0f} min"])
        out += [f"## Estimación a {n1:,} productos y {p1:,} pares (segundos)", ""]
        out += table(["paso", "código anterior", "fix/refresco-2", "base"], rows)

    # 3. vectorizador
    rows = []
    labels = {"A-viejo": "A · código anterior (asyncio.run por ciclo)", "B-loop-sin-gc": "B · loop único, sin gc",
              "C-nuevo": "C · loop único + gc/empty_cache"}
    for f in sorted(d.glob("vec-mem-*.json")):
        b = load(f)
        key = next((k for k in labels if k in f.stem), None)
        label = f"{labels.get(key, f.stem)} · {'con' if 'con-timeouts' in f.stem else 'sin'} timeouts" + (
            f" · {b.get('python', '')} aiohttp {b.get('aiohttp', '')}")
        alive = [r["alive"] for r in b["rows"] if "alive" in r]
        loops = [a.get("BaseEventLoop") for a in alive]
        ssl = [a.get("SSLProtocol") for a in alive]
        gcs = [r["gc_collected"] for r in b["rows"] if r.get("gc_collected") is not None]
        gsec = [r["gc_seconds"] for r in b["rows"] if r.get("gc_seconds") is not None]
        done = len(b["rows"])
        imgs = sum(r["images"] for r in b["rows"])
        rows.append([label, done, imgs, b["private_mb_first_cycle"], b["private_mb_last"], b["private_mb_max"],
                     b["slope_mb_per_cycle_second_half"], "/".join(str(x) for x in loops) or "—",
                     "/".join(str(x) for x in ssl) or "—", b["final_gc_collected"],
                     round(b["private_mb_before_final_gc"] - b["private_mb_after_final_gc"], 1),
                     (round(sum(gcs[1:]) / max(1, len(gcs) - 1), 1) if len(gcs) > 1 else None),
                     (round(sum(gsec) / len(gsec), 3) if gsec else None)])
    out += ["## Vectorizador: prueba de memoria (servidor HTTPS local en otro proceso, generador falso, torch y "
            "transformers importados)", ""]
    out += table(["variante", "ciclos", "imágenes", "privada ciclo 1 MB", "privada final MB", "máx MB",
                  "MB/ciclo (2.ª mitad)", "loops vivos (censos)", "SSLProtocol vivos", "gc final objetos",
                  "gc final MB", "gc por ciclo (objetos, media desde el 2.º)", "gc por ciclo s"], rows)

    csv_path = d / "vectorizer-mem.csv"
    if csv_path.exists():
        with csv_path.open(encoding="utf-8-sig") as fh:
            recs = [r for r in csv.DictReader(fh) if int(r["private_mb"]) > 100]
        by_pid: dict[str, list] = {}
        for r in recs:
            by_pid.setdefault(r["pid"], []).append(r)
        rows = []
        for pid, rs in by_pid.items():
            first, last = rs[0], rs[-1]
            peak = max(rs, key=lambda r: int(r["private_mb"]))
            rows.append([pid, first["start"], first["time"], int(first["private_mb"]), last["time"],
                         int(last["private_mb"]), int(peak["private_mb"]), peak["time"], len(rs)])
        out += ["## Vectorizador real (daemon del orquestador, código anterior): memoria privada cada minuto", ""]
        out += table(["pid", "arranque", "primera muestra", "MB", "última muestra", "MB", "máx MB", "a las",
                      "muestras"], rows)

    text = "\n".join(out).rstrip() + "\n"
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
        print(f"-> {args.out}")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
