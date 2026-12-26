from unittest.mock import patch

from rest_framework.test import APITestCase

from subscription.models import Donation


class DonationTests(APITestCase):
    order = {'order_tracking_id': 'abc', 'redirect_url': 'https://pay.example/x'}

    def test_guest_sponsorship_is_priced_by_the_server_and_confirmed_by_pesapal(self):
        with patch('subscription.donations.pesapal_client.submit_order', return_value=self.order):
            res = self.client.post('/api/v1/donations/', {'kind': 'sponsorship', 'plan': 'learner',
                                   'billing_cycle': 'annual', 'amount': 1, 'name': 'A', 'email': 'a@b.co'})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(Donation.objects.get().amount, 300000)
        paid = {'payment_status_description': 'Completed', 'amount': 300000}
        with patch('subscription.donations.pesapal_client.get_transaction_status', return_value=paid):
            self.assertEqual(self.client.get('/api/v1/donations/verify/abc/').data['status'], 'completed')
