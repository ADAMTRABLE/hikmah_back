from rest_framework.test import APITestCase

from core.models import CustomUser
from courses.models import Assessment, AssessmentAttempt, Course, Question, SubTopic, Topic


class CertificateTests(APITestCase):
    def test_module_test_gates_and_final_exam_earns_certificate(self):
        teacher = CustomUser.objects.create_user('t', 't@x.com', 'Str0ng-pass-123')
        student = CustomUser.objects.create_user('s', 's@x.com', 'Str0ng-pass-123')
        course = Course.objects.create(title='c', description='d', instructor=teacher, is_paid=False)
        topics = [Topic.objects.create(course=course, title=f't{n}', position=n) for n in (1, 2)]
        lessons = [SubTopic.objects.create(topic=t, title='l', notes='n') for t in topics]
        test = Assessment.objects.create(course=course, topic=topics[0], name='q', assessment_type='Test')
        Question.objects.create(assessment=test, text='?')
        exam = Assessment.objects.create(course=course, name='e', assessment_type='Exam', passmark=60)
        self.client.force_authenticate(student)
        done = lambda n: self.client.post(f'/api/v1/courses/subtopics/{lessons[n].id}/complete/').status_code
        claim = lambda: self.client.post(f'/api/v1/courses/{course.id}/certificate/')
        self.assertEqual(done(1), 403)
        attempt = AssessmentAttempt.objects.create(user=student, assessment=test)
        attempt.grade_and_submit()
        self.assertTrue(attempt.passed)
        self.assertEqual(done(1), 403)  # submitted, but corrections not read yet
        self.assertEqual(self.client.get(f'/api/v1/courses/attempts/{attempt.id}/review/').status_code, 200)
        self.assertEqual((done(0), done(1)), (201, 201))
        self.assertEqual(claim().status_code, 400)
        AssessmentAttempt.objects.create(user=student, assessment=exam, status='submitted', passed=True)
        number = claim().data['number']
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get(f'/api/v1/certificates/{number}/').data['course'], 'c')
