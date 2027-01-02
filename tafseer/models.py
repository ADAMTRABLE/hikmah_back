from django.core.exceptions import ValidationError
from django.db import models

from core.models import TimeStamp
from core.storage import raw_upload_storage

AYAH_COUNTS = [7, 286, 200, 176, 120, 165, 206, 75, 129, 109, 123, 111, 43, 52, 99, 128, 111, 110, 98, 135, 112, 78, 118, 64, 77, 227, 93, 88, 69, 60, 34, 30, 73, 54, 45, 83, 182, 88, 75, 85, 54, 53, 89, 59, 37, 35, 38, 29, 18, 45, 60, 49, 62, 55, 78, 96, 29, 22, 24, 13, 14, 11, 11, 18, 12, 12, 30, 52, 52, 44, 28, 28, 20, 56, 40, 31, 50, 40, 46, 42, 29, 19, 36, 25, 22, 17, 19, 26, 30, 20, 15, 21, 11, 8, 8, 19, 5, 8, 8, 11, 11, 8, 3, 9, 5, 4, 7, 3, 6, 3, 5, 4, 5, 6]

KINDS = [('text', 'Written research'), ('video', 'Video'), ('audio', 'Audio'), ('pdf', 'PDF'), ('other', 'Other file')]


class TafsirResource(TimeStamp):
    """One item under an ayah. An ayah can have any number of them."""
    surah = models.PositiveSmallIntegerField()
    ayah = models.PositiveSmallIntegerField()
    kind = models.CharField(max_length=10, choices=KINDS)
    title = models.CharField(max_length=200)
    body = models.TextField(blank=True)
    url = models.URLField(max_length=500, blank=True)
    file = models.FileField(upload_to='tafsir/', storage=raw_upload_storage, blank=True, null=True)
    is_published = models.BooleanField(default=True)

    class Meta:
        ordering = ['surah', 'ayah', 'id']

    def clean(self):
        if not 1 <= (self.surah or 0) <= 114 or not 1 <= (self.ayah or 0) <= AYAH_COUNTS[self.surah - 1]:
            raise ValidationError({'ayah': 'That surah and ayah do not exist.'})

    def __str__(self):
        return f'{self.surah}:{self.ayah} {self.title}'
