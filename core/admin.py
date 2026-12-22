from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import CustomUser, Resource

@admin.register(CustomUser)
class CustomUserAdmin(UserAdmin):
    list_display = ['username', 'email', 'first_name', 'last_name', 'is_staff', 'is_subscribed']
    fieldsets = UserAdmin.fieldsets + (
        ('Additional Info', {'fields': ('other_name', 'gender', 'contact', 'country_code', 'is_subscribed')}),
    )

@admin.register(Resource)
class ResourceAdmin(admin.ModelAdmin):
    list_display = ['title', 'resource_format', 'position', 'content_type', 'object_id']
    list_filter = ['resource_format', 'content_type']
    search_fields = ['title']

from .models import Enquiry


@admin.register(Enquiry)
class EnquiryAdmin(admin.ModelAdmin):
    list_display = ('created_at', 'name', 'email', 'subject', 'handled')
    list_filter = ('handled',)
