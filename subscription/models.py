import secrets
from decimal import Decimal

from django.db import models
from django.utils import timezone

from core.models import TimeStamp
from core.models import CustomUser


def generate_discount_code():
    return 'HIKMAH-' + secrets.token_hex(3).upper()


class SiteConfig(models.Model):
    """
    Singleton row controlling site-wide behaviour. Access via SiteConfig.get_solo() —
    never query this model directly, since there should only ever be one row.
    """
    subscription_enforced = models.BooleanField(
        default=True,
        help_text=(
            'When ON, courses and library resources are locked behind an active '
            'subscription. When OFF, everyone can access everything for free.'
        ),
    )

    class Meta:
        verbose_name = 'Site Configuration'
        verbose_name_plural = 'Site Configuration'

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        pass  # singleton — never actually deletable

    @classmethod
    def get_solo(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj

    def __str__(self):
        return 'Site Configuration'


class DiscountCode(TimeStamp):
    DISCOUNT_PERCENT = 'percent'
    DISCOUNT_FIXED = 'fixed'
    DISCOUNT_TYPE_CHOICES = [
        (DISCOUNT_PERCENT, 'Percentage off'),
        (DISCOUNT_FIXED, 'Fixed amount off (UGX)'),
    ]

    code = models.CharField(max_length=40, unique=True, blank=True)
    discount_type = models.CharField(max_length=10, choices=DISCOUNT_TYPE_CHOICES, default=DISCOUNT_PERCENT)
    amount = models.DecimalField(
        max_digits=10, decimal_places=2,
        help_text='Percentage (e.g. 20 for 20% off) or a fixed UGX amount, depending on discount_type.',
    )
    max_uses = models.PositiveIntegerField(null=True, blank=True, help_text='Leave blank for unlimited uses.')
    times_used = models.PositiveIntegerField(default=0)
    active = models.BooleanField(default=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    note = models.CharField(max_length=200, blank=True, help_text='e.g. who this was issued to, for your own reference.')

    class Meta:
        verbose_name = 'Discount Code'
        verbose_name_plural = 'Discount Codes'

    def __str__(self):
        return self.code

    def save(self, *args, **kwargs):
        if not self.code:
            self.code = generate_discount_code()
        super().save(*args, **kwargs)

    def is_valid(self):
        if not self.active:
            return False
        if self.expires_at and self.expires_at < timezone.now():
            return False
        if self.max_uses is not None and self.times_used >= self.max_uses:
            return False
        return True

    def calculate_discounted_amount(self, original_amount):
        original_amount = Decimal(original_amount)
        if self.discount_type == self.DISCOUNT_PERCENT:
            discounted = original_amount * (Decimal('1') - (self.amount / Decimal('100')))
        else:
            discounted = original_amount - self.amount
        return max(discounted, Decimal('0'))


class Subscription(TimeStamp):
    STATUS_PENDING = 'pending'
    STATUS_COMPLETED = 'completed'
    STATUS_FAILED = 'failed'
    STATUS_CHOICES = [
        (STATUS_PENDING, 'Pending'),
        (STATUS_COMPLETED, 'Completed'),
        (STATUS_FAILED, 'Failed'),
    ]

    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name='subscriptions')
    package = models.CharField(max_length=200, default='annual')
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    currency = models.CharField(max_length=10, default='UGX')
    discount_code = models.ForeignKey(
        DiscountCode, on_delete=models.SET_NULL, null=True, blank=True, related_name='subscriptions'
    )

    # Pesapal references
    merchant_reference = models.CharField(max_length=100, unique=True)
    order_tracking_id = models.CharField(max_length=100, null=True, blank=True)
    payment_method = models.CharField(max_length=100, null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_PENDING)

    start_datetime = models.DateTimeField(null=True, blank=True)
    end_datetime = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"{self.user.username} - {self.package} - {self.status}"

    @property
    def is_active(self):
        return (
            self.status == self.STATUS_COMPLETED
            and self.end_datetime is not None
            and self.end_datetime > timezone.now()
        )

    def activate(self, days=365):
        """Marks this subscription as paid and unlocks access for `days`."""
        self.status = self.STATUS_COMPLETED
        self.start_datetime = timezone.now()
        self.end_datetime = timezone.now() + timezone.timedelta(days=days)
        self.save()
        self.user.is_subscribed = True
        self.user.save(update_fields=['is_subscribed'])


class Donation(models.Model):
    """A gift or a student sponsorship. No account is needed."""
    kind = models.CharField(max_length=12)          # donation or sponsorship
    purpose = models.CharField(max_length=160)      # the cause, or the sponsored plan
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    name = models.CharField(max_length=100)
    email = models.EmailField()
    phone = models.CharField(max_length=30, blank=True)
    merchant_reference = models.CharField(max_length=50, unique=True)
    order_tracking_id = models.CharField(max_length=100, blank=True)
    status = models.CharField(max_length=10, default='pending')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.kind}: {self.name} ({self.amount})'
