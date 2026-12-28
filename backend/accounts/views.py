import re
import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model, login, logout
from django.contrib.auth.hashers import check_password, make_password
from django.db import transaction
from django.middleware.csrf import get_token
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views.decorators.csrf import csrf_protect
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle
from rest_framework_simplejwt.tokens import RefreshToken

from catalog.models import Event

from .models import OTP, Favorite, Profile, balance
from .sms import DeliveryError, deliver


class AuthThrottle(AnonRateThrottle):
    scope = "otp"


def phone_of(request):
    phone = str(request.data.get("phone", "")).strip()
    return phone if re.fullmatch(r"\+998[0-9]{9}", phone) else None


def info(user):
    if not user.is_authenticated:
        return None
    p = Profile.objects.filter(user=user).first()
    return {
        "phone": p.phone if p else "",
        "name": user.first_name or ("Admin" if user.is_staff else ""),
        "role": "administrator" if user.is_superuser else p.role if p else "customer",
        "staff": user.is_staff,
        "balance": balance(user.pk),
        "favorites": list(
            Favorite.objects.filter(user=user).values_list("event_id", flat=True)
        ),
    }


@api_view(["GET"])
@permission_classes([AllowAny])
def state(request):
    return Response(
        {
            "csrf": get_token(request._request),
            "user": info(request.user),
            "otp_demo": settings.OTP_DEMO,
            "payment_mode": settings.PAYMENT_MODE,
            "now": timezone.now(),
        }
    )


@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([AuthThrottle])
def send_otp(request):
    phone = phone_of(request)
    if not phone:
        return Response({"detail": "Telefon formati +998XXXXXXXXX"}, 400)
    if settings.OTP_DEMO and (settings.PRODUCTION or not settings.DEBUG):
        return Response(status=503)
    with transaction.atomic():
        obj, _ = OTP.objects.get_or_create(phone=phone)
        obj = OTP.objects.select_for_update().get(pk=obj.pk)
        now = timezone.now()
        if obj.sent_at and now - obj.sent_at < timedelta(seconds=60):
            return Response({"detail": "60 soniya kuting"}, 429)
        code = f"{secrets.randbelow(1000000):06d}"
        obj.sandbox = settings.OTP_DEMO
        obj.digest = make_password(code)
        obj.sent_at = now
        obj.expires_at = now + timedelta(minutes=5)
        obj.attempts = 0
        obj.save()
        if not settings.OTP_DEMO:
            try:
                deliver(phone, code)
            except DeliveryError:
                obj.digest = ""
                obj.save(update_fields=["digest"])
                return Response(
                    {"detail": "SMS yuborilmadi. SMS xizmatini tekshiring."}, 503
                )
    return Response(
        {"demo_code": code, "ttl": 300} if settings.OTP_DEMO else {"ttl": 300}
    )


@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([AuthThrottle])
def verify(request):
    return verify_code(request, False)


@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([AuthThrottle])
@csrf_protect
def web_verify(request):
    return verify_code(request, True)


def verify_code(request, web):
    if settings.OTP_DEMO and (settings.PRODUCTION or not settings.DEBUG):
        return Response(status=503)
    phone = phone_of(request)
    code = str(request.data.get("code", ""))
    if not phone or not re.fullmatch("[0-9]{6}", code):
        return Response({"detail": "Telefon yoki kod noto‘g‘ri"}, 400)
    with transaction.atomic():
        obj = OTP.objects.select_for_update().filter(phone=phone).first()
        if (
            not obj
            or obj.sandbox != settings.OTP_DEMO
            or not obj.digest
            or obj.expires_at <= timezone.now()
            or obj.attempts >= 5
        ):
            return Response({"detail": "Yangi kod so‘rang"}, 400)
        obj.attempts += 1
        obj.save(update_fields=["attempts"])
        if not check_password(code, obj.digest):
            return Response({"detail": "Kod noto‘g‘ri"}, 400)
        obj.digest = ""
        obj.save(update_fields=["digest"])
        profile = Profile.objects.filter(phone=phone).select_related("user").first()
        name = str(request.data.get("name", "")).strip()[:32]
        if not profile:
            user = get_user_model().objects.create_user(
                username="phone_" + phone[1:], first_name=name, password=None
            )
            profile = Profile.objects.create(user=user, phone=phone)
        u = profile.user
        if not u.is_active or u.is_staff or u.is_superuser:
            return Response({"detail": "Bu hisobga SMS orqali kirib bo‘lmaydi."}, 403)
        if web:
            login(request._request, u)
            return Response({"user": info(u), "csrf": get_token(request._request)})
        token = RefreshToken.for_user(u)
        return Response({"access": str(token.access_token), "refresh": str(token)})


@api_view(["POST"])
def signout(request):
    logout(request._request)
    return Response(status=204)


@api_view(["GET", "PATCH"])
def me(request):
    if request.method == "PATCH":
        request.user.first_name = str(request.data.get("name", "")).strip()[:32]
        request.user.save(update_fields=["first_name"])
    return Response(info(request.user))


@api_view(["PUT", "DELETE"])
def favorite(request, id):
    event = get_object_or_404(Event, pk=id, published=True)
    qs = Favorite.objects.filter(user=request.user, event=event)
    if request.method == "PUT":
        Favorite.objects.get_or_create(user=request.user, event=event)
    else:
        qs.delete()
    return Response({"saved": request.method == "PUT"})
