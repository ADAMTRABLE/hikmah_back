from datetime import date, time

from django.urls import reverse
from rest_framework.test import APITestCase
from rest_framework import status

from core.models import CustomUser
from .models import Sheikh, Event, EventBooking


def make_user(username='student', is_staff=False):
    return CustomUser.objects.create_user(
        username=username, email=f'{username}@example.com', password='testpass123',
        first_name='Test', last_name='User', is_staff=is_staff,
    )


def make_booking(sheikh=None, **overrides):
    defaults = dict(
        contact_name='Jane', contact_email='jane@example.com', contact_phone='123',
        event_name='Community Talk', event_location='Hall A', event_date=date(2026, 12, 1),
        start_time=time(10, 0), end_time=time(12, 0), service_type='lecture',
        theme='Unity', attendees=50, expectations='A great talk', sheikh=sheikh,
    )
    defaults.update(overrides)
    return EventBooking.objects.create(**defaults)


class BookingCreationTests(APITestCase):
    def test_public_creation_always_starts_pending_even_if_status_is_spoofed(self):
        res = self.client.post(reverse('event-booking-list-create'), {
            'contact_name': 'X', 'contact_email': 'x@example.com', 'contact_phone': '123',
            'event_name': 'Sneaky Event', 'event_location': 'Hall B', 'event_date': '2026-12-01',
            'start_time': '10:00', 'end_time': '12:00', 'service_type': 'lecture',
            'theme': 'T', 'attendees': 10, 'expectations': 'e', 'status': 'Approved',
        }, format='json')
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res.data['status'], 'Pending')


class BookingPublishWorkflowTests(APITestCase):
    def setUp(self):
        self.admin = make_user('events_admin', is_staff=True)
        self.sheikh = Sheikh.objects.create(name='Sheikh Omar', title='Fiqh')
        self.booking = make_booking(sheikh=self.sheikh)

    def test_publish_before_approval_is_rejected(self):
        self.client.force_authenticate(user=self.admin)
        url = reverse('event-booking-publish', args=[self.booking.id])
        res = self.client.post(url, {}, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Event.objects.count(), 0)

    def test_publish_after_approval_creates_public_event(self):
        self.booking.status = 'Approved'
        self.booking.save()
        self.client.force_authenticate(user=self.admin)

        url = reverse('event-booking-publish', args=[self.booking.id])
        res = self.client.post(url, {'event_type': 'Community Gathering'}, format='json')

        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        event = Event.objects.get()
        self.assertEqual(event.title, 'Community Talk')
        self.assertEqual(event.category, 'invited')
        self.assertEqual(event.sheikh, self.sheikh)
        self.assertTrue(event.is_published)
        self.assertIn('Sheikh Omar', event.subtitle)

        self.booking.refresh_from_db()
        self.assertEqual(self.booking.published_event, event)

    def test_publish_twice_is_rejected(self):
        self.booking.status = 'Approved'
        self.booking.save()
        self.client.force_authenticate(user=self.admin)
        url = reverse('event-booking-publish', args=[self.booking.id])

        self.client.post(url, {}, format='json')
        res = self.client.post(url, {}, format='json')

        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Event.objects.count(), 1)

    def test_publish_requires_admin(self):
        self.booking.status = 'Approved'
        self.booking.save()
        non_admin = make_user('regular_user2')
        self.client.force_authenticate(user=non_admin)

        url = reverse('event-booking-publish', args=[self.booking.id])
        res = self.client.post(url, {}, format='json')
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

    def test_published_event_appears_on_public_events_list(self):
        self.booking.status = 'Approved'
        self.booking.save()
        self.client.force_authenticate(user=self.admin)
        self.client.post(reverse('event-booking-publish', args=[self.booking.id]), {}, format='json')

        self.client.force_authenticate(user=None)
        res = self.client.get(reverse('event-list'))
        self.assertEqual(len(res.data), 1)
        self.assertEqual(res.data[0]['category'], 'invited')
