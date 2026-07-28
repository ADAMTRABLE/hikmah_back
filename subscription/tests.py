from decimal import Decimal
from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APITestCase
from rest_framework import status

from core.models import CustomUser
from .models import Subscription, SiteConfig, DiscountCode
from .access import is_subscription_enforced, user_has_active_subscription, resource_is_locked
from .pesapal import PesapalError


def make_user(username='student', is_staff=False, **extra):
    return CustomUser.objects.create_user(
        username=username,
        email=f'{username}@example.com',
        password='testpass123',
        first_name='Test',
        last_name='User',
        is_staff=is_staff,
        **extra,
    )


# ─────────────────────────────────────────────────────────────
# Models
# ─────────────────────────────────────────────────────────────

class DiscountCodeModelTests(TestCase):
    def test_code_auto_generated_when_blank(self):
        code = DiscountCode.objects.create(discount_type='percent', amount=10)
        self.assertTrue(code.code.startswith('HIKMAH-'))

    def test_explicit_code_is_preserved(self):
        code = DiscountCode.objects.create(code='RAMADAN25', discount_type='percent', amount=25)
        self.assertEqual(code.code, 'RAMADAN25')

    def test_is_valid_false_when_inactive(self):
        code = DiscountCode.objects.create(discount_type='percent', amount=10, active=False)
        self.assertFalse(code.is_valid())

    def test_is_valid_false_when_expired(self):
        code = DiscountCode.objects.create(
            discount_type='percent', amount=10,
            expires_at=timezone.now() - timezone.timedelta(days=1),
        )
        self.assertFalse(code.is_valid())

    def test_is_valid_false_when_uses_exhausted(self):
        code = DiscountCode.objects.create(discount_type='percent', amount=10, max_uses=1, times_used=1)
        self.assertFalse(code.is_valid())

    def test_is_valid_true_within_limits(self):
        code = DiscountCode.objects.create(discount_type='percent', amount=10, max_uses=5, times_used=2)
        self.assertTrue(code.is_valid())

    def test_percent_discount_calculation(self):
        code = DiscountCode.objects.create(discount_type='percent', amount=20)
        self.assertEqual(code.calculate_discounted_amount(150000), Decimal('120000'))

    def test_fixed_discount_calculation(self):
        code = DiscountCode.objects.create(discount_type='fixed', amount=50000)
        self.assertEqual(code.calculate_discounted_amount(150000), Decimal('100000'))

    def test_discount_never_goes_negative(self):
        code = DiscountCode.objects.create(discount_type='fixed', amount=999999)
        self.assertEqual(code.calculate_discounted_amount(150000), Decimal('0'))


class SubscriptionModelTests(TestCase):
    def setUp(self):
        self.user = make_user()

    def test_not_active_when_pending(self):
        sub = Subscription.objects.create(
            user=self.user, amount=150000, merchant_reference='REF-1', status=Subscription.STATUS_PENDING,
        )
        self.assertFalse(sub.is_active)

    def test_not_active_when_completed_but_expired(self):
        sub = Subscription.objects.create(
            user=self.user, amount=150000, merchant_reference='REF-2',
            status=Subscription.STATUS_COMPLETED,
            end_datetime=timezone.now() - timezone.timedelta(days=1),
        )
        self.assertFalse(sub.is_active)

    def test_active_when_completed_and_not_expired(self):
        sub = Subscription.objects.create(
            user=self.user, amount=150000, merchant_reference='REF-3',
            status=Subscription.STATUS_COMPLETED,
            end_datetime=timezone.now() + timezone.timedelta(days=30),
        )
        self.assertTrue(sub.is_active)

    def test_activate_sets_status_dates_and_flags_user(self):
        sub = Subscription.objects.create(
            user=self.user, amount=150000, merchant_reference='REF-4', status=Subscription.STATUS_PENDING,
        )
        sub.activate(days=365)
        sub.refresh_from_db()
        self.user.refresh_from_db()

        self.assertEqual(sub.status, Subscription.STATUS_COMPLETED)
        self.assertIsNotNone(sub.start_datetime)
        self.assertIsNotNone(sub.end_datetime)
        self.assertGreater(sub.end_datetime, timezone.now() + timezone.timedelta(days=360))
        self.assertTrue(self.user.is_subscribed)


class SiteConfigModelTests(TestCase):
    def test_get_solo_creates_singleton(self):
        self.assertEqual(SiteConfig.objects.count(), 0)
        config = SiteConfig.get_solo()
        self.assertEqual(config.pk, 1)
        self.assertEqual(SiteConfig.objects.count(), 1)

    def test_get_solo_always_returns_same_row(self):
        first = SiteConfig.get_solo()
        first.subscription_enforced = False
        first.save()
        second = SiteConfig.get_solo()
        self.assertEqual(second.pk, 1)
        self.assertFalse(second.subscription_enforced)

    def test_save_always_forces_pk_1(self):
        config = SiteConfig(subscription_enforced=False)
        config.save()
        self.assertEqual(config.pk, 1)
        self.assertEqual(SiteConfig.objects.count(), 1)

    def test_delete_is_a_noop(self):
        config = SiteConfig.get_solo()
        config.delete()
        self.assertEqual(SiteConfig.objects.count(), 1)


# ─────────────────────────────────────────────────────────────
# Access control helpers
# ─────────────────────────────────────────────────────────────

class AccessHelperTests(TestCase):
    def setUp(self):
        SiteConfig.objects.all().delete()

    def test_enforced_defaults_to_true(self):
        self.assertTrue(is_subscription_enforced())

    def test_enforced_can_be_turned_off(self):
        config = SiteConfig.get_solo()
        config.subscription_enforced = False
        config.save()
        self.assertFalse(is_subscription_enforced())

    def test_anonymous_user_has_no_subscription(self):
        class FakeAnon:
            is_authenticated = False
        self.assertFalse(user_has_active_subscription(FakeAnon()))

    def test_user_with_no_subscriptions_is_locked(self):
        user = make_user('locked_user')

        class Req:
            pass
        req = Req()
        req.user = user
        self.assertTrue(resource_is_locked(req))

    def test_user_with_active_subscription_is_unlocked(self):
        user = make_user('paid_user')
        Subscription.objects.create(
            user=user, amount=150000, merchant_reference='REF-PAID',
            status=Subscription.STATUS_COMPLETED,
            end_datetime=timezone.now() + timezone.timedelta(days=30),
        )

        class Req:
            pass
        req = Req()
        req.user = user
        self.assertFalse(resource_is_locked(req))

    def test_staff_always_unlocked_even_without_subscription(self):
        staff = make_user('staff_user', is_staff=True)

        class Req:
            pass
        req = Req()
        req.user = staff
        self.assertFalse(resource_is_locked(req))

    def test_everyone_unlocked_when_enforcement_off(self):
        config = SiteConfig.get_solo()
        config.subscription_enforced = False
        config.save()

        user = make_user('free_user')

        class Req:
            pass
        req = Req()
        req.user = user
        self.assertFalse(resource_is_locked(req))


# ─────────────────────────────────────────────────────────────
# API views
# ─────────────────────────────────────────────────────────────

class SubscriptionConfigViewTests(APITestCase):
    def setUp(self):
        SiteConfig.objects.all().delete()

    def test_config_is_publicly_readable(self):
        url = reverse('subscription-config')
        res = self.client.get(url)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn('enforced', res.data)

    def test_update_config_requires_admin(self):
        user = make_user('nonadmin')
        self.client.force_authenticate(user=user)
        url = reverse('subscription-config-update')
        res = self.client.patch(url, {'enforced': False}, format='json')
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

    def test_update_config_as_admin_changes_value(self):
        admin = make_user('admin', is_staff=True)
        self.client.force_authenticate(user=admin)
        url = reverse('subscription-config-update')
        res = self.client.patch(url, {'enforced': False}, format='json')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertFalse(res.data['enforced'])
        self.assertFalse(SiteConfig.get_solo().subscription_enforced)

    def test_update_config_requires_enforced_field(self):
        admin = make_user('admin2', is_staff=True)
        self.client.force_authenticate(user=admin)
        url = reverse('subscription-config-update')
        res = self.client.patch(url, {}, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)


class DiscountValidationViewTests(APITestCase):
    def setUp(self):
        self.user = make_user()
        self.client.force_authenticate(user=self.user)

    def test_valid_code_returns_discounted_amount(self):
        DiscountCode.objects.create(code='SAVE20', discount_type='percent', amount=20)
        url = reverse('subscription-discount-validate')
        res = self.client.post(url, {'code': 'save20'}, format='json')  # case-insensitive
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertTrue(res.data['valid'])
        self.assertEqual(Decimal(res.data['discounted_amount']), Decimal('120000'))

    def test_unknown_code_returns_404(self):
        url = reverse('subscription-discount-validate')
        res = self.client.post(url, {'code': 'DOESNOTEXIST'}, format='json')
        self.assertEqual(res.status_code, status.HTTP_404_NOT_FOUND)

    def test_expired_code_is_invalid(self):
        DiscountCode.objects.create(
            code='OLDCODE', discount_type='percent', amount=20,
            expires_at=timezone.now() - timezone.timedelta(days=1),
        )
        url = reverse('subscription-discount-validate')
        res = self.client.post(url, {'code': 'OLDCODE'}, format='json')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertFalse(res.data['valid'])


class InitiateSubscriptionViewTests(APITestCase):
    def setUp(self):
        self.user = make_user()
        self.client.force_authenticate(user=self.user)
        self.url = reverse('subscription-initiate')

    @patch('subscription.views.pesapal_client')
    def test_initiate_creates_pending_subscription_and_returns_redirect(self, mock_client):
        mock_client.submit_order.return_value = {
            'order_tracking_id': 'ORDER-123',
            'redirect_url': 'https://pesapal.example/pay/ORDER-123',
        }

        res = self.client.post(self.url, {}, format='json')

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data['redirect_url'], 'https://pesapal.example/pay/ORDER-123')
        self.assertEqual(res.data['order_tracking_id'], 'ORDER-123')

        sub = Subscription.objects.get(user=self.user)
        self.assertEqual(sub.status, Subscription.STATUS_PENDING)
        self.assertEqual(sub.order_tracking_id, 'ORDER-123')
        mock_client.submit_order.assert_called_once()

    @patch('subscription.views.pesapal_client')
    def test_initiate_applies_valid_discount_code(self, mock_client):
        mock_client.submit_order.return_value = {
            'order_tracking_id': 'ORDER-456', 'redirect_url': 'https://pesapal.example/pay/ORDER-456',
        }
        DiscountCode.objects.create(code='HALF', discount_type='percent', amount=50)

        res = self.client.post(self.url, {'code': 'HALF'}, format='json')

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(Decimal(res.data['amount']), Decimal('75000'))
        sub = Subscription.objects.get(order_tracking_id='ORDER-456')
        self.assertEqual(sub.amount, Decimal('75000'))
        self.assertIsNotNone(sub.discount_code)

    def test_initiate_rejects_invalid_discount_code(self):
        res = self.client.post(self.url, {'code': 'NOPE'}, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Subscription.objects.count(), 0)

    @patch('subscription.views.pesapal_client')
    def test_initiate_marks_subscription_failed_on_pesapal_error(self, mock_client):
        mock_client.submit_order.side_effect = PesapalError('Gateway unreachable')

        res = self.client.post(self.url, {}, format='json')

        self.assertEqual(res.status_code, status.HTTP_502_BAD_GATEWAY)
        sub = Subscription.objects.get(user=self.user)
        self.assertEqual(sub.status, Subscription.STATUS_FAILED)

    def test_initiate_requires_authentication(self):
        self.client.force_authenticate(user=None)
        res = self.client.post(self.url, {}, format='json')
        self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)


class PesapalIPNViewTests(APITestCase):
    def setUp(self):
        self.user = make_user()
        self.sub = Subscription.objects.create(
            user=self.user, amount=150000, merchant_reference='REF-IPN',
            order_tracking_id='TRACK-IPN', status=Subscription.STATUS_PENDING,
        )
        self.url = reverse('subscription-ipn')

    @patch('subscription.views.pesapal_client')
    def test_ipn_activates_subscription_on_completed(self, mock_client):
        mock_client.get_transaction_status.return_value = {
            'payment_status_description': 'COMPLETED', 'payment_method': 'Mpesa',
        }

        res = self.client.get(self.url, {
            'OrderTrackingId': 'TRACK-IPN', 'OrderMerchantReference': 'REF-IPN',
        })

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.sub.refresh_from_db()
        self.assertEqual(self.sub.status, Subscription.STATUS_COMPLETED)
        self.assertTrue(self.sub.is_active)

    @patch('subscription.views.pesapal_client')
    def test_ipn_marks_failed_on_failed_status(self, mock_client):
        mock_client.get_transaction_status.return_value = {'payment_status_description': 'FAILED'}

        self.client.get(self.url, {'OrderTrackingId': 'TRACK-IPN'})

        self.sub.refresh_from_db()
        self.assertEqual(self.sub.status, Subscription.STATUS_FAILED)

    @patch('subscription.views.pesapal_client')
    def test_ipn_leaves_pending_subscription_untouched_when_still_pending(self, mock_client):
        mock_client.get_transaction_status.return_value = {'payment_status_description': 'PENDING'}

        self.client.get(self.url, {'OrderTrackingId': 'TRACK-IPN'})

        self.sub.refresh_from_db()
        self.assertEqual(self.sub.status, Subscription.STATUS_PENDING)

    @patch('subscription.views.pesapal_client')
    def test_ipn_applies_discount_usage_increment_on_completion(self, mock_client):
        code = DiscountCode.objects.create(code='ONEUSE', discount_type='percent', amount=10, max_uses=1)
        self.sub.discount_code = code
        self.sub.save(update_fields=['discount_code'])
        mock_client.get_transaction_status.return_value = {'payment_status_description': 'COMPLETED'}

        self.client.get(self.url, {'OrderTrackingId': 'TRACK-IPN'})

        code.refresh_from_db()
        self.assertEqual(code.times_used, 1)

    def test_ipn_does_not_error_for_unknown_reference(self):
        res = self.client.get(self.url, {'OrderTrackingId': 'GHOST', 'OrderMerchantReference': 'GHOST-REF'})
        self.assertEqual(res.status_code, status.HTTP_200_OK)

    @patch('subscription.views.pesapal_client')
    def test_ipn_is_idempotent_does_not_double_activate(self, mock_client):
        mock_client.get_transaction_status.return_value = {'payment_status_description': 'COMPLETED'}

        self.client.get(self.url, {'OrderTrackingId': 'TRACK-IPN'})
        first_end = Subscription.objects.get(pk=self.sub.pk).end_datetime

        self.client.get(self.url, {'OrderTrackingId': 'TRACK-IPN'})
        second_end = Subscription.objects.get(pk=self.sub.pk).end_datetime

        # Calling the IPN twice for an already-completed subscription must not re-activate
        # (re-activating would push end_datetime further out each time).
        self.assertEqual(first_end, second_end)


class VerifySubscriptionViewTests(APITestCase):
    def setUp(self):
        self.user = make_user()
        self.other_user = make_user('someone_else')
        self.sub = Subscription.objects.create(
            user=self.user, amount=150000, merchant_reference='REF-VERIFY',
            order_tracking_id='TRACK-VERIFY', status=Subscription.STATUS_PENDING,
        )

    @patch('subscription.views.pesapal_client')
    def test_owner_can_verify_and_gets_synced_status(self, mock_client):
        mock_client.get_transaction_status.return_value = {'payment_status_description': 'COMPLETED'}
        self.client.force_authenticate(user=self.user)

        url = reverse('subscription-verify', args=['TRACK-VERIFY'])
        res = self.client.get(url)

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data['status'], 'completed')

    def test_other_user_cannot_verify_someone_elses_subscription(self):
        self.client.force_authenticate(user=self.other_user)
        url = reverse('subscription-verify', args=['TRACK-VERIFY'])
        res = self.client.get(url)
        self.assertEqual(res.status_code, status.HTTP_404_NOT_FOUND)

    def test_verify_requires_authentication(self):
        url = reverse('subscription-verify', args=['TRACK-VERIFY'])
        res = self.client.get(url)
        self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)


class SubscriptionStatusViewTests(APITestCase):
    def test_no_subscription_returns_inactive(self):
        user = make_user()
        self.client.force_authenticate(user=user)
        res = self.client.get(reverse('subscription-status'))
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertFalse(res.data['active'])

    def test_active_subscription_returns_active(self):
        user = make_user()
        Subscription.objects.create(
            user=user, amount=150000, merchant_reference='REF-STATUS',
            status=Subscription.STATUS_COMPLETED,
            end_datetime=timezone.now() + timezone.timedelta(days=10),
        )
        self.client.force_authenticate(user=user)
        res = self.client.get(reverse('subscription-status'))
        self.assertTrue(res.data['active'])

    def test_expired_subscription_returns_inactive(self):
        user = make_user()
        Subscription.objects.create(
            user=user, amount=150000, merchant_reference='REF-EXPIRED',
            status=Subscription.STATUS_COMPLETED,
            end_datetime=timezone.now() - timezone.timedelta(days=1),
        )
        self.client.force_authenticate(user=user)
        res = self.client.get(reverse('subscription-status'))
        self.assertFalse(res.data['active'])
