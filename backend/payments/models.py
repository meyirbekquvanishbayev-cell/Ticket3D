from django.db import models

from booking.models import Order


class Payment(models.Model):
    provider_time = models.BigIntegerField(default=0)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    reason = models.IntegerField(null=True, blank=True)
    order = models.ForeignKey(Order, on_delete=models.PROTECT, related_name="payments")
    provider = models.CharField(
        max_length=10,
        choices=[("payme", "Payme"), ("click", "Click"), ("demo", "Sinov")],
    )
    external_id = models.CharField(max_length=128)
    amount = models.PositiveBigIntegerField()
    status = models.CharField(max_length=20, default="pending")
    created_at = models.DateTimeField(auto_now_add=True)
    paid_at = models.DateTimeField(null=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["provider", "external_id"], name="unique_provider_transaction"
            )
        ]
