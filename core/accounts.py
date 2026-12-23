from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import default_token_generator
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny, IsAdminUser, IsAuthenticated
from rest_framework.response import Response
from rest_framework_simplejwt.tokens import RefreshToken

from .models import CustomUser, HikmahEmailRequest, SocialIdentity
from .social import verify
from .throttles import ContactThrottle, LoginThrottle


def username_for(identifier):
    """Accept a Hikmah email, a username or an ordinary email that only one account uses."""
    user = (CustomUser.objects.filter(hikmah_email__iexact=identifier).first()
            or CustomUser.objects.filter(username=identifier).first())
    if not user:
        matches = CustomUser.objects.filter(email__iexact=identifier)[:2]
        user = matches[0] if len(matches) == 1 else None
    return user.username if user else identifier


def send_password_link(user, address, intro):
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    link = f'{settings.FRONTEND_URL}/reset-password?uid={uid}&token={default_token_generator.make_token(user)}'
    send_mail('Set your Hikmah password', f'{intro}\n\n{link}\n', None, [address])


@api_view(['POST'])
@permission_classes([AllowAny])
@throttle_classes([LoginThrottle])
def social_login(request, provider):
    try:
        claims = verify(provider, request.data.get('credential', ''))
    except Exception:
        return Response({'detail': 'Sign-in could not be verified.'}, status=400)
    identity = SocialIdentity.objects.filter(provider=provider, subject=claims['sub']).select_related('user').first()
    current = request.user if request.user.is_authenticated else None
    if identity:
        if current and identity.user != current:
            return Response({'detail': 'That sign-in belongs to another account.'}, status=409)
        user = identity.user
    elif current:
        user = current
    else:
        email = (claims.get('email') or claims.get('preferred_username') or '').lower()
        if not email or (provider == 'google' and not claims.get('email_verified')):
            return Response({'detail': 'No verified email was received.'}, status=400)
        # Never join an existing account on the strength of an email address alone
        if CustomUser.objects.filter(Q(email__iexact=email) | Q(hikmah_email__iexact=email) | Q(username__iexact=email)).exists():
            return Response({'detail': 'An account already uses this email. Log in with your password '
                                       '(or use Forgot password), then connect this sign-in from My Account.'}, status=409)
        user = CustomUser.objects.create_user(username=email, email=email, first_name=claims.get('given_name', ''),
                                              last_name=claims.get('family_name', ''))
        user.set_unusable_password()
        user.save()
    if not user.is_active:
        return Response({'detail': 'This account is disabled.'}, status=403)
    SocialIdentity.objects.get_or_create(provider=provider, subject=claims['sub'], defaults={'user': user})
    refresh = RefreshToken.for_user(user)
    return Response({'access': str(refresh.access_token), 'refresh': str(refresh)})


@api_view(['POST'])
@permission_classes([AllowAny])
@throttle_classes([ContactThrottle])
def forgot_password(request):
    identifier = str(request.data.get('email', '')).strip()
    user = CustomUser.objects.filter(username=username_for(identifier), is_active=True).first()
    if user:
        address = identifier if identifier.lower() == (user.hikmah_email or '').lower() else user.email
        if address:
            send_password_link(user, address, 'Use this link to set a new password:')
    # Same answer either way, so nobody can test which addresses have accounts
    return Response({'detail': 'If that account exists, a link has been sent.'})


@api_view(['POST'])
@permission_classes([AllowAny])
@throttle_classes([LoginThrottle])
def reset_password(request):
    try:
        user = CustomUser.objects.get(pk=urlsafe_base64_decode(request.data.get('uid', '')).decode())
    except (CustomUser.DoesNotExist, ValueError, UnicodeDecodeError):
        user = None
    if not user or not default_token_generator.check_token(user, request.data.get('token', '')):
        return Response({'detail': 'This link is invalid or has expired.'}, status=400)
    password = request.data.get('password', '')
    try:
        validate_password(password, user)
    except ValidationError as exc:
        return Response({'detail': ' '.join(exc.messages)}, status=400)
    user.set_password(password)
    user.save()
    return Response({'detail': 'Password saved. You can now log in.'})


@api_view(['GET', 'POST'])
@permission_classes([IsAuthenticated])
def my_hikmah_email(request):
    user = request.user
    latest = user.email_requests.first()
    if request.method == 'POST':
        reason = str(request.data.get('reason', '')).strip()[:500]
        if user.hikmah_email or (latest and latest.status == 'pending'):
            return Response({'detail': 'You already have an address or a pending application.'}, status=400)
        if not reason:
            return Response({'detail': 'Tell us why you need the address.'}, status=400)
        latest = HikmahEmailRequest.objects.create(user=user, reason=reason)
    return Response({'email': user.hikmah_email, 'status': latest.status if latest else None,
                     'connected': list(user.identities.values_list('provider', flat=True))})


@api_view(['GET'])
@permission_classes([IsAdminUser])
def email_requests(request):
    return Response([{'id': r.id, 'status': r.status, 'reason': r.reason, 'created_at': r.created_at,
                      'name': r.user.get_full_name() or r.user.username, 'email': r.user.email,
                      'hikmah_email': r.user.hikmah_email}
                     for r in HikmahEmailRequest.objects.select_related('user')])


@api_view(['POST'])
@permission_classes([IsAdminUser])
def decide_email_request(request, pk):
    with transaction.atomic():
        item = get_object_or_404(HikmahEmailRequest.objects.select_for_update(), pk=pk)
        action, user = request.data.get('action'), item.user
        if action == 'reject' and item.status == 'pending':
            item.status = 'rejected'
        elif action == 'revoke' and item.status == 'approved':
            item.status, user.hikmah_email = 'revoked', None
            user.save(update_fields=['hikmah_email'])
        elif action == 'approve' and item.status == 'pending':
            address = str(request.data.get('email', '')).strip().lower()
            try:
                validate_email(address)
            except ValidationError:
                return Response({'detail': 'Enter a valid address.'}, status=400)
            if not address.endswith('@' + settings.HIKMAH_EMAIL_DOMAIN):
                return Response({'detail': f'The address must end in @{settings.HIKMAH_EMAIL_DOMAIN}.'}, status=400)
            if CustomUser.objects.exclude(pk=user.pk).filter(Q(hikmah_email__iexact=address) | Q(email__iexact=address) | Q(username__iexact=address)).exists():
                return Response({'detail': 'Another account already uses that address.'}, status=400)
            user.hikmah_email = address
            try:
                user.save(update_fields=['hikmah_email'])
            except IntegrityError:
                return Response({'detail': 'That address is already assigned.'}, status=400)
            item.status = 'approved'
        else:
            return Response({'detail': 'That action is not available for this application.'}, status=400)
        item.save(update_fields=['status'])
    sent = True
    if action == 'approve':
        try:
            send_password_link(user, user.hikmah_email, 'Your Hikmah email is approved. Set a password to log in with it:')
        except Exception:
            sent = False
    return Response({'status': item.status, 'link_sent': sent})
