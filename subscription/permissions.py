from rest_framework.permissions import BasePermission

from .access import resource_is_locked


class HasActiveSubscription(BasePermission):
    """
    Use this on any view/viewset that should be locked once a user's annual
    subscription expires, e.g.:

        class LessonDetailView(RetrieveAPIView):
            permission_classes = [HasActiveSubscription]

    Automatically allows everyone through when SiteConfig.subscription_enforced
    is off, and always allows staff/superusers through regardless.
    """
    message = 'An active subscription is required to access this content.'

    def has_permission(self, request, view):
        return not resource_is_locked(request)
