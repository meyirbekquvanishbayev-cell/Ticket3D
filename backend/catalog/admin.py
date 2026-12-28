from django import forms
from django.contrib import admin
from django.db import models
from django.utils import timezone

from .arena import inventory
from .models import Event, Hall, Session, SessionSeat, Venue

admin.site.register(Venue)


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "published")
    list_filter = ("category", "published")
    search_fields = ("name",)
    readonly_fields = ("display_id",)


@admin.register(Hall)
class HallAdmin(admin.ModelAdmin):
    readonly_fields = ("geometry", "version")
    list_display = ("name", "venue", "version")

    def has_add_permission(self, request):
        return False


class SessionForm(forms.ModelForm):
    class Meta:
        model = Session
        fields = "__all__"
        labels = {
            "standard_price": "Oddiy chipta (tiyin)",
            "vip_extra": "VIP ustamasi (tiyin)",
        }

    def clean(self):
        d = super().clean()
        if self.instance.pk:
            return d
        if self.errors:
            return d
        h = Hall.objects.select_for_update().get(pk=d["hall"].pk)
        if h.geometry.get("type") != d["event"].category or not h.geometry.get("cols"):
            raise forms.ValidationError("Tadbirga mos 3D zalni tanlang.")
        if d["starts_at"] <= timezone.now() or d["starts_at"].second:
            raise forms.ValidationError(
                "Kelajakdagi sana va vaqtni tanlang, soniya 00 bo‘lsin."
            )
        if (
            d["standard_price"] < 100
            or d["standard_price"] % 100
            or d["vip_extra"] % 100
        ):
            raise forms.ValidationError(
                "Narxlar butun so‘m bo‘lishi kerak. 1 so‘m = 100 tiyin."
            )
        if (
            Session.objects.filter(active=True, starts_at=d["starts_at"])
            .filter(models.Q(hall=h) | models.Q(event=d["event"]))
            .exists()
        ):
            raise forms.ValidationError("Ushbu vaqt band.")
        return d


@admin.register(Session)
class SessionAdmin(admin.ModelAdmin):
    form = SessionForm
    list_display = ("id", "event", "hall", "starts_at", "active")
    list_filter = ("active", "event__category", "starts_at")

    def get_readonly_fields(self, request, obj=None):
        return (
            ("event", "hall", "starts_at", "standard_price", "vip_extra") if obj else ()
        )

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        if not change:
            SessionSeat.objects.bulk_create(inventory(obj))


@admin.register(SessionSeat)
class SeatAdmin(admin.ModelAdmin):
    list_display = ("session_id", "seat", "price", "status")
    list_filter = ("status",)
    readonly_fields = ("session", "seat", "status")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return (obj is None or obj.status == "free") and super().has_change_permission(
            request, obj
        )

    def has_delete_permission(self, request, obj=None):
        return False
