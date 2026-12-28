from rest_framework.permissions import BasePermission


class IsOrganizer(BasePermission):
    def has_permission(self, request, view):
        u = request.user
        return bool(
            u.is_authenticated
            and (
                u.is_superuser
                or getattr(getattr(u, "ticket_profile", None), "role", None)
                == "organizer"
            )
        )
