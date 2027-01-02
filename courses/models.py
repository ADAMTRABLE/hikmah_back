from django.db import models
from django.utils import timezone
from core.models.TimeStamp import TimeStamp
from core.models import CustomUser


RESULT_STATUS_CHOICES = (
    ('Failed', 'Failed'),
    ('Passed', 'Passed'),
)

ASSESSMENT_TYPE_CHOICES = (
    ('Test', 'Test'),
    ('Exam', 'Exam'),
)

BOOKING_STATUS = (
    ('Assigned', 'Assigned'),
    ('Pending', 'Pending'),
    ('Rejected', 'Rejected')
)

RESOURCE_FORMAT_CHOICES = (
    ('video', 'Video'),
    ('audio', 'Audio'),
    ('pdf', 'PDF'),
)

QUESTION_TYPE_CHOICES = (
    ('single', 'Single Select'),
    ('multi', 'Multi Select'),
    ('boolean', 'True / False'),
)

GRADING_MODE_CHOICES = (
    ('all_or_nothing', 'All or Nothing'),
    ('partial_credit', 'Partial Credit'),
)


class Category(TimeStamp):
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=100, unique=True)
    description = models.TextField(blank=True)
    icon = models.CharField(max_length=50, blank=True, default='book')

    class Meta:
        verbose_name_plural = 'Categories'
        ordering = ['name']

    def __str__(self):
        return self.name


class Course(TimeStamp):
    instructor = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name='courses')
    category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, related_name='courses')
    title = models.CharField(max_length=100)
    description = models.TextField()
    long_description = models.TextField(blank=True)
    duration = models.CharField(max_length=50, blank=True)
    rating = models.CharField(max_length=10, blank=True)
    icon = models.CharField(max_length=50, blank=True, default='book-quran')
    tag = models.CharField(max_length=20, blank=True)
    cover_image = models.ImageField(upload_to='course_covers/', blank=True, null=True)
    is_paid = models.BooleanField(default=True)
    # Counting from the first topic, how many a non-subscriber may open. Everything after is locked.
    free_topics = models.PositiveIntegerField(default=0)

    def __str__(self):
        return f"{self.title}"


class Topic(TimeStamp):
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='topics')
    title = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    position = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ['position']
        verbose_name = 'Module'
        verbose_name_plural = 'Modules'

    def __str__(self):
        return f"{self.position}. {self.title}"

    @property
    def instructor(self):
        return self.course.instructor


class SubTopic(TimeStamp):
    topic = models.ForeignKey(Topic, on_delete=models.CASCADE, related_name='subtopics')
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    notes = models.TextField(blank=True)   # fills the reading screen when there is no video
    position = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ['position']
        verbose_name = 'Lesson'
        verbose_name_plural = 'Lessons'

    def __str__(self):
        return f"{self.position}. {self.title}"


class SubTopicResource(TimeStamp):
    subtopic = models.ForeignKey(SubTopic, on_delete=models.CASCADE, related_name='resources')
    title = models.CharField(max_length=200)
    url = models.URLField()
    resource_format = models.CharField(max_length=10, choices=RESOURCE_FORMAT_CHOICES)
    position = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ['position']
        verbose_name = 'Lesson Resource'
        verbose_name_plural = 'Lesson Resources'

    def __str__(self):
        return f"{self.position}. {self.title} ({self.resource_format})"


class Assessment(TimeStamp):
    course = models.ForeignKey(Course, on_delete=models.CASCADE)
    # Left blank for a course-wide final exam. Set for a single-module test.
    topic = models.ForeignKey(Topic, on_delete=models.CASCADE, null=True, blank=True)
    assessment_url = models.URLField(blank=True)
    name = models.CharField(max_length=100)
    assessment_type = models.CharField(max_length=10, choices=ASSESSMENT_TYPE_CHOICES)
    # Percentage (0-100) a student must reach on the computed score to pass.
    passmark = models.FloatField(default=0)   # only the final exam (no topic) uses it
    time_limit_minutes = models.PositiveIntegerField(null=True, blank=True, help_text="Blank = untimed")
    max_attempts = models.PositiveIntegerField(null=True, blank=True, help_text="Blank = unlimited attempts")
    shuffle_questions = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.name} - {self.assessment_type}"


class Result(TimeStamp):
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE)
    assessment = models.ForeignKey(Assessment, on_delete=models.CASCADE)
    score = models.CharField(max_length=25)
    status = models.CharField(max_length=10, choices=RESULT_STATUS_CHOICES)

    def __str__(self):
        return f"{self.user.username} - {self.status}"


class CourseLiveBooking(TimeStamp):
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE)
    topic = models.ForeignKey(Topic, on_delete=models.CASCADE)
    description = models.CharField(max_length=200, null=True, blank=True)
    status = models.CharField(max_length=50, choices=BOOKING_STATUS)

    def __str__(self):
        return f"{self.user.first_name} - {self.topic.title}"


class LiveSession(TimeStamp):
    instructor = models.ForeignKey(CustomUser, on_delete=models.CASCADE)
    datetime = models.DateTimeField()
    topic = models.ForeignKey(Topic, on_delete=models.CASCADE)
    expected_no = models.PositiveSmallIntegerField()
    status = models.CharField(max_length=20, choices=(('Complete', 'Complete'), ('Pending', 'Pending')))

    def __str__(self):
        return f"{self.datetime} - {self.topic.title}"


# ─────────────────────────────────────────────────────────────
# Learning progress — powers the "My Learning" page
# ─────────────────────────────────────────────────────────────

class Enrollment(TimeStamp):
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name='enrollments')
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='enrollments')
    last_accessed = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['user', 'course'], name='unique_user_course_enrollment')
        ]
        ordering = ['-last_accessed']

    def __str__(self):
        return f"{self.user.username} - {self.course.title}"


class LessonProgress(TimeStamp):
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name='lesson_progress')
    subtopic = models.ForeignKey(SubTopic, on_delete=models.CASCADE, related_name='progress_entries')
    completed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['user', 'subtopic'], name='unique_user_subtopic_progress')
        ]
        ordering = ['-completed_at']
        verbose_name_plural = 'Lesson progress entries'

    def __str__(self):
        return f"{self.user.username} completed {self.subtopic.title}"


# ─────────────────────────────────────────────────────────────
# Quiz engine — module tests and course exams
# ─────────────────────────────────────────────────────────────

class Question(TimeStamp):
    assessment = models.ForeignKey(Assessment, on_delete=models.CASCADE, related_name='questions')
    text = models.TextField()
    question_type = models.CharField(max_length=10, choices=QUESTION_TYPE_CHOICES, default='single')
    # Only meaningful when question_type='multi'. Ignored for single/boolean (always all-or-nothing there).
    grading_mode = models.CharField(max_length=20, choices=GRADING_MODE_CHOICES, default='all_or_nothing')
    points = models.FloatField(default=1)
    position = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ['position', 'id']

    def __str__(self):
        return self.text[:60]

    def correct_choice_ids(self):
        return set(self.choices.filter(is_correct=True).values_list('id', flat=True))

    def grade(self, selected_choice_ids):
        """Returns points earned (float) for a given set of selected choice IDs."""
        selected_choice_ids = set(selected_choice_ids)
        correct_ids = self.correct_choice_ids()

        if self.question_type in ('single', 'boolean') or self.grading_mode == 'all_or_nothing':
            return self.points if selected_choice_ids == correct_ids else 0

        # Multi-select, partial credit: +1 per correct pick, -1 per incorrect pick, floored at 0
        incorrect_ids = set(self.choices.filter(is_correct=False).values_list('id', flat=True))
        num_correct_selected = len(selected_choice_ids & correct_ids)
        num_incorrect_selected = len(selected_choice_ids & incorrect_ids)
        if not correct_ids:
            return 0
        fraction = max(0, num_correct_selected - num_incorrect_selected) / len(correct_ids)
        return round(fraction * self.points, 2)


class Choice(TimeStamp):
    question = models.ForeignKey(Question, on_delete=models.CASCADE, related_name='choices')
    text = models.CharField(max_length=255)
    is_correct = models.BooleanField(default=False)
    position = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ['position', 'id']

    def __str__(self):
        return self.text[:60]


class AssessmentAttempt(TimeStamp):
    STATUS_IN_PROGRESS = 'in_progress'
    STATUS_SUBMITTED = 'submitted'
    STATUS_CHOICES = (
        (STATUS_IN_PROGRESS, 'In Progress'),
        (STATUS_SUBMITTED, 'Submitted'),
    )

    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name='assessment_attempts')
    assessment = models.ForeignKey(Assessment, on_delete=models.CASCADE, related_name='attempts')
    attempt_number = models.PositiveIntegerField(default=1)
    status = models.CharField(max_length=15, choices=STATUS_CHOICES, default=STATUS_IN_PROGRESS)
    started_at = models.DateTimeField(auto_now_add=True)
    submitted_at = models.DateTimeField(null=True, blank=True)
    score = models.FloatField(default=0)
    max_score = models.FloatField(default=0)
    percentage = models.FloatField(default=0)
    passed = models.BooleanField(default=False)
    reviewed_at = models.DateTimeField(null=True, blank=True)  # when the student opened the corrections

    class Meta:
        ordering = ['-started_at']

    def __str__(self):
        return f"{self.user.username} - {self.assessment.name} (attempt {self.attempt_number})"

    def grade_and_submit(self):
        """Grades every question in the assessment (including skipped ones, scored as 0),
        stores the result, and marks the attempt submitted."""
        questions = list(self.assessment.questions.all())
        max_score = sum(q.points for q in questions)
        score = 0
        for question in questions:
            answer, _ = AttemptAnswer.objects.get_or_create(attempt=self, question=question)
            points_earned = question.grade(answer.selected_choice_ids())
            answer.points_earned = points_earned
            answer.save(update_fields=['points_earned'])
            score += points_earned

        percentage = round((score / max_score) * 100, 2) if max_score > 0 else 0
        self.score = score
        self.max_score = max_score
        self.percentage = percentage
        self.passed = percentage >= self.assessment.passmark
        self.status = self.STATUS_SUBMITTED
        if self.assessment.topic_id:  # module tests have no pass mark: taking them is enough
            self.passed = True
        self.submitted_at = timezone.now()
        self.save(update_fields=['score', 'max_score', 'percentage', 'passed', 'status', 'submitted_at'])

        Result.objects.update_or_create(
            user=self.user, assessment=self.assessment,
            defaults={
                'score': f"{percentage}%",
                'status': 'Passed' if self.passed else 'Failed',
            }
        )
        return self


class AttemptAnswer(TimeStamp):
    attempt = models.ForeignKey(AssessmentAttempt, on_delete=models.CASCADE, related_name='answers')
    question = models.ForeignKey(Question, on_delete=models.CASCADE, related_name='answers')
    selected_choices = models.ManyToManyField(Choice, blank=True, related_name='selected_in_answers')
    points_earned = models.FloatField(default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['attempt', 'question'], name='unique_attempt_question_answer')
        ]

    def __str__(self):
        return f"{self.attempt} - Q{self.question_id}"

    def selected_choice_ids(self):
        return set(self.selected_choices.values_list('id', flat=True))

class LessonComment(TimeStamp):
    subtopic = models.ForeignKey(SubTopic, on_delete=models.CASCADE, related_name='comments')
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE)
    parent = models.ForeignKey('self', on_delete=models.CASCADE, null=True, blank=True, related_name='replies')
    text = models.TextField(max_length=2000)

    class Meta:
        ordering = ['created_at']


class CourseRating(TimeStamp):
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='ratings')
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE)
    stars = models.PositiveSmallIntegerField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=['course', 'user'], name='one_rating_per_student')]


class Certificate(TimeStamp):
    course = models.ForeignKey(Course, on_delete=models.CASCADE)
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE)
    number = models.CharField(max_length=20, unique=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['course', 'user'], name='one_certificate_per_course')]
