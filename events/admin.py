from django.contrib import admin
from .models import Sheikh, Event, EventBooking


@admin.register(Sheikh)
class SheikhAdmin(admin.ModelAdmin):
    list_display = ('name', 'title', 'is_active')
    search_fields = ('name', 'title')


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = ('title', 'category', 'event_type', 'event_date', 'sheikh', 'is_published')
    list_filter = ('category', 'event_type', 'is_published')
    search_fields = ('title', 'description', 'location')


@admin.register(EventBooking)
class EventBookingAdmin(admin.ModelAdmin):
    list_display = ('event_name', 'contact_name', 'sheikh', 'event_date', 'status')
    list_filter = ('status', 'service_type')
    search_fields = ('event_name', 'contact_name', 'contact_email')
