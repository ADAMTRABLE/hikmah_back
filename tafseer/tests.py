from rest_framework.test import APITestCase

from core.models import CustomUser
from subscription.models import SiteConfig


class TafsirTests(APITestCase):
    def test_links_are_hidden_without_premium_and_bad_ayahs_rejected(self):
        SiteConfig.objects.update_or_create(pk=SiteConfig.get_solo().pk, defaults={'subscription_enforced': True})
        self.client.force_authenticate(CustomUser.objects.create_user('a', 'a@x.com', 'Str0ng-pass-123', is_staff=True))
        data = {'surah': 1, 'ayah': 8, 'kind': 'video', 'title': 't', 'url': 'https://x.com/v'}
        self.assertEqual(self.client.post('/api/v1/tafsir/', data).status_code, 400)
        self.assertEqual(self.client.post('/api/v1/tafsir/', {**data, 'ayah': 7}).status_code, 201)
        self.client.force_authenticate(None)
        item = self.client.get('/api/v1/tafsir/?surah=1&ayah=7').data[0]
        self.assertTrue(item['is_locked'])
        self.assertEqual(item['url'], '')
