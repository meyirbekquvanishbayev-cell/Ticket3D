import requests
from django.conf import settings


class DeliveryError(Exception):
    pass


def deliver(phone, code):
    sid = settings.TWILIO_ACCOUNT_SID
    token = settings.TWILIO_AUTH_TOKEN
    service = settings.TWILIO_MESSAGING_SERVICE_SID
    if not all((sid, token, service)):
        raise DeliveryError()
    try:
        response = requests.post(
            f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json",
            auth=(sid, token),
            data={
                "MessagingServiceSid": service,
                "To": phone,
                "Body": f"Arena Plus. Tasdiqlash kodi {code}. 5 daqiqa amal qiladi. Uni hech kimga aytmang.",
            },
            timeout=(3, 6),
            allow_redirects=False,
        )
        if response.status_code != 201 or not response.json().get("sid"):
            raise DeliveryError()
    except (requests.RequestException, ValueError) as exc:
        raise DeliveryError() from exc
