from django.urls import reverse
from rest_framework.test import APITestCase
from rest_framework import status

from core.models import CustomUser


def make_user(username='admin_user', is_staff=True):
    return CustomUser.objects.create_user(
        username=username, email=f'{username}@example.com', password='testpass123',
        first_name='Test', last_name='User', is_staff=is_staff,
    )


class RegistrationTests(APITestCase):
    def setUp(self):
        self.url = reverse('register')
        self.valid_payload = {
            'username': 'newstudent', 'email': 'newstudent@example.com', 'password': 'testpass12345',
            'first_name': 'Amina', 'last_name': 'K', 'contact': '+256700111222',
            'location': 'Kampala, Uganda', 'date_of_birth': '1998-05-10',
        }

    def test_valid_registration_succeeds_and_returns_tokens(self):
        res = self.client.post(self.url, self.valid_payload, format='json')
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertIn('access', res.data)
        self.assertIn('refresh', res.data)
        self.assertEqual(res.data['user']['username'], 'newstudent')

    def test_registration_requires_location(self):
        payload = {**self.valid_payload}
        del payload['location']
        res = self.client.post(self.url, payload, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('location', res.data)

    def test_registration_requires_date_of_birth(self):
        payload = {**self.valid_payload}
        del payload['date_of_birth']
        res = self.client.post(self.url, payload, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('date_of_birth', res.data)

    def test_registration_requires_contact(self):
        payload = {**self.valid_payload}
        del payload['contact']
        res = self.client.post(self.url, payload, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('contact', res.data)

    def test_password_is_never_returned(self):
        res = self.client.post(self.url, self.valid_payload, format='json')
        self.assertNotIn('password', res.data['user'])

    def test_created_user_is_not_staff_by_default(self):
        self.client.post(self.url, self.valid_payload, format='json')
        user = CustomUser.objects.get(username='newstudent')
        self.assertFalse(user.is_staff)


class UserAdminEditTests(APITestCase):
    """Admin-created/edited users use UserSerializer directly (not RegisterSerializer),
    so location/date_of_birth/contact should stay optional there, and editing a user
    should never require re-sending their password."""

    def setUp(self):
        self.admin = make_user()
        self.client.force_authenticate(user=self.admin)
        self.target = CustomUser.objects.create_user(
            username='editme', email='editme@example.com', password='original123',
            first_name='Old', last_name='Name',
        )

    def test_admin_can_create_user_without_location_or_dob(self):
        res = self.client.post(reverse('customuser-list'), {
            'username': 'quickadd', 'email': 'quickadd@example.com', 'password': 'testpass12345',
            'first_name': 'Q', 'last_name': 'A',
        }, format='json')
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)

    def test_patch_user_without_password_succeeds(self):
        url = reverse('customuser-detail', args=[self.target.id])
        res = self.client.patch(url, {'first_name': 'NewName'}, format='json')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.target.refresh_from_db()
        self.assertEqual(self.target.first_name, 'NewName')

    def test_patch_does_not_wipe_existing_password(self):
        url = reverse('customuser-detail', args=[self.target.id])
        self.client.patch(url, {'first_name': 'NewName'}, format='json')
        self.target.refresh_from_db()
        self.assertTrue(self.target.check_password('original123'))

    def test_non_admin_cannot_list_users(self):
        regular = CustomUser.objects.create_user(
            username='regular', email='regular@example.com', password='testpass123',
        )
        self.client.force_authenticate(user=regular)
        res = self.client.get(reverse('customuser-list'))
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)
