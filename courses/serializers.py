from rest_framework import serializers
from .models import (
    Category, Course, Topic, SubTopic, SubTopicResource,
    Assessment, Result, CourseLiveBooking, LiveSession,
    Enrollment, LessonProgress,
    Question, Choice, AssessmentAttempt, AttemptAnswer,
)
from .access import lock_reason, topic_locked


class CategorySerializer(serializers.ModelSerializer):
    course_count = serializers.SerializerMethodField()

    class Meta:
        model = Category
        fields = ['id', 'name', 'slug', 'description', 'icon', 'course_count']
        read_only_fields = ['id']

    def get_course_count(self, obj):
        return obj.courses.count()


class SubTopicResourceSerializer(serializers.ModelSerializer):
    is_locked = serializers.SerializerMethodField()

    class Meta:
        model = SubTopicResource
        fields = ['id', 'subtopic', 'title', 'url', 'resource_format', 'position', 'is_locked']
        read_only_fields = ['id']

    def get_is_locked(self, obj):
        return topic_locked(obj.subtopic.topic, self.context.get('request'))

    def to_representation(self, instance):
        # `url` stays a normal writable field (so admin create/update still works) —
        # we only blank it out in the outgoing response when the request is locked.
        data = super().to_representation(instance)
        if data.get('is_locked'):
            data['url'] = None
        return data


class SubTopicSerializer(serializers.ModelSerializer):
    resources = SubTopicResourceSerializer(many=True, read_only=True)

    class Meta:
        model = SubTopic
        fields = ['id', 'topic', 'title', 'description', 'notes', 'position', 'resources']
        read_only_fields = ['id']

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data['lock_reason'] = lock_reason(instance.topic, self.context.get('request'))
        data['is_locked'] = data['lock_reason'] is not None
        if data['is_locked']:
            data['notes'] = ''
        return data


class TopicSerializer(serializers.ModelSerializer):
    subtopics = SubTopicSerializer(many=True, read_only=True)

    class Meta:
        model = Topic
        fields = ['id', 'course', 'title', 'description', 'position', 'subtopics']
        read_only_fields = ['id']


class CourseSerializer(serializers.ModelSerializer):
    instructor_name = serializers.SerializerMethodField()
    category_name = serializers.SerializerMethodField()
    category_slug = serializers.SerializerMethodField()
    topics = TopicSerializer(many=True, read_only=True)
    average_rating = serializers.SerializerMethodField()
    rating_count = serializers.SerializerMethodField()
    my_rating = serializers.SerializerMethodField()

    def get_average_rating(self, obj):
        stars = [r.stars for r in obj.ratings.all()]
        return round(sum(stars) / len(stars), 1) if stars else None

    def get_rating_count(self, obj):
        return len(obj.ratings.all())

    def get_my_rating(self, obj):
        request = self.context.get('request')
        user = getattr(request, 'user', None)
        return next((r.stars for r in obj.ratings.all() if user and r.user_id == user.id), None)

    class Meta:
        model = Course
        fields = [
            'is_paid', 'free_topics', 'average_rating', 'rating_count', 'my_rating',
            'id', 'title', 'category', 'category_name', 'category_slug',
            'description', 'long_description', 'duration', 'rating',
            'icon', 'tag', 'cover_image', 'instructor', 'instructor_name',
            'topics', 'created_at',
        ]
        read_only_fields = ['id', 'created_at']

    def get_instructor_name(self, obj):
        return f"{obj.instructor.first_name} {obj.instructor.last_name}".strip() or obj.instructor.username

    def get_category_name(self, obj):
        return obj.category.name if obj.category else ''

    def get_category_slug(self, obj):
        return obj.category.slug if obj.category else ''


class AssessmentSerializer(serializers.ModelSerializer):
    question_count = serializers.SerializerMethodField()

    class Meta:
        model = Assessment
        fields = [
            'id', 'course', 'topic', 'assessment_url', 'name', 'assessment_type', 'passmark',
            'time_limit_minutes', 'max_attempts', 'shuffle_questions', 'question_count',
        ]
        read_only_fields = ['id']

    def get_question_count(self, obj):
        return obj.questions.count()


class ResultSerializer(serializers.ModelSerializer):
    class Meta:
        model = Result
        fields = ['id', 'user', 'assessment', 'score', 'status']
        read_only_fields = ['id']


class CourseLiveBookingSerializer(serializers.ModelSerializer):
    class Meta:
        model = CourseLiveBooking
        fields = ['id', 'user', 'topic', 'description', 'status']
        read_only_fields = ['id']


class LiveSessionSerializer(serializers.ModelSerializer):
    class Meta:
        model = LiveSession
        fields = ['id', 'instructor', 'datetime', 'topic', 'expected_no', 'status']
        read_only_fields = ['id']


class EnrollmentSerializer(serializers.ModelSerializer):
    course_title = serializers.SerializerMethodField()
    course_icon = serializers.SerializerMethodField()
    course_cover_image = serializers.SerializerMethodField()
    course_instructor_name = serializers.SerializerMethodField()
    total_lessons = serializers.SerializerMethodField()
    completed_lessons = serializers.SerializerMethodField()

    class Meta:
        model = Enrollment
        fields = [
            'id', 'user', 'course', 'course_title', 'course_icon', 'course_cover_image',
            'course_instructor_name', 'total_lessons', 'completed_lessons',
            'last_accessed', 'created_at',
        ]
        read_only_fields = ['id', 'user', 'last_accessed', 'created_at']

    def get_course_title(self, obj):
        return obj.course.title

    def get_course_icon(self, obj):
        return obj.course.icon

    def get_course_cover_image(self, obj):
        if not obj.course.cover_image:
            return None
        request = self.context.get('request')
        return request.build_absolute_uri(obj.course.cover_image.url) if request else obj.course.cover_image.url

    def get_course_instructor_name(self, obj):
        instructor = obj.course.instructor
        return f"{instructor.first_name} {instructor.last_name}".strip() or instructor.username

    def get_total_lessons(self, obj):
        return SubTopic.objects.filter(topic__course=obj.course).count()

    def get_completed_lessons(self, obj):
        lesson_ids = SubTopic.objects.filter(topic__course=obj.course).values_list('id', flat=True)
        return LessonProgress.objects.filter(user=obj.user, subtopic_id__in=lesson_ids).count()


class LessonProgressSerializer(serializers.ModelSerializer):
    class Meta:
        model = LessonProgress
        fields = ['id', 'user', 'subtopic', 'completed_at']
        read_only_fields = ['id', 'user', 'completed_at']


# ─────────────────────────────────────────────────────────────
# Quiz engine
# ─────────────────────────────────────────────────────────────

class ChoiceAdminSerializer(serializers.ModelSerializer):
    """Used by admin endpoints only — includes is_correct."""
    class Meta:
        model = Choice
        fields = ['id', 'text', 'is_correct', 'position']
        read_only_fields = ['id']


class ChoiceTakeSerializer(serializers.ModelSerializer):
    """Used when a student is taking a test — is_correct is deliberately omitted."""
    class Meta:
        model = Choice
        fields = ['id', 'text', 'position']


class QuestionAdminSerializer(serializers.ModelSerializer):
    choices = ChoiceAdminSerializer(many=True)

    class Meta:
        model = Question
        fields = ['id', 'assessment', 'text', 'question_type', 'grading_mode', 'points', 'position', 'choices']
        read_only_fields = ['id']

    def validate(self, attrs):
        choices = self.initial_data.get('choices', [])
        q_type = attrs.get('question_type', getattr(self.instance, 'question_type', 'single'))
        if q_type == 'boolean' and choices:
            raise serializers.ValidationError({'choices': 'Boolean questions get True/False choices automatically — do not supply your own.'})
        if q_type != 'boolean' and len(choices) < 2:
            raise serializers.ValidationError({'choices': 'Provide at least 2 choices.'})
        if q_type != 'boolean' and not any(c.get('is_correct') for c in choices):
            raise serializers.ValidationError({'choices': 'Mark at least one choice as correct.'})
        if q_type == 'single' and sum(1 for c in choices if c.get('is_correct')) != 1:
            raise serializers.ValidationError({'choices': 'Single-select questions need exactly one correct choice.'})
        return attrs

    def create(self, validated_data):
        choices_data = validated_data.pop('choices', [])
        question = Question.objects.create(**validated_data)
        self._save_choices(question, choices_data)
        return question

    def update(self, instance, validated_data):
        choices_data = validated_data.pop('choices', None)
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()
        if choices_data is not None:
            instance.choices.all().delete()
            self._save_choices(instance, choices_data)
        return instance

    def _save_choices(self, question, choices_data):
        if question.question_type == 'boolean':
            Choice.objects.create(question=question, text='True', is_correct=True, position=1)
            Choice.objects.create(question=question, text='False', is_correct=False, position=2)
            return
        for i, choice in enumerate(choices_data, start=1):
            Choice.objects.create(
                question=question,
                text=choice['text'],
                is_correct=choice.get('is_correct', False),
                position=choice.get('position', i),
            )


class QuestionTakeSerializer(serializers.ModelSerializer):
    """What a student sees while taking a test — never includes correct answers."""
    choices = ChoiceTakeSerializer(many=True)

    class Meta:
        model = Question
        fields = ['id', 'text', 'question_type', 'points', 'position', 'choices']


class AssessmentAttemptSerializer(serializers.ModelSerializer):
    assessment_name = serializers.CharField(source='assessment.name', read_only=True)
    is_module_test = serializers.SerializerMethodField()
    course_id = serializers.IntegerField(source='assessment.course_id', read_only=True)

    def get_is_module_test(self, obj):
        return obj.assessment.topic_id is not None
    user_name = serializers.SerializerMethodField()

    class Meta:
        model = AssessmentAttempt
        fields = [
            'id', 'user', 'user_name', 'assessment', 'assessment_name', 'attempt_number', 'status',
            'started_at', 'submitted_at', 'score', 'max_score', 'percentage', 'passed', 'is_module_test', 'course_id',
        ]
        read_only_fields = fields

    def get_user_name(self, obj):
        return f"{obj.user.first_name} {obj.user.last_name}".strip() or obj.user.username


class AttemptAnswerInSerializer(serializers.Serializer):
    """Input shape for autosaving one answer: {question: id, selected_choices: [id, ...]}"""
    question = serializers.PrimaryKeyRelatedField(queryset=Question.objects.all())
    selected_choices = serializers.PrimaryKeyRelatedField(queryset=Choice.objects.all(), many=True)


class AttemptReviewAnswerSerializer(serializers.ModelSerializer):
    """Post-submission review — correct answers are revealed here, and only here."""
    question_text = serializers.CharField(source='question.text', read_only=True)
    question_points = serializers.FloatField(source='question.points', read_only=True)
    question_choices = serializers.SerializerMethodField()
    selected_choice_ids = serializers.SerializerMethodField()
    correct_choice_ids = serializers.SerializerMethodField()

    class Meta:
        model = AttemptAnswer
        fields = ['id', 'question', 'question_text', 'question_points', 'question_choices', 'selected_choice_ids', 'correct_choice_ids', 'points_earned']

    def get_question_choices(self, obj):
        return [{'id': c.id, 'text': c.text} for c in obj.question.choices.all()]

    def get_selected_choice_ids(self, obj):
        return list(obj.selected_choice_ids())

    def get_correct_choice_ids(self, obj):
        return list(obj.question.correct_choice_ids())