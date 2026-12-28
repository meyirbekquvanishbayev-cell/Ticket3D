from django.conf import settings
from django.db import models


class Profile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="ticket_profile",
    )
    phone = models.CharField(max_length=16, unique=True)
    role = models.CharField(
        max_length=20,
        choices=[(x, x) for x in ("customer", "organizer", "venue_owner", "inspector")],
        default="customer",
    )


class OTP(models.Model):
    sandbox = models.BooleanField(default=False)
    phone = models.CharField(max_length=16, unique=True)
    digest = models.CharField(max_length=128, blank=True)
    expires_at = models.DateTimeField(null=True)
    sent_at = models.DateTimeField(null=True)
    attempts = models.PositiveSmallIntegerField(default=0)


class Favorite(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    event = models.ForeignKey("catalog.Event", on_delete=models.CASCADE)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "event"], name="unique_favorite")
        ]


class BonusEntry(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    order = models.ForeignKey("booking.Order", on_delete=models.PROTECT)
    kind = models.CharField(
        max_length=12, choices=[("sale", "Sotuv"), ("refund", "Qaytarish")]
    )
    points = models.BigIntegerField(help_text="1 ball = 1 so‘m")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["order", "kind"], name="one_bonus_change_per_action"
            )
        ]


def balance(uid):
    return (
        BonusEntry.objects.filter(user_id=uid).aggregate(s=models.Sum("points"))["s"]
        or 0
    )
