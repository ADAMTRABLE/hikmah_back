from rest_framework.test import APITestCase

from core.models import CustomUser
from library.models import LibraryResource


class InkwellTests(APITestCase):
    def test_every_member_comments_before_publishing(self):
        def user(name, **extra):
            return CustomUser.objects.create_user(name, f'{name}@x.com', 'Str0ng-pass-123', **extra)
        writer, a, b = user('w', is_inkwell=True), user('a', is_inkwell=True), user('b', is_inkwell=True)
        admin = user('boss', is_staff=True)
        self.client.force_authenticate(writer)
        pk = self.client.post('/api/v1/inkwell/articles/', {'title': 't', 'text': 'body', 'genre': 'Family & Gender'}).data['id']
        url = f'/api/v1/inkwell/articles/{pk}/'
        self.assertEqual(self.client.post(url + 'comment/', {'comment': 'mine'}).status_code, 400)
        self.client.force_authenticate(a)
        self.assertEqual(self.client.post(url + 'comment/', {'comment': 'good'}).data['status'], 'Pending')
        self.client.force_authenticate(admin)
        self.assertEqual(self.client.post(url + 'decide/', {'action': 'publish'}).status_code, 400)
        self.client.force_authenticate(b)
        self.assertEqual(self.client.post(url + 'comment/', {'comment': 'fine'}).data['status'], 'Reviewed')
        self.client.force_authenticate(admin)
        self.assertEqual(self.client.post(url + 'decide/', {'action': 'publish'}).status_code, 200)
        self.assertEqual(LibraryResource.objects.get().body, 'body')
