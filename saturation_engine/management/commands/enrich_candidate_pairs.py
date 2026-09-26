"""Fill the expensive optional signals of existing ``candidate_pairs``.

    py manage.py enrich_candidate_pairs [--visual-max-img] [--phash] [--all]

* ``--visual-max-img``: max SigLIP cosine over every image pair of the two
  galleries (``image_embeddings``), only for pairs that already exist.
* ``--phash``: min pHash Hamming distance over every image pair
  (``image_hashes``, optional table filled by feat/image-hashes; partial data
  is fine, re-run later to fill more).

By default only rows where the column is still NULL are processed; ``--all``
recomputes every row.

Since D-246 ``build_candidate_pairs`` computes both columns before its COPY, so
after a normal build this command has nothing to fill except pairs whose
images arrived later. It stays as the alternative path: builds written with
``--no-enrich`` or before D-246, and re-filling after new hashes/embeddings.
It UPDATEs row by row through a staging table: at 7.5 M rows that took 68 min
and doubled the table size (H-276).
"""

from __future__ import annotations

from django.core.management.base import BaseCommand

from saturation_engine.services import retrieval as r


class Command(BaseCommand):
    help = "Compute visual_max_img and phash_min_hamming for existing candidate pairs."

    def add_arguments(self, parser):
        parser.add_argument("--visual-max-img", action="store_true")
        parser.add_argument("--phash", action="store_true")
        parser.add_argument("--all", action="store_true", help="recompute rows that already have a value")

    def handle(self, *args, **o):
        if not (o["visual_max_img"] or o["phash"]):
            o["visual_max_img"] = o["phash"] = True
        only_missing = not o["all"]
        if o["visual_max_img"]:
            self.stdout.write(f"visual_max_img: {r.enrich_visual_max_img(only_missing)}")
        if o["phash"]:
            self.stdout.write(f"phash_min_hamming: {r.enrich_phash(only_missing)}")
