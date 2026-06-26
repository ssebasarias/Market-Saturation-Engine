"""
Vector field contract for the saturation engine.

`EMBED_DIM` is the width of the **visual** product embedding produced by the
SigLIP SO400M / patch14-384 vision tower. Every visual `VectorField` column in
the schema declares this width. The text tower (MiniLM-L12-v2, 384-d) declares
its own width inline where it is used.

Keeping the dimensionality in one place means the whole pipeline — embedding
writer, centroid calculator, clusterizer — shares a single source of truth.
"""

EMBED_DIM = 1152  # SigLIP SO400M patch14-384 (visual tower)
EMBED_NORMALIZE = True

# pgvector is required for VectorField support. We fail fast with an actionable
# message rather than letting Django raise an opaque error at model-load time.
try:
    from pgvector.django import VectorField
except Exception as exc:  # pragma: no cover
    raise RuntimeError(
        "pgvector.django.VectorField is required. Install 'pgvector' and enable "
        f"the 'vector' extension in PostgreSQL. Original error: {exc}"
    )
