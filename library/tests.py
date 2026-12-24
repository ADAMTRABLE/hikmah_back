from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APITestCase
from rest_framework import status

from core.models import CustomUser
from subscription.models import Subscription, SiteConfig
from .models import LibraryResource, LibrarySubmission


def make_user(username='student', is_staff=False):
    return CustomUser.objects.create_user(
        username=username, email=f'{username}@example.com', password='testpass123',
        first_name='Test', last_name='User', is_staff=is_staff,
    )


class LibraryResourceLockingTests(APITestCase):
    def setUp(self):
        SiteConfig.objects.all().delete()
        self.resource = LibraryResource.objects.create(
            category='Theology & Philosophy', subcategory='Al-Fatihah', title='Tafsir',
            description='d', author_name='Ustadh A', resource_type='pdf',
            url='https://example.com/tafsir.pdf', is_published=True,
        )

    def test_anonymous_sees_locked_resource_in_list(self):
        res = self.client.get(reverse('library-resource-list'))
        item = res.data[0]
        self.assertTrue(item['is_locked'])
        self.assertIsNone(item['url'])

    def test_title_and_description_remain_visible_when_locked(self):
        # Browsing (titles/descriptions) should stay open even when the actual link is paywalled.
        res = self.client.get(reverse('library-resource-list'))
        item = res.data[0]
        self.assertEqual(item['title'], 'Tafsir')
        self.assertEqual(item['description'], 'd')

    def test_subscribed_user_sees_unlocked_url(self):
        user = make_user('paid_reader')
        Subscription.objects.create(
            user=user, amount=150000, merchant_reference='REF-LIB-1',
            status=Subscription.STATUS_COMPLETED,
            end_datetime=timezone.now() + timezone.timedelta(days=30),
        )
        self.client.force_authenticate(user=user)

        res = self.client.get(reverse('library-resource-list'))
        item = res.data[0]
        self.assertFalse(item['is_locked'])
        self.assertEqual(item['url'], 'https://example.com/tafsir.pdf')

    def test_enforcement_disabled_unlocks_everyone(self):
        config = SiteConfig.get_solo()
        config.subscription_enforced = False
        config.save()

        res = self.client.get(reverse('library-resource-list'))
        item = res.data[0]
        self.assertFalse(item['is_locked'])


class LibraryMetaTests(APITestCase):
    def test_meta_exposes_canonical_categories_and_types(self):
        res = self.client.get(reverse('library-meta'))
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        category_values = [c['value'] for c in res.data['categories']]
        self.assertIn('Theology & Philosophy', category_values)
        self.assertIn('Seerah & Strategy', category_values)
        type_values = [t['value'] for t in res.data['resource_types']]
        self.assertIn('video', type_values)


class SubmissionPublishWorkflowTests(APITestCase):
    def setUp(self):
        self.admin = make_user('lib_admin', is_staff=True)
        self.submission = LibrarySubmission.objects.create(
            resource_title='New Resource', resource_author='Bilal',
            resource_type='article', resource_category='Spirituality & Growth',
            resource_description='d', contact_email='bilal@example.com',
        )

    def test_public_creation_always_starts_pending_even_if_status_is_spoofed(self):
        self.client.force_authenticate(user=self.admin)
        res = self.client.post(reverse('library-submission-list-create'), {
            'resource_title': 'Sneaky', 'resource_author': 'X', 'resource_type': 'article',
            'resource_category': 'Family & Gender', 'resource_description': 'd', 'contact_email': 'x@example.com',
            'status': 'Approved',
        }, format='json')
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res.data['status'], 'Pending')

    def test_publish_before_approval_is_rejected(self):
        self.client.force_authenticate(user=self.admin)
        url = reverse('library-submission-publish', args=[self.submission.id])
        res = self.client.post(url, {}, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_publish_without_url_or_file_is_rejected(self):
        self.submission.status = 'Approved'
        self.submission.save()
        self.client.force_authenticate(user=self.admin)

        url = reverse('library-submission-publish', args=[self.submission.id])
        LibrarySubmission.objects.all().update(resource_type='pdf')  # articles need no link
        res = self.client.post(url, {}, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(LibraryResource.objects.count(), 0)

    def test_publish_with_url_creates_live_resource(self):
        self.submission.status = 'Approved'
        self.submission.save()
        self.client.force_authenticate(user=self.admin)

        url = reverse('library-submission-publish', args=[self.submission.id])
        res = self.client.post(url, {'url': 'https://example.com/new.pdf'}, format='json')

        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        resource = LibraryResource.objects.get()
        self.assertEqual(resource.title, 'New Resource')
        self.assertTrue(resource.is_published)

        self.submission.refresh_from_db()
        self.assertEqual(self.submission.published_resource, resource)

    def test_publish_twice_is_rejected(self):
        self.submission.status = 'Approved'
        self.submission.save()
        self.client.force_authenticate(user=self.admin)
        url = reverse('library-submission-publish', args=[self.submission.id])

        self.client.post(url, {'url': 'https://example.com/new.pdf'}, format='json')
        res = self.client.post(url, {'url': 'https://example.com/again.pdf'}, format='json')

        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(LibraryResource.objects.count(), 1)

    def test_publish_requires_admin(self):
        self.submission.status = 'Approved'
        self.submission.save()
        non_admin = make_user('regular_user')
        self.client.force_authenticate(user=non_admin)

        url = reverse('library-submission-publish', args=[self.submission.id])
        res = self.client.post(url, {'url': 'https://example.com/x.pdf'}, format='json')
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

    def test_approve_then_reject_then_reapprove_via_patch(self):
        self.client.force_authenticate(user=self.admin)
        detail_url = reverse('library-submission-detail', args=[self.submission.id])

        res = self.client.patch(detail_url, {'status': 'Approved'}, format='json')
        self.assertEqual(res.data['status'], 'Approved')

        res = self.client.patch(detail_url, {'status': 'Rejected'}, format='json')
        self.assertEqual(res.data['status'], 'Rejected')
