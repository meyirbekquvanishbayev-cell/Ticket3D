from django.utils import timezone
from rest_framework import serializers
from rest_framework.decorators import api_view
from rest_framework.response import Response

from catalog.arena import local_slot

from .models import Order
from .services import release, reserve


class Input(serializers.Serializer):
    session_id = serializers.IntegerField(min_value=1)
    seat_ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1), min_length=1, max_length=6
    )
    expected_total = serializers.IntegerField(min_value=1, required=False)
    use_bonus = serializers.BooleanField(default=False)


def data(o):
    event = o.session.event
    items = list(o.items.all())
    paid = next((p for p in o.payments.all() if p.status == "paid"), None)
    return {
        "id": o.pk,
        "session_id": o.session_id,
        "status": "expired"
        if o.status == "held" and o.expires_at <= timezone.now()
        else o.status,
        "amount": o.amount,
        "currency": "UZS",
        "unit": "tiyin",
        "expires_at": o.expires_at,
        "server_time": timezone.now(),
        "event": event.display_id if event.display_id is not None else event.id + 1000,
        "title": event.name,
        "venue": o.session.hall.venue.name,
        "minutes": event.metadata.get("min", 120),
        "slot": local_slot(o.session.starts_at),
        "bonus_used": o.bonus_used,
        "sandbox": o.sandbox,
        "method": paid.provider if paid else "",
        "items": [
            {
                "session_seat__seat_id": i.session_seat.seat_id,
                "name": i.session_seat.seat.row + str(i.session_seat.seat.number),
                "price": i.price,
                "ticket": i.ticket.pk
                if o.status == "paid" and hasattr(i, "ticket")
                else None,
            }
            for i in items
        ],
    }


@api_view(["GET", "POST"])
def orders(request):
    if request.method == "GET":
        qs = (
            Order.objects.filter(user=request.user)
            .select_related("session__event", "session__hall__venue")
            .prefetch_related("items__session_seat__seat", "payments", "items__ticket")
            .order_by("-id")
        )
        return Response([data(o) for o in qs[:100]])
    form = Input(data=request.data)
    form.is_valid(raise_exception=True)
    o = reserve(request.user.pk, **form.validated_data)
    return Response(data(o), 201)


@api_view(["GET", "POST"])
def detail(request, id):
    o = Order.objects.filter(user=request.user, pk=id).first()
    if not o:
        return Response({"detail": "Topilmadi"}, 404)
    if request.method == "POST":
        o = release(request.user.pk, id)
    return Response(data(o))
