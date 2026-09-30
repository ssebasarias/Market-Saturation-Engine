"""Pares para etiquetar a partir de las sondas del buscador de Dropi con sesión (cola ``dropi``, lote ``b10``).

Entrada: las consultas de ``docs/evidencia/sonda-dropi-28/lote*.json`` (orquestador, 28 sep; formato por consulta:
``pid`` del candidato, ``mode`` = ``cls`` Clásica / ``sem`` IA / ``img`` foto / ``id``, ``q``, ``n`` y ``rows`` =
``[product_id, supplier_id, proveedor, precio, stock, título]``).

Para cada candidato, sus pares = (candidato, listado que devolvió Dropi) con el listado **de otra identidad de
proveedor** (``supplier_groups`` ``--sg-version``, defecto ``sg-v2``; una cuenta sin fila es su propia identidad) y
**vendible hoy** en ``mse_dev`` (``listing_kind = 'PRODUCT'`` y activo). Fuera: pares con etiqueta en ``pair_labels``
(cualquier fuente) y pares de los lotes ya exportados (``--batches-dir``/*/pairs.json).

Grupos (veredictos a mano del orquestador; listas de ``scripts/exp/brand_probe_validate.py`` y H-540/H-541/H-577):

* ``pos:falso_unico`` — los 24 falsos únicos (H-540 y los 6 «saturados por nombre» del lote 7) y el magnesio con
  ashwagandha (1085004), que H-577 corrigió a saturado. Modo ``cls`` > ``sem`` > ``img``; hasta ``--cap-pos``.
* ``pos:otro`` — el resto de candidatos con resultados (sin veredicto: sin concluir, nicho, cabeza de ``cv2.8``).
  Mismo orden; hasta ``--cap-other``.
* ``neg:unico`` — los únicos confirmados (H-541, sin 1085004) y los 2 héroes rescatados de H-577 (Peti Poop,
  chaleco de brazos). Modo ``sem`` > ``cls`` > ``img`` (lo más parecido que Dropi encontró con otras palabras);
  hasta ``--cap-neg``.
* ``neg:tipo`` — únicos por modelo en un tipo saturado (H-541: FAN-20, GT1, YBH-13, Cleanhome, La Patrona). Como
  ``neg:unico``.

Dentro de cada modo manda el parecido de título: coseno bge de ``product_title_embeddings`` (``1 - <=>``) o, sin
embedding, ``difflib`` sobre ``title_core`` (o el título si está vacío; se dice en ``sim_src``). Primero un listado por identidad rival; si
sobran huecos, un segundo (nunca más de ``--max-per-identity``). Un par elegido para un candidato no se repite en otro.

Salidas:

* ``--out-csv``: ``pid_a,pid_b,origin`` (``origin`` = ``dropi:<modo>``; el grupo **no** va, D-193), en orden
  pseudoaleatorio reproducible (``md5(semilla:pid_a:pid_b)``) para que las partes mezclen candidatos y grupos.
* ``--out-strata``: una fila por par con candidato, grupo, modo, consulta, puesto, parecido, identidades y clúster;
  es para el análisis del acuerdo, **no** para los anotadores.
* ``--out-summary``: conteos por grupo, modo y candidato (Markdown, generado).

Solo lee la BD. Uso (desde la raíz del repo):

    py scripts/exp/dropi_probe_pairs.py --out-csv docs/evidencia/cola-dropi/pares-b10.csv \
        --out-strata docs/evidencia/cola-dropi/estratos-b10.csv --out-summary docs/evidencia/cola-dropi/resumen-b10.md
"""

from __future__ import annotations

import argparse
import csv
import difflib
import glob
import hashlib
import importlib.util
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MODES = ("cls", "sem", "img", "id")
POS_ORDER = {"cls": 0, "sem": 1, "img": 2, "id": 3}
NEG_ORDER = {"sem": 0, "cls": 1, "img": 2, "id": 3}

#: H-577: «super magnesio y ashwagandha» no es único (≥ 6 proveedores en IA con el mismo combo).
CORRECTED_SATURATED = {1085004: "Magnesio + ashwagandha (H-577)"}
#: H-577: héroes rescatados (en IA solo salen productos de otro uso).
RESCUED = {494596: "Peti Poop (H-577)", 1829898: "Chaleco moldeador de brazos (H-577)"}
#: H-541: únicos por modelo en un tipo saturado.
TYPE_SATURATED = {2032959: "Ventilador FAN-20", 2095923: "Reloj GT1", 2089650: "Lonchera YBH-13",
                  535357: "Set Cleanhome", 1920162: "Matacucarachas La Patrona"}


def _brand_lists():
    spec = importlib.util.spec_from_file_location("brand_probe_validate", ROOT / "scripts/exp/brand_probe_validate.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return dict(mod.FALSE_UNIQUE), dict(mod.CONFIRMED_UNIQUE)


def groups_of() -> dict[int, tuple[str, str]]:
    """``{pid: (grupo, nombre)}`` para los candidatos con veredicto."""
    false_unique, confirmed = _brand_lists()
    out: dict[int, tuple[str, str]] = {}
    for pid, name in {**false_unique, **CORRECTED_SATURATED}.items():
        out[pid] = ("pos:falso_unico", name)
    for pid, name in {**confirmed, **RESCUED}.items():
        if pid not in CORRECTED_SATURATED:
            out[pid] = ("neg:unico", name)
    for pid, name in TYPE_SATURATED.items():
        out[pid] = ("neg:tipo", name)
    return out


def load_queries(pattern: str) -> list[dict]:
    qs = []
    for f in sorted(glob.glob(pattern)):
        for q in json.load(open(f, encoding="utf-8")):
            if "pid" in q and "rows" in q and q.get("mode") in MODES:
                q = dict(q)
                q["file"] = Path(f).name
                qs.append(q)
    return qs


def env(path: Path) -> dict:
    vals = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            vals[k.strip()] = v.strip().strip('"').strip("'")
    return vals


def key(a: int, b: int) -> tuple[int, int]:
    return (a, b) if a < b else (b, a)


def exported_keys(batches_dir: Path) -> set[tuple[int, int]]:
    keys = set()
    for f in sorted(batches_dir.glob("*/pairs.json")):
        for rec in json.loads(f.read_text(encoding="utf-8")):
            keys.add(key(int(rec["pid_a"]), int(rec["pid_b"])))
    return keys


def order_key(seed: str, a: int, b: int) -> str:
    return hashlib.md5(f"{seed}:{a}:{b}".encode()).hexdigest()


def select(cands: dict[int, list[dict]], caps: dict[str, int], max_per_ident: int) -> list[dict]:
    """Puro. ``cands[pid]`` = opciones ya filtradas (``group``, ``mode``, ``sim``, ``rival``, ``other``…) de un
    candidato; devuelve las elegidas, por candidato, en orden de prioridad (modo del grupo, parecido)."""
    chosen: list[dict] = []
    taken: set[tuple[int, int]] = set()
    for pid in sorted(cands):
        opts = cands[pid]
        if not opts:
            continue
        group = opts[0]["group"]
        order = NEG_ORDER if group.startswith("neg:") else POS_ORDER
        opts = sorted(opts, key=lambda o: (order[o["mode"]], -(o["sim"] if o["sim"] is not None else -1.0),
                                           o["rank"], o["other"]))
        cap = caps[group]
        mine: list[dict] = []
        per_ident: Counter = Counter()
        for limit in range(1, max_per_ident + 1):  # primero uno por identidad rival, luego el segundo…
            for o in opts:
                if len(mine) >= cap:
                    break
                k = key(pid, o["other"])
                if k in taken or per_ident[o["rival"]] >= limit:
                    continue
                taken.add(k)
                per_ident[o["rival"]] += 1
                mine.append(o)
        chosen += mine
    return chosen


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--probes", default=str(ROOT / "docs/evidencia/sonda-dropi-28/lote*.json"))
    ap.add_argument("--batches-dir", type=Path,
                    default=Path("C:/Users/guerr/Documents/market-saturation-engine/docs/evidencia/etiquetas-claude/batches"),
                    help="lotes ya exportados (sus pares quedan fuera)")
    ap.add_argument("--env", type=Path, default=ROOT / ".env")
    ap.add_argument("--sg-version", default="sg-v2")
    ap.add_argument("--build", default="cv2.8", help="solo para anotar si el par ya comparte clúster")
    ap.add_argument("--cap-pos", type=int, default=10)
    ap.add_argument("--cap-other", type=int, default=4)
    ap.add_argument("--cap-neg", type=int, default=3)
    ap.add_argument("--max-per-identity", type=int, default=2)
    ap.add_argument("--seed", default="b10")
    ap.add_argument("--out-csv", type=Path, required=True)
    ap.add_argument("--out-strata", type=Path, required=True)
    ap.add_argument("--out-summary", type=Path, required=True)
    a = ap.parse_args(argv)

    import psycopg

    queries = load_queries(a.probes)
    groups = groups_of()
    cand_pids = sorted({int(q["pid"]) for q in queries})
    row_pids = {int(r[0]) for q in queries for r in q["rows"] if r and r[0] is not None}
    e = env(a.env)
    conn = psycopg.connect(host=e.get("POSTGRES_HOST", "localhost"), port=e.get("POSTGRES_PORT", "5434"),
                           dbname=e.get("POSTGRES_DB", "mse_dev"), user=e.get("POSTGRES_USER"),
                           password=e.get("POSTGRES_PASSWORD"), options="-c default_transaction_read_only=on")
    all_pids = sorted(row_pids | set(cand_pids))
    with conn.cursor() as cur:
        cur.execute("SELECT product_id, supplier_id, is_active, listing_kind, title, title_core FROM products "
                    "WHERE product_id = ANY(%s)", (all_pids,))
        prod = {int(r[0]): {"sid": r[1], "active": r[2], "kind": r[3], "title": r[4] or "", "core": r[5] or ""}
                for r in cur.fetchall()}
        sids = sorted({p["sid"] for p in prod.values() if p["sid"] is not None})
        cur.execute("SELECT supplier_id, group_id FROM supplier_groups WHERE version = %s AND supplier_id = ANY(%s)",
                    (a.sg_version, sids))
        grp = {int(r[0]): int(r[1]) for r in cur.fetchall()}
        cur.execute("SELECT product_id, cluster_id FROM cluster_membership_v2 WHERE build_version = %s "
                    "AND level = 'PRODUCT' AND product_id = ANY(%s)", (a.build, all_pids))
        cluster = {int(r[0]): int(r[1]) for r in cur.fetchall()}

    def ident(pid: int) -> str:
        sid = prod[pid]["sid"]
        return f"g{grp[sid]}" if sid in grp else f"acc{sid}"

    # opciones por candidato (antes de etiquetas y lotes), con su modo y puesto
    stats = Counter()
    raw: dict[tuple[int, int], dict] = {}  # (candidato, otro) -> mejor aparición
    for q in queries:
        cpid = int(q["pid"])
        if cpid not in prod:
            stats["candidato_fuera_de_bd"] += 1
            continue
        for rank, r in enumerate(q["rows"], start=1):
            stats["filas"] += 1
            other = int(r[0])
            if other == cpid:
                stats["el_propio_candidato"] += 1
                continue
            if other not in prod:
                stats["fuera_de_mse_dev"] += 1
                continue
            if not (prod[other]["active"] and prod[other]["kind"] == "PRODUCT"):
                stats["no_vendible"] += 1
                continue
            if ident(other) == ident(cpid):
                stats["misma_identidad"] += 1
                continue
            group = groups.get(cpid, ("pos:otro", ""))[0]
            order = NEG_ORDER if group.startswith("neg:") else POS_ORDER
            k = (cpid, other)
            prev = raw.get(k)
            if prev is None or (order[q["mode"]], rank) < (order[prev["mode"]], prev["rank"]):
                raw[k] = {"cand": cpid, "other": other, "mode": q["mode"], "q": q["q"], "rank": rank,
                          "file": q["file"], "group": group, "rival": ident(other)}
            stats["elegibles_con_repetidos"] += 1
    stats["elegibles"] = len(raw)

    labeled: set[tuple[int, int]] = set()
    keys = sorted({key(c, o) for c, o in raw})
    with conn.cursor() as cur:
        cur.execute("SELECT DISTINCT l.pid_a, l.pid_b FROM pair_labels l JOIN unnest(%s::bigint[], %s::bigint[]) "
                    "AS k(a, b) ON l.pid_a = k.a AND l.pid_b = k.b", ([k[0] for k in keys], [k[1] for k in keys]))
        labeled = {(int(r[0]), int(r[1])) for r in cur.fetchall()}
        cur.execute(
            "SELECT k.a, k.b, 1 - (ta.emb_bge <=> tb.emb_bge) FROM unnest(%s::bigint[], %s::bigint[]) AS k(a, b) "
            "JOIN product_title_embeddings ta ON ta.product_id = k.a "
            "JOIN product_title_embeddings tb ON tb.product_id = k.b "
            "WHERE ta.emb_bge IS NOT NULL AND tb.emb_bge IS NOT NULL",
            ([k[0] for k in keys], [k[1] for k in keys]))
        bge = {(int(r[0]), int(r[1])): float(r[2]) for r in cur.fetchall()}
    exported = exported_keys(a.batches_dir) if a.batches_dir.is_dir() else set()

    cands: dict[int, list[dict]] = defaultdict(list)
    for (c, o), opt in raw.items():
        k = key(c, o)
        if k in labeled:
            stats["con_etiqueta"] += 1
            continue
        if k in exported:
            stats["en_otro_lote"] += 1
            continue
        if k in bge:
            opt["sim"], opt["sim_src"] = round(bge[k], 4), "bge"
        else:
            ta, tb = (" ".join((prod[p]["core"] or prod[p]["title"]).lower().split()) for p in (c, o))
            opt["sim"] = round(difflib.SequenceMatcher(None, ta, tb).ratio(), 4)
            opt["sim_src"] = "difflib"
        cands[c].append(opt)
    caps = {"pos:falso_unico": a.cap_pos, "pos:otro": a.cap_other, "neg:unico": a.cap_neg, "neg:tipo": a.cap_neg}
    chosen = select(cands, caps, a.max_per_identity)

    # salidas
    for p in (a.out_csv, a.out_strata, a.out_summary):
        p.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    for o in chosen:
        pa, pb = key(o["cand"], o["other"])
        same_cluster = cluster.get(pa) is not None and cluster.get(pa) == cluster.get(pb)
        rows.append({**o, "pid_a": pa, "pid_b": pb, "origin": f"dropi:{o['mode']}", "same_cluster": same_cluster})
    rows.sort(key=lambda r: order_key(a.seed, r["pid_a"], r["pid_b"]))
    with open(a.out_csv, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["pid_a", "pid_b", "origin"])
        for r in rows:
            w.writerow([r["pid_a"], r["pid_b"], r["origin"]])
    with open(a.out_strata, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["pair_id", "candidato", "otro", "grupo", "nombre_candidato", "modo", "consulta", "puesto",
                    "sim", "sim_src", "identidad_candidato", "identidad_otro", "mismo_cluster_" + a.build, "sonda"])
        for r in rows:
            w.writerow([f"{r['pid_a']}-{r['pid_b']}", r["cand"], r["other"], r["group"],
                        groups.get(r["cand"], ("", prod[r["cand"]]["title"][:40]))[1] or prod[r["cand"]]["title"][:40],
                        r["mode"], r["q"], r["rank"], r["sim"], r["sim_src"], ident(r["cand"]), r["rival"],
                        int(r["same_cluster"]), r["file"]])

    by_group = Counter(r["group"] for r in rows)
    by_mode = Counter(r["mode"] for r in rows)
    by_gm = Counter((r["group"], r["mode"]) for r in rows)
    by_cand = defaultdict(Counter)
    for r in rows:
        by_cand[r["cand"]][r["mode"]] += 1
    avail = {c: len(v) for c, v in cands.items()}
    n = len(rows)
    lines = [
        "# Cola `dropi`: pares a partir de las sondas del buscador de Dropi (generado)",
        "",
        f"- Comando: `py scripts/exp/dropi_probe_pairs.py {' '.join(sys.argv[1:] if argv is None else argv)}`",
        f"- Sondas: `{Path(a.probes).name}` → {len(queries)} consultas de {len(cand_pids)} candidatos; identidad "
        f"`{a.sg_version}`; clúster de `{a.build}` solo informativo; semilla del orden `{a.seed}`.",
        f"- Topes: falsos únicos {a.cap_pos}, otros {a.cap_other}, negativos {a.cap_neg} por candidato; "
        f"≤ {a.max_per_identity} por identidad rival (primero 1).",
        "",
        "## Embudo",
        "",
        "| paso | filas |",
        "|---|---:|",
    ]
    for k_ in ("filas", "el_propio_candidato", "fuera_de_mse_dev", "no_vendible", "misma_identidad",
               "elegibles_con_repetidos", "elegibles", "con_etiqueta", "en_otro_lote"):
        lines.append(f"| {k_} | {stats.get(k_, 0)} |")
    lines += [f"| elegidos | {n} |", "", "## Por grupo y modo", "",
              "| grupo | cls | sem | img | total | % |", "|---|---:|---:|---:|---:|---:|"]
    for g in ("pos:falso_unico", "pos:otro", "neg:unico", "neg:tipo"):
        lines.append(f"| {g} | {by_gm[(g, 'cls')]} | {by_gm[(g, 'sem')]} | {by_gm[(g, 'img')]} | {by_group[g]} | "
                     f"{100 * by_group[g] / n:.1f} |" if n else f"| {g} | 0 | 0 | 0 | 0 | — |")
    lines.append(f"| **total** | {by_mode['cls']} | {by_mode['sem']} | {by_mode['img']} | {n} | 100 |")
    same = sum(1 for r in rows if r["same_cluster"])
    lines += ["", f"- Pares que ya comparten clúster en `{a.build}`: {same}.",
              f"- Parecido de título: bge {sum(1 for r in rows if r['sim_src'] == 'bge')}, "
              f"difflib (sin embedding) {sum(1 for r in rows if r['sim_src'] == 'difflib')}.",
              "", "## Por candidato", "",
              "| candidato | grupo | nombre / título | elegibles | cls | sem | img | elegidos |",
              "|---:|---|---|---:|---:|---:|---:|---:|"]
    for c in sorted(set(avail) | set(by_cand), key=lambda c: (groups.get(c, ("pos:otro",))[0], c)):
        g, name = groups.get(c, ("pos:otro", ""))
        name = (name or prod[c]["title"][:40]).replace("|", "/")
        bc = by_cand.get(c, Counter())
        lines.append(f"| {c} | {g} | {name} | {avail.get(c, 0)} | {bc['cls']} | {bc['sem']} | {bc['img']} | "
                     f"{sum(bc.values())} |")
    no_pairs = [c for c in cand_pids if c not in avail]
    lines += ["", f"Candidatos sin ningún par elegible ({len(no_pairs)}): "
              + ", ".join(f"{c}" + (f" ({groups[c][0]})" if c in groups else "") for c in no_pairs)]
    a.out_summary.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"{n} pares ({dict(by_group)}); modos {dict(by_mode)}; candidatos con pares {len(by_cand)} de "
          f"{len(cand_pids)}; embudo {dict(stats)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
