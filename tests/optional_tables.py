"""Test helpers for tables that production code reads defensively (``to_regclass``).

Some of those tables are created by migrations on ``desarrollo``
(``candidate_pairs`` and ``product_title_embeddings`` — 0008, ``image_hashes`` —
0004); others still live on feature branches (``pair_judgments`` on
``feat/pair-judge``, ``product_concepts`` / ``concepts`` on ``feat/concept-v2``).
Tests must cover both states no matter which branches are merged:

* :func:`tables_hidden` simulates "table missing" by renaming the tables that
  exist for the duration of the block (inside the test transaction) and
  restoring them in ``finally``.
* :func:`ad_hoc_table` creates a table with raw DDL only when no migration made
  it, and drops it again in ``finally`` (only if it created it).
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from django.db import DatabaseError, connection, transaction

HIDDEN_SUFFIX = "__hidden"


def table_exists(name: str) -> bool:
    with connection.cursor() as cur:
        cur.execute("SELECT to_regclass(%s) IS NOT NULL", [name])
        return bool(cur.fetchone()[0])


@contextmanager
def tables_hidden(*names: str) -> Iterator[list[str]]:
    """Make ``names`` look absent (``to_regclass`` → NULL) inside the block.

    Existing tables are renamed to ``<name>__hidden``; absent ones are left
    alone. A stand-in table created inside the block under the original name is
    dropped before the real one is restored.
    """
    qn = connection.ops.quote_name
    hidden = [n for n in names if table_exists(n)]
    with connection.cursor() as cur:
        for n in hidden:
            cur.execute(f"ALTER TABLE {qn(n)} RENAME TO {qn(n + HIDDEN_SUFFIX)}")
    try:
        # Savepoint: a failing query inside the block must not leave the
        # transaction aborted, otherwise the restore below could not run.
        with transaction.atomic():
            yield hidden
    finally:
        with connection.cursor() as cur:
            for n in hidden:
                cur.execute(f"DROP TABLE IF EXISTS {qn(n)}")
                cur.execute(f"ALTER TABLE {qn(n + HIDDEN_SUFFIX)} RENAME TO {qn(n)}")


@contextmanager
def ad_hoc_table(name: str, ddl: str) -> Iterator[bool]:
    """Create ``name`` with ``ddl`` (``CREATE TABLE IF NOT EXISTS …``) unless it already exists.

    Yields whether the table was created here. Once a migration adds the real
    table, creation is skipped and the caller's rows go into the real table.
    """
    created = not table_exists(name)
    if created:
        with connection.cursor() as cur:
            cur.execute(ddl)
    try:
        yield created
    finally:
        if created:
            try:
                with connection.cursor() as cur:
                    cur.execute(f"DROP TABLE IF EXISTS {connection.ops.quote_name(name)}")
            except DatabaseError:
                pass  # transaction already aborted: the test rollback removes the table anyway
