import uuid

from django.shortcuts import get_object_or_404
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from core.models import SiteSetup

from .access import lock_reason
from .models import AssessmentAttempt, Certificate, Course, LessonComment, LessonProgress, SubTopic


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def claim(request, course_id):
    """Issue the certificate once every lesson is complete and the final exam is passed."""
    course = get_object_or_404(Course, pk=course_id)
    certificate = Certificate.objects.filter(course=course, user=request.user).first()
    if not certificate:
        # A paid course cannot be certified on the strength of progress clicks alone
        locked = any(lock_reason(t, request) == 'subscription' for t in course.topics.all())
        if locked:
            return Response({'detail': 'Subscribe to receive the certificate for this course.'}, status=403)
        lessons = SubTopic.objects.filter(topic__course=course).count()
        done = LessonProgress.objects.filter(user=request.user, subtopic__topic__course=course).count()
        if not lessons or done < lessons:
            return Response({'detail': f'Complete all lessons first ({done} of {lessons}).'}, status=400)
        passed = AssessmentAttempt.objects.filter(user=request.user, assessment__course=course,
                                                  assessment__topic__isnull=True, status='submitted', passed=True)
        if not passed.exists():
            return Response({'detail': 'Pass the final exam first.'}, status=400)
        certificate, _ = Certificate.objects.get_or_create(
            course=course, user=request.user, defaults={'number': 'HK-' + uuid.uuid4().hex[:12].upper()})
    return Response({'number': certificate.number})


@api_view(['GET'])
@permission_classes([AllowAny])
def verify(request, number):
    item = get_object_or_404(Certificate.objects.select_related('user', 'course'), number=number.upper())
    setup = SiteSetup.get_solo()
    return Response({
        'number': item.number, 'name': item.user.get_full_name() or item.user.username, 'course': item.course.title,
        'issued': item.created_at.date(), 'signatory_name': setup.signatory_name, 'signatory_title': setup.signatory_title,
        'signature': request.build_absolute_uri(setup.signature.url) if setup.signature else None,
    })


@api_view(['DELETE'])
@permission_classes([IsAuthenticated])
def delete_comment(request, pk):
    item = get_object_or_404(LessonComment.objects.select_related('subtopic__topic__course'), pk=pk)
    if not (request.user.is_staff or item.subtopic.topic.course.instructor_id == request.user.id):
        return Response({'detail': 'Only the instructor or an admin can delete comments.'}, status=403)
    item.delete()
    return Response(status=204)
