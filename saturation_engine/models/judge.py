"""
Caché de veredictos del juez LLM/VLM de pares (`services/pair_judge.py`).

Un veredicto se identifica por (pid_a, pid_b, mode, model, prompt_version) con
pid_a < pid_b: el mismo par juzgado con otro modelo, otro modo (texto / visión /
lista) u otra versión del prompt es otra fila. Solo se guardan veredictos con
JSON válido; los fallos (JSON inválido, imagen no disponible, Ollama caído)
nunca se cachean (lección de la auditoría §3.4).

`input_hash` (D-171, H-193) es el SHA-1 de las dos `ListingView` (en orden de pid)
más `prompt_version`, `mode` y `model` (`pair_judge.judge_input_hash`). Si la
publicación cambia (título, precio, descripción, imagen...), el hash deja de
coincidir y el veredicto guardado se considera obsoleto: `judge_pair` /
`judge_listwise` vuelven a juzgar y sobrescriben la fila, y el clusterizador no lo
aplica desde la caché. NULL = procedencia desconocida (fila anterior a la
migración 0022 cuyo producto cambió, o que no se pudo verificar): cuenta como
obsoleto.
"""

from django.db import models
from django.db.models import F, Q


class PairJudgment(models.Model):
    MODE_TEXT = "text"
    MODE_VISION = "vision"
    MODE_LISTWISE = "listwise"
    MODE_CHOICES = [
        (MODE_TEXT, "texto"),
        (MODE_VISION, "texto + imágenes"),
        (MODE_LISTWISE, "lista (objetivo + candidatos)"),
    ]
    RELATION_CHOICES = [
        ("SAME", "mismo producto"),
        ("VARIANT", "variante (color/talla/personaje/cantidad)"),
        ("DIFFERENT_MODEL", "mismo tipo, otro modelo"),
        ("DIFFERENT", "producto distinto"),
        ("UNSURE", "incierto"),
    ]

    id = models.BigAutoField(primary_key=True)
    pid_a = models.BigIntegerField(db_index=True)
    pid_b = models.BigIntegerField(db_index=True)
    mode = models.CharField(max_length=16, choices=MODE_CHOICES)
    model = models.CharField(max_length=64)
    prompt_version = models.CharField(max_length=32)

    same_product = models.BooleanField()
    confidence = models.FloatField()
    relation = models.CharField(max_length=20, choices=RELATION_CHOICES)
    reasoning = models.TextField(blank=True, default="")
    attributes_a = models.JSONField(default=dict, blank=True)
    attributes_b = models.JSONField(default=dict, blank=True)
    evidence = models.JSONField(default=dict, blank=True)  # coincidencias / conflictos

    latency_s = models.FloatField(null=True, blank=True)
    output_tokens = models.IntegerField(null=True, blank=True)
    input_hash = models.CharField(max_length=40, null=True, blank=True, default=None)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "pair_judgments"
        constraints = [
            models.UniqueConstraint(
                fields=["pid_a", "pid_b", "mode", "model", "prompt_version"],
                name="uniq_pair_judgment",
            ),
            models.CheckConstraint(condition=Q(pid_a__lt=F("pid_b")), name="pair_judgment_ordered"),
        ]

    def __str__(self):
        return f"{self.pid_a}~{self.pid_b} [{self.mode}/{self.model}/{self.prompt_version}] {self.relation}"
