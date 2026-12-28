from io import BytesIO
from xml.sax.saxutils import escape

import qrcode
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer

from .models import Ticket


def issue(order):
    if order.status != "paid":
        raise ValueError("Order not paid")
    return [Ticket.objects.get_or_create(item=item)[0] for item in order.items.all()]


def pdf(ticket):
    item = ticket.item
    session = item.order.session
    seat = item.session_seat.seat
    out = BytesIO()
    qr = BytesIO()
    qrcode.make(str(ticket.token)).save(qr, format="PNG")
    qr.seek(0)
    styles = getSampleStyleSheet()
    from django.utils.timezone import localtime

    lines = [
        "Arena Plus - DEMO" if item.order.sandbox else "Arena Plus",
        session.event.name,
        session.hall.venue.name,
        session.hall.name,
        localtime(session.starts_at).strftime("%d.%m.%Y  %H:%M (UTC+5)"),
        f"Row: {seat.row} / Seat: {seat.number}",
        f"Ticket #{ticket.pk}",
    ]
    story = [Paragraph(escape(line), styles["Normal"]) for line in lines]
    story += [Spacer(1, 20), Image(qr, width=160, height=160)]
    SimpleDocTemplate(out).build(story)
    return out.getvalue()
