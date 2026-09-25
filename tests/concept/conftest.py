"""Fixtures for the concept-v2 test-suite.

The test database name is set once for the whole session by
``tests/conftest.py`` (one database per checkout, review H-130). The former
session-scoped ``django_db_modify_db_settings`` override here (suffix
``_concept``) made the name depend on which DB test was collected first, so it
was removed.
"""
