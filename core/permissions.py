from rest_framework.permissions import SAFE_METHODS, BasePermission


def _staff(request):
    return bool(request.user and request.user.is_authenticated and request.user.is_staff)


class IsAdminOrReadOnly(BasePermission):
    """Anyone may read; only staff may change."""
    def has_permission(self, request, view):
        return request.method in SAFE_METHODS or _staff(request)


class AuthReadAdminWrite(BasePermission):
    """Signed-in users may read; only staff may change."""
    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return bool(request.user and request.user.is_authenticated)
        return _staff(request)


class PostAnyoneReadAdmin(BasePermission):
    """Public forms: anyone may submit, only staff may list."""
    def has_permission(self, request, view):
        return request.method in ('POST', 'OPTIONS') or _staff(request)


class PostUserReadAdmin(BasePermission):
    def has_permission(self, request, view):
        if request.method in ('POST', 'OPTIONS'):
            return bool(request.user and request.user.is_authenticated)
        return _staff(request)
