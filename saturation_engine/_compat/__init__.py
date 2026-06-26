"""
Infrastructure adapters.

This package isolates the pieces that, in the original multi-tenant SaaS, were
provided by the host application: access control, the heavy-pipeline scheduling
lock, and container orchestration. They are kept here as thin, well-documented
stubs so the rest of the engine reads exactly as it did in production while
staying free of any host-app coupling. Wire them to your own auth / Redis /
orchestrator to run the pipeline for real.
"""
