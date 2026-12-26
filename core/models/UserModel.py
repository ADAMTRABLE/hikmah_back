from django.db import models
from django.conf import settings
from django.utils import timezone
from django.contrib.auth.models import AbstractBaseUser,  BaseUserManager, PermissionsMixin, AbstractUser

# Create your models here.
class CustomUser(AbstractUser ):
    other_name = models.CharField(max_length=255, blank=True)
    gender =  models.CharField(max_length=10, blank=True)
    contact = models.CharField(max_length=25, blank=True, null=True)
    country_code = models.CharField(max_length=5, blank=True, null=True)
    is_subscribed = models.BooleanField(default=False)
    location = models.CharField(max_length=150, blank=True, null=True, help_text="City/Country, used for subscriptions and regional content")
    date_of_birth = models.DateField(blank=True, null=True)
    hikmah_email = models.EmailField(unique=True, null=True, blank=True)
    is_inkwell = models.BooleanField("Inkwell member", default=False)
    profession = models.CharField(max_length=100, blank=True)
    occupation = models.CharField(max_length=100, blank=True)

    def __str_(self):
        return self.username



