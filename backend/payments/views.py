import base64
import hmac

from django.conf import settings as cfg
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from rest_framework.decorators import (
    api_view,
    authentication_classes,
    permission_classes,
    throttle_classes,
)
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from booking.models import Order
from booking.services import Conflict

from .gateway import Reject, checkout_url, click, enabled, payme, ready
from .services import confirm_verified_payment


def demo_allowed():
    return cfg.DEBUG and not cfg.PRODUCTION and cfg.PAYMENT_MODE == "demo"


@api_view(["GET"])
def options(request, id):
    order = get_object_or_404(Order, pk=id, user=request.user)
    can = ready(order)
    return Response(
        {
            "order_id": order.pk,
            "amount": order.amount,
            "currency": "UZS",
            "unit": "tiyin",
            "eligible": can,
            "demo": demo_allowed() and order.sandbox,
            "providers": [
                {
                    "name": p,
                    "url": checkout_url(order, p) if can else None,
                    "enabled": enabled(p),
                }
                for p in ["payme", "click"]
            ],
        }
    )


@api_view(["POST"])
@transaction.atomic
def demo(request, id):
    if not demo_allowed():
        return Response(status=404)
    o = get_object_or_404(Order, pk=id, sandbox=True, user=request.user)
    if o.status != "paid" and not ready(o):
        raise Conflict("Bron muddati tugagan")
    pay = confirm_verified_payment("demo", "local-" + str(o.pk), o.pk, o.amount)
    if pay.status != "paid":
        raise Conflict("Bron muddati tugagan")
    return Response({"status": "paid", "order": o.pk})


@api_view(["POST"])
@permission_classes([AllowAny])
@authentication_classes([])
@throttle_classes([])
def callback(request, provider):
    if not enabled(provider):
        return Response({"detail": "Xizmat yoqilmagan"}, 503)
    if provider == "click":
        try:
            return Response(click(request.data))
        except Reject as e:
            return Response({"error": e.code, "error_note": e.msg})
        except (ValueError, TypeError, KeyError, IntegrityError):
            return Response({"error": -8, "error_note": "Invalid request"})
    body = request.data
    rid = body.get("id") if isinstance(body, dict) else None
    auth = (
        "Basic "
        + base64.b64encode((cfg.PAYME_LOGIN + ":" + cfg.PAYME_KEY).encode()).decode()
    )
    try:
        if not hmac.compare_digest(
            request.headers.get("Authorization", "").encode(), auth.encode()
        ):
            raise Reject(-32504, "Access denied")
        result = payme(body["method"], body["params"])
        return Response({"id": rid, "result": result})
    except Reject as exc:
        err = exc
    except (KeyError, TypeError, ValueError, IntegrityError):
        err = Reject(-32600, "Invalid request")
    return Response(
        {
            "id": rid,
            "error": {
                "code": err.code,
                "message": {k: err.msg for k in ["uz", "ru", "en"]},
                "data": err.field,
            },
        }
    )
