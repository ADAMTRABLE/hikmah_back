from django.db import connection
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APITestCase

from core.models import CustomUser
from courses.models import Course, SubTopic, Topic


class SpeedTests(APITestCase):
    def test_course_list_queries_do_not_grow_with_lessons(self):
        teacher = CustomUser.objects.create_user('t', 't@x.com', 'Str0ng-pass-123')
        for c in range(5):
            course = Course.objects.create(title=f'c{c}', description='d', instructor=teacher)
            for t in range(4):
                topic = Topic.objects.create(course=course, title=f't{t}', position=t)
                for s in range(4):
                    SubTopic.objects.create(topic=topic, title=f's{s}', position=s)
        with CaptureQueriesContext(connection) as ctx:
            self.assertEqual(self.client.get('/api/v1/courses/').status_code, 200)
        self.assertLess(len(ctx), 10)
