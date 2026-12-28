from django.contrib import admin

from accounts.models import BonusEntry, Favorite

from .models import Order


class LedgerAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(Order)
class OrderAdmin(LedgerAdmin):
    list_display = (
        "id",
        "user",
        "session",
        "status",
        "amount",
        "bonus_used",
        "sandbox",
        "created_at",
    )
    list_filter = ("status", "sandbox")
    search_fields = ("user__username",)


admin.site.register(BonusEntry, LedgerAdmin)
admin.site.register(Favorite, LedgerAdmin)
