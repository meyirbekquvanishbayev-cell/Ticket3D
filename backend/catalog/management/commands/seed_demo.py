import json
from datetime import date, datetime, time, timedelta
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from catalog.arena import NAMES, build_hall, inventory
from catalog.models import Event, Hall, Session, SessionSeat, Venue


class Command(BaseCommand):
    help = "Add new demo sessions only. Existing bookings/prices are preserved."

    @transaction.atomic
    def handle(self, *args, **kwargs):
        if settings.PRODUCTION:
            raise CommandError("Production rejimida sinov tadbirlari qo‘shilmaydi.")
        events = json.loads(
            (Path(__file__).resolve().parents[2] / "events.json").read_text("utf8")
        )
        halls = {}
        for kind, name in NAMES.items():
            hall = (
                Hall.objects.filter(geometry__type=kind)
                .order_by("-version", "-id")
                .first()
            )
            if not hall:
                venue, _ = Venue.objects.get_or_create(
                    name=name, city="Toshkent", defaults={"address": "Namuna"}
                )
                hall = build_hall(venue, kind)
            halls[kind] = hall
        today = timezone.localdate()
        added = 0
        for meta in events:
            category = meta["type"]
            e, _ = Event.objects.get_or_create(
                display_id=meta["id"],
                defaults={
                    "metadata": meta,
                    "name": meta["name"],
                    "category": category,
                    "description": meta["story"],
                    "published": True,
                },
            )
            idx = meta["index"]
            hour = (
                ["09:00", "11:40", "13:50", "16:15", "18:10", "20:10"][idx]
                if category == "cinema"
                else ("18:30" if category == "sport" else "20:00")
            )
            for i in range(14):
                day = today + timedelta(days=i)
                if (
                    category != "cinema"
                    and ((day - date(1970, 1, 1)).days + 1) % 6 != idx
                ):
                    continue
                dt = timezone.make_aware(
                    datetime.combine(day, time.fromisoformat(hour))
                )
                if (
                    dt <= timezone.now()
                    or Session.objects.filter(event=e, starts_at=dt).exists()
                ):
                    continue
                session = Session.objects.create(
                    event=e,
                    hall=halls[category],
                    starts_at=dt,
                    active=True,
                    standard_price=meta["price"] * 100,
                )
                SessionSeat.objects.bulk_create(inventory(session))
                added += 1
        self.stdout.write(f"18 tadbir, 3 turdagi zal. Yangi seanslar soni {added}.")
