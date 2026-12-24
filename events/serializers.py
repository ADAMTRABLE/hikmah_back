from rest_framework import serializers
from .models import Sheikh, Event, EventBooking


class SheikhSerializer(serializers.ModelSerializer):
    class Meta:
        model = Sheikh
        fields = ['id', 'name', 'title', 'group', 'position', 'portrait', 'summary', 'bio', 'interests', 'is_active']
        read_only_fields = ['id']


class EventSerializer(serializers.ModelSerializer):
    sheikh_name = serializers.SerializerMethodField()

    class Meta:
        model = Event
        fields = [
            'id', 'category', 'event_type', 'icon', 'title', 'subtitle',
            'description', 'event_date', 'start_time', 'end_time', 'location',
            'status_label', 'registration_url', 'sheikh', 'sheikh_name',
            'is_published', 'created_at',
        ]
        read_only_fields = ['id', 'created_at']

    def get_sheikh_name(self, obj):
        return obj.sheikh.name if obj.sheikh else ''


class EventBookingSerializer(serializers.ModelSerializer):
    class Meta:
        model = EventBooking
        fields = [
            'id', 'contact_name', 'contact_email', 'contact_phone', 'organization',
            'sheikh', 'event_name', 'event_location', 'event_date', 'start_time',
            'end_time', 'service_type', 'theme', 'attendees', 'expectations',
            'other_guests', 'additional_info', 'status', 'status_reason',
            'published_event', 'created_at',
        ]
        read_only_fields = ['id', 'published_event', 'created_at']
