"""``services/pg_compat``: bulk PostgreSQL I/O that works with psycopg 3 or psycopg2 (H-705, H-715, D-700)."""
from __future__ import annotations

import datetime as dt

import numpy as np
import pytest

from saturation_engine.services import pg_compat as pc


# ----------------------------------------------------------------------------- pure
def test_parse_pgvector_send_reads_float4_big_endian():
    vals = np.array([0.5, -1.0, 2.25], dtype=">f4")
    blob = np.array([3, 0], dtype=">u2").tobytes() + vals.tobytes()
    out = pc.parse_pgvector_send([blob, bytearray(blob)], dim=3)
    assert out.dtype == np.float32 and out.shape == (2, 3)
    assert out[1].tolist() == [0.5, -1.0, 2.25]
    assert pc.parse_pgvector_send([], dim=3).shape == (0, 3)
    with pytest.raises(ValueError):
        pc.parse_pgvector_send([blob], dim=4)


def test_parse_halfvec_reads_float16_big_endian():
    vals = np.array([0.5, -1.0, 2.0], dtype=">f2")
    blob = np.array([3, 0], dtype=">u2").tobytes() + vals.tobytes()
    out = pc.parse_halfvec([blob], dim=3)
    assert out.dtype == np.float32 and out[0].tolist() == [0.5, -1.0, 2.0]
    assert pc.parse_halfvec([], dim=3).shape == (0, 3)


def test_copy_text_value_formats_every_type():
    v = pc.copy_text_value
    assert v(None) == "\\N" and v(True) == "t" and v(False) == "f"
    assert v(7) == "7" and v(np.int64(7)) == "7" and v(np.bool_(True)) == "t"
    assert v(0.1) == "0.1" and v(float("nan")) == "NaN" and v(float("inf")) == "Infinity"
    assert v(float("-inf")) == "-Infinity" and v(np.float32(0.5)) == "0.5"
    assert v("a\tb\nc\\d\re") == "a\\tb\\nc\\\\d\\re"
    assert v({"a": [1, None]}) == '{"a": [1, null]}'
    assert v(dt.datetime(2026, 10, 15, 8, 0, tzinfo=dt.timezone.utc)) == "2026-10-15T08:00:00+00:00"
    assert v(np.array([0.5, 1.0], dtype=np.float32)) == "[0.5,1.0]"
    assert list(pc.copy_text_lines([(1, None), ("x", 2.5)])) == ["1\t\\N\n", "x\t2.5\n"]


def test_psycopg3_usable_honours_the_force_flag(monkeypatch):
    monkeypatch.setenv("MSE_FORCE_PSYCOPG2", "1")
    assert pc.psycopg3_usable() is False
    monkeypatch.setenv("MSE_FORCE_PSYCOPG2", "0")
    monkeypatch.setattr(pc, "_USABLE", True)
    assert pc.psycopg3_usable() is True
    monkeypatch.delenv("MSE_FORCE_PSYCOPG2")
    monkeypatch.setattr(pc, "_USABLE", False)  # DLL blocked: ImportError was cached
    assert pc.psycopg3_usable() is False


def test_psycopg3_usable_is_false_when_the_import_fails(monkeypatch):
    import sys

    monkeypatch.delenv("MSE_FORCE_PSYCOPG2", raising=False)
    monkeypatch.setattr(pc, "_USABLE", None)
    monkeypatch.setitem(sys.modules, "psycopg", None)  # `import psycopg` -> ImportError
    assert pc.psycopg3_usable() is False
    monkeypatch.setattr(pc, "_USABLE", None)


# ----------------------------------------------------------------------------- database
def _vec(i, dim=8):
    rng = np.random.default_rng(i)
    return rng.standard_normal(dim).astype(np.float32)


@pytest.mark.django_db
def test_fetch_vectors_same_result_with_both_drivers(monkeypatch):
    from django.db import connection

    monkeypatch.delenv("MSE_FORCE_PSYCOPG2", raising=False)
    with connection.cursor() as cur:
        cur.execute("CREATE TEMP TABLE _pgc_v (id bigint, v vector(8))")
        for i in (5, 2, 9, 7):
            cur.execute("INSERT INTO _pgc_v VALUES (%s, %s::vector)", [i, "[" + ",".join(repr(float(x)) for x in _vec(i)) + "]"])
        cur.execute("INSERT INTO _pgc_v VALUES (11, NULL)")
    sql = "SELECT id, v FROM _pgc_v WHERE id = ANY(%s) ORDER BY id"
    ids_a, m_a = pc.fetch_vectors(sql, [[2, 5, 7, 9, 11]], 8)
    monkeypatch.setenv("MSE_FORCE_PSYCOPG2", "1")
    ids_b, m_b = pc.fetch_vectors(sql, [[2, 5, 7, 9, 11]], 8)
    assert ids_a.tolist() == ids_b.tolist() == [2, 5, 7, 9]
    assert m_a.dtype == m_b.dtype == np.float32 and m_a.shape == (4, 8)
    np.testing.assert_array_equal(m_a, m_b)
    np.testing.assert_allclose(m_b[0], _vec(2), rtol=1e-6)
    ids_c, m_c = pc.fetch_vectors(sql, [[99]], 8)
    assert ids_c.shape == (0,) and m_c.shape == (0, 8)


@pytest.mark.django_db
def test_iter_batches_client_and_named_cursors_agree():
    from django.db import connection

    with connection.cursor() as cur:
        cur.execute("CREATE TEMP TABLE _pgc_b (id bigint, x float8)")
        cur.execute("INSERT INTO _pgc_b SELECT g, g * 0.5 FROM generate_series(1, 25) g")
    sql = "SELECT id, x FROM _pgc_b WHERE id > %s ORDER BY id"
    a = [r for batch in pc.iter_batches(sql, [3], 10) for r in batch]
    b = [r for batch in pc.iter_batches(sql, [3], 10, name="mse_test_batches") for r in batch]
    assert len(a) == 22 and a == b and a[0] == (4, 2.0)


@pytest.mark.django_db
def test_copy_rows_text_format_roundtrip_through_a_psycopg2_connection():
    """The psycopg2 branch of ``copy_rows`` on a real psycopg2 connection (the one Django falls back to)."""
    import psycopg2
    from django.db import connection

    cfg = connection.settings_dict
    conn = psycopg2.connect(dbname=cfg["NAME"], user=cfg["USER"], password=cfg["PASSWORD"], host=cfg["HOST"],
                            port=cfg["PORT"])
    try:
        when = dt.datetime(2026, 10, 15, 8, 0, tzinfo=dt.timezone.utc)
        rows = [(1, "plain", 0.25, True, None, {"k": [1, 2]}, when, _vec(1)),
                (2, "tab\tnl\nbs\\ end", float("nan"), False, 3, None, None, _vec(2)),
                (np.int64(3), "ñandú «x»", np.float32(1.5), np.bool_(True), np.int64(4), {}, when, None)]
        with conn.cursor() as cur:
            cur.execute("CREATE TEMP TABLE _pgc_c (id bigint, s text, f float8, b bool, i int, j jsonb, "
                        "t timestamptz, v vector(8))")
            seen = []
            n = pc.copy_rows(cur, "_pgc_c", ("id", "s", "f", "b", "i", "j", "t", "v"), iter(rows), block=2,
                             progress=seen.append, every=2)
            assert n == 3 and seen == [2]
            cur.execute("SELECT id, s, f, b, i, j, t, v::text FROM _pgc_c ORDER BY id")
            got = cur.fetchall()
        assert got[0][:6] == (1, "plain", 0.25, True, None, {"k": [1, 2]}) and got[0][6] == when
        assert got[1][1] == "tab\tnl\nbs\\ end" and np.isnan(got[1][2]) and got[1][3] is False and got[1][5] is None
        assert got[2][1] == "ñandú «x»" and got[2][2] == 1.5 and got[2][4] == 4 and got[2][5] == {} and got[2][7] is None
        np.testing.assert_allclose(np.array(eval(got[0][7])), _vec(1), rtol=1e-6)
    finally:
        conn.rollback()
        conn.close()


@pytest.mark.django_db
def test_title_embeddings_upsert_works_when_psycopg3_is_blocked(monkeypatch):
    """``_copy_upsert`` falls back to the text COPY branch when psycopg 3 is not usable (H-705)."""
    from django.db import connection

    from saturation_engine.services import title_embeddings as te

    monkeypatch.setenv("MSE_FORCE_PSYCOPG2", "1")
    with connection.cursor() as cur:
        cur.execute("CREATE TEMP TABLE _pgc_u (id bigint, emb vector(8), txt text, mv jsonb)")
    rows = [(1, _vec(1), "a", {"bge": {"m": 1}}), (2, _vec(2), "b\tc", {"bge": {"m": 1}})]
    n = te._copy_upsert(["bigint", "vector", "text", "jsonb"], ["id", "emb", "txt", "mv"], rows,
                        "INSERT INTO _pgc_u SELECT id, emb, txt, mv FROM _pte_tmp")
    assert n == 2
    with connection.cursor() as cur:
        cur.execute("SELECT id, txt, mv->'bge'->>'m' FROM _pgc_u ORDER BY id")
        assert cur.fetchall() == [(1, "a", "1"), (2, "b\tc", "1")]
