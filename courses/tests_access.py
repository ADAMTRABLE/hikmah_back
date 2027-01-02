from rest_framework.test import APITestCase

from core.models import CustomUser
from courses.models import Course, SubTopic, SubTopicResource, Topic
from subscription.models import SiteConfig


class CourseAccessTests(APITestCase):
    def test_only_the_opening_topics_are_free(self):
        SiteConfig.objects.update_or_create(pk=SiteConfig.get_solo().pk, defaults={'subscription_enforced': True})
        teacher = CustomUser.objects.create_user('t', 't@x.com', 'Str0ng-pass-123')
        course = Course.objects.create(title='c', description='d', instructor=teacher, free_topics=1)
        for n in (1, 2, 3):
            topic = Topic.objects.create(course=course, title=f't{n}', position=n)
            lesson = SubTopic.objects.create(topic=topic, title='s', position=1)
            SubTopicResource.objects.create(subtopic=lesson, title='v', url='https://x.com/v', position=1)
        def urls():
            topics = self.client.get(f'/api/v1/courses/{course.id}/').data['topics']
            return [bool(t['subtopics'][0]['resources'][0]['url']) for t in topics]
        self.assertEqual(urls(), [True, False, False])
        course.is_paid = False
        course.save()
        self.assertEqual(urls(), [True, True, True])
