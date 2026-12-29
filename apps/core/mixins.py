from django.contrib.auth.mixins import AccessMixin
from django.core.exceptions import PermissionDenied


class AppPermissionRequiredMixin(AccessMixin):
    """يفحص الصلاحية في الـ Backend: غير المسجل يُحوَّل للدخول، والمسجل بلا صلاحية يحصل على 403."""

    required_perm = None

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        if self.required_perm and not request.user.has_app_perm(self.required_perm):
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)
