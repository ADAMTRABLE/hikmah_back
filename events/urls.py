from django.urls import path
from . import views

urlpatterns = [
    # Events
    path('api/v1/events/', views.event_list, name='event-list'),
    path('api/v1/events/<int:pk>/', views.event_detail, name='event-detail'),

    # Sheikhs
    path('api/v1/events/sheikhs/', views.sheikh_list, name='sheikh-list'),
    path('api/v1/events/sheikhs/<int:pk>/', views.sheikh_detail, name='sheikh-detail'),

    # Booking requests ("Request a Sheikh for Your Event")
    path('api/v1/events/bookings/', views.booking_list_create, name='event-booking-list-create'),
    path('api/v1/events/bookings/<int:pk>/', views.booking_detail, name='event-booking-detail'),
    path('api/v1/events/bookings/<int:pk>/publish/', views.booking_publish, name='event-booking-publish'),
]
