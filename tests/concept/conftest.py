"""Fixtures for the concept-v2 test-suite.

The Django test database gets its own suffix (``test_<db>_concept``) so that a
concurrent pytest session from another feature branch (which uses the default
``test_<db>`` name and destroys it on start) cannot clobber ours.
"""

from __future__ import annotations

import pytest


@pytest.fixture(scope="session")
def django_db_modify_db_settings(django_db_modify_db_settings_parallel_suffix):  # noqa: ARG001
    from pytest_django.fixtures import _set_suffix_to_test_databases

    _set_suffix_to_test_databases(suffix="concept")
