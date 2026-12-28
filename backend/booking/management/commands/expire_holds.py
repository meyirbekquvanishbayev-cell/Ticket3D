from django.core.management.base import BaseCommand
from django.utils import timezone

from booking.models import Order
from booking.services import release


class Command(BaseCommand):
    def handle(self, *args, **kwargs):
        for pk, uid in (
            Order.objects.filter(status="held", expires_at__lte=timezone.now())
            .values_list("pk", "user_id")
            .iterator()
        ):
            release(uid, pk, True)
