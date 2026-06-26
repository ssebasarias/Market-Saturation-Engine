"""
Tasks del dominio Winner Products.

Solo el scheduler (start/stop de contenedores por horario).
Los workers se ejecutan en sus contenedores vía management command --stage.
"""

from .scheduler import (  # noqa: F401
    run_scheduled_start_winner_pipeline_sync,
    run_scheduled_pause_winner_pipeline_sync,
)
