from datetime import timedelta

from django.db import transaction
from django.db.models import Count, Q, Sum
from django.utils import timezone
from rest_framework import serializers
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAdminUser
from rest_framework.response import Response

from booking.models import Order
from booking.services import Conflict

from .models import Hall, Seat, Session, SessionSeat

NAMES = {
    "cinema": "Panorama Cinema",
    "sport": "Toshkent Arena",
    "concert": "Humo Stage",
}


def build_hall(venue, category, rows=8, cols=10, gap=1.25, version=1):
    hall = Hall.objects.create(
        venue=venue,
        name=NAMES[category],
        version=version,
        geometry={"type": category, "rows": rows, "cols": cols, "gap": gap},
    )
    pitch = category == "sport"
    Seat.objects.bulk_create(
        [
            Seat(
                hall=hall,
                row=chr(65 + r),
                number=c + 1,
                x=(c - (cols - 1) / 2) * 1.04,
                y=(3.45 + r * 0.62 * gap if pitch else r * 0.23),
                z=(8.5 if pitch else 5.3) + r * gap,
            )
            for r in range(rows)
            for c in range(cols)
        ]
    )
    return hall


def inventory(session):
    hall = session.hall
    rows = hall.geometry["rows"]
    first = rows - max(1, int(rows / 4 + 0.5))
    return [
        SessionSeat(
            session=session,
            seat=seat,
            price=session.standard_price
            + (session.vip_extra if ord(seat.row) - 65 >= first else 0),
        )
        for seat in hall.seats.all()
    ]


def session_data(queryset):
    now = timezone.now()
    seats = (
        SessionSeat.objects.filter(session__in=queryset)
        .values_list(
            "session_id",
            "seat_id",
            "seat__row",
            "seat__number",
            "price",
            "status",
            "hold__expires_at",
        )
        .order_by("session_id", "seat__row", "seat__number")
    )
    by_id = {}
    for session_id, sid, row, col, price, status, expiry in seats:
        busy = status == "sold" or (status == "held" and (not expiry or expiry > now))
        by_id.setdefault(session_id, []).append([sid, row + str(col), price, int(busy)])
    return by_id


def local_slot(dt):
    return timezone.localtime(dt).strftime("%Y-%m-%dT%H:%M")


@api_view(["GET"])
@permission_classes([AllowAny])
def schedule(request):
    now = timezone.now()
    qs = Session.objects.filter(
        active=True,
        event__published=True,
        starts_at__gt=now,
        starts_at__date__lte=timezone.localdate() + timedelta(days=13),
        event__category__in=NAMES,
    ).order_by("starts_at", "id")
    data = session_data(qs)
    events = {}
    for s in qs.select_related("event", "hall__venue"):
        e = s.event
        g = s.hall.geometry
        if not g.get("cols") or not data.get(s.pk):
            continue
        key = e.display_id if e.display_id is not None else e.id + 1000
        info = events.setdefault(
            key,
            dict(
                id=key,
                pk=e.pk,
                name=e.name,
                type=e.category,
                place=s.hall.venue.name,
                description=e.description,
                meta=e.metadata,
                slots={},
            ),
        )
        info["slots"][local_slot(s.starts_at)] = {
            "id": s.id,
            "layout": g,
            "places": data[s.id],
            "venue": s.hall.venue.name,
        }
    return Response({"events": list(events.values()), "server_time": now})


class Dimensions(serializers.Serializer):
    type = serializers.ChoiceField(choices=list(NAMES))
    rows = serializers.IntegerField(min_value=2, max_value=12)
    cols = serializers.IntegerField(min_value=4, max_value=16)
    gap = serializers.DecimalField(
        max_digits=3, decimal_places=2, min_value=1, max_value=2
    )


@api_view(["POST"])
@permission_classes([IsAdminUser])
@transaction.atomic
def resize(request):
    if not request.user.is_superuser:
        return Response(status=403)
    form = Dimensions(data=request.data)
    form.is_valid(raise_exception=True)
    d = form.validated_data
    old = (
        Hall.objects.select_for_update()
        .filter(geometry__type=d["type"])
        .order_by("-version", "-id")
        .first()
    )
    if not old:
        raise Conflict("Zal topilmadi")
    active = list(
        Session.objects.select_for_update()
        .filter(hall=old, starts_at__gt=timezone.now(), active=True)
        .order_by("pk")
    )
    if (
        Order.objects.filter(session__in=active)
        .filter(Q(status="paid") | Q(status="held", expires_at__gt=timezone.now()))
        .exists()
    ):
        raise Conflict("Faol bron yoki chipta bor. Zal saqlandi, o‘lcham o‘zgarmadi.")
    new = build_hall(
        old.venue, d["type"], d["rows"], d["cols"], float(d["gap"]), old.version + 1
    )
    Session.objects.filter(pk__in=[s.pk for s in active]).update(active=False)
    for s in active:
        replacement = Session.objects.create(
            event_id=s.event_id,
            hall=new,
            active=True,
            starts_at=s.starts_at,
            standard_price=s.standard_price,
            vip_extra=s.vip_extra,
        )
        SessionSeat.objects.bulk_create(inventory(replacement))
    return Response({"version": new.version, "sessions": len(active)})


@api_view(["GET"])
@permission_classes([IsAdminUser])
def stats(request):
    paid = Order.objects.filter(status="paid")
    from django.db.models.functions import TruncDate

    from tickets.models import Ticket

    tickets = Ticket.objects.filter(item__order__status="paid")
    counts = (
        tickets.annotate(day=TruncDate("created_at"))
        .filter(day__gte=timezone.localdate() - timedelta(days=6))
        .values("day")
        .annotate(n=Count("pk"))
        .order_by("day")
    )
    return Response(
        {
            "sold": tickets.count(),
            "revenue": paid.aggregate(v=Sum("amount"))["v"] or 0,
            "demo_revenue": paid.filter(sandbox=True).aggregate(v=Sum("amount"))["v"]
            or 0,
            "daily": {str(d["day"]): d["n"] for d in counts},
            "used": tickets.filter(used_at__isnull=False).count(),
            "active_holds": Order.objects.filter(
                status="held", expires_at__gt=timezone.now()
            ).count(),
        }
    )


class Suggestion(serializers.Serializer):
    count = serializers.IntegerField(min_value=1, max_value=6)
    style = serializers.ChoiceField(
        choices=["best", "cheap", "vip", "edge"], default="best"
    )
    budget = serializers.IntegerField(min_value=0, max_value=10**12, required=False)
    offset = serializers.IntegerField(min_value=0, default=0)


@api_view(["GET"])
@permission_classes([AllowAny])
def suggest(request, id):
    import math

    from django.shortcuts import get_object_or_404

    params = Suggestion(data=request.query_params)
    params.is_valid(raise_exception=True)
    d = params.validated_data
    session = get_object_or_404(
        Session.objects.select_related("hall", "event"),
        id=id,
        active=True,
        event__published=True,
        starts_at__gt=timezone.now(),
    )
    now = timezone.now()
    places = list(
        session.seats.select_related("seat", "hold").order_by(
            "seat__row", "seat__number"
        )
    )
    field = session.event.category == "sport"
    k = d["count"]
    hall = session.hall.geometry
    rows, cols = hall["rows"], hall.get("cols") or hall["columns"]

    def quality(p):
        s = p.seat
        r = ord(s.row) - 65 if s.row.isalpha() and len(s.row) == 1 else int(s.row) - 1
        angle = math.degrees(math.atan2(abs(s.x), s.z + (5 if field else 0)))
        return int(
            0.5
            + max(
                32,
                100
                - angle * 0.84
                - 29 * abs(r / max(1, rows - 1) - (0.68 if field else 0.56)),
            )
        )

    def free(p):
        return p.status == "free" or (
            p.status == "held" and hasattr(p, "hold") and p.hold.expires_at <= now
        )

    groups = []
    for i in range(len(places) - k + 1):
        g = places[i : i + k]
        start = g[0].seat
        if any(
            not free(p) or p.seat.row != start.row or p.seat.number != start.number + j
            for j, p in enumerate(g)
        ):
            continue
        if any(
            start.number <= a < start.number + k - 1
            for a in hall.get("aisle_after", [])
        ):
            continue
        if d["style"] == "vip" and i // cols < rows - max(1, int(rows / 4 + 0.5)):
            continue
        if d["style"] == "edge" and start.number != 1 and g[-1].seat.number != cols:
            continue
        groups.append(
            {
                "seat_ids": [p.seat_id for p in g],
                "amount": sum(p.price for p in g),
                "score": int(sum(quality(p) for p in g) / k + 0.5),
            }
        )
    least = min((r["amount"] for r in groups), default=None)
    if "budget" in d:
        groups = [g for g in groups if g["amount"] <= d["budget"]]
    groups.sort(
        key=lambda g: (
            g["amount"] if d["style"] == "cheap" else 0,
            -g["score"],
            g["amount"],
        )
    )
    ix = d["offset"] % len(groups) if groups else 0
    return Response(
        {
            "group": groups[ix] if groups else None,
            "minimum": least,
            "offset": ix,
            "count": len(groups),
            "unit": "tiyin",
        }
    )
