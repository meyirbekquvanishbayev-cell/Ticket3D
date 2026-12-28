from django.db.models import OuterRef, Subquery, Value
from django.db.models.functions import Coalesce
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from .models import Event, Hall, Session


@api_view(["GET"])
@permission_classes([AllowAny])
def events(request):
    qs = Event.objects.filter(published=True).order_by("id")
    # The Ticket3D bot displays a single city for each event.
    upcoming = Session.objects.filter(
        event_id=OuterRef("pk"), active=True, starts_at__gt=timezone.now()
    )
    if request.GET.get("category"):
        qs = qs.filter(category=request.GET["category"])
    if request.GET.get("city"):
        upcoming = upcoming.filter(hall__venue__city=request.GET["city"])
    city = upcoming.order_by("starts_at", "pk").values("hall__venue__city")[:1]
    qs = qs.annotate(city=Coalesce(Subquery(city), Value("")))
    if request.GET.get("city"):
        qs = qs.filter(city=request.GET["city"])
    return Response(
        list(qs.values("id", "name", "city", "category", "description", "poster")[:100])
    )


@api_view(["GET"])
@permission_classes([AllowAny])
def sessions(request, id):
    return Response(
        list(
            Session.objects.filter(
                event_id=id,
                event__published=True,
                active=True,
                starts_at__gt=timezone.now(),
            ).values("id", "hall_id", "starts_at")
        )
    )


@api_view(["GET"])
@permission_classes([AllowAny])
def seats(request, id):
    session = get_object_or_404(
        Session, id=id, active=True, event__published=True, starts_at__gt=timezone.now()
    )
    rows = list(
        session.seats.filter(seat__hall_id=session.hall_id).values(
            "seat_id",
            "seat__row",
            "seat__number",
            "price",
            "status",
            "hold__expires_at",
        )
    )
    now = timezone.now()
    for row in rows:
        expiry = row.pop("hold__expires_at")
        if row["status"] == "held" and expiry and expiry <= now:
            row["status"] = "free"
    return Response(rows)


@api_view(["GET"])
@permission_classes([AllowAny])
def scene(request, id):
    hall = get_object_or_404(
        Hall.objects.filter(
            session__active=True, session__event__published=True
        ).distinct(),
        id=id,
    )
    return Response(
        {
            "version": hall.version,
            "geometry": hall.geometry,
            "seats": list(hall.seats.values("id", "row", "number", "x", "y", "z")),
        }
    )
