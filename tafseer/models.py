from django.db import models

from core.models import TimeStamp, Resource
from django.contrib.contenttypes.fields import GenericRelation


# Create your models here.
from django.db import models

class QuranTafseer(TimeStamp):    
    category = models.IntegerField()  # Placeholder instead of ForeignKey
    title = models.CharField(max_length=100)
    description = models.TextField()
    resources = GenericRelation(Resource) # to reference to resources

    def __str__(self):
        return f"{self.title} (Category ID: {self.category})"
