from django.contrib import admin

from .models import Subscription, SiteConfig, DiscountCode


@admin.register(Subscription)
class SubscriptionAdmin(admin.ModelAdmin):
    list_display = ('user', 'package', 'amount', 'currency', 'status', 'payment_method', 'end_datetime')
    list_filter = ('status', 'package', 'currency')
    search_fields = ('user__username', 'user__email', 'merchant_reference', 'order_tracking_id')
    readonly_fields = ('merchant_reference', 'order_tracking_id', 'created_at', 'updated_at')


@admin.register(SiteConfig)
class SiteConfigAdmin(admin.ModelAdmin):
    list_display = ('subscription_enforced',)

    def has_add_permission(self, request):
        # Singleton — only one row should ever exist
        return not SiteConfig.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(DiscountCode)
class DiscountCodeAdmin(admin.ModelAdmin):
    list_display = ('code', 'discount_type', 'amount', 'times_used', 'max_uses', 'active', 'expires_at', 'note')
    list_filter = ('active', 'discount_type')
    search_fields = ('code', 'note')
    readonly_fields = ('times_used', 'created_at', 'updated_at')

    fieldsets = (
        (None, {
            'fields': ('code', 'note'),
            'description': 'Leave "code" blank to auto-generate one (e.g. HIKMAH-A1B2C3).',
        }),
        ('Discount', {'fields': ('discount_type', 'amount')}),
        ('Limits', {'fields': ('max_uses', 'times_used', 'active', 'expires_at')}),
    )


from .models import Donation


@admin.register(Donation)
class DonationAdmin(admin.ModelAdmin):
    list_display = ('created_at', 'kind', 'name', 'purpose', 'amount', 'status')
    list_filter = ('kind', 'status')
    readonly_fields = ('merchant_reference', 'order_tracking_id')
