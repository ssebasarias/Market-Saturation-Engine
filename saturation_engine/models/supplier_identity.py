"""Identidad de proveedor materializada (``supplier_groups``, versión ``sg-v1``; D-183, D-214, D-220).

Un mismo negocio aparece en Dropi con varias cuentas (``supplier_id`` distintos, H-212). ``supplier_groups`` guarda,
para cada cuenta de ``suppliers`` en el momento de construirla, el grupo (identidad) al que pertenece:

* ``group_id`` = menor ``supplier_id`` de la componente conexa (determinista: misma entrada → mismos grupos);
* ``reason`` = el enlace más fuerte que une la cuenta con otra del grupo: ``phone`` > ``url`` > ``name_person`` >
  ``name_city``; ``self`` si la cuenta está sola (su propio grupo);
* ``evidence`` = el valor normalizado que unió (``key``), con qué cuenta (``with``) y los enlaces de la cuenta.

La construye ``manage.py build_supplier_groups --version sg-v1`` (reglas en ``services/supplier_identity.py``). Una sola
versión materializada a la vez (``supplier_id`` es la clave primaria): una versión nueva reemplaza las filas.
Una cuenta que llegó después de la última construcción no tiene fila y cuenta como su propia identidad.
"""

from django.db import models
from django.utils import timezone


class SupplierGroup(models.Model):
    REASON_PHONE = "phone"
    REASON_URL = "url"
    REASON_NAME_PERSON = "name_person"
    REASON_NAME_CITY = "name_city"
    REASON_SELF = "self"
    REASON_CHOICES = [
        (REASON_PHONE, "Mismo teléfono"),
        (REASON_URL, "Misma URL de tienda"),
        (REASON_NAME_PERSON, "Mismo nombre de tienda y de persona"),
        (REASON_NAME_CITY, "Mismo nombre de tienda y ciudad"),
        (REASON_SELF, "Cuenta sola"),
    ]

    supplier = models.OneToOneField(
        "saturation_engine.Supplier", primary_key=True, on_delete=models.CASCADE, db_column="supplier_id",
        related_name="identity_group",
    )
    group_id = models.BigIntegerField(db_index=True)
    version = models.CharField(max_length=16, db_index=True)
    reason = models.CharField(max_length=16, choices=REASON_CHOICES)
    evidence = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "supplier_groups"
        indexes = [models.Index(fields=["version", "group_id"], name="supgroups_version_group_idx")]

    def __str__(self) -> str:  # pragma: no cover - trivial
        return f"SupplierGroup({self.supplier_id} -> {self.group_id}, {self.version}, {self.reason})"
