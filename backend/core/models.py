from django.db import models
from django.conf import settings
class Hall(models.Model):
    name=models.CharField(max_length=150)
    geometry=models.JSONField()
class Seat(models.Model):
    hall=models.ForeignKey(Hall,on_delete=models.PROTECT)
    row=models.PositiveIntegerField(); number=models.PositiveIntegerField()
    x=models.FloatField(); y=models.FloatField(); z=models.FloatField()
    class Meta:
        constraints=[models.UniqueConstraint(fields=['hall','row','number'],name='unique_hall_seat')]
class Event(models.Model):
    name=models.CharField(max_length=200)
    city=models.CharField(max_length=100)
class Session(models.Model):
    event=models.ForeignKey(Event,on_delete=models.PROTECT)
    hall=models.ForeignKey(Hall,on_delete=models.PROTECT)
    starts_at=models.DateTimeField()
class Order(models.Model):
    user=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    session=models.ForeignKey(Session,on_delete=models.PROTECT)
    amount=models.PositiveBigIntegerField()
    expires_at=models.DateTimeField()
    status=models.CharField(max_length=16,default='held')
class SessionSeat(models.Model):
    session=models.ForeignKey(Session,on_delete=models.PROTECT)
    seat=models.ForeignKey(Seat,on_delete=models.PROTECT)
    price=models.PositiveBigIntegerField()
    status=models.CharField(max_length=16,default='free')
    order=models.ForeignKey(Order,null=True,on_delete=models.PROTECT)
    hold_expires_at=models.DateTimeField(null=True)
    class Meta:
        constraints=[models.UniqueConstraint(fields=['session','seat'],name='unique_session_seat')]

class OTP(models.Model):
    phone=models.CharField(max_length=16,unique=True)
    digest=models.CharField(max_length=128)
    expires_at=models.DateTimeField()
    attempts=models.PositiveIntegerField(default=0)
    created_at=models.DateTimeField(auto_now=True)

class Payment(models.Model):
    order=models.ForeignKey(Order,on_delete=models.PROTECT)
    provider=models.CharField(max_length=16)
    external_id=models.CharField(max_length=128)
    amount=models.PositiveBigIntegerField()
    class Meta:
        constraints=[models.UniqueConstraint(fields=['provider','external_id'],name='unique_payment')]

class Ticket(models.Model):
    order=models.ForeignKey(Order,on_delete=models.PROTECT)
    seat=models.OneToOneField(SessionSeat,on_delete=models.PROTECT)
    code=models.UUIDField(unique=True,default=__import__('uuid').uuid4,editable=False)
    used_at=models.DateTimeField(null=True)
