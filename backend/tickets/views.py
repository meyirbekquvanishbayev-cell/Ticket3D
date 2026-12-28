from uuid import UUID

from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .models import Ticket
from .services import pdf


@api_view(["GET"])
def mine(request):
    qs = Ticket.objects.filter(
        item__order__user=request.user, item__order__status="paid"
    ).select_related("item__order__session__event", "item__session_seat__seat")
    return Response(
        [
            {
                "id": t.pk,
                "event": t.item.order.session.event.name,
                "row": t.item.session_seat.seat.row,
                "seat": t.item.session_seat.seat.number,
                "used": bool(t.used_at),
            }
            for t in qs
        ]
    )


@api_view(["GET"])
def download(request, id):
    t = get_object_or_404(
        Ticket, item__order__user=request.user, item__order__status="paid", pk=id
    )
    response = HttpResponse(pdf(t), content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="ticket-{id}.pdf"'
    response["Cache-Control"] = "no-store"
    return response


@api_view(["POST"])
@transaction.atomic
def scan(request):
    # Staff may check admission only for a specific session.
    if not request.user.is_staff:
        return Response({"detail": "Forbidden"}, status=403)
    try:
        token = UUID(str(request.data.get("token")))
        session_id = int(request.data.get("session_id"))
    except (ValueError, TypeError):
        return Response({"detail": "Invalid input"}, status=400)
    from booking.models import Order

    order_id = (
        Ticket.objects.filter(token=token)
        .values_list("item__order_id", flat=True)
        .first()
    )
    order = get_object_or_404(
        Order.objects.select_for_update(),
        pk=order_id,
        session_id=session_id,
        status="paid",
    )
    t = get_object_or_404(
        Ticket.objects.select_for_update(of=("self",)), token=token, item__order=order
    )
    from django.conf import settings

    if order.sandbox and settings.PAYMENT_MODE not in ("demo", "sandbox"):
        return Response({"detail": "Sinov chiptasi"}, status=403)
    if t.used_at:
        return Response({"detail": "Bu chiptadan oldin foydalanilgan"}, status=409)
    t.used_at = timezone.now()
    t.used_by = request.user
    t.save(update_fields=["used_at", "used_by"])
    return Response({"accepted": True, "ticket_id": t.pk})


@api_view(["GET"])
def qr(request, id):
    import qrcode

    t = get_object_or_404(
        Ticket, pk=id, item__order__user=request.user, item__order__status="paid"
    )
    response = HttpResponse(content_type="image/png")
    qrcode.make(str(t.token)).save(response, format="PNG")
    return response
