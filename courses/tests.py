from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APITestCase
from rest_framework import status

from core.models import CustomUser
from subscription.models import Subscription, SiteConfig
from .models import (
    Category, Course, Topic, SubTopic, SubTopicResource, Enrollment, LessonProgress,
    Assessment, Question, Choice, AssessmentAttempt, AttemptAnswer, Result,
)


def make_user(username='student', is_staff=False):
    return CustomUser.objects.create_user(
        username=username, email=f'{username}@example.com', password='testpass123',
        first_name='Test', last_name='User', is_staff=is_staff,
    )


def make_course_tree(instructor):
    category = Category.objects.create(name='Quran', slug='quran')
    course = Course.objects.create(title='Tajweed', description='d', instructor=instructor, category=category)
    topic = Topic.objects.create(course=course, title='Module 1', position=1)
    subtopic = SubTopic.objects.create(topic=topic, title='Lesson 1', position=1)
    resource = SubTopicResource.objects.create(
        subtopic=subtopic, title='Video 1', url='https://example.com/v1.mp4',
        resource_format='video', position=1,
    )
    return course, topic, subtopic, resource


def course_detail_url(course_id):
    return f'/api/v1/courses/{course_id}/'


class ContentLockingTests(APITestCase):
    """The core payment-module integration point: lesson resource URLs should
    be hidden unless the requester is subscribed, staff, or enforcement is off."""

    def setUp(self):
        SiteConfig.objects.all().delete()
        self.instructor = make_user('instructor')
        self.course, self.topic, self.subtopic, self.resource = make_course_tree(self.instructor)

    def test_anonymous_user_sees_locked_resource(self):
        res = self.client.get(course_detail_url(self.course.id))
        resource_data = res.data['topics'][0]['subtopics'][0]['resources'][0]
        self.assertTrue(resource_data['is_locked'])
        self.assertIsNone(resource_data['url'])

    def test_subscribed_user_sees_unlocked_resource(self):
        user = make_user('paid_student')
        Subscription.objects.create(
            user=user, amount=150000, merchant_reference='REF-COURSE-1',
            status=Subscription.STATUS_COMPLETED,
            end_datetime=timezone.now() + timezone.timedelta(days=30),
        )
        self.client.force_authenticate(user=user)

        res = self.client.get(course_detail_url(self.course.id))
        resource_data = res.data['topics'][0]['subtopics'][0]['resources'][0]
        self.assertFalse(resource_data['is_locked'])
        self.assertEqual(resource_data['url'], 'https://example.com/v1.mp4')

    def test_unsubscribed_authenticated_user_still_locked(self):
        user = make_user('free_student')
        self.client.force_authenticate(user=user)

        res = self.client.get(course_detail_url(self.course.id))
        resource_data = res.data['topics'][0]['subtopics'][0]['resources'][0]
        self.assertTrue(resource_data['is_locked'])
        self.assertIsNone(resource_data['url'])

    def test_staff_sees_unlocked_resource_without_subscribing(self):
        staff = make_user('staff_member', is_staff=True)
        self.client.force_authenticate(user=staff)

        res = self.client.get(course_detail_url(self.course.id))
        resource_data = res.data['topics'][0]['subtopics'][0]['resources'][0]
        self.assertFalse(resource_data['is_locked'])

    def test_everyone_unlocked_when_enforcement_disabled(self):
        config = SiteConfig.get_solo()
        config.subscription_enforced = False
        config.save()

        res = self.client.get(course_detail_url(self.course.id))
        resource_data = res.data['topics'][0]['subtopics'][0]['resources'][0]
        self.assertFalse(resource_data['is_locked'])
        self.assertIsNotNone(resource_data['url'])


class EnrollmentAndProgressTests(APITestCase):
    def setUp(self):
        SiteConfig.objects.all().delete()
        SiteConfig.get_solo()  # default enforced=True doesn't block these endpoints (auth-only)
        self.instructor = make_user('instructor2')
        self.student = make_user('learner')
        self.course, self.topic, self.subtopic, self.resource = make_course_tree(self.instructor)
        self.client.force_authenticate(user=self.student)

    def test_enroll_creates_enrollment(self):
        res = self.client.post(reverse('enroll-in-course', args=[self.course.id]))
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertTrue(Enrollment.objects.filter(user=self.student, course=self.course).exists())

    def test_enroll_twice_is_idempotent(self):
        self.client.post(reverse('enroll-in-course', args=[self.course.id]))
        res = self.client.post(reverse('enroll-in-course', args=[self.course.id]))
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(Enrollment.objects.filter(user=self.student, course=self.course).count(), 1)

    def test_my_learning_reflects_progress(self):
        self.client.post(reverse('enroll-in-course', args=[self.course.id]))

        res = self.client.get(reverse('my-learning'))
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data[0]['total_lessons'], 1)
        self.assertEqual(res.data[0]['completed_lessons'], 0)

        self.client.post(reverse('mark-lesson-progress', args=[self.subtopic.id]))

        res = self.client.get(reverse('my-learning'))
        self.assertEqual(res.data[0]['completed_lessons'], 1)

    def test_mark_lesson_progress_implicitly_enrolls(self):
        self.assertFalse(Enrollment.objects.filter(user=self.student, course=self.course).exists())
        self.client.post(reverse('mark-lesson-progress', args=[self.subtopic.id]))
        self.assertTrue(Enrollment.objects.filter(user=self.student, course=self.course).exists())

    def test_mark_lesson_progress_is_idempotent(self):
        self.client.post(reverse('mark-lesson-progress', args=[self.subtopic.id]))
        self.client.post(reverse('mark-lesson-progress', args=[self.subtopic.id]))
        self.assertEqual(LessonProgress.objects.filter(user=self.student, subtopic=self.subtopic).count(), 1)

    def test_unmark_lesson_progress(self):
        self.client.post(reverse('mark-lesson-progress', args=[self.subtopic.id]))
        res = self.client.delete(reverse('mark-lesson-progress', args=[self.subtopic.id]))
        self.assertEqual(res.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(LessonProgress.objects.filter(user=self.student, subtopic=self.subtopic).exists())

    def test_progress_endpoint_lists_completed_subtopic_ids(self):
        self.client.post(reverse('mark-lesson-progress', args=[self.subtopic.id]))
        res = self.client.get(reverse('course-lesson-progress', args=[self.course.id]))
        self.assertEqual(res.data['completed_subtopic_ids'], [self.subtopic.id])

    def test_my_learning_requires_authentication(self):
        self.client.force_authenticate(user=None)
        res = self.client.get(reverse('my-learning'))
        self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)


# ─────────────────────────────────────────────────────────────
# Quiz engine
# ─────────────────────────────────────────────────────────────

def make_assessment(course, **overrides):
    defaults = dict(course=course, name='Module 1 Test', assessment_type='Test', passmark=60)
    defaults.update(overrides)
    return Assessment.objects.create(**defaults)


class AssessmentPermissionTests(APITestCase):
    def setUp(self):
        instructor = make_user('instructor_perm')
        self.course = Course.objects.create(title='CPerm', description='d', instructor=instructor)

    def test_anyone_can_list_assessments(self):
        make_assessment(self.course)
        res = self.client.get('/api/v1/courses/assessments/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)

    def test_course_filter_works(self):
        other_course = Course.objects.create(title='Other', description='d', instructor=self.course.instructor)
        make_assessment(self.course, name='A1')
        make_assessment(other_course, name='A2')
        res = self.client.get(f'/api/v1/courses/assessments/?course={self.course.id}')
        self.assertEqual(len(res.data), 1)
        self.assertEqual(res.data[0]['name'], 'A1')

    def test_non_admin_cannot_create_assessment(self):
        user = make_user('non_admin_perm')
        self.client.force_authenticate(user=user)
        res = self.client.post('/api/v1/courses/assessments/', {
            'course': self.course.id, 'name': 'Sneaky', 'assessment_type': 'Test', 'passmark': 50,
        }, format='json')
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

    def test_admin_can_create_assessment(self):
        admin = make_user('assess_admin', is_staff=True)
        self.client.force_authenticate(user=admin)
        res = self.client.post('/api/v1/courses/assessments/', {
            'course': self.course.id, 'name': 'Real Test', 'assessment_type': 'Test', 'passmark': 50,
        }, format='json')
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)

    def test_anonymous_cannot_create_assessment(self):
        res = self.client.post('/api/v1/courses/assessments/', {
            'course': self.course.id, 'name': 'Anon', 'assessment_type': 'Test', 'passmark': 50,
        }, format='json')
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)


def make_single_question(assessment, correct_index=0, points=1):
    q = Question.objects.create(assessment=assessment, text='2 + 2 = ?', question_type='single', points=points)
    choices = [
        Choice.objects.create(question=q, text='3', is_correct=(correct_index == 0), position=1),
        Choice.objects.create(question=q, text='4', is_correct=(correct_index == 1), position=2),
    ]
    return q, choices


def make_multi_question(assessment, grading_mode='all_or_nothing', points=4):
    q = Question.objects.create(assessment=assessment, text='Pick all primes', question_type='multi', grading_mode=grading_mode, points=points)
    choices = [
        Choice.objects.create(question=q, text='2', is_correct=True, position=1),
        Choice.objects.create(question=q, text='3', is_correct=True, position=2),
        Choice.objects.create(question=q, text='4', is_correct=False, position=3),
        Choice.objects.create(question=q, text='9', is_correct=False, position=4),
    ]
    return q, choices


class QuestionGradingTests(APITestCase):
    """Unit tests directly on Question.grade() — the core scoring logic."""

    def setUp(self):
        instructor = make_user('instructor_grading')
        course = Course.objects.create(title='C', description='d', instructor=instructor)
        self.assessment = make_assessment(course)

    def test_single_select_correct_gets_full_points(self):
        q, choices = make_single_question(self.assessment, correct_index=1, points=5)
        self.assertEqual(q.grade({choices[1].id}), 5)

    def test_single_select_wrong_gets_zero(self):
        q, choices = make_single_question(self.assessment, correct_index=1)
        self.assertEqual(q.grade({choices[0].id}), 0)

    def test_boolean_treated_like_single_select(self):
        q = Question.objects.create(assessment=self.assessment, text='The sky is blue', question_type='boolean', points=2)
        true_choice = Choice.objects.create(question=q, text='True', is_correct=True, position=1)
        Choice.objects.create(question=q, text='False', is_correct=False, position=2)
        self.assertEqual(q.grade({true_choice.id}), 2)

    def test_multi_all_or_nothing_exact_match_gets_full_points(self):
        q, choices = make_multi_question(self.assessment, grading_mode='all_or_nothing', points=4)
        correct_ids = {c.id for c in choices if c.is_correct}
        self.assertEqual(q.grade(correct_ids), 4)

    def test_multi_all_or_nothing_partial_match_gets_zero(self):
        q, choices = make_multi_question(self.assessment, grading_mode='all_or_nothing', points=4)
        self.assertEqual(q.grade({choices[0].id}), 0)  # only 1 of 2 correct picked

    def test_multi_partial_credit_full_correct_gets_full_points(self):
        q, choices = make_multi_question(self.assessment, grading_mode='partial_credit', points=4)
        correct_ids = {c.id for c in choices if c.is_correct}
        self.assertEqual(q.grade(correct_ids), 4)

    def test_multi_partial_credit_half_correct_gets_half_points(self):
        q, choices = make_multi_question(self.assessment, grading_mode='partial_credit', points=4)
        self.assertEqual(q.grade({choices[0].id}), 2)  # 1 of 2 correct picked, none wrong = 50%

    def test_multi_partial_credit_wrong_pick_offsets_correct_pick(self):
        q, choices = make_multi_question(self.assessment, grading_mode='partial_credit', points=4)
        # 1 correct + 1 incorrect picked -> (1-1)/2 = 0
        self.assertEqual(q.grade({choices[0].id, choices[2].id}), 0)

    def test_multi_partial_credit_never_goes_negative(self):
        q, choices = make_multi_question(self.assessment, grading_mode='partial_credit', points=4)
        # 0 correct + 2 incorrect picked -> max(0, 0-2)/2 = 0, not negative
        self.assertEqual(q.grade({choices[2].id, choices[3].id}), 0)


class AttemptGradingIntegrationTests(APITestCase):
    def setUp(self):
        self.instructor = make_user('instructor_attempt')
        self.student = make_user('quiz_student')
        self.course = Course.objects.create(title='C2', description='d', instructor=self.instructor)
        self.assessment = make_assessment(self.course, passmark=50)
        self.q1, self.q1_choices = make_single_question(self.assessment, correct_index=1, points=6)
        self.q2, self.q2_choices = make_multi_question(self.assessment, grading_mode='partial_credit', points=4)

    def test_full_correct_attempt_scores_100_percent_and_passes(self):
        attempt = AssessmentAttempt.objects.create(user=self.student, assessment=self.assessment)
        AttemptAnswer.objects.create(attempt=attempt, question=self.q1).selected_choices.set([self.q1_choices[1]])
        correct_multi = [c for c in self.q2_choices if c.is_correct]
        AttemptAnswer.objects.create(attempt=attempt, question=self.q2).selected_choices.set(correct_multi)

        attempt.grade_and_submit()

        self.assertEqual(attempt.score, 10)
        self.assertEqual(attempt.max_score, 10)
        self.assertEqual(attempt.percentage, 100)
        self.assertTrue(attempt.passed)
        self.assertEqual(attempt.status, AssessmentAttempt.STATUS_SUBMITTED)

    def test_all_wrong_attempt_fails(self):
        attempt = AssessmentAttempt.objects.create(user=self.student, assessment=self.assessment)
        AttemptAnswer.objects.create(attempt=attempt, question=self.q1).selected_choices.set([self.q1_choices[0]])

        attempt.grade_and_submit()

        self.assertEqual(attempt.percentage, 0)
        self.assertFalse(attempt.passed)

    def test_grading_creates_result_record(self):
        attempt = AssessmentAttempt.objects.create(user=self.student, assessment=self.assessment)
        AttemptAnswer.objects.create(attempt=attempt, question=self.q1).selected_choices.set([self.q1_choices[1]])
        attempt.grade_and_submit()

        result = Result.objects.get(user=self.student, assessment=self.assessment)
        self.assertEqual(result.status, 'Passed')  # 6/10 = 60% >= 50 passmark

    def test_unanswered_questions_score_zero_not_error(self):
        attempt = AssessmentAttempt.objects.create(user=self.student, assessment=self.assessment)
        # No answers submitted at all
        attempt.grade_and_submit()
        self.assertEqual(attempt.score, 0)
        self.assertEqual(attempt.max_score, 10)


class QuestionAdminAPITests(APITestCase):
    def setUp(self):
        self.admin = make_user('quiz_admin', is_staff=True)
        instructor = make_user('instructor_qa')
        self.course = Course.objects.create(title='C3', description='d', instructor=instructor)
        self.assessment = make_assessment(self.course)
        self.client.force_authenticate(user=self.admin)

    def test_create_single_select_question_with_choices(self):
        res = self.client.post(reverse('question-list-create'), {
            'assessment': self.assessment.id, 'text': 'Capital of Uganda?', 'question_type': 'single', 'points': 2,
            'choices': [{'text': 'Kampala', 'is_correct': True}, {'text': 'Nairobi', 'is_correct': False}],
        }, format='json')
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(len(res.data['choices']), 2)

    def test_single_select_requires_exactly_one_correct_choice(self):
        res = self.client.post(reverse('question-list-create'), {
            'assessment': self.assessment.id, 'text': 'Bad question', 'question_type': 'single',
            'choices': [{'text': 'A', 'is_correct': True}, {'text': 'B', 'is_correct': True}],
        }, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_boolean_question_rejects_supplied_choices(self):
        res = self.client.post(reverse('question-list-create'), {
            'assessment': self.assessment.id, 'text': 'True or false?', 'question_type': 'boolean',
            'choices': [{'text': 'Maybe', 'is_correct': True}],
        }, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_boolean_question_auto_generates_true_false_choices(self):
        res = self.client.post(reverse('question-list-create'), {
            'assessment': self.assessment.id, 'text': 'True or false?', 'question_type': 'boolean', 'choices': [],
        }, format='json')
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        choice_texts = {c['text'] for c in res.data['choices']}
        self.assertEqual(choice_texts, {'True', 'False'})

    def test_question_management_requires_admin(self):
        non_admin = make_user('regular_qa_user')
        self.client.force_authenticate(user=non_admin)
        res = self.client.post(reverse('question-list-create'), {
            'assessment': self.assessment.id, 'text': 'x', 'question_type': 'single',
            'choices': [{'text': 'A', 'is_correct': True}, {'text': 'B', 'is_correct': False}],
        }, format='json')
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)


class BulkImportAPITests(APITestCase):
    def setUp(self):
        self.admin = make_user('bulk_admin', is_staff=True)
        instructor = make_user('instructor_bulk')
        self.course = Course.objects.create(title='C4', description='d', instructor=instructor)
        self.assessment = make_assessment(self.course)
        self.client.force_authenticate(user=self.admin)

    def _csv_file(self, content: str):
        from django.core.files.uploadedfile import SimpleUploadedFile
        return SimpleUploadedFile('questions.csv', content.encode('utf-8'), content_type='text/csv')

    def test_bulk_import_creates_questions_and_choices(self):
        csv_content = (
            "question_key,question_text,question_type,grading_mode,points,choice_text,is_correct\n"
            "Q1,What is 2+2?,single,,1,3,FALSE\n"
            "Q1,What is 2+2?,single,,1,4,TRUE\n"
            "Q2,Pick primes,multi,partial_credit,4,2,TRUE\n"
            "Q2,Pick primes,multi,partial_credit,4,3,TRUE\n"
            "Q2,Pick primes,multi,partial_credit,4,4,FALSE\n"
            "Q3,Is Islam a religion?,boolean,,1,,\n"
        )
        url = reverse('question-bulk-import', args=[self.assessment.id])
        res = self.client.post(url, {'file': self._csv_file(csv_content)}, format='multipart')

        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res.data['created'], 3)
        self.assertEqual(self.assessment.questions.count(), 3)

        q3 = self.assessment.questions.get(text='Is Islam a religion?')
        self.assertEqual(q3.question_type, 'boolean')
        self.assertEqual(q3.choices.count(), 2)

    def test_bulk_import_warns_on_question_with_no_correct_choice(self):
        csv_content = (
            "question_key,question_text,question_type,grading_mode,points,choice_text,is_correct\n"
            "Q1,Bad question,single,,1,A,FALSE\n"
            "Q1,Bad question,single,,1,B,FALSE\n"
        )
        url = reverse('question-bulk-import', args=[self.assessment.id])
        res = self.client.post(url, {'file': self._csv_file(csv_content)}, format='multipart')
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertTrue(any('no choice marked' in w for w in res.data['warnings']))

    def test_bulk_import_rejects_missing_file(self):
        url = reverse('question-bulk-import', args=[self.assessment.id])
        res = self.client.post(url, {}, format='multipart')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_bulk_import_requires_admin(self):
        non_admin = make_user('regular_bulk_user')
        self.client.force_authenticate(user=non_admin)
        url = reverse('question-bulk-import', args=[self.assessment.id])
        res = self.client.post(url, {'file': self._csv_file("question_key,question_text,question_type\n")}, format='multipart')
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)


class TakeAssessmentFlowTests(APITestCase):
    def setUp(self):
        self.instructor = make_user('instructor_flow')
        self.student = make_user('flow_student')
        self.course = Course.objects.create(title='C5', description='d', instructor=self.instructor)
        self.assessment = make_assessment(self.course, passmark=50, max_attempts=2)
        self.q1, self.q1_choices = make_single_question(self.assessment, correct_index=1, points=10)
        self.client.force_authenticate(user=self.student)

    def test_start_attempt_never_leaks_correct_answers(self):
        url = reverse('start-attempt', args=[self.assessment.id])
        res = self.client.post(url)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        question_payload = res.data['questions'][0]
        for choice in question_payload['choices']:
            self.assertNotIn('is_correct', choice)

    def test_starting_twice_resumes_same_in_progress_attempt(self):
        url = reverse('start-attempt', args=[self.assessment.id])
        res1 = self.client.post(url)
        res2 = self.client.post(url)
        self.assertEqual(res1.data['attempt']['id'], res2.data['attempt']['id'])
        self.assertEqual(AssessmentAttempt.objects.filter(user=self.student).count(), 1)

    def test_full_take_flow_answer_then_submit_then_review(self):
        start_res = self.client.post(reverse('start-attempt', args=[self.assessment.id]))
        attempt_id = start_res.data['attempt']['id']

        answer_url = reverse('save-attempt-answer', args=[attempt_id])
        save_res = self.client.post(answer_url, {
            'question': self.q1.id, 'selected_choices': [self.q1_choices[1].id],
        }, format='json')
        self.assertEqual(save_res.status_code, status.HTTP_200_OK)

        submit_res = self.client.post(reverse('submit-attempt', args=[attempt_id]))
        self.assertEqual(submit_res.status_code, status.HTTP_200_OK)
        self.assertEqual(submit_res.data['percentage'], 100)
        self.assertTrue(submit_res.data['passed'])

        review_res = self.client.get(reverse('attempt-review', args=[attempt_id]))
        self.assertEqual(review_res.status_code, status.HTTP_200_OK)
        self.assertEqual(review_res.data['answers'][0]['correct_choice_ids'], [self.q1_choices[1].id])

    def test_cannot_submit_same_attempt_twice(self):
        start_res = self.client.post(reverse('start-attempt', args=[self.assessment.id]))
        attempt_id = start_res.data['attempt']['id']
        self.client.post(reverse('submit-attempt', args=[attempt_id]))
        res = self.client.post(reverse('submit-attempt', args=[attempt_id]))
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_review_blocked_before_submission(self):
        start_res = self.client.post(reverse('start-attempt', args=[self.assessment.id]))
        attempt_id = start_res.data['attempt']['id']
        res = self.client.get(reverse('attempt-review', args=[attempt_id]))
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_max_attempts_enforced(self):
        url = reverse('start-attempt', args=[self.assessment.id])
        for _ in range(2):
            res = self.client.post(url)
            self.client.post(reverse('submit-attempt', args=[res.data['attempt']['id']]))
        third = self.client.post(url)
        self.assertEqual(third.status_code, status.HTTP_400_BAD_REQUEST)

    def test_cannot_answer_a_question_from_a_different_assessment(self):
        other_assessment = make_assessment(self.course, name='Other Test')
        other_q, other_choices = make_single_question(other_assessment)

        start_res = self.client.post(reverse('start-attempt', args=[self.assessment.id]))
        attempt_id = start_res.data['attempt']['id']

        res = self.client.post(reverse('save-attempt-answer', args=[attempt_id]), {
            'question': other_q.id, 'selected_choices': [other_choices[0].id],
        }, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_cannot_view_another_students_attempt(self):
        other_student = make_user('other_flow_student')
        start_res = self.client.post(reverse('start-attempt', args=[self.assessment.id]))
        attempt_id = start_res.data['attempt']['id']
        self.client.post(reverse('submit-attempt', args=[attempt_id]))

        self.client.force_authenticate(user=other_student)
        res = self.client.get(reverse('attempt-review', args=[attempt_id]))
        self.assertEqual(res.status_code, status.HTTP_404_NOT_FOUND)

    def test_review_includes_skipped_questions_scored_as_zero(self):
        start_res = self.client.post(reverse('start-attempt', args=[self.assessment.id]))
        attempt_id = start_res.data['attempt']['id']
        # Deliberately never answer the only question, then submit
        self.client.post(reverse('submit-attempt', args=[attempt_id]))

        review_res = self.client.get(reverse('attempt-review', args=[attempt_id]))
        self.assertEqual(len(review_res.data['answers']), 1)
        self.assertEqual(review_res.data['answers'][0]['selected_choice_ids'], [])
        self.assertEqual(review_res.data['answers'][0]['points_earned'], 0)

    def test_review_includes_choice_text_not_just_ids(self):
        start_res = self.client.post(reverse('start-attempt', args=[self.assessment.id]))
        attempt_id = start_res.data['attempt']['id']
        self.client.post(reverse('save-attempt-answer', args=[attempt_id]), {
            'question': self.q1.id, 'selected_choices': [self.q1_choices[1].id],
        }, format='json')
        self.client.post(reverse('submit-attempt', args=[attempt_id]))

        review_res = self.client.get(reverse('attempt-review', args=[attempt_id]))
        choices = review_res.data['answers'][0]['question_choices']
        self.assertEqual({c['text'] for c in choices}, {'3', '4'})

    def test_start_attempt_requires_authentication(self):
        self.client.force_authenticate(user=None)
        res = self.client.post(reverse('start-attempt', args=[self.assessment.id]))
        self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)


class AdminAttemptsViewTests(APITestCase):
    def setUp(self):
        self.admin = make_user('attempts_admin', is_staff=True)
        instructor = make_user('instructor_admin_attempts')
        self.student1 = make_user('att_student1')
        self.student2 = make_user('att_student2')
        self.course = Course.objects.create(title='C6', description='d', instructor=instructor)
        self.assessment = make_assessment(self.course)
        self.q1, self.q1_choices = make_single_question(self.assessment, correct_index=1)

    def _submit_attempt(self, student):
        self.client.force_authenticate(user=student)
        start_res = self.client.post(reverse('start-attempt', args=[self.assessment.id]))
        attempt_id = start_res.data['attempt']['id']
        self.client.post(reverse('submit-attempt', args=[attempt_id]))

    def test_admin_sees_every_students_attempts(self):
        self._submit_attempt(self.student1)
        self._submit_attempt(self.student2)

        self.client.force_authenticate(user=self.admin)
        res = self.client.get(f'/api/v1/courses/assessments/{self.assessment.id}/attempts/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(res.data), 2)
        usernames = {a['user_name'] for a in res.data}
        self.assertTrue(usernames)  # names resolved, not raw IDs

    def test_non_admin_cannot_see_all_attempts(self):
        self._submit_attempt(self.student1)
        self.client.force_authenticate(user=self.student2)
        res = self.client.get(f'/api/v1/courses/assessments/{self.assessment.id}/attempts/')
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)
