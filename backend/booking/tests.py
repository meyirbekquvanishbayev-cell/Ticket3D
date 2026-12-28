import base64
import hashlib
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from unittest import skipUnless
from unittest.mock import Mock, patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.management import call_command
from django.db import connection, connections
from django.test import TestCase, TransactionTestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import BonusEntry, balance
from catalog.arena import build_hall, inventory
from catalog.models import Event, Session, SessionSeat, Venue
from payments.models import Payment
from tickets.models import Ticket

from .models import Hold, Order
from .services import Conflict, release, reserve

API = "/api/v1/"


def fixtures(test):
    cache.clear()
    test.u, test.v = [
        get_user_model().objects.create_user(username=n) for n in ("buyer", "other")
    ]
    venue = Venue.objects.create(name="Cinema", city="Toshkent", address="Demo")
    hall = build_hall(venue, "cinema")
    test.event = Event.objects.create(
        name="Film", category="cinema", published=True, display_id=0
    )
    test.show = Session.objects.create(
        hall=hall,
        event=test.event,
        active=True,
        starts_at=timezone.now() + timedelta(days=1),
        standard_price=3500000,
    )
    SessionSeat.objects.bulk_create(inventory(test.show))
    test.ids = list(hall.seats.order_by("pk").values_list("pk", flat=True))
    test.api = APIClient()
    test.api.force_authenticate(test.u)


@override_settings(DEBUG=True, PRODUCTION=False, OTP_DEMO=True, PAYMENT_MODE="demo")
class Sales(TestCase):
    def setUp(self):
        fixtures(self)

    def reserve(self, n=2):
        return reserve(self.u.pk, self.show.pk, self.ids[:n])

    def demo(self, o):
        return self.api.post(f"{API}orders/{o.pk}/demo-pay/", {}, format="json")

    def test_public_bot_catalogue(self):
        api = APIClient()
        path = f"{API}events/"
        Event.objects.create(name="Draft", category="cinema", published=False)
        venue = Venue.objects.create(name="Hall", city="Samarqand", address="Demo")
        other = Session.objects.create(
            event=self.event,
            hall=build_hall(venue, "cinema"),
            starts_at=self.show.starts_at + timedelta(days=1),
            active=True,
        )
        events = api.get(path).json()
        self.assertEqual([e["name"] + " — " + e["city"] for e in events], ["Film — Toshkent"])
        self.assertEqual(api.get(path, {"city": "Samarqand"}).json()[0]["city"], "Samarqand")
        other.active = False
        other.save()
        self.assertEqual(api.get(path, {"city": "Samarqand"}).json(), [])
        self.show.starts_at = timezone.now() - timedelta(minutes=1)
        self.show.save()
        self.assertEqual(api.get(path).json()[0]["city"], "")

    def test_suggestions(self):
        path = f"{API}sessions/{self.show.pk}/suggest/"
        self.assertEqual(self.api.get(path, {"count": 7}).status_code, 400)
        cheap = self.api.get(
            path, {"count": 4, "style": "cheap", "budget": 14000000}
        ).json()
        self.assertEqual(cheap["group"]["amount"], 14000000)
        ids = cheap["group"]["seat_ids"]
        self.assertEqual(len(ids), 4)
        reserve(self.u.pk, self.show.pk, ids)
        nxt = self.api.get(path, {"count": 4, "style": "best"}).json()
        self.assertFalse(set(ids) & set(nxt["group"]["seat_ids"]))
        self.assertIsNone(
            self.api.get(path, {"count": 4, "style": "vip", "budget": 14000000}).json()[
                "group"
            ]
        )

    def test_group_and_price(self):
        for ids in ([], self.ids[:7], [self.ids[0]] * 2):
            with self.assertRaises(Conflict):
                reserve(self.u.pk, self.show.pk, ids)
        with self.assertRaises(Conflict):
            reserve(self.u.pk, self.show.pk, self.ids[:1], expected_total=1)
        o = self.reserve(6)
        self.assertEqual(o.amount, 21000000)
        with self.assertRaises(Conflict):
            reserve(self.v.pk, self.show.pk, self.ids[4:9])
        with self.assertRaises(Conflict):
            reserve(self.u.pk, self.show.pk, self.ids[10:11])
        self.assertEqual(Hold.objects.count(), 6)
        self.assertLessEqual(o.expires_at - timezone.now(), timedelta(minutes=10))

    def test_expiration_reuse(self):
        o = self.reserve()
        past = timezone.now() - timedelta(seconds=1)
        Order.objects.filter(pk=o.pk).update(expires_at=past)
        Hold.objects.filter(order=o).update(expires_at=past)
        self.assertEqual(self.demo(o).status_code, 409)
        active = reserve(self.v.pk, self.show.pk, self.ids[:1])
        call_command("expire_holds")
        self.assertEqual(Hold.objects.get().order_id, active.pk)
        self.assertEqual(Order.objects.get(pk=o.pk).status, "expired")
        self.assertEqual(SessionSeat.objects.filter(status="free").count(), 79)

    def test_cancel(self):
        o = self.reserve()
        self.api.force_authenticate(self.v)
        self.assertEqual(self.api.post(f"{API}orders/{o.pk}/").status_code, 404)
        self.assertEqual(self.demo(o).status_code, 404)
        release(self.u.pk, o.pk)
        self.api.force_authenticate(self.u)
        self.assertFalse(Hold.objects.exists())
        self.assertEqual(self.demo(o).status_code, 409)

    def test_ticket_bonus_ownership_and_scan(self):
        o = self.reserve(4)
        self.assertEqual(self.demo(o).status_code, 200)
        self.assertEqual(self.demo(o).status_code, 200)
        self.assertEqual(Payment.objects.count(), 1)
        self.assertEqual(Ticket.objects.count(), 4)
        self.assertEqual(balance(self.u.pk), 1400)
        self.assertEqual(BonusEntry.objects.count(), 1)
        t = Ticket.objects.first()
        url = f"{API}tickets/{t.pk}/"
        self.assertTrue(self.api.get(url + "pdf/").content.startswith(b"%PDF"))
        self.assertTrue(self.api.get(url + "qr/").content.startswith(b"\x89PNG"))
        self.api.force_authenticate(self.v)
        self.assertEqual(self.api.get(url + "pdf/").status_code, 404)
        self.assertEqual(self.api.get(url + "qr/").status_code, 404)
        scan = lambda: self.api.post(
            API + "tickets/scan/",
            {"token": str(t.token), "session_id": self.show.pk},
            format="json",
        )
        self.assertEqual(scan().status_code, 403)
        self.v.is_staff = True
        self.v.save()
        self.assertEqual(scan().status_code, 200)
        self.assertEqual(scan().status_code, 409)
        self.api.force_authenticate(self.u)
        o2 = reserve(self.u.pk, self.show.pk, [self.ids[7]], use_bonus=True)
        self.assertEqual(o2.amount, 3360000)
        self.assertEqual(self.demo(o2).status_code, 200)
        self.assertEqual(balance(self.u.pk), 336)
        with self.assertRaises(Conflict):
            reserve(self.v.pk, self.show.pk, self.ids[:1])

    def test_login_favorite_and_otp_use_once(self):
        client = APIClient(enforce_csrf_checks=True)
        token = client.get(API + "state/").json()["csrf"]
        phone = {"phone": "+998000000001"}
        result = client.post(API + "auth/otp/", phone, format="json")
        code = result.json()["demo_code"]
        self.assertEqual(
            client.post(API + "auth/otp/", phone, format="json").status_code, 429
        )
        data = dict(phone, code=code)
        self.assertEqual(
            client.post(API + "auth/login/", data, format="json").status_code, 403
        )
        auth = client.post(
            API + "auth/login/", data, format="json", HTTP_X_CSRFTOKEN=token
        )
        self.assertEqual(auth.status_code, 200)
        self.assertEqual(
            client.post(
                API + "auth/verify/",
                data,
                format="json",
                HTTP_X_CSRFTOKEN=auth.json()["csrf"],
            ).status_code,
            400,
        )
        url = API + "favorites/" + str(self.event.pk) + "/"
        self.assertEqual(client.put(url, {}, format="json").status_code, 403)
        self.assertEqual(
            client.put(
                url, {}, format="json", HTTP_X_CSRFTOKEN=auth.json()["csrf"]
            ).status_code,
            200,
        )
        self.assertEqual(
            client.get(API + "state/").json()["user"]["favorites"], [self.event.pk]
        )

    @override_settings(
        OTP_DEMO=False,
        TWILIO_ACCOUNT_SID="test",
        TWILIO_AUTH_TOKEN="dummy",
        TWILIO_MESSAGING_SERVICE_SID="sender",
    )
    @patch("accounts.sms.requests.post")
    def test_sms_delivery(self, sms):
        sms.return_value = Mock(status_code=201, json=lambda: {"sid": "mocked"})
        r = self.api.post(API + "auth/otp/", {"phone": "+998000000002"}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertNotIn("demo_code", r.json())
        sms.assert_called_once()

    def test_stats_and_builder(self):
        self.assertEqual(self.api.get(API + "manage/stats/").status_code, 403)
        self.v.is_staff = self.v.is_superuser = True
        self.v.save()
        self.api.force_authenticate(self.v)
        payload = {"type": "cinema", "rows": 5, "cols": 8, "gap": 1.25}
        o = self.reserve()
        self.assertEqual(
            self.api.post(API + "manage/resize/", payload, format="json").status_code,
            409,
        )
        release(self.u.pk, o.pk)
        self.api.force_authenticate(self.v)
        self.assertEqual(
            self.api.post(API + "manage/resize/", payload, format="json").status_code,
            200,
        )
        self.assertEqual(Session.objects.get(active=True).seats.count(), 40)

    @override_settings(PAYMENT_MODE="disabled")
    def test_no_provider(self):
        self.assertEqual(self.demo(self.reserve()).status_code, 404)
        for name in ("click", "payme"):
            self.assertEqual(
                self.api.post(
                    API + "payments/" + name + "/", {}, format="json"
                ).status_code,
                503,
            )

    @override_settings(
        PAYMENT_MODE="sandbox", PAYME_KEY="mock", PAYME_MERCHANT_ID="shop"
    )
    def test_payme(self):
        o = self.reserve()
        endpoint = API + "payments/payme/"
        auth = "Basic " + base64.b64encode(b"Paycom:mock").decode()

        def post(method, params):
            return self.api.post(
                endpoint,
                {"method": method, "params": params, "id": 1},
                format="json",
                HTTP_AUTHORIZATION=auth,
            ).json()

        info = {"amount": o.amount, "account": {"order_id": str(o.pk)}}
        self.assertEqual(
            self.api.post(endpoint, {}, format="json").json()["error"]["code"], -32504
        )
        self.assertTrue(post("CheckPerformTransaction", info)["result"]["allow"])
        self.assertEqual(
            post("CheckPerformTransaction", dict(info, amount=1))["error"]["code"],
            -31001,
        )
        txn = {"id": "abc123"}
        stamp = int(timezone.now().timestamp() * 1000)
        req = dict(info, time=stamp, **txn)
        self.assertEqual(post("CreateTransaction", req)["result"]["state"], 1)
        self.assertEqual(post("CreateTransaction", req)["result"]["state"], 1)
        for _ in range(2):
            self.assertEqual(post("PerformTransaction", txn)["result"]["state"], 2)
        self.assertEqual(post("CheckTransaction", txn)["result"]["state"], 2)
        self.assertEqual(
            len(
                post("GetStatement", {"from": 0, "to": stamp + 1000})["result"][
                    "transactions"
                ]
            ),
            1,
        )
        self.assertEqual(Ticket.objects.count(), 2)
        for _ in range(2):
            self.assertEqual(
                post("CancelTransaction", dict(txn, reason=5))["result"]["state"], -2
            )
        self.assertEqual(balance(self.u.pk), 0)
        self.assertEqual(self.api.get(API + "tickets/").json(), [])

    @override_settings(
        PAYMENT_MODE="live",
        CLICK_SERVICE_ID="25",
        CLICK_SECRET="test",
        CLICK_MERCHANT_ID="26",
    )
    def test_click(self):
        o = self.reserve()
        url = API + "payments/click/"
        req = {
            "click_trans_id": "340",
            "service_id": "25",
            "merchant_trans_id": str(o.pk),
            "amount": "70000.00",
            "action": "0",
            "sign_time": "2026-12-26 18:00:00",
            "error": "0",
        }

        def post():
            text = (
                "34025test"
                + str(o.pk)
                + req.get("merchant_prepare_id", "")
                + req["amount"]
                + req["action"]
                + req["sign_time"]
            )
            req["sign_string"] = hashlib.md5(
                text.encode(), usedforsecurity=False
            ).hexdigest()
            return self.api.post(url, req).json()

        self.assertEqual(self.api.post(url, req).json()["error"], -1)
        result = post()
        self.assertEqual(result["error"], 0)
        req.update(action="1", merchant_prepare_id=str(result["merchant_prepare_id"]))
        self.assertEqual(post()["error"], 0)
        self.assertEqual(post()["error"], 0)
        self.assertEqual(Ticket.objects.count(), 2)
        self.assertEqual(balance(self.u.pk), 700)


@skipUnless(connection.vendor == "postgresql", "PostgreSQL row locks")
class Race(TransactionTestCase):
    def test_simultaneous_overlapping_groups(self):
        fixtures(self)
        barrier = Barrier(2)

        def buyer(arg):
            uid, ids = arg
            try:
                barrier.wait(timeout=5)
                reserve(uid, self.show.pk, ids)
                return "held"
            except Conflict:
                return "conflict"
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(
                pool.map(buyer, [(self.u.pk, self.ids[:3]), (self.v.pk, self.ids[2:5])])
            )
        self.assertCountEqual(results, ["held", "conflict"])
        self.assertEqual(Order.objects.count(), 1)
        self.assertEqual(Hold.objects.count(), 3)
