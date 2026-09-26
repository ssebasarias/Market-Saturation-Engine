"""Consultas SQL de SOLO LECTURA contra la BD del proyecto (mse_dev) por TCP, sin `docker exec`.

Por qué existe: el 2026-09-25 `docker exec ... psql` se colgaba desde las 13:00 y el agente-refresco pasó a
consultar por TCP con psycopg2 (docs/evidencia/2026-09-25-refresco-cv2.5.md, cabecera). Este script es esa
herramienta, sin rutas de una sesión concreta.

Uso (desde cualquier carpeta del checkout):
    py .claude/skills/mse-contexto/scripts/sql_ro.py -f .claude/skills/mse-refresco/scripts/foto-bd.sql
    py .claude/skills/mse-contexto/scripts/sql_ro.py -f .claude/skills/mse-refresco/scripts/resumen-build.sql \
        -v b=cv2.5 -v old=cv2.3
    echo "SELECT count(*) FROM products;" | py .claude/skills/mse-contexto/scripts/sql_ro.py

- Credenciales: las lee del `.env` del checkout (el primero hacia arriba desde el directorio actual que tenga
  también `manage.py`) o de `--env`. Nunca las imprime.
- La sesión es READ ONLY: un INSERT/UPDATE/DELETE falla y además se hace rollback al final.
- `-v clave=valor` sustituye `{clave}` en el SQL (texto literal: úselo solo con valores propios, no de terceros).
- Las sentencias se separan por `;` al final de línea. Cada resultado sale separado por ` | `.
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path


def find_env(start: Path) -> Path | None:
    for d in [start, *start.parents]:
        if (d / ".env").is_file() and (d / "manage.py").is_file():
            return d / ".env"
    return None


def read_env(path: Path) -> dict:
    env: dict = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            env[k.strip()] = v.strip().strip('"').strip("'")
    return env


def split_statements(sql: str) -> list[str]:
    out, cur = [], []
    for line in sql.splitlines():
        if line.strip().startswith("--") and not cur:
            continue
        cur.append(line)
        if line.rstrip().endswith(";"):
            stmt = "\n".join(cur).strip().rstrip(";").strip()
            if stmt:
                out.append(stmt)
            cur = []
    tail = "\n".join(cur).strip().rstrip(";").strip()
    if tail:
        out.append(tail)
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="SQL de solo lectura contra mse_dev (TCP)")
    ap.add_argument("-f", "--file", help="archivo .sql (por defecto, la entrada estándar)")
    ap.add_argument("-v", "--var", action="append", default=[], help="clave=valor para {clave} en el SQL")
    ap.add_argument("--env", help="ruta del .env (por defecto, el del checkout)")
    ap.add_argument("--timeout", type=int, default=int(os.environ.get("QT", "300")), help="statement_timeout en s")
    args = ap.parse_args()

    env_path = Path(args.env) if args.env else find_env(Path.cwd())
    if env_path is None or not env_path.is_file():
        print("No encuentro el .env del checkout (use --env).", file=sys.stderr)
        return 2
    env = read_env(env_path)
    # Las variables reales del entorno ganan, como en config/settings.py (D-037).
    get = lambda k, d=None: os.environ.get(k) or env.get(k) or d  # noqa: E731

    sql = Path(args.file).read_text(encoding="utf-8") if args.file else sys.stdin.read()
    for item in args.var:
        k, _, v = item.partition("=")
        sql = sql.replace("{" + k + "}", v)

    import psycopg2  # instalado con requirements.txt (Django lo usa)

    conn = psycopg2.connect(
        host=get("POSTGRES_HOST", "localhost"), port=get("POSTGRES_PORT", "5434"),
        dbname=get("POSTGRES_DB", "mse_dev"), user=get("POSTGRES_USER"), password=get("POSTGRES_PASSWORD"),
        connect_timeout=15,
    )
    conn.set_session(readonly=True, autocommit=False)
    cur = conn.cursor()
    cur.execute(f"SET statement_timeout = '{int(args.timeout)}s'")
    t0 = time.time()
    try:
        for stmt in split_statements(sql):
            cur.execute(stmt)
            if cur.description:
                cols = [d[0] for d in cur.description]
                rows = cur.fetchall()
                print(" | ".join(cols))
                for r in rows:
                    print(" | ".join("" if x is None else str(x) for x in r))
                print(f"-- {len(rows)} filas")
    finally:
        conn.rollback()
        conn.close()
    print(f"-- {time.time() - t0:.1f} s", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
