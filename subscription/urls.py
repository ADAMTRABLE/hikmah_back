from django.urls import path

from . import donations

from .views import (
    initiate_subscription, pesapal_ipn, verify_subscription, subscription_status,
    validate_discount_code, subscription_config, update_subscription_config,
)

urlpatterns = [
    path('api/v1/donations/', donations.donate),
    path('api/v1/donations/verify/<str:tracking_id>/', donations.verify_donation),
    path('api/v1/subscription/initiate/', initiate_subscription, name='subscription-initiate'),
    path('api/v1/subscription/ipn/', pesapal_ipn, name='subscription-ipn'),
    path('api/v1/subscription/verify/<str:order_tracking_id>/', verify_subscription, name='subscription-verify'),
    path('api/v1/subscription/status/', subscription_status, name='subscription-status'),
    path('api/v1/subscription/discount/validate/', validate_discount_code, name='subscription-discount-validate'),
    path('api/v1/subscription/config/', subscription_config, name='subscription-config'),
    path('api/v1/subscription/config/update/', update_subscription_config, name='subscription-config-update'),
]
