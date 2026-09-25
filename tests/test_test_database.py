"""H-130: the session runs on this checkout's own test database (tests/conftest.py)."""

import pytest


@pytest.mark.django_db
def test_session_uses_the_per_checkout_test_database():
    from django.db import connection

    from tests.conftest import worktree_test_db_name

    assert connection.settings_dict["NAME"] == worktree_test_db_name()
    assert connection.settings_dict["NAME"] not in ("test_mse_dev", "test_mse_hashes")
