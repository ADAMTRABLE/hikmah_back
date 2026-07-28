from django.urls import path
from .views import quran_tafseer_list_create, quran_tafseer_detail

urlpatterns = [
    path('api/v1/tafseer/', quran_tafseer_list_create, name='tafseer-list-create'),
    path('api/v1/tafseer/<str:pk>/', quran_tafseer_detail, name='tafseer-detail'),
]
