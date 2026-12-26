import uuid
from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.shortcuts import get_object_or_404
from requests import RequestException
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle

from .models import Donation
from .pesapal import PesapalError, pesapal_client
from .plans import resolve_plan


class DonateThrottle(AnonRateThrottle):
    scope, rate = 'donate', '20/hour'


def sync(donation):
    """Ask Pesapal for the real state; the browser's word is never taken."""
    if not donation.order_tracking_id or donation.status == 'completed':
        return donation
    data = pesapal_client.get_transaction_status(donation.order_tracking_id)
    state = (data.get('payment_status_description') or '').upper()
    paid = data.get('amount')
    if state == 'COMPLETED' and (paid is None or Decimal(str(paid)) >= donation.amount):
        donation.status = 'completed'
    elif state in ('FAILED', 'INVALID', 'REVERSED'):
        donation.status = 'failed'
    donation.save(update_fields=['status'])
    return donation


def bad(detail):
    return Response({'detail': detail}, status=400)


@api_view(['POST'])
@permission_classes([AllowAny])
@throttle_classes([DonateThrottle])
def donate(request):
    name, email, phone = (str(request.data.get(k, '')).strip() for k in ('name', 'email', 'phone'))
    try:
        validate_email(email)
    except ValidationError:
        return bad('Enter a valid email address.')
    if not name:
        return bad('Enter your name.')
    kind = request.data.get('kind')
    if kind == 'sponsorship':
        chosen = resolve_plan(request.data) if request.data.get('plan') else None
        if not chosen:
            return bad('Choose a plan.')
        purpose, amount = chosen[0], chosen[1]
    elif kind == 'donation':
        purpose = str(request.data.get('cause', '')).strip()[:160] or 'General'
        try:
            amount = Decimal(str(request.data.get('amount')))
        except InvalidOperation:
            return bad('Enter an amount.')
        if not amount.is_finite() or not 1000 <= amount <= 100_000_000:
            return bad('The amount must be between UGX 1,000 and UGX 100,000,000.')
    else:
        return bad('Unknown payment.')

    item = Donation.objects.create(kind=kind, purpose=purpose, amount=amount, name=name[:100], email=email,
                                   phone=phone[:30], merchant_reference=f'GIFT-{uuid.uuid4().hex[:16]}')
    callback = settings.PESAPAL_CALLBACK_URL
    try:
        order = pesapal_client.submit_order(
            merchant_reference=item.merchant_reference, amount=amount, currency=settings.SUBSCRIPTION_CURRENCY,
            description=f'Hikmah {kind}', ipn_id=settings.PESAPAL_IPN_ID, email=email, phone_number=item.phone,
            first_name=name, callback_url=callback + ('&' if '?' in callback else '?') + 'type=donation')
    except (PesapalError, RequestException, ValueError):
        item.status = 'failed'
        item.save(update_fields=['status'])
        return Response({'detail': 'The payment service is unavailable. Please try again.'}, status=502)
    item.order_tracking_id = order.get('order_tracking_id') or ''
    item.save(update_fields=['order_tracking_id'])
    return Response({'redirect_url': order.get('redirect_url')})


@api_view(['GET'])
@permission_classes([AllowAny])
def verify_donation(request, tracking_id):
    item = get_object_or_404(Donation, order_tracking_id=tracking_id)
    return Response({'status': sync(item).status})
