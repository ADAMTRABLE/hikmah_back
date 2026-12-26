from .donations import sync as sync_donation
from .models import Donation
import uuid
from decimal import Decimal

from django.conf import settings
from django.db.models import F
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated, IsAdminUser
from rest_framework.response import Response

from .models import Subscription, SiteConfig, DiscountCode
from .plans import PLANS, resolve_plan
from .pesapal import pesapal_client, PesapalError
from .serializers import SubscriptionSerializer


def _sync_subscription(subscription):
    """
    Fetches the latest status from Pesapal and updates our record accordingly.
    Idempotent by design — safe to call from both the IPN handler (Pesapal's
    server-to-server callback) and the frontend's manual verify request
    (used as a fallback in case the IPN is delayed, which is common with
    mobile money).
    """
    if not subscription.order_tracking_id:
        return subscription

    data = pesapal_client.get_transaction_status(subscription.order_tracking_id)
    description = (data.get('payment_status_description') or '').upper()

    if description == 'COMPLETED':
        if subscription.status != Subscription.STATUS_COMPLETED:
            subscription.payment_method = data.get('payment_method', subscription.payment_method)
            paid = data.get('amount')
            if paid is not None and Decimal(str(paid)) < subscription.amount:
                return subscription  # short payment: leave pending for an admin to check
            subscription.activate(days=PLANS.get(subscription.package, (0, 365))[1])
            if subscription.discount_code_id:
                DiscountCode.objects.filter(pk=subscription.discount_code_id).update(times_used=F('times_used') + 1)
    elif description in ('FAILED', 'INVALID', 'REVERSED'):
        subscription.status = Subscription.STATUS_FAILED
        subscription.save(update_fields=['status'])
    # else: still PENDING — leave as-is, caller will check again later

    return subscription


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def initiate_subscription(request):
    """Creates a pending Subscription and returns the Pesapal redirect_url
    the frontend should send the browser to. Accepts an optional `code`
    field in the body to apply a discount."""
    user = request.user
    merchant_reference = f"HIKMAH-{user.id}-{uuid.uuid4().hex[:10]}"

    chosen = resolve_plan(request.data)
    if not chosen:
        return Response({'detail': 'Unknown plan.'}, status=status.HTTP_400_BAD_REQUEST)
    package, amount, _ = chosen
    discount_code = None

    code_str = (request.data.get('code') or '').strip()
    if code_str:
        discount_code = DiscountCode.objects.filter(code__iexact=code_str).first()
        if not discount_code:
            return Response({'detail': 'Invalid discount code.'}, status=status.HTTP_400_BAD_REQUEST)
        if not discount_code.is_valid():
            return Response(
                {'detail': 'This discount code has expired or is no longer available.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        amount = discount_code.calculate_discounted_amount(amount)

    subscription = Subscription.objects.create(
        user=user,
        package=package,
        amount=amount,
        currency=settings.SUBSCRIPTION_CURRENCY,
        merchant_reference=merchant_reference,
        status=Subscription.STATUS_PENDING,
        discount_code=discount_code,
    )

    try:
        order = pesapal_client.submit_order(
            merchant_reference=merchant_reference,
            amount=amount,
            currency=settings.SUBSCRIPTION_CURRENCY,
            description=f'Hikmah {package} subscription',
            callback_url=settings.PESAPAL_CALLBACK_URL,
            ipn_id=settings.PESAPAL_IPN_ID,
            email=user.email,
            phone_number=user.contact or '',
            first_name=user.first_name,
            last_name=user.last_name,
        )
    except PesapalError as exc:
        subscription.status = Subscription.STATUS_FAILED
        subscription.save(update_fields=['status'])
        return Response({'detail': str(exc)}, status=status.HTTP_502_BAD_GATEWAY)

    subscription.order_tracking_id = order.get('order_tracking_id')
    subscription.save(update_fields=['order_tracking_id'])

    return Response({
        'redirect_url': order.get('redirect_url'),
        'order_tracking_id': subscription.order_tracking_id,
        'merchant_reference': merchant_reference,
        'amount': str(amount),
        'currency': settings.SUBSCRIPTION_CURRENCY,
    })


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def validate_discount_code(request):
    """Lets the frontend preview a discount before the user commits to checkout."""
    code_str = (request.data.get('code') or '').strip()
    discount_code = DiscountCode.objects.filter(code__iexact=code_str).first()

    if not discount_code:
        return Response({'valid': False, 'detail': 'Invalid code.'}, status=status.HTTP_404_NOT_FOUND)
    if not discount_code.is_valid():
        return Response({'valid': False, 'detail': 'This code has expired or reached its usage limit.'})

    chosen = resolve_plan(request.data)
    if not chosen:
        return Response({'valid': False, 'detail': 'Unknown plan.'}, status=status.HTTP_400_BAD_REQUEST)
    original = chosen[1]
    discounted = discount_code.calculate_discounted_amount(original)
    return Response({
        'valid': True,
        'code': discount_code.code,
        'original_amount': str(original),
        'discounted_amount': str(discounted),
        'currency': settings.SUBSCRIPTION_CURRENCY,
    })


@api_view(['GET', 'POST'])
@permission_classes([AllowAny])
def pesapal_ipn(request):
    """Pesapal calls this endpoint server-to-server — there's no logged-in
    user in this request, so we look the subscription up by the reference
    Pesapal sends back."""
    order_tracking_id = request.query_params.get('OrderTrackingId') or request.data.get('OrderTrackingId')
    merchant_reference = request.query_params.get('OrderMerchantReference') or request.data.get('OrderMerchantReference')

    subscription = None
    if merchant_reference:
        subscription = Subscription.objects.filter(merchant_reference=merchant_reference).first()
    if not subscription and order_tracking_id:
        subscription = Subscription.objects.filter(order_tracking_id=order_tracking_id).first()

    if subscription:
        _sync_subscription(subscription)
    else:
        donation = Donation.objects.filter(merchant_reference=merchant_reference or '').first()
        if donation:
            sync_donation(donation)

    # Pesapal expects this exact response shape to acknowledge receipt of the IPN
    return Response({
        'orderNotificationType': request.query_params.get('OrderNotificationType', 'IPNCHANGE'),
        'orderTrackingId': order_tracking_id,
        'orderMerchantReference': merchant_reference,
        'status': 200,
    })


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def verify_subscription(request, order_tracking_id):
    """Called by the frontend's payment-callback page right after the user
    returns from Pesapal, in case the IPN hasn't landed yet."""
    subscription = get_object_or_404(
        Subscription, order_tracking_id=order_tracking_id, user=request.user
    )
    _sync_subscription(subscription)
    return Response(SubscriptionSerializer(subscription).data)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def subscription_status(request):
    """What the frontend polls to decide whether to show locked/unlocked content."""
    subscription = (
        Subscription.objects.filter(user=request.user, status=Subscription.STATUS_COMPLETED)
        .order_by('-end_datetime')
        .first()
    )
    if not subscription:
        return Response({'active': False, 'expires_at': None})

    return Response({
        'active': subscription.is_active,
        'expires_at': subscription.end_datetime,
        'package': subscription.package,
    })


@api_view(['GET'])
@permission_classes([AllowAny])
def subscription_config(request):
    """Public — the frontend checks this to know whether to show locks at all."""
    return Response({'enforced': SiteConfig.get_solo().subscription_enforced})


@api_view(['PATCH'])
@permission_classes([IsAdminUser])
def update_subscription_config(request):
    """Admin-only kill switch for the whole subscription requirement."""
    enforced = request.data.get('enforced')
    if enforced is None:
        return Response({'detail': 'enforced field is required'}, status=status.HTTP_400_BAD_REQUEST)

    config = SiteConfig.get_solo()
    config.subscription_enforced = bool(enforced)
    config.save()
    return Response({'enforced': config.subscription_enforced})
