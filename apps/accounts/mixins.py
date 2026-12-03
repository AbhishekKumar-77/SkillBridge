"""Role-based access control mixins for class-based views."""
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.core.exceptions import PermissionDenied


class RoleRequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
    """Restrict view access to users matching one of `allowed_roles`."""

    allowed_roles: tuple[str, ...] = ()

    def test_func(self) -> bool:
        user = self.request.user
        if user.is_superuser:
            return True
        return user.role_type in self.allowed_roles

    def handle_no_permission(self):
        if self.request.user.is_authenticated:
            raise PermissionDenied("You do not have permission to access this page.")
        return super().handle_no_permission()


class ManagerRequiredMixin(RoleRequiredMixin):
    """Allow Managers and Admins."""

    allowed_roles = ("MANAGER", "ADMIN")


class AdminRequiredMixin(RoleRequiredMixin):
    """Allow Admins only."""

    allowed_roles = ("ADMIN",)
