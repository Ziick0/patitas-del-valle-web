from django.conf import settings
from django.db import models

from app_catalogo.models import Servicio
from app_usuarios.models import Mascota


class Cita(models.Model):
    ESTADOS = [
        ("SOLICITADA", "Solicitada"),
        ("CONFIRMADA", "Confirmada"),
        ("COMPLETADA", "Completada"),
        ("CANCELADA", "Cancelada"),
    ]

    cliente = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="citas"
    )
    mascota = models.ForeignKey(
        Mascota, on_delete=models.CASCADE, related_name="citas"
    )
    servicio = models.ForeignKey(
        Servicio, on_delete=models.PROTECT, related_name="citas"
    )
    pedido = models.ForeignKey(
        "app_pedidos.Pedido",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="citas",
    )
    fecha_hora = models.DateTimeField()
    estado = models.CharField(max_length=12, choices=ESTADOS, default="SOLICITADA")
    observaciones = models.CharField(max_length=200, blank=True)
    creada_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-fecha_hora"]

    def __str__(self):
        return f"{self.servicio.nombre} - {self.mascota.nombre} - {self.fecha_hora:%d/%m/%Y %H:%M}"