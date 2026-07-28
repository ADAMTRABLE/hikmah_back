from django.utils import timezone


def is_subscription_enforced():
    from .models import SiteConfig
    return SiteConfig.get_solo().subscription_enforced


def user_has_active_subscription(user):
    if not user or not getattr(user, 'is_authenticated', False):
        return False
    return user.subscriptions.filter(
        status='completed', end_datetime__gt=timezone.now()
    ).exists()


def resource_is_locked(request):
    """
    True if the current request should NOT be able to see full resource URLs
    (video/audio/pdf links, library resource links, etc).

    Staff/superusers are never locked out, so admins can always manage content
    from the admin panel regardless of their own subscription status.
    """
    if not is_subscription_enforced():
        return False

    user = getattr(request, 'user', None)
    if user and getattr(user, 'is_authenticated', False) and (user.is_staff or user.is_superuser):
        return False

    return not user_has_active_subscription(user)
