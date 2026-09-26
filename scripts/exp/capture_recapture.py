"""E6 (agente-experimentos; actualiza H-280 del anexo 05 §A): tamaño del catálogo de Dropi por captura–recaptura.

Lee ``raw_data/processed/raw_products_*_deep_s*.jsonl.gz`` (cada archivo trae los productos **nuevos para su
pasada**: el modo ``deep`` deduplica dentro de una pasada) y los logs ``raw_data/logs/scraper-deep-full-*.log``
(``+nuevos`` y ``dup`` por página). Solo lectura; no toca la BD.

Ocasiones de captura: el nombre de cada archivo lleva la hora UTC de su primera página y el offset inicial
(``deep_s<inicio>-<fin>``). Se abre una ocasión nueva (a) en cada frontera de ``--boundaries`` (horas UTC
``AAAAMMDDhhmmss``; por defecto las del anexo: 13:20 UTC = fin de las pruebas ``smoke``, 18:51 UTC = reanudación
``run2`` con un conjunto de vistos nuevo, H-217) y (b) cuando el offset inicial vuelve a bajar (una pasada nueva
desde 0, D-186). Estimadores:

* Chapman (Lincoln–Petersen corregido) para cada par de ocasiones, con IC 95 % normal;
* Schnabel sobre la secuencia de ocasiones;
* con ≥ 3 ocasiones, frecuencias de captura f_k y el estimador de Chao para heterogeneidad (M_h, cota inferior):
  ``N̂ = S + f1(f1 − 1) / (2 (f2 + 1))``;
* dentro de cada log, ocupación iid ``D = N (1 − e^(−r/N))`` (r avistamientos, D únicos) y Schnabel por páginas
  en las últimas 300 páginas;
* cobertura de la unión y proyección ``1 − e^(−r/N)``.

    py scripts/exp/capture_recapture.py --raw-dir ../market-saturation-engine/raw_data \
        --out docs/evidencia/exp-fusion-psf2/e6-captura-recaptura.md
"""

from __future__ import annotations

import argparse
import collections
import glob
import gzip
import itertools
import json
import math
import os
import re
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from saturation_engine.console import utf8_stdio  # noqa: E402

utf8_stdio()
NAME_RE = re.compile(r"raw_products_(\d{8})_(\d{6})_deep_s(\d+)-(\d+)")
LOG_RE = re.compile(r"\[deep\] page (\d+)/\S+ start=(\d+) \+(\d+) dup=(\d+) total=(\d+)")
DEFAULT_BOUNDARIES = "20260925132000,20260925185100"


def chapman(n1: int, n2: int, m: int) -> tuple[float, float]:
    """(N̂, sd) de Chapman: N̂ = (n1+1)(n2+1)/(m+1) − 1."""
    n = (n1 + 1) * (n2 + 1) / (m + 1) - 1
    var = (n1 + 1) * (n2 + 1) * (n1 - m) * (n2 - m) / ((m + 1) ** 2 * (m + 2))
    return n, math.sqrt(max(var, 0.0))


def schnabel(samples: list[set]) -> float:
    """Σ C_t M_t / Σ R_t sobre ocasiones (C = capturados, M = marcados antes, R = recapturas)."""
    marked: set = set()
    num = den = 0.0
    for s in samples:
        r = len(s & marked)
        num += len(s) * len(marked)
        den += r
        marked |= s
    return num / den if den else float("nan")


def chao_mh(freqs: collections.Counter, t: int) -> float:
    """Chao (1987) M_h con la corrección de muestra finita (t − 1)/t (t = ocasiones)."""
    s = sum(freqs.values())
    f1, f2 = freqs.get(1, 0), freqs.get(2, 0)
    return s + (t - 1) / t * f1 * (f1 - 1) / (2 * (f2 + 1))


def capture_freqs(samples: list[set]) -> collections.Counter:
    cnt = collections.Counter()
    for s in samples:
        for p in s:
            cnt[p] += 1
    return collections.Counter(cnt.values())


def occupancy_n(r: int, d: int) -> float:
    """N con D = N (1 − e^(−r/N)) (bisección); inf si d == r (sin repetidos)."""
    if d >= r:
        return float("inf")
    lo, hi = float(d), float(d) * 1000.0
    for _ in range(200):
        mid = (lo + hi) / 2
        if mid * (1 - math.exp(-r / mid)) < d:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def parse_log(path: str) -> dict:
    pages = []
    with open(path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            m = LOG_RE.search(line)
            if m:
                pages.append(tuple(int(x) for x in m.groups()))  # page, start, new, dup, total
    if not pages:
        return {}
    new = sum(p[2] for p in pages)
    dup = sum(p[3] for p in pages)
    # Schnabel over the last 300 pages: C_t = new + dup, M_t = unique before, R_t = dup
    last = pages[-300:]
    before = new - sum(p[2] for p in last)
    num = den = 0.0
    m_t = before
    for p in last:
        num += (p[2] + p[3]) * m_t
        den += p[3]
        m_t += p[2]
    return {"pages": len(pages), "sightings": new + dup, "unique": new, "repeats": dup,
            "n_occupancy": occupancy_n(new + dup, new), "n_schnabel_last300": num / den if den else float("nan"),
            "last_start": pages[-1][1], "last_page": pages[-1][0]}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--raw-dir", default=str(ROOT.parent / "market-saturation-engine" / "raw_data"))
    ap.add_argument("--boundaries", default=DEFAULT_BOUNDARIES)
    ap.add_argument("--out", required=True)
    ap.add_argument("--json-out", default=None)
    args = ap.parse_args()
    raw = Path(args.raw_dir)
    bounds = sorted(x.strip() for x in args.boundaries.split(",") if x.strip())
    files = []
    for f in glob.glob(str(raw / "processed" / "*deep_s*.jsonl.gz")):
        m = NAME_RE.match(os.path.basename(f))
        if m:
            files.append(("".join(m.group(1, 2)), int(m.group(3)), int(m.group(4)), f))
    files.sort()
    # occasions
    occ_of = []
    occ = 0
    prev_start = None
    names = ["o0"]
    b_iter = 0
    for ts, s0, s1, f in files:
        new_occ = False
        while b_iter < len(bounds) and ts >= bounds[b_iter]:
            b_iter += 1
            new_occ = True
        if bounds and ts >= bounds[-1] and prev_start is not None and prev_start > 0 and s0 < prev_start * 0.5:
            new_occ = True
        if new_occ and occ_of:
            occ += 1
            names.append(f"o{occ}")
        occ_of.append(occ)
        prev_start = s0
    ids: dict[int, set] = collections.defaultdict(set)
    sups: dict[int, set] = collections.defaultdict(set)
    first_ts: dict[int, str] = {}
    last_ts: dict[int, str] = {}
    n_files = collections.Counter()
    bad = 0
    for (ts, s0, s1, f), o in zip(files, occ_of):
        n_files[o] += 1
        first_ts.setdefault(o, ts)
        last_ts[o] = ts
        with gzip.open(f, "rt", encoding="utf-8") as fh:
            for line in fh:
                try:
                    d = json.loads(line)
                except ValueError:
                    bad += 1
                    continue
                pid = d.get("id")
                if pid is None:
                    continue
                ids[o].add(int(pid))
                s = d.get("supplier") or {}
                sid = s.get("id") if isinstance(s, dict) else s
                if sid is not None:
                    sups[o].add(sid)
    occs = sorted(ids)

    def local(ts: str) -> str:
        t = datetime.strptime(ts, "%Y%m%d%H%M%S").replace(tzinfo=timezone.utc) - timedelta(hours=5)
        return t.strftime("%m-%d %H:%M")

    L = ["# E6 · Tamaño del catálogo de Dropi por captura–recaptura (actualiza H-280)", "",
         f"- Generado: {datetime.now():%Y-%m-%d %H:%M} (hora local) · commit "
         f"`{subprocess.run(['git', '-C', str(ROOT), 'rev-parse', '--short', 'HEAD'], capture_output=True, text=True).stdout.strip()}`"
         " · solo lectura de `raw_data/`",
         f"- Comando: `py scripts/exp/capture_recapture.py --raw-dir {args.raw_dir} --boundaries {args.boundaries} "
         f"--out {args.out}`",
         f"- {len(files)} archivos `deep_s*`; {bad} líneas ilegibles. Fronteras de ocasión (UTC): {', '.join(bounds)} "
         "y cada vuelta del offset a 0.", "",
         "## 1. Ocasiones", "",
         "| ocasión | archivos | primera / última (hora local) | offsets | productos únicos | cuentas |",
         "|---|---:|---|---|---:|---:|"]
    for o in occs:
        offs = [s0 for (ts, s0, s1, f), oo in zip(files, occ_of) if oo == o]
        offe = [s1 for (ts, s0, s1, f), oo in zip(files, occ_of) if oo == o]
        L.append(f"| {names[o]} | {n_files[o]} | {local(first_ts[o])} → {local(last_ts[o])} | {min(offs):,}–{max(offe):,} | "
                 f"{len(ids[o]):,} | {len(sups[o]):,} |")
    union = set().union(*ids.values()) if ids else set()
    usup = set().union(*sups.values()) if sups else set()
    L += ["", f"Unión: **{len(union):,}** productos, {len(usup):,} cuentas.", "", "## 2. Chapman por pares de ocasiones", "",
          "| ocasiones | n1 | n2 | m | N̂ productos [IC 95 %] | N̂ cuentas [IC 95 %] |", "|---|---:|---:|---:|---:|---:|"]
    est = []
    for a, b in itertools.combinations(occs, 2):
        n1, n2, m = len(ids[a]), len(ids[b]), len(ids[a] & ids[b])
        if m == 0:
            continue
        nh, sd = chapman(n1, n2, m)
        sn1, sn2, sm = len(sups[a]), len(sups[b]), len(sups[a] & sups[b])
        snh, ssd = chapman(sn1, sn2, sm) if sm else (float("nan"), float("nan"))
        est.append({"pair": f"{names[a]}×{names[b]}", "n1": n1, "n2": n2, "m": m, "N": nh, "sd": sd,
                    "N_sup": snh, "sd_sup": ssd})
        L.append(f"| {names[a]} × {names[b]} | {n1:,} | {n2:,} | {m:,} | {nh:,.0f} [{nh - 1.96 * sd:,.0f}–{nh + 1.96 * sd:,.0f}] | "
                 f"{snh:,.0f} [{snh - 1.96 * ssd:,.0f}–{snh + 1.96 * ssd:,.0f}] |")
    sch = schnabel([ids[o] for o in occs])
    freqs = capture_freqs([ids[o] for o in occs])
    big = max((len(ids[o]) for o in occs), default=0)
    main_occs = [o for o in occs if len(ids[o]) >= 0.10 * big]
    freqs_main = capture_freqs([ids[o] for o in main_occs])
    L += ["", "## 3. Varias ocasiones", "",
          f"- Schnabel sobre {len(occs)} ocasiones: **{sch:,.0f}**.",
          f"- Frecuencias de captura f_k (k = nº de ocasiones en que se vio): "
          + ", ".join(f"f{k} = {v:,}" for k, v in sorted(freqs.items())) + ".",
          f"- Ocasiones grandes (≥ 10 % de la mayor): {', '.join(names[o] for o in main_occs)}; f_k: "
          + ", ".join(f"f{k} = {v:,}" for k, v in sorted(freqs_main.items())) + "."]
    chao_main = chao_mh(freqs_main, len(main_occs)) if len(main_occs) >= 2 else float("nan")
    L.append(f"- Chao M_h con corrección (t − 1)/t sobre las ocasiones grandes (t = {len(main_occs)}): "
             f"**{chao_main:,.0f}** (cota inferior si hay heterogeneidad). Supone el mismo esfuerzo en cada ocasión: "
             "con ocasiones de tamaños muy distintos (aquí " + " / ".join(f"{len(ids[o]):,}" for o in main_occs)
             + ") f1 queda inflado y la cifra no es fiable; con t = 2 el modelo ni siquiera es identificable. La prueba "
             "útil de heterogeneidad es que los Chapman por pares con la ocasión nueva coincidan con el de o1 × o2 (§2).")
    L += ["", "## 4. Dentro de cada log (muestreo con reemplazo)", "",
          "| log | páginas | avistamientos | únicos | repetidos | N̂ ocupación | N̂ Schnabel (últimas 300 páginas) | último offset |",
          "|---|---:|---:|---:|---:|---:|---:|---:|"]
    logs = {}
    for lp in sorted(glob.glob(str(raw / "logs" / "scraper-deep-full-*.log"))
                     + glob.glob(str(raw / "logs" / "scraper-deep-pass*-*.log"))):
        r = parse_log(lp)
        if not r:
            continue
        logs[os.path.basename(lp)] = r
        L.append(f"| `{os.path.basename(lp)}` | {r['pages']:,} | {r['sightings']:,} | {r['unique']:,} | {r['repeats']:,} | "
                 f"{r['n_occupancy']:,.0f} | {r['n_schnabel_last300']:,.0f} | {r['last_start']:,} |")
    main_est = next((e for e in est if e["pair"] == "o1×o2"), est[0] if est else None)
    if main_est:
        N = main_est["N"]
        L += ["", "## 5. Cobertura", "",
              f"- Con N̂ = {N:,.0f} ({main_est['pair']}): la unión cubre **{100 * len(union) / N:.1f} %** del catálogo; "
              f"cuentas: {len(usup):,} de {main_est['N_sup']:,.0f} ({100 * len(usup) / main_est['N_sup']:.1f} %).",
              f"- Proyección con muestreo con reemplazo: una pasada completa más (r ≈ N avistamientos) llevaría la "
              f"cobertura a ≈ {100 * (1 - (1 - len(union) / N) * math.exp(-1)):.0f} %; dos, a "
              f"≈ {100 * (1 - (1 - len(union) / N) * math.exp(-2)):.0f} %.",
              "- π de un build = listados del universo del build / N̂ (solo los vendibles cargados antes del corte)."]
    Path(args.out).write_text("\n".join(L) + "\n", encoding="utf-8")
    if args.json_out:
        Path(args.json_out).write_text(json.dumps({"occasions": {names[o]: {"files": n_files[o], "unique": len(ids[o]),
                                                                            "accounts": len(sups[o])} for o in occs},
                                                   "union": len(union), "union_accounts": len(usup), "chapman": est,
                                                   "schnabel": sch, "freqs": dict(freqs),
                                                   "chao_mh_main": chao_main, "main_occasions": [names[o] for o in main_occs],
                                                   "logs": logs}, indent=1), encoding="utf-8")
    print("\n".join(L))
    return 0


if __name__ == "__main__":
    sys.exit(main())
