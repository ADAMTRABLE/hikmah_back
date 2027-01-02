from rest_framework.test import APITestCase

from core.models import CustomUser
from courses.models import Course, Enrollment, SubTopic, Topic


class DiscussionTests(APITestCase):
    def test_enrolled_students_comment_and_rate_once(self):
        teacher = CustomUser.objects.create_user('t', 't@x.com', 'Str0ng-pass-123')
        student = CustomUser.objects.create_user('s', 's@x.com', 'Str0ng-pass-123')
        course = Course.objects.create(title='c', description='d', instructor=teacher, is_paid=False)
        lesson = SubTopic.objects.create(topic=Topic.objects.create(course=course, title='t'), title='l', notes='n')
        url = f'/api/v1/courses/subtopics/{lesson.id}/comments/'
        self.client.force_authenticate(student)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.assertEqual(self.client.post(f'/api/v1/courses/{course.id}/rate/', {'stars': 5}).status_code, 403)
        Enrollment.objects.create(user=student, course=course)
        first = self.client.post(url, {'text': 'question'}).data[0]
        self.client.force_authenticate(teacher)
        self.assertEqual(len(self.client.post(url, {'text': 'answer', 'parent': first['id']}).data), 2)
        self.client.force_authenticate(student)
        self.assertEqual(self.client.post(f'/api/v1/courses/{course.id}/rate/', {'stars': 4}).status_code, 201)
        self.assertEqual(self.client.post(f'/api/v1/courses/{course.id}/rate/', {'stars': 1}).status_code, 400)
        self.assertEqual(self.client.get(f'/api/v1/courses/{course.id}/').data['average_rating'], 4)
