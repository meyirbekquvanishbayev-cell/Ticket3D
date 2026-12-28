from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone

from booking.models import Hold, Order
from catalog.models import SessionSeat

from .models import Payment


@transaction.atomic
def confirm_verified_payment(provider, external_id, order_id, amount):
    # Internal service only: caller must authenticate and verify provider settlement.
    user_id = Order.objects.values_list("user_id", flat=True).get(pk=order_id)
    get_user_model().objects.select_for_update().get(pk=user_id)
    order = Order.objects.select_for_update().get(pk=order_id)
    payment, created = Payment.objects.get_or_create(
        provider=provider,
        external_id=external_id,
        defaults={"order": order, "amount": amount},
    )
    if payment.order_id != order.pk or payment.amount != amount:
        raise ValueError("Transaction mismatch")
    if not created and payment.status != "pending":
        return payment
    ids = list(order.items.values_list("session_seat_id", flat=True))
    seats = list(
        SessionSeat.objects.select_for_update().filter(pk__in=ids).order_by("pk")
    )
    now = timezone.now()
    owned = set(
        Hold.objects.filter(order=order, expires_at__gt=now).values_list(
            "session_seat_id", flat=True
        )
    )
    if (
        amount != order.amount
        or order.status != "held"
        or order.expires_at <= now
        or not ids
        or owned != set(ids)
        or any(s.status != "held" for s in seats)
    ):
        payment.status = "refund_required"
    else:
        SessionSeat.objects.filter(pk__in=ids).update(status="sold")
        Hold.objects.filter(order=order).delete()
        order.status = "paid"
        order.save(update_fields=["status"])
        payment.status = "paid"
        from accounts.models import BonusEntry

        BonusEntry.objects.create(
            user_id=order.user_id,
            order=order,
            kind="sale",
            points=amount // 10000 - order.bonus_used,
        )
        from tickets.services import issue

        issue(order)
    payment.paid_at = now
    payment.save(update_fields=["status", "paid_at"])
    return payment
