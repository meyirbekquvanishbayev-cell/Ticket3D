from django.urls import path
from django.contrib import admin
from . import views
urlpatterns=[path('admin/',admin.site.urls),path('api/v1/events/',views.events),path('api/v1/events/<int:pk>/sessions/',views.sessions),path('api/v1/layouts/<int:pk>/scene/',views.scene),path('api/v1/sessions/<int:pk>/seats/',views.seats),path('api/v1/orders/',views.hold)]
from . import checkout
from rest_framework_simplejwt.views import TokenRefreshView
urlpatterns += [path('api/v1/auth/otp/',checkout.otp),path('api/v1/auth/verify/',checkout.verify),path('api/v1/auth/refresh/',TokenRefreshView.as_view()),path('api/v1/orders/<int:pk>/pay/',checkout.pay),path('api/v1/tickets/',checkout.tickets),path('api/v1/tickets/<int:pk>/qr/',checkout.qr),path('api/v1/tickets/check-in/',checkout.checkin)]
