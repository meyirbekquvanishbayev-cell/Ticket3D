from django.contrib import admin
from .models import Hall,Seat,Event,Session,Order,SessionSeat
admin.site.register([Hall,Seat,Event,Session,Order,SessionSeat])
