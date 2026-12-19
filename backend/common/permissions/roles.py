from rest_framework.permissions import BasePermission


class HasAllowedRole(BasePermission):
    """Deny access unless the view explicitly declares its permitted roles."""

    def has_permission(self, request, view):
        user = request.user
        allowed_roles = getattr(view, "allowed_roles", ())
        return bool(user and user.is_authenticated and user.is_active and user.role in allowed_roles)
