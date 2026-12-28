from django.db import IntegrityError
from rest_framework.response import Response
from rest_framework.views import exception_handler

from booking.services import Conflict


def api_error(exc, context):
    if isinstance(exc, (Conflict, IntegrityError)):
        return Response(
            {
                "detail": str(exc)
                if isinstance(exc, Conflict)
                else "Bir vaqtda o‘zgarish bo‘ldi. Qayta urinib ko‘ring."
            },
            status=409,
        )
    return exception_handler(exc, context)


class PrivateResponse:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if request.path.startswith("/api/"):
            response["Cache-Control"] = "no-store"
        return response
