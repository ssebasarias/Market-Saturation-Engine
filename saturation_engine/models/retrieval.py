"""Retrieval v2 (plan-v2 phase 2): clean title embeddings and candidate pairs.

* ``ProductTitleEmbedding`` replaces the HTML-polluted ``product_text_embeddings``
  (H-032) for identity matching: it embeds only the normalised title.
* ``CandidatePair`` is the output of the candidate-generation stage: every pair
  of listings that MIGHT be the same physical product, with the lanes that
  produced it and all raw similarity signals, so that scoring / judging /
  clustering never recompute them.

See docs/retrieval-v2.md.
"""

from django.db import models
from django.db.models import F, Q

from saturation_engine.models.base import VectorField

MINILM_DIM = 384  # sentence-transformers paraphrase-multilingual-MiniLM-L12-v2
BGE_DIM = 1024  # Ollama bge-m3 (dense)


class ProductTitleEmbedding(models.Model):
    """L2-normalised embeddings of the cleaned title (never the HTML description).

    * ``emb_minilm``: MiniLM-L12 multilingual over ``products.title_clean``.
    * ``emb_bge``: bge-m3 (Ollama ``/api/embed``) over ``products.title_clean``;
      NULL while Ollama has not been available (``embed_titles --only-missing``).

    ``title_clean`` keeps model codes (D-042 / D-014); ``title_core`` is used
    only by the exact lane and the token Jaccard of ``candidate_pairs``.
    """

    product = models.OneToOneField(
        'Product',
        on_delete=models.CASCADE,
        db_column='product_id',
        primary_key=True,
        related_name='title_embedding',
    )
    emb_minilm = VectorField(dimensions=MINILM_DIM)
    emb_bge = VectorField(dimensions=BGE_DIM, null=True, blank=True)
    # Text fed to MiniLM and to bge-m3 (both title_clean); lets
    # --only-missing detect rows made stale by a new hygiene version.
    text_used = models.TextField()
    text_used_bge = models.TextField(null=True, blank=True)
    # {"minilm": {"model": ..., "input": "title_clean", "device": ...},
    #  "bge": {"model": "bge-m3", "input": "title_clean", "digest": ...}}
    model_versions = models.JSONField(default=dict)
    computed_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'product_title_embeddings'

    def __str__(self):
        return f"TitleEmbedding product_id={self.product_id}"


class CandidatePair(models.Model):
    """A candidate "same physical product" pair (unordered, ``pid_a < pid_b``)."""

    LANE_VISUAL = 'visual_knn'
    LANE_TITLE_MINILM = 'title_knn_minilm'
    LANE_TITLE_BGE = 'title_knn_bge'
    LANE_TITLE_CORE = 'title_core_exact'
    LANE_PHASH = 'phash'
    LANES = (LANE_VISUAL, LANE_TITLE_MINILM, LANE_TITLE_BGE, LANE_TITLE_CORE, LANE_PHASH)

    id = models.BigAutoField(primary_key=True)
    pid_a = models.BigIntegerField(db_index=True)
    pid_b = models.BigIntegerField(db_index=True)
    supplier_a = models.BigIntegerField(null=True, blank=True)
    supplier_b = models.BigIntegerField(null=True, blank=True)
    # Same-supplier pairs are kept (variants / calibration negatives) but must
    # never count as a cross-supplier match downstream.
    same_supplier = models.BooleanField(default=False)

    # --- raw similarity signals -------------------------------------------
    visual_cos = models.FloatField(null=True, blank=True)  # SigLIP centroid cosine
    visual_max_img = models.FloatField(null=True, blank=True)  # max cosine over image pairs
    title_cos_minilm = models.FloatField(null=True, blank=True)
    title_cos_bge = models.FloatField(null=True, blank=True)
    title_core_equal = models.BooleanField(default=False)
    token_jaccard = models.FloatField(null=True, blank=True)  # over title_core tokens
    price_ratio = models.FloatField(null=True, blank=True)  # min/max sale_price
    phash_min_hamming = models.IntegerField(null=True, blank=True)  # min over image pairs

    # --- provenance / graph signals ---------------------------------------
    lanes = models.JSONField(default=list)  # subset of LANES, sorted
    mutual_visual = models.BooleanField(default=False)
    mutual_title = models.BooleanField(default=False)
    rank_visual = models.IntegerField(null=True, blank=True)  # 1-based, min of both directions
    rank_title = models.IntegerField(null=True, blank=True)  # min over both title lanes
    # {lane: [rank of b in a's list | null, rank of a in b's list | null]}
    lane_ranks = models.JSONField(default=dict)

    created_at = models.DateTimeField(auto_now_add=True)
    build_version = models.CharField(max_length=32)

    class Meta:
        db_table = 'candidate_pairs'
        constraints = [
            models.UniqueConstraint(fields=['pid_a', 'pid_b'], name='candidate_pairs_pid_a_pid_b_uniq'),
            models.CheckConstraint(condition=Q(pid_a__lt=F('pid_b')), name='candidate_pairs_pid_a_lt_pid_b'),
        ]
        indexes = [
            models.Index(fields=['same_supplier'], name='candidate_pairs_same_sup_idx'),
        ]

    def __str__(self):
        return f"CandidatePair({self.pid_a}, {self.pid_b}) lanes={self.lanes}"
