"""Conexión de solo lectura a mse_dev (la de sql_ro.py y sobreparticion/scripts/db.py) y constantes del build medido."""
import os
import sys
from pathlib import Path

REPO = Path("C:/Users/guerr/Documents/market-saturation-engine")
sys.path.insert(0, str(REPO / ".claude/skills/mse-contexto/scripts"))
from sql_ro import read_env  # noqa: E402

BUILD = "cv2.8"
PAIRS = "rv2.3"
SG = "sg-v2"
SCORER = "ps2"
CUT = "2026-09-28T05:40:00-05:00"  # corte T de cv2.8
STRONG = ["VISUAL_HIGH", "PHASH", "TITLE_EXACT", "SCORER_ACCEPT", "JUDGE_SAME", "HUMAN_SAME"]


def connect(timeout_s: int = 600):
    import psycopg2

    env = read_env(REPO / ".env")
    get = lambda k, d=None: os.environ.get(k) or env.get(k) or d  # noqa: E731
    conn = psycopg2.connect(
        host=get("POSTGRES_HOST", "localhost"), port=get("POSTGRES_PORT", "5434"),
        dbname=get("POSTGRES_DB", "mse_dev"), user=get("POSTGRES_USER"), password=get("POSTGRES_PASSWORD"),
        connect_timeout=15,
    )
    conn.set_session(readonly=True, autocommit=False)
    cur = conn.cursor()
    cur.execute(f"SET statement_timeout = '{int(timeout_s)}s'")
    return conn
