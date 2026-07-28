from django.contrib import admin
from .models import (
    Category, Course, Topic, SubTopic, SubTopicResource,
    Assessment, Result, CourseLiveBooking, LiveSession,
    Enrollment, LessonProgress,
    Question, Choice, AssessmentAttempt, AttemptAnswer,
)


class SubTopicResourceInline(admin.TabularInline):
    model = SubTopicResource
    extra = 1
    fields = ['position', 'title', 'url', 'resource_format']
    ordering = ['position']


class SubTopicInline(admin.StackedInline):
    model = SubTopic
    extra = 1
    fields = ['position', 'title', 'description']
    ordering = ['position']
    show_change_link = True


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ['name', 'slug', 'icon', 'created_at']
    search_fields = ['name']
    prepopulated_fields = {'slug': ('name',)}


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ['title', 'category', 'instructor', 'duration', 'tag', 'created_at']
    list_filter = ['category', 'tag']
    search_fields = ['title', 'description']


@admin.register(Topic)
class TopicAdmin(admin.ModelAdmin):
    list_display = ['position', 'title', 'course', 'created_at']
    list_filter = ['course']
    search_fields = ['title']
    ordering = ['course', 'position']
    inlines = [SubTopicInline]


@admin.register(SubTopic)
class SubTopicAdmin(admin.ModelAdmin):
    list_display = ['position', 'title', 'topic', 'created_at']
    list_filter = ['topic__course', 'topic']
    search_fields = ['title']
    ordering = ['topic', 'position']
    inlines = [SubTopicResourceInline]


@admin.register(SubTopicResource)
class SubTopicResourceAdmin(admin.ModelAdmin):
    list_display = ['position', 'title', 'subtopic', 'resource_format']
    list_filter = ['resource_format', 'subtopic__topic__course']
    search_fields = ['title']
    ordering = ['subtopic', 'position']


@admin.register(Assessment)
class AssessmentAdmin(admin.ModelAdmin):
    list_display = ['name', 'assessment_type', 'course', 'topic', 'passmark']
    list_filter = ['assessment_type', 'course']


@admin.register(Result)
class ResultAdmin(admin.ModelAdmin):
    list_display = ['user', 'assessment', 'score', 'status']
    list_filter = ['status']


@admin.register(CourseLiveBooking)
class CourseLiveBookingAdmin(admin.ModelAdmin):
    list_display = ['user', 'topic', 'status', 'created_at']
    list_filter = ['status']


@admin.register(LiveSession)
class LiveSessionAdmin(admin.ModelAdmin):
    list_display = ['topic', 'instructor', 'datetime', 'status', 'expected_no']
    list_filter = ['status']


@admin.register(Enrollment)
class EnrollmentAdmin(admin.ModelAdmin):
    list_display = ['user', 'course', 'last_accessed', 'created_at']
    list_filter = ['course']
    search_fields = ['user__username', 'course__title']


@admin.register(LessonProgress)
class LessonProgressAdmin(admin.ModelAdmin):
    list_display = ['user', 'subtopic', 'completed_at']
    list_filter = ['subtopic__topic__course']
    search_fields = ['user__username', 'subtopic__title']


class ChoiceInline(admin.TabularInline):
    model = Choice
    extra = 2


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = ['text', 'assessment', 'question_type', 'grading_mode', 'points', 'position']
    list_filter = ['question_type', 'assessment__course']
    search_fields = ['text']
    inlines = [ChoiceInline]


@admin.register(AssessmentAttempt)
class AssessmentAttemptAdmin(admin.ModelAdmin):
    list_display = ['user', 'assessment', 'attempt_number', 'status', 'percentage', 'passed', 'submitted_at']
    list_filter = ['status', 'passed', 'assessment__course']
    search_fields = ['user__username', 'assessment__name']