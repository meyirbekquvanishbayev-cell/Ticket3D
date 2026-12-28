from django.conf import settings
from django.db import models
from django.db.models import Q

from catalog.models import Session, SessionSeat


class Order(models.Model):
    bonus_used = models.PositiveIntegerField(default=0)
    sandbox = models.BooleanField(default=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    session = models.ForeignKey(Session, on_delete=models.PROTECT)
    status = models.CharField(
        max_length=12,
        default="held",
        choices=[(s, s) for s in ("held", "expired", "cancelled", "paid", "refunded")],
    )
    amount = models.PositiveBigIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(db_index=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user"],
                condition=Q(status="held"),
                name="one_held_order_per_user",
            )
        ]


class OrderItem(models.Model):
    order = models.ForeignKey(Order, related_name="items", on_delete=models.PROTECT)
    session_seat = models.ForeignKey(SessionSeat, on_delete=models.PROTECT)
    price = models.PositiveBigIntegerField()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["order", "session_seat"], name="unique_order_item"
            )
        ]


class Hold(models.Model):
    session_seat = models.OneToOneField(
        SessionSeat, on_delete=models.PROTECT, related_name="hold"
    )
    order = models.ForeignKey(Order, on_delete=models.PROTECT)
    expires_at = models.DateTimeField(db_index=True)
