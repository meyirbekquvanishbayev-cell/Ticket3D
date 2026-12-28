from django.conf import settings
from django.contrib import admin
from django.http import FileResponse, Http404, JsonResponse
from django.urls import path, re_path
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_safe
from rest_framework_simplejwt.views import TokenBlacklistView, TokenRefreshView

from accounts import views as auth_views
from booking import views as booking_views
from catalog import arena, management_api, views
from payments import views as payment_views
from tickets import views as ticket_views

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/health/", lambda r: JsonResponse({"status": "ok"})),
    path("api/v1/events/", views.events),
    path("api/v1/events/<int:id>/sessions/", views.sessions),
    path("api/v1/sessions/<int:id>/seats/", views.seats),
    path("api/v1/layouts/<int:id>/scene/", views.scene),
]


urlpatterns += [
    path("api/v1/auth/otp/", auth_views.send_otp),
    path("api/v1/auth/verify/", auth_views.verify),
    path("api/v1/auth/me/", auth_views.me),
    path("api/v1/auth/refresh/", TokenRefreshView.as_view()),
    path("api/v1/auth/logout/", TokenBlacklistView.as_view()),
]


urlpatterns += [
    path("api/v1/manage/halls/", management_api.create_hall),
    path("api/v1/manage/events/", management_api.create_event),
    path("api/v1/manage/sessions/", management_api.create_session),
]

urlpatterns += [
    path("api/v1/orders/", booking_views.orders),
    path("api/v1/orders/<int:id>/", booking_views.detail),
]

urlpatterns += [
    path("api/v1/orders/<int:id>/payment-options/", payment_views.options),
    path("api/v1/payments/payme/", payment_views.callback, {"provider": "payme"}),
    path("api/v1/payments/click/", payment_views.callback, {"provider": "click"}),
]

urlpatterns += [
    path("api/v1/tickets/", ticket_views.mine),
    path("api/v1/tickets/<int:id>/pdf/", ticket_views.download),
    path("api/v1/tickets/scan/", ticket_views.scan),
]


@require_safe
@ensure_csrf_cookie
@never_cache
def index(request):
    return FileResponse(
        (settings.FRONTEND / "index.html").open("rb"),
        content_type="text/html; charset=utf-8",
    )


@require_safe
def asset(request, name):
    f = settings.FRONTEND / name
    if not f.is_file():
        raise Http404
    return FileResponse(f.open("rb"))


urlpatterns += [
    path("", index),
    re_path(
        r"^(?P<name>(?:assets|src|vendor)/[a-zA-Z0-9_.-]+\.(?:js|woff|css|webp))$",
        asset,
    ),
    path("api/v1/state/", auth_views.state),
    path("api/v1/auth/login/", auth_views.web_verify),
    path("api/v1/auth/signout/", auth_views.signout),
    path("api/v1/favorites/<int:id>/", auth_views.favorite),
    path("api/v1/schedule/", arena.schedule),
    path("api/v1/manage/stats/", arena.stats),
    path("api/v1/manage/resize/", arena.resize),
    path("api/v1/orders/<int:id>/demo-pay/", payment_views.demo),
]
admin.site.site_header = "Arena Plus · Boshqaruv"

urlpatterns.append(path("api/v1/tickets/<int:id>/qr/", ticket_views.qr))
urlpatterns.append(path("api/v1/sessions/<int:id>/suggest/", arena.suggest))
