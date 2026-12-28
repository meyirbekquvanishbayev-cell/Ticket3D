from django.core.validators import MinValueValidator
from django.db import models


class Venue(models.Model):
    name = models.CharField(max_length=200)
    city = models.CharField(max_length=100)
    address = models.CharField(max_length=300)

    def __str__(self):
        return self.name


class Hall(models.Model):
    def __str__(self):
        return self.name + " v" + str(self.version)

    venue = models.ForeignKey(Venue, on_delete=models.PROTECT)
    name = models.CharField(max_length=100)
    geometry = models.JSONField(default=dict)
    version = models.PositiveIntegerField(default=1)


class Seat(models.Model):
    def __str__(self):
        return self.row + str(self.number)

    hall = models.ForeignKey(Hall, on_delete=models.PROTECT, related_name="seats")
    row = models.CharField(max_length=20)
    number = models.PositiveIntegerField()
    x = models.FloatField()
    y = models.FloatField()
    z = models.FloatField()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["hall", "row", "number"], name="unique_hall_seat"
            )
        ]


class Event(models.Model):
    def __str__(self):
        return self.name

    display_id = models.PositiveIntegerField(null=True, blank=True, unique=True)
    metadata = models.JSONField(default=dict, blank=True)
    name = models.CharField(max_length=200)
    category = models.CharField(
        max_length=20,
        choices=[
            ("cinema", "Kino"),
            ("concert", "Konsert"),
            ("sport", "Sport"),
            ("theatre", "Teatr"),
        ],
    )
    description = models.TextField(blank=True)
    poster = models.URLField(blank=True)
    published = models.BooleanField(default=False)


class Session(models.Model):
    def __str__(self):
        return f"{self.event} · {self.pk}"

    standard_price = models.PositiveBigIntegerField(default=0)
    vip_extra = models.PositiveBigIntegerField(default=3000000)
    event = models.ForeignKey(Event, on_delete=models.PROTECT, related_name="sessions")
    hall = models.ForeignKey(Hall, on_delete=models.PROTECT)
    starts_at = models.DateTimeField()
    active = models.BooleanField(default=False)


class SessionSeat(models.Model):
    session = models.ForeignKey(Session, on_delete=models.PROTECT, related_name="seats")
    seat = models.ForeignKey(Seat, on_delete=models.PROTECT)
    price = models.PositiveBigIntegerField(
        validators=[MinValueValidator(1)], help_text="Tiyin"
    )
    status = models.CharField(
        max_length=10,
        choices=[("free", "Bo‘sh"), ("held", "Band"), ("sold", "Sotilgan")],
        default="free",
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["session", "seat"], name="unique_session_seat"
            )
        ]

    def clean(self):
        from django.core.exceptions import ValidationError

        if (
            self.session_id
            and self.seat_id
            and self.session.hall_id != self.seat.hall_id
        ):
            raise ValidationError("O‘rindiq boshqa zalga tegishli")
