from django.db import models
from django.contrib.contenttypes.models  import ContentType
from django.contrib.contenttypes.fields import GenericForeignKey
from core.models.TimeStamp import TimeStamp


class Resource(TimeStamp):

    RESOURCE_TYPES = [
        ('audio', 'Audio'),
        ('video', 'Video'),
        ('pdf', 'PDF Document'),
    ]

    url = models.URLField(max_length=500, blank=True, null=True)
    title = models.CharField(max_length=255)
    resource_format = models.CharField(max_length=10, choices=RESOURCE_TYPES)
    position = models.PositiveSmallIntegerField()

    # Generic foreign key fields
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE)
    object_id = models.PositiveIntegerField()
    content_object = GenericForeignKey('content_type', 'object_id')


    class Meta:
        ordering = ['position', 'created_at']
        verbose_name = "Attached  Resource"
        verbose_name_plural = "Attached Resources"
        indexes = [
            models.Index(fields=['content_type', 'object_id'])
        ]
        constraints = [
            models.UniqueConstraint(
                fields=['content_type', 'object_id', 'position'],
                name='unique_resource_position_per_object'
            )
        ]

    def __str__(self):
        return self.title

