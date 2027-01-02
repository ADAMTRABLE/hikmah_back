from subscription.access import resource_is_locked

from .models import Assessment, AssessmentAttempt


def _pending_tests(request):
    """Module tests this person has not taken and read the corrections for: {course_id: earliest module position}."""
    if not hasattr(request, '_pending_tests'):
        taken = AssessmentAttempt.objects.filter(user=request.user, status='submitted', reviewed_at__isnull=False).values('assessment_id')
        rows = (Assessment.objects.filter(topic__isnull=False, questions__isnull=False).exclude(pk__in=taken)
                .values_list('course_id', 'topic__position', 'topic_id'))
        pending = {}
        for course_id, position, topic_id in rows:
            pending[course_id] = min(pending.get(course_id, (position, topic_id)), (position, topic_id))
        request._pending_tests = pending
    return request._pending_tests


def lock_reason(topic, request):
    """None, 'subscription' or 'test'."""
    course = topic.course
    if not request:
        return None
    if course.is_paid:
        order = [t.id for t in sorted(course.topics.all(), key=lambda t: (t.position, t.id))]
        if order.index(topic.id) >= course.free_topics:
            if not hasattr(request, '_subscriber_lock'):
                request._subscriber_lock = resource_is_locked(request)
            if request._subscriber_lock:
                return 'subscription'
    user = request.user
    if user.is_authenticated and not user.is_staff and course.instructor_id != user.id:
        first = _pending_tests(request).get(course.id)
        if first and (topic.position, topic.id) > first:
            return 'test'
    return None


def topic_locked(topic, request):
    return lock_reason(topic, request) is not None
