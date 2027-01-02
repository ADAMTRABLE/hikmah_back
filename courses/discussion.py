from django.shortcuts import get_object_or_404
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import Course, CourseRating, Enrollment, LessonComment, SubTopic
from .serializers import topic_locked


def can_discuss(request, lesson):
    user, course = request.user, lesson.topic.course
    if user.is_staff or course.instructor_id == user.id:
        return True
    return (Enrollment.objects.filter(user=user, course=course).exists()
            and not topic_locked(lesson.topic, request))


def shape(comment, course):
    return {'id': comment.id, 'parent': comment.parent_id, 'text': comment.text, 'created_at': comment.created_at,
            'name': comment.user.get_full_name() or comment.user.username,
            'is_instructor': comment.user_id == course.instructor_id}


@api_view(['GET', 'POST'])
@permission_classes([IsAuthenticated])
def comments(request, subtopic_id):
    lesson = get_object_or_404(SubTopic, pk=subtopic_id)
    if not can_discuss(request, lesson):
        return Response({'detail': 'Only enrolled students can see the discussion.'}, status=403)
    if request.method == 'POST':
        text = str(request.data.get('text', '')).strip()[:2000]
        if not text:
            return Response({'detail': 'Write something first.'}, status=400)
        parent = None
        if str(request.data.get('parent') or '').isdigit():
            parent = get_object_or_404(LessonComment, pk=request.data['parent'], subtopic=lesson, parent=None)
        LessonComment.objects.create(subtopic=lesson, user=request.user, parent=parent, text=text)
    rows = lesson.comments.select_related('user')
    return Response([shape(c, lesson.topic.course) for c in rows])


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def rate(request, course_id):
    course = get_object_or_404(Course, pk=course_id)
    if not Enrollment.objects.filter(user=request.user, course=course).exists():
        return Response({'detail': 'Only enrolled students can rate a course.'}, status=403)
    stars = str(request.data.get('stars', ''))
    if stars not in ('1', '2', '3', '4', '5'):
        return Response({'detail': 'Choose 1 to 5 stars.'}, status=400)
    _, created = CourseRating.objects.get_or_create(course=course, user=request.user, defaults={'stars': int(stars)})
    if not created:
        return Response({'detail': 'You have already rated this course.'}, status=400)
    return Response({'stars': int(stars)}, status=201)
