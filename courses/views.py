from django.utils import timezone
from .access import lock_reason, topic_locked
from subscription.limits import course_limit_reached
from core.permissions import IsAdminOrReadOnly, AuthReadAdminWrite, PostAnyoneReadAdmin, PostUserReadAdmin

# views.py
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from rest_framework import status


from django.shortcuts import get_object_or_404
from rest_framework.permissions import AllowAny, IsAuthenticatedOrReadOnly, IsAuthenticated, IsAdminUser
from .models import (
    Course, Result, Assessment, Topic, SubTopic, SubTopicResource,
    CourseLiveBooking, LiveSession, Category, Enrollment, LessonProgress,
    Question, Choice, AssessmentAttempt, AttemptAnswer,
)
from .serializers import (
    CourseSerializer, ResultSerializer, AssessmentSerializer,
    TopicSerializer, SubTopicSerializer, SubTopicResourceSerializer,
    CourseLiveBookingSerializer, LiveSessionSerializer,
    CategorySerializer, EnrollmentSerializer, LessonProgressSerializer,
    QuestionAdminSerializer, QuestionTakeSerializer, AssessmentAttemptSerializer,
    AttemptAnswerInSerializer, AttemptReviewAnswerSerializer,
)

# ====================== Course Views ======================
@api_view(['GET', 'POST'])
@permission_classes([IsAdminOrReadOnly])
def course_list(request):
    if request.method == 'GET':
        category = request.query_params.get('category')
        # Load the whole tree in a few queries instead of one per topic and lesson
        courses = Course.objects.select_related('instructor', 'category').prefetch_related('topics__subtopics__resources', 'ratings')
        if category:
            courses = courses.filter(category=category)
        serializer = CourseSerializer(courses, many=True, context={'request': request})
        return Response(serializer.data)
    
    elif request.method == 'POST':
        serializer = CourseSerializer(data=request.data, context={'request': request})
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['GET', 'PUT', 'PATCH', 'DELETE'])
@permission_classes([IsAdminOrReadOnly])
def course_detail(request, pk):
    course = get_object_or_404(Course.objects.prefetch_related('topics__subtopics__resources', 'ratings'), pk=pk)
    
    if request.method == 'GET':
        serializer = CourseSerializer(course, context={'request': request})
        return Response(serializer.data)
    
    elif request.method in ('PUT', 'PATCH'):
        serializer = CourseSerializer(course, data=request.data, partial=(request.method == 'PATCH'), context={'request': request})
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    elif request.method == 'DELETE':
        course.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

# ====================== Result Views ======================
@api_view(['GET', 'POST'])
@permission_classes([IsAdminUser])
def result_list(request):
    # List all results or create new result
    if request.method == 'GET':
        results = Result.objects.all()
        serializer = ResultSerializer(results, many=True)
        return Response(serializer.data)
    
    elif request.method == 'POST':
        serializer = ResultSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

@api_view(['GET', 'PUT', 'PATCH', 'DELETE'])
@permission_classes([IsAdminUser])
def result_detail(request, pk):
    # Get/Update/Delete specific result
    result = get_object_or_404(Result, pk=pk)
    
    if request.method == 'GET':
        serializer = ResultSerializer(result)
        return Response(serializer.data)
    
    elif request.method in ('PUT', 'PATCH'):
        serializer = ResultSerializer(result, data=request.data, partial=(request.method == 'PATCH'))
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    elif request.method == 'DELETE':
        result.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

# ====================== Assessment Views ======================
@api_view(['GET', 'POST'])
@permission_classes([AllowAny])
def assessment_list(request):
    # List all assessments (optionally filtered by ?course=) or create new assessment
    if request.method == 'GET':
        assessments = Assessment.objects.all()
        course_id = request.query_params.get('course')
        if course_id:
            assessments = assessments.filter(course_id=course_id)
        serializer = AssessmentSerializer(assessments, many=True)
        return Response(serializer.data)

    elif request.method == 'POST':
        if not (request.user and request.user.is_authenticated and request.user.is_staff):
            return Response({'error': 'Admin access required.'}, status=status.HTTP_403_FORBIDDEN)
        serializer = AssessmentSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

@api_view(['GET', 'PUT', 'PATCH', 'DELETE'])
@permission_classes([AllowAny])
def assessment_detail(request, pk):
    # Get specific assessment (public); update/delete restricted to admins
    assessment = get_object_or_404(Assessment, pk=pk)

    if request.method == 'GET':
        serializer = AssessmentSerializer(assessment)
        return Response(serializer.data)

    if not (request.user and request.user.is_authenticated and request.user.is_staff):
        return Response({'error': 'Admin access required.'}, status=status.HTTP_403_FORBIDDEN)

    if request.method in ('PUT', 'PATCH'):
        serializer = AssessmentSerializer(assessment, data=request.data, partial=(request.method == 'PATCH'))
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    elif request.method == 'DELETE':
        assessment.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
    

@api_view(['GET', 'POST'])
@permission_classes([IsAdminOrReadOnly])
def topic_list_create(request):
    if request.method == 'GET':
        course_id = request.query_params.get('course')
        topics = Topic.objects.all()
        if course_id:
            topics = topics.filter(course_id=course_id)
        serializer = TopicSerializer(topics, many=True, context={'request': request})
        return Response(serializer.data)
    
    elif request.method == 'POST':
        serializer = TopicSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['GET', 'PUT', 'PATCH', 'DELETE'])
@permission_classes([IsAdminOrReadOnly])
def topic_detail(request, pk):
    try:
        topic = Topic.objects.get(pk=pk)
    except Topic.DoesNotExist:
        return Response({"error": "Topic not found"}, status=status.HTTP_404_NOT_FOUND)

    if request.method == 'GET':
        serializer = TopicSerializer(topic, context={'request': request})
        return Response(serializer.data)
    
    elif request.method in ('PUT', 'PATCH'):
        serializer = TopicSerializer(topic, data=request.data, partial=(request.method == 'PATCH'))
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    elif request.method == 'DELETE':
        topic.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


# ====================== SubTopic (Lesson) Views ======================

@api_view(['GET', 'POST'])
@permission_classes([IsAdminOrReadOnly])
def subtopic_list_create(request):
    if request.method == 'GET':
        topic_id = request.query_params.get('topic')
        subtopics = SubTopic.objects.all()
        if topic_id:
            subtopics = subtopics.filter(topic_id=topic_id)
        serializer = SubTopicSerializer(subtopics, many=True, context={'request': request})
        return Response(serializer.data)

    elif request.method == 'POST':
        serializer = SubTopicSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['GET', 'PUT', 'PATCH', 'DELETE'])
@permission_classes([IsAdminOrReadOnly])
def subtopic_detail(request, pk):
    try:
        subtopic = SubTopic.objects.get(pk=pk)
    except SubTopic.DoesNotExist:
        return Response({"error": "Lesson not found"}, status=status.HTTP_404_NOT_FOUND)

    if request.method == 'GET':
        serializer = SubTopicSerializer(subtopic, context={'request': request})
        return Response(serializer.data)

    elif request.method in ('PUT', 'PATCH'):
        serializer = SubTopicSerializer(subtopic, data=request.data, partial=(request.method == 'PATCH'))
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    elif request.method == 'DELETE':
        subtopic.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


# ====================== SubTopic Resource (Lesson Resource) Views ======================

@api_view(['GET', 'POST'])
@permission_classes([IsAdminOrReadOnly])
def subtopic_resource_list_create(request):
    if request.method == 'GET':
        subtopic_id = request.query_params.get('subtopic')
        resources = SubTopicResource.objects.all()
        if subtopic_id:
            resources = resources.filter(subtopic_id=subtopic_id)
        serializer = SubTopicResourceSerializer(resources, many=True, context={'request': request})
        return Response(serializer.data)

    elif request.method == 'POST':
        serializer = SubTopicResourceSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['GET', 'PUT', 'PATCH', 'DELETE'])
@permission_classes([IsAdminOrReadOnly])
def subtopic_resource_detail(request, pk):
    try:
        resource = SubTopicResource.objects.get(pk=pk)
    except SubTopicResource.DoesNotExist:
        return Response({"error": "Lesson resource not found"}, status=status.HTTP_404_NOT_FOUND)

    if request.method == 'GET':
        serializer = SubTopicResourceSerializer(resource, context={'request': request})
        return Response(serializer.data)

    elif request.method in ('PUT', 'PATCH'):
        serializer = SubTopicResourceSerializer(resource, data=request.data, partial=(request.method == 'PATCH'))
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    elif request.method == 'DELETE':
        resource.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

# ====================== Course Booking Views ======================


@api_view(['GET', 'POST'])
@permission_classes([PostUserReadAdmin])
def course_booking_list_create(request):
    if request.method == 'GET':
        bookings = CourseLiveBooking.objects.all()
        serializer = CourseLiveBookingSerializer(bookings, many=True)
        return Response(serializer.data)
    
    elif request.method == 'POST':
        serializer = CourseLiveBookingSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['GET', 'PUT', 'PATCH', 'DELETE'])
@permission_classes([IsAdminUser])
def course_booking_detail(request, pk):
    try:
        booking = CourseLiveBooking.objects.get(pk=pk)
    except CourseLiveBooking.DoesNotExist:
        return Response({"error": "Booking does not exist"}, status=status.HTTP_404_NOT_FOUND)

    if request.method == 'GET':
        serializer = CourseLiveBookingSerializer(booking)
        return Response(serializer.data)
    
    elif request.method in ('PUT', 'PATCH'):
        serializer = CourseLiveBookingSerializer(booking, data=request.data, partial=(request.method == 'PATCH'))
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    elif request.method == 'DELETE':
        booking.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)



# ====================== Course live scheduling Views ======================


@api_view(['GET', 'POST'])
@permission_classes([AuthReadAdminWrite])
def course_session_list_create(request):
    if request.method == 'GET':
        sessions = LiveSession.objects.all()
        serializer = LiveSessionSerializer(sessions, many=True)
        return Response(serializer.data)
    
    elif request.method == 'POST':
        serializer = LiveSessionSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['GET', 'PUT', 'PATCH', 'DELETE'])
@permission_classes([AuthReadAdminWrite])
def course_session_detail(request, pk):
    try:
        session = LiveSession.objects.get(pk=pk)
    except LiveSession.DoesNotExist:
        return Response({"error": "Session doesn't exist"}, status=status.HTTP_404_NOT_FOUND)

    if request.method == 'GET':
        serializer = LiveSessionSerializer(session)
        return Response(serializer.data)
    
    elif request.method in ('PUT', 'PATCH'):
        serializer = LiveSessionSerializer(session, data=request.data, partial=(request.method == 'PATCH'))
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    elif request.method == 'DELETE':
        session.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
    
# ====================== Category Views ======================

@api_view(['GET', 'POST'])
@permission_classes([IsAdminOrReadOnly])
def category_list(request):
    if request.method == 'GET':
        categories = Category.objects.all()
        serializer = CategorySerializer(categories, many=True)
        return Response(serializer.data)

    elif request.method == 'POST':
        serializer = CategorySerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['GET', 'PUT', 'PATCH', 'DELETE'])
@permission_classes([IsAdminOrReadOnly])
def category_detail(request, pk):
    category = get_object_or_404(Category, pk=pk)

    if request.method == 'GET':
        serializer = CategorySerializer(category)
        return Response(serializer.data)

    elif request.method in ('PUT', 'PATCH'):
        serializer = CategorySerializer(category, data=request.data, partial=(request.method == 'PATCH'))
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    elif request.method == 'DELETE':
        category.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


# ====================== Enrollment & Progress Views ======================
# Powers the "My Learning" page — what a student is studying and how far they've gotten.

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def my_learning(request):
    """All courses the current user is enrolled in, with progress counts."""
    enrollments = Enrollment.objects.filter(user=request.user).select_related('course')
    serializer = EnrollmentSerializer(enrollments, many=True, context={'request': request})
    return Response(serializer.data)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def enroll_in_course(request, course_id):
    """Enroll the current user in a course. Safe to call again (idempotent)."""
    course = get_object_or_404(Course, pk=course_id)
    if not Enrollment.objects.filter(user=request.user, course=course).exists():
        limit = course_limit_reached(request.user)
        if limit:
            return Response({'detail': f'Your plan allows {limit} active courses. Finish one to start another.'},
                            status=status.HTTP_403_FORBIDDEN)
    enrollment, created = Enrollment.objects.get_or_create(user=request.user, course=course)
    if not created:
        # Touch last_accessed so "Continue Learning" surfaces this course again
        enrollment.save(update_fields=['last_accessed'])
    serializer = EnrollmentSerializer(enrollment, context={'request': request})
    return Response(serializer.data, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def lesson_progress_for_course(request, course_id):
    """List of subtopic IDs the current user has completed within a course."""
    completed_ids = list(
        LessonProgress.objects
        .filter(user=request.user, subtopic__topic__course_id=course_id)
        .values_list('subtopic_id', flat=True)
    )
    return Response({'completed_subtopic_ids': completed_ids})


@api_view(['POST', 'DELETE'])
@permission_classes([IsAuthenticated])
def mark_lesson_progress(request, subtopic_id):
    """Mark (POST) or unmark (DELETE) a lesson as completed for the current user."""
    subtopic = get_object_or_404(SubTopic, pk=subtopic_id)

    if request.method == 'POST':
        if lock_reason(subtopic.topic, request) == 'test':
            return Response({'detail': 'This lesson is locked.'}, status=status.HTTP_403_FORBIDDEN)
        progress, created = LessonProgress.objects.get_or_create(user=request.user, subtopic=subtopic)
        # Enrolling implicitly the first time a student completes a lesson in a course they weren't tracked in
        Enrollment.objects.get_or_create(user=request.user, course=subtopic.topic.course)
        serializer = LessonProgressSerializer(progress)
        return Response(serializer.data, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)

    elif request.method == 'DELETE':
        LessonProgress.objects.filter(user=request.user, subtopic=subtopic).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


# ====================== Quiz Engine: Admin Question Management ======================

@api_view(['GET', 'POST'])
@permission_classes([IsAdminUser])
def question_list_create(request):
    if request.method == 'GET':
        assessment_id = request.query_params.get('assessment')
        questions = Question.objects.all()
        if assessment_id:
            questions = questions.filter(assessment_id=assessment_id)
        serializer = QuestionAdminSerializer(questions, many=True)
        return Response(serializer.data)

    elif request.method == 'POST':
        serializer = QuestionAdminSerializer(data=request.data)
        if serializer.is_valid():
            question = serializer.save()
            return Response(QuestionAdminSerializer(question).data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['GET', 'PUT', 'PATCH', 'DELETE'])
@permission_classes([IsAdminUser])
def question_detail(request, pk):
    question = get_object_or_404(Question, pk=pk)

    if request.method == 'GET':
        return Response(QuestionAdminSerializer(question).data)

    elif request.method in ('PUT', 'PATCH'):
        serializer = QuestionAdminSerializer(question, data=request.data, partial=(request.method == 'PATCH'))
        if serializer.is_valid():
            question = serializer.save()
            return Response(QuestionAdminSerializer(question).data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    elif request.method == 'DELETE':
        question.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


@api_view(['POST'])
@permission_classes([IsAdminUser])
def question_bulk_import(request, assessment_id):
    """
    Bulk-create questions + choices from a CSV file (one row per choice).
    Expected columns: question_key, question_text, question_type, grading_mode, points, choice_text, is_correct

    - question_key: any repeated label ("Q1","Q1","Q2"...) grouping rows into one question
    - question_type: single | multi | boolean
    - grading_mode: all_or_nothing | partial_credit (only used for question_type=multi)
    - points: number, defaults to 1 if blank
    - is_correct: TRUE/FALSE, 1/0, yes/no
    Boolean questions don't need choice_text/is_correct rows — True/False are generated automatically.
    """
    import csv
    import io

    assessment = get_object_or_404(Assessment, pk=assessment_id)
    upload = request.FILES.get('file')
    if not upload:
        return Response({'error': 'No CSV file provided (expected multipart field "file").'}, status=status.HTTP_400_BAD_REQUEST)

    try:
        decoded = io.TextIOWrapper(upload.file, encoding='utf-8-sig')
        reader = csv.DictReader(decoded)
        rows = list(reader)
    except Exception:
        return Response({'error': 'Could not read that file as CSV.'}, status=status.HTTP_400_BAD_REQUEST)

    if not rows:
        return Response({'error': 'The CSV file is empty.'}, status=status.HTTP_400_BAD_REQUEST)

    required_cols = {'question_key', 'question_text', 'question_type'}
    missing = required_cols - set(reader.fieldnames or [])
    if missing:
        return Response({'error': f'Missing required columns: {", ".join(sorted(missing))}'}, status=status.HTTP_400_BAD_REQUEST)

    def truthy(value):
        return str(value).strip().lower() in ('true', '1', 'yes', 'y')

    # Group rows by question_key, preserving first-seen order
    grouped = {}
    order = []
    for row in rows:
        key = (row.get('question_key') or '').strip()
        if not key:
            continue
        if key not in grouped:
            grouped[key] = []
            order.append(key)
        grouped[key].append(row)

    created_questions = []
    errors = []
    next_position = assessment.questions.count() + 1

    for key in order:
        group_rows = grouped[key]
        first = group_rows[0]
        q_type = (first.get('question_type') or 'single').strip().lower()
        if q_type not in ('single', 'multi', 'boolean'):
            errors.append(f'{key}: invalid question_type "{q_type}"')
            continue

        try:
            points = float(first.get('points') or 1)
        except ValueError:
            points = 1

        question = Question.objects.create(
            assessment=assessment,
            text=(first.get('question_text') or '').strip(),
            question_type=q_type,
            grading_mode=(first.get('grading_mode') or 'all_or_nothing').strip().lower() or 'all_or_nothing',
            points=points,
            position=next_position,
        )
        next_position += 1

        if q_type == 'boolean':
            Choice.objects.create(question=question, text='True', is_correct=True, position=1)
            Choice.objects.create(question=question, text='False', is_correct=False, position=2)
        else:
            for i, row in enumerate(group_rows, start=1):
                choice_text = (row.get('choice_text') or '').strip()
                if not choice_text:
                    continue
                Choice.objects.create(
                    question=question,
                    text=choice_text,
                    is_correct=truthy(row.get('is_correct')),
                    position=i,
                )
            if not question.choices.exists():
                errors.append(f'{key}: no choices found, question created without any')
            elif not question.choices.filter(is_correct=True).exists():
                errors.append(f'{key}: no choice marked is_correct — nobody can score points on this question')

        created_questions.append(question)

    return Response({
        'created': len(created_questions),
        'questions': QuestionAdminSerializer(created_questions, many=True).data,
        'warnings': errors,
    }, status=status.HTTP_201_CREATED)


# ====================== Quiz Engine: Taking a Test/Exam ======================

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def start_attempt(request, assessment_id):
    """Starts a new attempt at an assessment, enforcing max_attempts if set."""
    assessment = get_object_or_404(Assessment, pk=assessment_id)

    topics = [assessment.topic] if assessment.topic else list(assessment.course.topics.all())
    if not request.user.is_staff and any(topic_locked(t, request) for t in topics):
        return Response({'error': 'Finish the earlier module tests, or subscribe, before taking this.'},
                        status=status.HTTP_403_FORBIDDEN)

    previous_attempts = AssessmentAttempt.objects.filter(user=request.user, assessment=assessment)
    if assessment.max_attempts and previous_attempts.count() >= assessment.max_attempts:
        return Response(
            {'error': f'You have already used all {assessment.max_attempts} attempt(s) for this assessment.'},
            status=status.HTTP_400_BAD_REQUEST
        )

    # Resume an in-progress attempt instead of starting a new one, so refreshing the page doesn't burn an attempt
    in_progress = previous_attempts.filter(status=AssessmentAttempt.STATUS_IN_PROGRESS).first()
    if in_progress:
        attempt = in_progress
    else:
        attempt = AssessmentAttempt.objects.create(
            user=request.user, assessment=assessment,
            attempt_number=previous_attempts.count() + 1,
        )

    questions = list(assessment.questions.prefetch_related('choices').all())
    if assessment.shuffle_questions:
        import random
        random.shuffle(questions)

    return Response({
        'attempt': AssessmentAttemptSerializer(attempt).data,
        'time_limit_minutes': assessment.time_limit_minutes,
        'questions': QuestionTakeSerializer(questions, many=True).data,
    })


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def save_attempt_answer(request, attempt_id):
    """Autosaves a single question's answer as the student progresses through the test."""
    attempt = get_object_or_404(AssessmentAttempt, pk=attempt_id, user=request.user)
    if attempt.status == AssessmentAttempt.STATUS_SUBMITTED:
        return Response({'error': 'This attempt has already been submitted.'}, status=status.HTTP_400_BAD_REQUEST)

    serializer = AttemptAnswerInSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    question = serializer.validated_data['question']
    selected_choices = serializer.validated_data['selected_choices']

    if question.assessment_id != attempt.assessment_id:
        return Response({'error': 'That question does not belong to this assessment.'}, status=status.HTTP_400_BAD_REQUEST)

    answer, _ = AttemptAnswer.objects.get_or_create(attempt=attempt, question=question)
    answer.selected_choices.set(selected_choices)
    return Response({'saved': True})


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def submit_attempt(request, attempt_id):
    """Finalizes an attempt: grades every answer and records score/percentage/pass-fail."""
    attempt = get_object_or_404(AssessmentAttempt, pk=attempt_id, user=request.user)
    if attempt.status == AssessmentAttempt.STATUS_SUBMITTED:
        return Response({'error': 'This attempt has already been submitted.'}, status=status.HTTP_400_BAD_REQUEST)

    attempt.grade_and_submit()
    return Response(AssessmentAttemptSerializer(attempt).data)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def attempt_review(request, attempt_id):
    """Post-submission review — this is the only place correct answers are ever revealed to a student."""
    attempt = get_object_or_404(AssessmentAttempt, pk=attempt_id, user=request.user)
    if attempt.status != AssessmentAttempt.STATUS_SUBMITTED:
        return Response({'error': 'This attempt has not been submitted yet.'}, status=status.HTTP_400_BAD_REQUEST)

    if not attempt.reviewed_at:
        attempt.reviewed_at = timezone.now()
        attempt.save(update_fields=['reviewed_at'])

    answers = attempt.answers.select_related('question').prefetch_related('selected_choices', 'question__choices')
    return Response({
        'attempt': AssessmentAttemptSerializer(attempt).data,
        'answers': AttemptReviewAnswerSerializer(answers, many=True).data,
    })


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def my_attempts(request, assessment_id):
    """All of the current user's past attempts at one assessment."""
    attempts = AssessmentAttempt.objects.filter(user=request.user, assessment_id=assessment_id)
    return Response(AssessmentAttemptSerializer(attempts, many=True).data)


@api_view(['GET'])
@permission_classes([IsAdminUser])
def assessment_attempts_admin(request, assessment_id):
    """Admin view: every student's attempts at one assessment (for grading/review)."""
    attempts = AssessmentAttempt.objects.filter(assessment_id=assessment_id).select_related('user', 'assessment')
    return Response(AssessmentAttemptSerializer(attempts, many=True).data)