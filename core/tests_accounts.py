from unittest.mock import patch

from django.core import mail
from rest_framework.test import APITestCase

from core.models import CustomUser


class AccountTests(APITestCase):
    def google(self, email, sub='g1'):
        claims = {'sub': sub, 'email': email, 'email_verified': True}
        with patch('core.accounts.verify', return_value=claims):
            return self.client.post('/api/v1/auth/social/google/', {'credential': 'x'})

    def test_social_login_never_takes_over_an_existing_account(self):
        CustomUser.objects.create_user('old', 'a@gmail.com', 'Str0ng-pass-123')
        self.assertEqual(self.google('a@gmail.com').status_code, 409)

    def test_apply_approve_then_log_in_with_hikmah_email(self):
        self.assertEqual(self.google('new@gmail.com').status_code, 200)
        user = CustomUser.objects.get(email='new@gmail.com')
        admin = CustomUser.objects.create_user('boss', 'b@x.com', 'Str0ng-pass-123', is_staff=True)
        self.client.force_authenticate(user)
        self.client.post('/api/v1/auth/hikmah-email/', {'reason': 'student'})
        url = f'/api/v1/auth/hikmah-email/requests/{user.email_requests.get().id}/'
        self.assertEqual(self.client.post(url, {'action': 'approve'}).status_code, 403)
        self.client.force_authenticate(admin)
        self.assertEqual(self.client.post(url, {'action': 'approve', 'email': 'x@gmail.com'}).status_code, 400)
        self.client.post(url, {'action': 'approve', 'email': 'new@hikmahsociety.org'})
        self.assertEqual(mail.outbox[-1].to, ['new@hikmahsociety.org'])
        self.client.force_authenticate(None)
        link = mail.outbox[-1].body
        data = {'uid': link.split('uid=')[1].split('&')[0], 'token': link.split('token=')[1].split()[0],
                'password': 'A-long-passphrase-9'}
        self.assertEqual(self.client.post('/api/v1/auth/password/reset/', data).status_code, 200)
        res = self.client.post('/api/v1/auth/login/', {'username': 'new@hikmahsociety.org', 'password': data['password']})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(self.google('new@gmail.com').status_code, 200)
