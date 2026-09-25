"""Configuración compartida de pytest.

La BD de pruebas usa un nombre propio (`test_mse_pytest`, configurable con
`MSE_TEST_DB_NAME`) para no chocar con la BD de desarrollo ni con la que Django
crea por defecto (`test_<POSTGRES_DB>`).
"""

import os

import pytest


@pytest.fixture(scope="session")
def django_db_modify_db_settings():
    from django.conf import settings

    name = os.environ.get("MSE_TEST_DB_NAME", "test_mse_pytest")
    settings.DATABASES["default"].setdefault("TEST", {})["NAME"] = name
