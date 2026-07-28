from django.contrib import admin
from .models import Article, Series, LibraryResource, LibrarySubmission


@admin.register(Article)
class ArticleAdmin(admin.ModelAdmin):
    list_display = ('topic', 'user', 'approval_status', 'created_at')
    list_filter = ('approval_status',)
    search_fields = ('topic', 'description')


@admin.register(Series)
class SeriesAdmin(admin.ModelAdmin):
    list_display = ('title', 'topic', 'created_at')
    search_fields = ('title', 'topic')


@admin.register(LibraryResource)
class LibraryResourceAdmin(admin.ModelAdmin):
    list_display = ('title', 'category', 'subcategory', 'resource_type', 'author_name', 'is_published', 'created_at')
    list_filter = ('category', 'resource_type', 'is_published')
    search_fields = ('title', 'description', 'author_name')


@admin.register(LibrarySubmission)
class LibrarySubmissionAdmin(admin.ModelAdmin):
    list_display = ('resource_title', 'resource_author', 'resource_category', 'status', 'created_at')
    list_filter = ('status', 'resource_category', 'resource_type')
    search_fields = ('resource_title', 'resource_author', 'contact_email')
