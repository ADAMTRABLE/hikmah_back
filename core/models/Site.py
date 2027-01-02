from django.db import models


class Announcement(models.Model):
    text = models.CharField(max_length=200)
    link = models.CharField(max_length=300, blank=True)
    starts_on = models.DateField(blank=True, null=True)
    ends_on = models.DateField(blank=True, null=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['-id']

    def __str__(self):
        return self.text


class SiteSetup(models.Model):
    """One row of website settings that the admin edits."""
    intro_video_url = models.URLField(max_length=500, blank=True)
    signatory_name = models.CharField(max_length=100, blank=True)
    signatory_title = models.CharField(max_length=100, blank=True)
    signature = models.ImageField(upload_to='signatures/', blank=True, null=True)

    @classmethod
    def get_solo(cls):
        return cls.objects.get_or_create(pk=1)[0]
