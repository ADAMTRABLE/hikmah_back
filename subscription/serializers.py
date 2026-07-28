from rest_framework import serializers

from .models import Subscription, DiscountCode


class SubscriptionSerializer(serializers.ModelSerializer):
    is_active = serializers.BooleanField(read_only=True)

    class Meta:
        model = Subscription
        fields = [
            'id', 'package', 'amount', 'currency', 'status',
            'payment_method', 'merchant_reference', 'order_tracking_id',
            'start_datetime', 'end_datetime', 'is_active', 'created_at',
        ]
        read_only_fields = fields


class DiscountCodeSerializer(serializers.ModelSerializer):
    class Meta:
        model = DiscountCode
        fields = [
            'id', 'code', 'discount_type', 'amount', 'max_uses', 'times_used',
            'active', 'expires_at', 'note', 'created_at',
        ]
        read_only_fields = ['id', 'code', 'times_used', 'created_at']
