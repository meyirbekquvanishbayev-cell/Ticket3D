"""Merchant callbacks. Lock order: customer, order, payment, inventory."""

import base64
import hashlib
import hmac
import re
from decimal import Decimal
from urllib.parse import urlencode

from django.conf import settings as cfg
from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone

from accounts.models import BonusEntry, balance
from booking.models import Order
from booking.services import release
from catalog.models import SessionSeat
from tickets.models import Ticket

from .models import Payment
from .services import confirm_verified_payment


def enabled(provider):
    if provider == "payme":
        return bool(
            cfg.PAYMENT_MODE in ("sandbox", "live")
            and cfg.PAYME_KEY
            and cfg.PAYME_MERCHANT_ID
            and cfg.PAYME_LOGIN
        )
    if provider == "click":
        return bool(
            cfg.PAYMENT_MODE == "live"
            and cfg.CLICK_SERVICE_ID
            and cfg.CLICK_SECRET
            and cfg.CLICK_MERCHANT_ID
        )
    return False


def checkout_url(order, provider):
    if not enabled(provider) or order.sandbox != (cfg.PAYMENT_MODE == "sandbox"):
        return None
    back = cfg.PUBLIC_ORIGIN + "/#wallet"
    if provider == "click":
        return "https://my.click.uz/services/pay?" + urlencode(
            dict(
                service_id=cfg.CLICK_SERVICE_ID,
                merchant_id=cfg.CLICK_MERCHANT_ID,
                amount=f"{Decimal(order.amount) / 100:.2f}",
                transaction_param=str(order.pk),
                return_url=back,
            )
        )
    text = f"m={cfg.PAYME_MERCHANT_ID};ac.order_id={order.pk};a={order.amount};l=uz;c={back}"
    host = "test.paycom.uz" if cfg.PAYMENT_MODE == "sandbox" else "checkout.paycom.uz"
    return f"https://{host}/" + base64.b64encode(text.encode()).decode()


def milliseconds(dt):
    return int(dt.timestamp() * 1000) if dt else 0


class Reject(Exception):
    def __init__(self, code, msg="Transaction rejected", field=None):
        self.code = code
        self.msg = msg
        self.field = field


def number(s):
    if not re.fullmatch("[0-9]{1,18}", str(s)):
        raise ValueError
    return int(s)


def lock_order(oid, code):
    uid = Order.objects.filter(pk=oid).values_list("user_id", flat=True).first()
    if uid is None:
        raise Reject(code, "Buyurtma topilmadi", "order_id")
    get_user_model().objects.select_for_update().get(pk=uid)
    o = Order.objects.select_for_update().get(pk=oid)
    if o.sandbox != (cfg.PAYMENT_MODE == "sandbox"):
        raise Reject(code, "Buyurtma rejimi mos emas", "order_id")
    return o


def ready(o):
    return (
        o.status == "held"
        and o.expires_at > timezone.now()
        and o.session.active
        and o.session.event.published
    )


def details(p):
    return {
        "transaction": str(p.pk),
        "create_time": milliseconds(p.created_at),
        "perform_time": milliseconds(p.paid_at),
        "cancel_time": milliseconds(p.cancelled_at),
        "state": {"pending": 1, "paid": 2, "cancelled": -1, "refunded": -2}.get(
            p.status, -1
        ),
        "reason": p.reason,
    }


def refund(o, p, reason):
    # Called only by an authenticated provider. Sold tickets cannot be recycled after admission.
    if p.status == "paid":
        if o.status != "paid" or o.session.starts_at <= timezone.now():
            raise Reject(-31007)
        entries = list(
            Ticket.objects.select_for_update(of=("self",)).filter(item__order=o)
        )
        if any(x.used_at for x in entries):
            raise Reject(-31007)
        movement = BonusEntry.objects.get(order=o, kind="sale")
        reserved = (
            Order.objects.filter(
                user_id=o.user_id, status="held", expires_at__gt=timezone.now()
            )
            .values_list("bonus_used", flat=True)
            .first()
            or 0
        )
        if balance(o.user_id) - reserved < movement.points:
            raise Reject(-31007)
        BonusEntry.objects.create(
            user_id=o.user_id, order=o, kind="refund", points=-movement.points
        )
        ids = list(o.items.values_list("session_seat_id", flat=True))
        SessionSeat.objects.filter(id__in=ids, status="sold").update(status="free")
        o.status = "refunded"
        o.save(update_fields=["status"])
        p.status = "refunded"
    elif p.status == "pending":
        p.status = "cancelled"
        if o.status == "held":
            release(o.user_id, o.pk)
    else:
        return
    p.reason = reason
    p.cancelled_at = timezone.now()
    p.save(update_fields=["status", "reason", "cancelled_at"])


def settle(p, o, code):
    if p.status == "paid":
        return p
    if p.status != "pending" or not ready(o):
        raise Reject(code)
    result = confirm_verified_payment(p.provider, p.external_id, o.pk, p.amount)
    if result.status != "paid":
        raise Reject(code)
    return result


@transaction.atomic
def payme(method, d):
    lookup = Payment.objects.filter(
        provider="payme", order__sandbox=cfg.PAYMENT_MODE == "sandbox"
    )
    if method == "GetStatement":
        start, end = number(d["from"]), number(d["to"])
        rows = lookup.filter(provider_time__gte=start, provider_time__lte=end).order_by(
            "provider_time", "pk"
        )
        return {
            "transactions": [
                dict(
                    details(p),
                    id=p.external_id,
                    time=p.provider_time,
                    amount=p.amount,
                    account={"order_id": str(p.order_id)},
                    receivers=None,
                )
                for p in rows
            ]
        }
    if method not in {
        "CheckPerformTransaction",
        "CreateTransaction",
        "PerformTransaction",
        "CheckTransaction",
        "CancelTransaction",
    }:
        raise Reject(-32601, "Method not found")
    if method in ("CheckPerformTransaction", "CreateTransaction"):
        try:
            oid = number(d["account"]["order_id"])
        except (TypeError, KeyError, ValueError):
            raise Reject(-31050, "Buyurtma topilmadi", "order_id")
        o = lock_order(oid, -31050)
        if type(d.get("amount")) != int or d["amount"] != o.amount:
            raise Reject(-31001, "Summa mos emas")
        if method == "CheckPerformTransaction":
            if not ready(o) or o.payments.filter(status="pending").exists():
                raise Reject(-31008)
            return {"allow": True}
    ext = d["id"]
    if not isinstance(ext, str) or not re.fullmatch("[0-9a-zA-Z_-]{1,128}", ext):
        raise Reject(-32600)
    if method == "CreateTransaction":
        stamp = number(d["time"])
        p = lookup.select_for_update(of=("self",)).filter(external_id=ext).first()
        if not p:
            if (
                not ready(o)
                or o.payments.filter(status="pending").exists()
                or abs(milliseconds(timezone.now()) - stamp) > 43200000
            ):
                raise Reject(-31008)
            p = Payment.objects.create(
                provider="payme",
                external_id=ext,
                provider_time=stamp,
                amount=o.amount,
                order=o,
            )
        if p.order_id != o.pk or p.status != "pending" or not ready(o):
            raise Reject(-31008)
        result = details(p)
        return {k: result[k] for k in ("create_time", "state", "transaction")}
    oid = lookup.filter(external_id=ext).values_list("order_id", flat=True).first()
    if oid is None:
        raise Reject(-31003, "Tranzaksiya topilmadi")
    o = lock_order(oid, -31003)
    p = lookup.select_for_update(of=("self",)).get(external_id=ext)
    if method == "CheckTransaction":
        if p.status == "pending" and o.expires_at <= timezone.now():
            release(o.user_id, o.pk, True)
            p.refresh_from_db()
        return details(p)
    if method == "PerformTransaction":
        p = settle(p, o, -31008)
        keys = ("transaction", "perform_time", "state")
    else:
        reason = number(d["reason"])
        if reason > 99:
            raise Reject(-32600)
        refund(o, p, reason)
        keys = ("transaction", "cancel_time", "state")
    result = details(p)
    return {k: result[k] for k in keys}


@transaction.atomic
def click(d):
    action = str(d["action"])
    if action not in ("0", "1"):
        raise Reject(-3, "Action not found")
    ext = str(d["click_trans_id"])
    service = str(d["service_id"])
    oid = str(d["merchant_trans_id"])
    prep = str(d["merchant_prepare_id"]) if action == "1" else ""
    amount = str(d["amount"])
    raw = "".join(
        [ext, service, cfg.CLICK_SECRET, oid, prep, amount, action, str(d["sign_time"])]
    )
    # This specific digest is required by the Click SHOP API protocol.
    signature = hashlib.md5(raw.encode(), usedforsecurity=False).hexdigest()
    if service != cfg.CLICK_SERVICE_ID or not hmac.compare_digest(
        str(d.get("sign_string", "")).lower(), signature
    ):
        raise Reject(-1, "Signature check failed")
    if not re.fullmatch(r"[0-9]{1,18}(?:\.[0-9]{1,2})?", amount):
        raise Reject(-2, "Incorrect amount")
    o = lock_order(number(oid), -5)
    if Decimal(amount) * 100 != o.amount:
        raise Reject(-2, "Incorrect amount")
    txid = number(ext)
    p = (
        Payment.objects.select_for_update()
        .filter(provider="click", external_id=ext)
        .first()
    )
    if p and (p.order_id != o.pk or p.amount != o.amount):
        raise Reject(-6, "Unknown transaction")
    if action == "0":
        if int(d["error"]) != 0:
            raise Reject(-8, "Error in request")
        if p and p.status == "paid" or o.status == "paid":
            raise Reject(-4, "Already paid")
        if not ready(o) or (p and p.status != "pending"):
            raise Reject(-9, "Transaction cancelled")
        if not p:
            if o.payments.filter(status="pending").exists():
                raise Reject(-9, "Another payment in progress")
            p = Payment.objects.create(
                provider="click", external_id=ext, amount=o.amount, order=o
            )
        key = "merchant_prepare_id"
    else:
        if not p or p.pk != number(prep):
            raise Reject(-6, "Unknown transaction")
        if int(d["error"]) < 0:
            if p.status == "paid":
                raise Reject(-4, "Already paid")
            refund(o, p, 5)
            return {
                "error": -9,
                "error_note": "Transaction cancelled",
                "click_trans_id": txid,
                "merchant_trans_id": oid,
            }
        if int(d["error"]) != 0:
            raise Reject(-8, "Error in request")
        p = settle(p, o, -9)
        key = "merchant_confirm_id"
    return {
        "click_trans_id": txid,
        "merchant_trans_id": oid,
        key: p.pk,
        "error": 0,
        "error_note": "Success",
    }
