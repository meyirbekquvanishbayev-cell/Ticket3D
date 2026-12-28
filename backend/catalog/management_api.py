from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from accounts.permissions import IsOrganizer

from .models import Event, Hall, Seat, Session, SessionSeat, Venue


class Geometry(serializers.Serializer):
    rows = serializers.IntegerField(min_value=1, max_value=100)
    columns = serializers.IntegerField(min_value=1, max_value=100)
    seat_spacing = serializers.FloatField(min_value=0.4, max_value=3)
    row_spacing = serializers.FloatField(min_value=0.6, max_value=5)
    rise = serializers.FloatField(min_value=0, max_value=1)
    first_distance = serializers.FloatField(min_value=1, max_value=100)
    curvature = serializers.FloatField(min_value=0, max_value=5, default=0)
    aisle_after = serializers.ListField(
        child=serializers.IntegerField(min_value=1, max_value=99), default=list
    )
    screen_width = serializers.FloatField(min_value=1, max_value=100)
    screen_height = serializers.FloatField(min_value=1, max_value=50)
    screen_bottom = serializers.FloatField(min_value=0, max_value=30, default=1)

    def validate(self, d):
        if d["rows"] * d["columns"] > 5000 or any(
            i >= d["columns"] for i in d["aisle_after"]
        ):
            raise serializers.ValidationError("Invalid capacity or aisle")
        return d


class HallInput(serializers.Serializer):
    venue_id = serializers.IntegerField(min_value=1)
    name = serializers.CharField(max_length=100)
    geometry = Geometry()


class EventInput(serializers.ModelSerializer):
    class Meta:
        model = Event
        fields = ["name", "category", "description", "poster"]


class SessionInput(serializers.Serializer):
    event_id = serializers.IntegerField(min_value=1)
    hall_id = serializers.IntegerField(min_value=1)
    starts_at = serializers.DateTimeField()
    price = serializers.IntegerField(min_value=1, max_value=10**12)


# Until organization ownership is implemented, mutations are restricted to superusers.
def admin_only(request):
    return request.user.is_superuser


@api_view(["POST"])
@permission_classes([IsOrganizer])
@transaction.atomic
def create_hall(request):
    if not admin_only(request):
        return Response({"detail": "Administrator approval required"}, status=403)
    s = HallInput(data=request.data)
    s.is_valid(raise_exception=True)
    d = s.validated_data
    venue = get_object_or_404(Venue, id=d["venue_id"])
    g = d["geometry"]
    g["focus"] = [0, g["screen_bottom"] + g["screen_height"] / 2, 0]
    if (
        g["rows"] > 12
        or g["rows"] < 2
        or g["columns"] > 16
        or g["columns"] < 4
        or g["aisle_after"]
        or g["curvature"]
    ):
        return Response(
            {"detail": "3D zal uchun 2–12 qator, 4–16 joy, tekis qatorlar kerak"}, 400
        )
    g.update(cols=g["columns"], gap=g["row_spacing"])
    hall = Hall.objects.create(venue=venue, name=d["name"], geometry=g)
    offsets = [
        c * g["seat_spacing"] + sum(1.2 for a in set(g["aisle_after"]) if c >= a)
        for c in range(g["columns"])
    ]
    center = (offsets[0] + offsets[-1]) / 2
    seats = [
        Seat(
            hall=hall,
            row=chr(65 + r),
            number=c + 1,
            x=offsets[c] - center,
            y=r * g["rise"],
            z=g["first_distance"]
            + r * g["row_spacing"]
            + g["curvature"] * ((offsets[c] - center) / max(center, 1)) ** 2,
        )
        for r in range(g["rows"])
        for c in range(g["columns"])
    ]
    Seat.objects.bulk_create(seats)
    return Response({"id": hall.id, "capacity": len(seats), "geometry": g}, status=201)


@api_view(["POST"])
@permission_classes([IsOrganizer])
def create_event(request):
    if not admin_only(request):
        return Response({"detail": "Administrator approval required"}, status=403)
    s = EventInput(data=request.data)
    s.is_valid(raise_exception=True)
    event = s.save(published=False)
    return Response({"id": event.id, **s.data}, status=201)


@api_view(["POST"])
@permission_classes([IsOrganizer])
@transaction.atomic
def create_session(request):
    if not admin_only(request):
        return Response({"detail": "Administrator approval required"}, status=403)
    s = SessionInput(data=request.data)
    s.is_valid(raise_exception=True)
    d = s.validated_data
    if d["starts_at"] <= timezone.now():
        return Response({"detail": "Future date required"}, status=400)
    hall = get_object_or_404(Hall.objects.select_for_update(), id=d["hall_id"])
    event = get_object_or_404(Event, id=d["event_id"])
    if Session.objects.filter(hall=hall, starts_at=d["starts_at"]).exists():
        return Response({"detail": "Session already exists"}, status=409)
    seats = list(hall.seats.all())
    if Session.objects.filter(
        event=event, active=True, starts_at=d["starts_at"]
    ).exists():
        return Response({"detail": "Tadbir shu vaqtda allaqachon bor"}, 409)
    if not seats:
        return Response({"detail": "Hall has no seats"}, status=400)
    session = Session.objects.create(
        hall=hall,
        event=event,
        starts_at=d["starts_at"],
        standard_price=d["price"],
        vip_extra=0,
        active=False,
    )
    SessionSeat.objects.bulk_create(
        [SessionSeat(session=session, seat=seat, price=d["price"]) for seat in seats]
    )
    return Response(
        {"id": session.id, "capacity": len(seats), "active": False}, status=201
    )
