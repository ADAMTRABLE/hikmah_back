from rest_framework.test import APITestCase

from core.models import CustomUser


class SecurityTests(APITestCase):
    def test_signup_cannot_grant_itself_rights(self):
        res = self.client.post('/api/v1/auth/register/', {
            'username': 'x', 'password': 'Str0ng-pass-123', 'email': 'a@b.co', 'contact': '1',
            'location': 'k', 'date_of_birth': '2000-01-01', 'is_staff': True, 'is_subscribed': True,
        }, format='json')
        self.assertEqual(res.status_code, 201)
        user = CustomUser.objects.get(username='x')
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_subscribed)

    def test_private_data_and_writes_are_closed_to_the_public(self):
        for url in ['/api/v1/events/bookings/', '/api/v1/library/submissions/', '/api/v1/resources/']:
            self.assertEqual(self.client.get(url).status_code, 401, url)
        for url in ['/api/v1/events/', '/api/v1/events/sheikhs/', '/api/v1/library/resources/']:
            self.assertEqual(self.client.post(url, {}).status_code, 401, url)

    def test_plan_price_is_set_by_the_server(self):
        from subscription.plans import resolve_plan
        self.assertEqual(resolve_plan({'plan': 'learner', 'billing_cycle': 'monthly', 'amount': 1})[1], 30000)
        self.assertIsNone(resolve_plan({'plan': 'free', 'billing_cycle': 'monthly'}))

    def test_contact_message_is_saved_but_not_publicly_listed(self):
        data = {'name': 'A', 'email': 'a@b.co', 'subject': 's', 'message': 'm'}
        self.assertEqual(self.client.post('/api/v1/enquiries/', data).status_code, 201)
        self.assertEqual(self.client.get('/api/v1/enquiries/').status_code, 401)
