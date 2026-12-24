from django.db import models
from core.models.TimeStamp import TimeStamp

# Create your models here.

EVENT_CATEGORY_CHOICES = (
    ('hikmah', 'Hikmah Events'),        # organized by Hikmah Institute
    ('invited', 'Sheikh Invitations'),  # events featuring Hikmah sheikhs elsewhere
)

SERVICE_TYPE_CHOICES = (
    ('teaching', 'Teaching Session'),
    ('counselling', 'Counselling'),
    ('lecture', 'Lecture/Presentation'),
    ('workshop', 'Workshop Facilitation'),
    ('panel', 'Panel Discussion'),
    ('other', 'Other'),
)

BOOKING_STATUS_CHOICES = (
    ('Pending', 'Pending'),
    ('Approved', 'Approved'),
    ('Rejected', 'Rejected'),
)


class Sheikh(TimeStamp):
    """A scholar who can be featured on events or invited to speak."""

    name = models.CharField(max_length=150)
    title = models.CharField(max_length=200, blank=True)   # role, e.g. "Principal Instructor"
    group = models.CharField(max_length=12, default='instructor',
                             choices=[('instructor', 'Instructor'), ('management', 'Management')])
    position = models.PositiveIntegerField(default=0)
    portrait = models.ImageField(upload_to='team/', blank=True, null=True)
    summary = models.TextField(blank=True)
    interests = models.CharField(max_length=500, blank=True)
    bio = models.TextField(blank=True)
    avatar_icon = models.CharField(max_length=50, blank=True, default='user')
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['name']
        verbose_name = 'Instructor'
        verbose_name_plural = 'Instructors'

    def __str__(self):
        return self.name


class Event(TimeStamp):
    """A single event card shown on the public Events page."""

    category = models.CharField(max_length=10, choices=EVENT_CATEGORY_CHOICES, default='hikmah')
    event_type = models.CharField(max_length=100, blank=True)  # Conference, Workshop, Seminar, etc.
    icon = models.CharField(max_length=50, blank=True, default='calendar')

    title = models.CharField(max_length=200)
    subtitle = models.CharField(max_length=255, blank=True)
    description = models.TextField()

    event_date = models.DateField()
    start_time = models.TimeField(null=True, blank=True)
    end_time = models.TimeField(null=True, blank=True)
    location = models.CharField(max_length=255, blank=True)

    # Free-text badge shown on the card, e.g. "Open for Registration", "Limited Seats"
    status_label = models.CharField(max_length=100, blank=True)
    registration_url = models.URLField(blank=True)

    sheikh = models.ForeignKey(
        Sheikh, on_delete=models.SET_NULL, null=True, blank=True, related_name='events'
    )

    is_published = models.BooleanField(default=True)

    class Meta:
        ordering = ['event_date', 'start_time']

    def __str__(self):
        return f"{self.title} ({self.event_date})"


class EventBooking(TimeStamp):
    """A 'Request a Sheikh for Your Event' booking submission."""

    # Contact information
    contact_name = models.CharField(max_length=150)
    contact_email = models.EmailField()
    contact_phone = models.CharField(max_length=30)
    organization = models.CharField(max_length=200, blank=True)

    # Event information
    sheikh = models.ForeignKey(
        Sheikh, on_delete=models.SET_NULL, null=True, blank=True, related_name='booking_requests'
    )
    event_name = models.CharField(max_length=200)
    event_location = models.CharField(max_length=255)
    event_date = models.DateField()
    start_time = models.TimeField()
    end_time = models.TimeField()
    service_type = models.CharField(max_length=20, choices=SERVICE_TYPE_CHOICES)
    theme = models.CharField(max_length=255)
    attendees = models.PositiveIntegerField()
    expectations = models.TextField()
    other_guests = models.TextField(blank=True)
    additional_info = models.TextField(blank=True)

    status = models.CharField(max_length=20, choices=BOOKING_STATUS_CHOICES, default='Pending')
    status_reason = models.TextField(blank=True)

    # Set once an approved booking is published as a public Event
    published_event = models.ForeignKey(
        Event, on_delete=models.SET_NULL, null=True, blank=True, related_name='source_booking'
    )

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.event_name} - {self.contact_name} ({self.status})"
