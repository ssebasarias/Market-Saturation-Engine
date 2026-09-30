"""Cabeza por defecto de la API (`scope=todos&exclude_catalog=1&deliverable=1`) de dos builds, por categoría y global
(agente-refresco-cv29, 2026-09-30). Solo lectura: GET a la API y SQL de solo lectura (credenciales del `.env`, nunca
impresas).

Para cada categoría (`categoria=<category_primary>`) toma los `--top` primeros de cada build y, para cada fila del
build viejo, busca en el nuevo el clúster que más miembros PRODUCT comparte (`cluster_membership_v2`) y su puesto en
la misma consulta de la API (si está en las primeras `--depth` filas) o, si no, su estado en `winners_v2`.

    py docs/evidencia/refresco-cv2.9/cabeza_api.py --old cv2.8 --new cv2.9 --base http://localhost:8013 \
        --out docs/evidencia/refresco-cv2.9/cabeza-api-cv2.8-vs-cv2.9.md --json-out docs/evidencia/refresco-cv2.9/cabeza-api.json
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / ".claude" / "skills" / "mse-contexto" / "scripts"))
from sql_ro import find_env, read_env  # noqa: E402

CATS = ["Belleza", "Bienestar", "Salud", "Herramientas", "Tecnologia", "Hogar"]
BASE_Q = {"scope": "todos", "exclude_catalog": "1", "deliverable": "1"}


def api(base: str, build: str, extra: dict, page_size: int, page: int = 1) -> dict:
    q = dict(BASE_Q, build=build, page_size=str(page_size), page=str(page), **extra)
    url = f"{base}/api/v2/winners/?{urllib.parse.urlencode(q)}"
    t0 = time.time()
    with urllib.request.urlopen(url, timeout=300) as r:
        d = json.loads(r.read().decode("utf-8"))
    d["_secs"] = round(time.time() - t0, 2)
    d["_url"] = url
    return d


def fetch(base: str, build: str, extra: dict, depth: int) -> tuple[dict, list[dict]]:
    """Primera página (meta) y las primeras `depth` filas (páginas de 100)."""
    rows: list[dict] = []
    first = None
    page = 1
    while len(rows) < depth:
        d = api(base, build, extra, 100, page)
        first = first or d
        rows.extend(d["results"])
        if not d.get("next"):
            break
        page += 1
    return first, rows[:depth]


def connect():
    import psycopg2

    env = read_env(find_env(ROOT))
    c = psycopg2.connect(host=env.get("POSTGRES_HOST", "localhost"), port=env.get("POSTGRES_PORT", "5434"),
                         dbname=env.get("POSTGRES_DB", "mse_dev"), user=env.get("POSTGRES_USER"),
                         password=env.get("POSTGRES_PASSWORD"), connect_timeout=15)
    c.set_session(readonly=True, autocommit=False)
    return c


def best_match(cur, clusters_old: list[int], new: str) -> dict[int, dict]:
    if not clusters_old:
        return {}
    cur.execute(
        """
        WITH mo AS (
          SELECT m0.cluster_id AS c0, m1.cluster_id AS c1, count(*) AS n
          FROM cluster_membership_v2 m0
          JOIN cluster_membership_v2 m1 ON m1.product_id = m0.product_id AND m1.build_version = %s AND m1.level = 'PRODUCT'
          WHERE m0.cluster_id = ANY(%s) AND m0.level = 'PRODUCT'
          GROUP BY 1, 2),
        best AS (SELECT DISTINCT ON (c0) c0, c1, n FROM mo ORDER BY c0, n DESC, c1)
        SELECT b.c0, b.c1, b.n, w.n_suppliers, w.is_candidate, w.is_deliverable, w.rank_v2,
               (w.ranking_breakdown -> 'gate' -> 'failed')::text, c.n_listings
        FROM best b JOIN winners_v2 w ON w.cluster_id = b.c1 AND w.build_version = %s
        JOIN clusters_v2 c ON c.cluster_id = b.c1
        """,
        [new, clusters_old, new],
    )
    out = {}
    for c0, c1, n, k, cand, ent, rank, failed, nl in cur.fetchall():
        out[c0] = {"cluster": c1, "shared": n, "k": k, "candidate": cand, "deliverable": ent, "rank_v2": rank,
                   "gate_failed": failed, "n_listings": nl}
    return out


def short(r: dict) -> dict:
    return {"cluster_id": r["cluster_id"], "title": (r.get("canonical_title") or "")[:60], "nivel": r.get("nivel"),
            "k": r.get("n_suppliers"), "cuentas": r.get("n_accounts"), "n_listings": r.get("n_listings"),
            "p": r.get("p_low_saturation"), "rank_v2": r.get("rank_v2"),
            "tipo": (r.get("type_competition") or {}).get("version") if isinstance(r.get("type_competition"), dict) else None,
            "marca": (r.get("brand_competition") or {}).get("suppliers") if isinstance(r.get("brand_competition"), dict) else None,
            "concepto": (r.get("concept_competition") or {}).get("suppliers") if isinstance(r.get("concept_competition"), dict) else None,
            "vigencia": r.get("vigencia")}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--old", default="cv2.8")
    ap.add_argument("--new", default="cv2.9")
    ap.add_argument("--base", default="http://localhost:8013")
    ap.add_argument("--top", type=int, default=12)
    ap.add_argument("--depth", type=int, default=300, help="filas del build nuevo donde buscar el puesto")
    ap.add_argument("--cats", default=",".join(CATS))
    ap.add_argument("--out", required=True)
    ap.add_argument("--json-out")
    a = ap.parse_args()

    conn = connect()
    cur = conn.cursor()
    cur.execute("SET statement_timeout = '300s'")
    cats = [c for c in a.cats.split(",") if c]
    res: dict = {"old": a.old, "new": a.new, "base": a.base, "query": BASE_Q, "top": a.top, "global": {}, "cats": {}}
    lines = [f"# Cabeza por defecto de la API: `{a.old}` frente a `{a.new}`", "",
             f"Generado por `cabeza_api.py` ({time.strftime('%Y-%m-%d %H:%M')}), API {a.base}, consulta "
             f"`scope=todos&exclude_catalog=1&deliverable=1` + `build=` (+ `categoria=`). «En {a.new}» = el clúster de "
             f"{a.new} que más miembros comparte y su puesto en la misma consulta (primeras {a.depth} filas).", ""]

    # Global: niveles
    lines += ["## Niveles globales (`meta.nivel_resumen`)", "", f"| nivel | {a.old} | {a.new} |", "|---|---:|---:|"]
    g = {}
    for b in (a.old, a.new):
        d = api(a.base, b, {}, 1)
        g[b] = {"count": d["count"], "niveles": {x["nivel"]: x["n"] for x in d.get("nivel_resumen") or []},
                "secs": d["_secs"], "type_version": d.get("type_version"), "concept_version": d.get("concept_version"),
                "brand_version": d.get("brand_version"), "ranking_version": d.get("ranking_version"),
                "vigencia_version": d.get("vigencia_version"), "type_counts": d.get("type_counts")}
    for nv in ["muy_baja", "baja", "media", "alta", "descartable"]:
        lines.append(f"| {nv} | {g[a.old]['niveles'].get(nv, 0):,} | {g[a.new]['niveles'].get(nv, 0):,} |")
    lines.append(f"| **total** | {g[a.old]['count']:,} | {g[a.new]['count']:,} |")
    for key in ["ranking_version", "type_version", "concept_version", "brand_version", "vigencia_version"]:
        lines.append(f"| `{key}` | {g[a.old][key]} | {g[a.new][key]} |")
    lines.append("")
    res["global"] = g

    for cat in [None] + cats:
        extra = {"categoria": cat} if cat else {}
        name = cat or "global (sin categoría)"
        mo, ro = fetch(a.base, a.old, extra, a.top)
        mn, rn = fetch(a.base, a.new, extra, max(a.depth, a.top))
        pos_new = {r["cluster_id"]: i + 1 for i, r in enumerate(rn)}
        match = best_match(cur, [r["cluster_id"] for r in ro], a.new)
        # y al revés: de dónde vienen los nuevos
        back = best_match(cur, [r["cluster_id"] for r in rn[:a.top]], a.old)
        _, ro_all = fetch(a.base, a.old, extra, a.depth)
        pos_old = {r["cluster_id"]: i + 1 for i, r in enumerate(ro_all)}
        keep = sum(1 for r in ro if match.get(r["cluster_id"]) and pos_new.get(match[r["cluster_id"]]["cluster"], 999) <= a.top)
        entry = {"count_old": mo["count"], "count_new": mn["count"], "niveles_old": mo.get("nivel_resumen"),
                 "niveles_new": mn.get("nivel_resumen"), "old": [], "new": [], "kept_in_top": keep}
        lines += [f"## {name}", "",
                  f"Filas en la consulta: {a.old} {mo['count']:,} · {a.new} {mn['count']:,}. "
                  f"De los {len(ro)} primeros de {a.old}, **{keep}** siguen entre los {a.top} primeros de {a.new}.", "",
                  f"| # | {a.old}: título | nivel · k | en {a.new}: puesto · nivel · k (miembros comunes) | si no está: estado en {a.new} |",
                  "|---:|---|---|---|---|"]
        for i, r in enumerate(ro, 1):
            m = match.get(r["cluster_id"])
            s = short(r)
            if m:
                p = pos_new.get(m["cluster"])
                rnrow = next((x for x in rn if x["cluster_id"] == m["cluster"]), None)
                where = (f"{p} · {rnrow['nivel']} · {rnrow['n_suppliers']} ({m['shared']})" if p else "—")
                state = "" if p else (f"k {m['k']}, cand {m['candidate']}, entregable {m['deliverable']}, "
                                      f"rank_v2 {m['rank_v2']}, compuerta {m['gate_failed']}")
            else:
                where, state = "—", "sin clúster (fuera del universo)"
            lines.append(f"| {i} | {s['title']} (`{r['cluster_id']}`) | {s['nivel']} · {s['k']} | {where} | {state} |")
            entry["old"].append({**s, "match": m, "pos_new": pos_new.get(m["cluster"]) if m else None})
        lines += ["", f"| # | {a.new}: título | nivel · k · cuentas · listados | viene de {a.old}: puesto en la consulta (miembros comunes) |",
                  "|---:|---|---|---|"]
        for i, r in enumerate(rn[:a.top], 1):
            s = short(r)
            b = back.get(r["cluster_id"])
            src = (f"{pos_old.get(b['cluster'], '> ' + str(a.depth))} (`{b['cluster']}`, {b['shared']}; k {b['k']})"
                   if b else "nuevo (sin miembros en el build viejo)")
            lines.append(f"| {i} | {s['title']} (`{r['cluster_id']}`) | {s['nivel']} · {s['k']} · {s['cuentas']} · "
                         f"{s['n_listings']} | {src} |")
            entry["new"].append({**s, "from_old": b, "pos_old": pos_old.get(b["cluster"]) if b else None})
        lines.append("")
        res["cats"][name] = entry

    conn.rollback()
    conn.close()
    Path(a.out).write_text("\n".join(lines) + "\n", encoding="utf-8")
    if a.json_out:
        Path(a.json_out).write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    print(f"ok: {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
