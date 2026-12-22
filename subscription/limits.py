from django.utils import timezone

from courses.models import Enrollment, LessonProgress, SubTopic

from .access import is_subscription_enforced

LIMITS = {'learner': 2, 'advanced': 3}


def course_limit_reached(user):
    """Return the plan's limit if the user cannot start another course, else None."""
    if user.is_staff or not is_subscription_enforced():
        return None
    current = user.subscriptions.filter(status='completed', end_datetime__gt=timezone.now()).order_by('-start_datetime').first()
    limit = LIMITS.get(current.package.split('-')[0]) if current else None
    if limit is None:
        return None
    active = 0
    for enrolment in Enrollment.objects.filter(user=user):
        lessons = SubTopic.objects.filter(topic__course=enrolment.course).count()
        done = LessonProgress.objects.filter(user=user, subtopic__topic__course=enrolment.course).count()
        if not lessons or done < lessons:
            active += 1
    return limit if active >= limit else None
