from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone

from catalog.models import Session, SessionSeat

from .models import Hold, Order, OrderItem


class Conflict(Exception):
    pass


# All booking mutations lock the buyer first, then seat rows in ascending order.
@transaction.atomic
def release(user_id, order_id, expired_only=False):
    get_user_model().objects.select_for_update().get(pk=user_id)
    order = (
        Order.objects.select_for_update().filter(pk=order_id, user_id=user_id).first()
    )
    if not order or order.status != "held":
        return order
    if expired_only and order.expires_at > timezone.now():
        return order
    ids = list(order.items.values_list("session_seat_id", flat=True))
    list(SessionSeat.objects.select_for_update().filter(pk__in=ids).order_by("pk"))
    owned = list(
        Hold.objects.filter(order=order).values_list("session_seat_id", flat=True)
    )
    SessionSeat.objects.filter(pk__in=owned, status="held").update(status="free")
    Hold.objects.filter(order=order).delete()
    from payments.models import Payment

    Payment.objects.filter(order=order, status="pending").update(
        status="cancelled",
        cancelled_at=timezone.now(),
        reason=4 if order.expires_at <= timezone.now() else 5,
    )
    order.status = "expired" if order.expires_at <= timezone.now() else "cancelled"
    order.save(update_fields=["status"])
    return order


@transaction.atomic
def reserve(user_id, session_id, seat_ids, use_bonus=False, expected_total=None):
    from django.conf import settings

    from accounts.models import balance

    get_user_model().objects.select_for_update().get(pk=user_id)
    now = timezone.now()
    old = Order.objects.filter(user_id=user_id, status="held").first()
    if old:
        if old.expires_at > now:
            raise Conflict("Faol buyurtma mavjud")
        release(user_id, old.pk, True)
    session = (
        Session.objects.select_for_update(of=("self",))
        .filter(pk=session_id, active=True, event__published=True, starts_at__gt=now)
        .first()
    )
    if not session:
        raise Conflict("Seans mavjud emas")
    ids = set(seat_ids)
    if not 1 <= len(ids) <= 6 or len(ids) != len(seat_ids):
        raise Conflict("1–6 ta noyob joy tanlang")
    seats = list(
        SessionSeat.objects.select_for_update()
        .filter(session=session, seat_id__in=ids, seat__hall_id=session.hall_id)
        .order_by("pk")
    )
    now = timezone.now()
    if len(seats) != len(ids) or session.starts_at <= now:
        raise Conflict("Joy yoki seans mavjud emas")
    holds = {h.session_seat_id: h for h in Hold.objects.filter(session_seat__in=seats)}
    for s in seats:
        h = holds.get(s.pk)
        if (
            s.status == "sold"
            or (h and h.expires_at > now)
            or (s.status == "held" and not h)
        ):
            raise Conflict("Joy band")
    expires = min(now + timedelta(minutes=10), session.starts_at)
    subtotal = sum(s.price for s in seats)
    if expected_total is not None and subtotal != expected_total:
        raise Conflict("Narx o‘zgargan. Joylarni qayta tanlang.")
    points = min(balance(user_id), subtotal // 500) if use_bonus else 0
    order = Order.objects.create(
        user_id=user_id,
        session=session,
        amount=subtotal - points * 100,
        bonus_used=points,
        expires_at=expires,
        sandbox=settings.PAYMENT_MODE in ("demo", "sandbox"),
    )
    for s in seats:
        Hold.objects.update_or_create(
            session_seat=s, defaults={"order": order, "expires_at": expires}
        )
    OrderItem.objects.bulk_create(
        [OrderItem(order=order, session_seat=s, price=s.price) for s in seats]
    )
    SessionSeat.objects.filter(pk__in=[s.pk for s in seats]).update(status="held")
    return order
