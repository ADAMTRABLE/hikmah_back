from django.db import models


class Enquiry(models.Model):
    """A message sent through the public contact form."""
    name = models.CharField(max_length=100)
    email = models.EmailField(max_length=150)
    phone = models.CharField(max_length=40, blank=True)
    location = models.CharField(max_length=100, blank=True)
    subject = models.CharField(max_length=160)
    message = models.TextField(max_length=2000)
    handled = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name_plural = 'Enquiries'

    def __str__(self):
        return f'{self.name}: {self.subject}'
