# urls.py
from django.urls import path
from . import certificates, discussion, views

urlpatterns = [
    path('api/v1/courses/<int:course_id>/certificate/', certificates.claim),
    path('api/v1/certificates/<str:number>/', certificates.verify),
    path('api/v1/courses/comments/<int:pk>/', certificates.delete_comment),
    path('api/v1/courses/subtopics/<int:subtopic_id>/comments/', discussion.comments),
    path('api/v1/courses/<int:course_id>/rate/', discussion.rate),
    # Course URLs
    path('api/v1/courses/', views.course_list),
    path('api/v1/courses/<int:pk>/', views.course_detail),
    
    # Result URLs
    path('api/v1/courses/results/', views.result_list),
    path('api/v1/courses/results/<int:pk>/', views.result_detail),
    
    # Assessment URLs
    path('api/v1/courses/assessments/', views.assessment_list),
    path('api/v1/courses/assessments/<int:pk>/', views.assessment_detail),

    #topic
    path('api/v1/courses/topics/', views.topic_list_create, name='topic-list-create'),
    path('api/v1/courses/topics/<int:pk>/', views.topic_detail, name='topic-detail'),

    #subtopics (lessons)
    path('api/v1/courses/subtopics/', views.subtopic_list_create, name='subtopic-list-create'),
    path('api/v1/courses/subtopics/<int:pk>/', views.subtopic_detail, name='subtopic-detail'),

    #subtopic resources (lesson resources)
    path('api/v1/courses/subtopic-resources/', views.subtopic_resource_list_create, name='subtopic-resource-list-create'),
    path('api/v1/courses/subtopic-resources/<int:pk>/', views.subtopic_resource_detail, name='subtopic-resource-detail'),

    #bookings
    path('api/v1/courses/bookings/', views.course_booking_list_create, name='course_booking_list_create'),
    path('api/v1/courses/bookings/<int:pk>/', views.course_booking_detail, name='course_booking_detail'),

    #sessions
    path('api/v1/courses/sessions/', views.course_session_list_create, name='course_session_list_create'),
    path('api/v1/courses/sessions/<int:pk>/', views.course_session_detail, name='course_session_detail'),

    path('api/v1/courses/categories/', views.category_list, name='category-list'),
    path('api/v1/courses/categories/<int:pk>/', views.category_detail, name='category-detail'),

    #my learning / enrollment / progress
    path('api/v1/my/learning/', views.my_learning, name='my-learning'),
    path('api/v1/courses/<int:course_id>/enroll/', views.enroll_in_course, name='enroll-in-course'),
    path('api/v1/courses/<int:course_id>/progress/', views.lesson_progress_for_course, name='course-lesson-progress'),
    path('api/v1/courses/subtopics/<int:subtopic_id>/complete/', views.mark_lesson_progress, name='mark-lesson-progress'),

    #quiz engine — admin question management
    path('api/v1/courses/questions/', views.question_list_create, name='question-list-create'),
    path('api/v1/courses/questions/<int:pk>/', views.question_detail, name='question-detail'),
    path('api/v1/courses/assessments/<int:assessment_id>/questions/bulk-import/', views.question_bulk_import, name='question-bulk-import'),

    #quiz engine — taking a test/exam
    path('api/v1/courses/assessments/<int:assessment_id>/start/', views.start_attempt, name='start-attempt'),
    path('api/v1/courses/assessments/<int:assessment_id>/my-attempts/', views.my_attempts, name='my-attempts'),
    path('api/v1/courses/assessments/<int:assessment_id>/attempts/', views.assessment_attempts_admin, name='assessment-attempts-admin'),
    path('api/v1/courses/attempts/<int:attempt_id>/answer/', views.save_attempt_answer, name='save-attempt-answer'),
    path('api/v1/courses/attempts/<int:attempt_id>/submit/', views.submit_attempt, name='submit-attempt'),
    path('api/v1/courses/attempts/<int:attempt_id>/review/', views.attempt_review, name='attempt-review'),

]