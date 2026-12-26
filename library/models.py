from django.db import models
from core.models import CustomUser, Resource
from core.models import TimeStamp
from core.storage import raw_upload_storage
from django.contrib.contenttypes.fields import GenericRelation

# Create your models here.


ARTICLE_APPROVAL_STATUS = (
    ('Approved', 'Approved'),
    ('Pending', 'Pending'),
    ('Rejected', 'Rejected')
)


class Article(TimeStamp):
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE)
    topic = models.CharField(max_length=200, null=True)
    description = models.TextField()
    approval_status = models.CharField(max_length=50, choices=ARTICLE_APPROVAL_STATUS)
    approval_date = models.DateTimeField(null=True, blank=True)
    approval_status_reason = models.TextField(null=True, blank=True)

    resources = GenericRelation(Resource) # to reference to resources

    def __str__(self):
        return f"{self.approval_status}-{self.topic}"


class Series(TimeStamp):
    title = models.CharField(max_length=200)
    topic = models.CharField(max_length=200)
    description = models.TextField()

    resources = GenericRelation(Resource) # to reference to resources

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['title', 'topic'], name='unique_title_topic')
        ]

    def __str__(self):
        return self.title


# ─────────────────────────────────────────────────────────────
# Public Library (matches the LibraryPage.tsx frontend)
# ─────────────────────────────────────────────────────────────

# The genres of Hikmah Inkwell, shared by the whole library
LIBRARY_CATEGORY_CHOICES = tuple((g, g) for g in (
    'Quran',
    'Theology & Philosophy',
    'Seerah & Strategy',
    'Spirituality & Growth',
    'Family & Gender',
    'Community & Ummah Issues',
    'Lifestyle & General',
))

LIBRARY_RESOURCE_TYPE_CHOICES = (
    ('video', 'Video'),
    ('pdf', 'PDF Document'),
    ('audio', 'Audio'),
    ('article', 'Article'),
    ('book', 'Book'),
    ('presentation', 'Presentation'),
)

SUBMISSION_STATUS_CHOICES = (
    ('Pending', 'Pending'),
    ('Reviewed', 'Reviewed'),
    ('Approved', 'Approved'),
    ('Rejected', 'Rejected'),
)


class LibraryResource(TimeStamp):
    """A single library item shown on the public Library page."""

    category = models.CharField(max_length=40, choices=LIBRARY_CATEGORY_CHOICES)
    # For 'Quran' this holds the Surah name (e.g. 'Al-Fatiha').
    # For other categories it holds the subcategory tab (e.g. 'Topics', 'Deep Dives', 'Special Editions').
    subcategory = models.CharField(max_length=100, blank=True)

    title = models.CharField(max_length=255)
    description = models.TextField()

    author_name = models.CharField(max_length=150)
    author_initials = models.CharField(max_length=5, blank=True)

    resource_type = models.CharField(max_length=20, choices=LIBRARY_RESOURCE_TYPE_CHOICES)
    icon = models.CharField(max_length=50, blank=True, default='file')
    url = models.URLField(max_length=500, blank=True)
    body = models.TextField(blank=True)   # article text, read on the website
    view_count = models.PositiveIntegerField(default=0)

    # Meta fields — only the ones relevant to resource_type are expected to be set
    duration = models.CharField(max_length=20, blank=True)   # video/audio
    views = models.CharField(max_length=20, blank=True)      # video
    listens = models.CharField(max_length=20, blank=True)    # audio
    pages = models.CharField(max_length=20, blank=True)      # pdf/book
    downloads = models.CharField(max_length=20, blank=True)  # pdf/book

    is_published = models.BooleanField(default=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Library Resource'
        verbose_name_plural = 'Library Resources'

    def __str__(self):
        return self.title


class LibrarySubmission(TimeStamp):
    """A community submission from the 'Contribute to Our Library' form."""

    resource_title = models.CharField(max_length=255)
    resource_author = models.CharField(max_length=150)
    resource_type = models.CharField(max_length=20, choices=LIBRARY_RESOURCE_TYPE_CHOICES)
    resource_category = models.CharField(max_length=40, choices=LIBRARY_CATEGORY_CHOICES)
    resource_description = models.TextField()

    file = models.FileField(upload_to='library_submissions/', blank=True, null=True, storage=raw_upload_storage)

    contact_email = models.EmailField()
    contact_phone = models.CharField(max_length=30, blank=True)
    additional_notes = models.TextField(blank=True)

    status = models.CharField(max_length=20, choices=SUBMISSION_STATUS_CHOICES, default='Pending')
    status_reason = models.TextField(blank=True)

    # Set once a scholar approves the submission and it becomes a real resource.
    published_resource = models.ForeignKey(
        'LibraryResource', on_delete=models.SET_NULL, null=True, blank=True, related_name='source_submission'
    )

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.resource_title} ({self.status})"


class LibraryLike(models.Model):
    resource = models.ForeignKey(LibraryResource, on_delete=models.CASCADE, related_name='likes')
    visitor = models.CharField(max_length=40)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['resource', 'visitor'], name='one_like_per_visitor')]


class InkwellReview(TimeStamp):
    """One Inkwell member's comment on a submitted article."""
    submission = models.ForeignKey(LibrarySubmission, on_delete=models.CASCADE, related_name='reviews')
    member = models.ForeignKey(CustomUser, on_delete=models.CASCADE)
    comment = models.TextField()

    class Meta:
        ordering = ['created_at']
        constraints = [models.UniqueConstraint(fields=['submission', 'member'], name='one_review_per_member')]
