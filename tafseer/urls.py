from django.urls import path

from .views import resource_detail, resource_list

urlpatterns = [
    path('api/v1/tafsir/', resource_list),
    path('api/v1/tafsir/<int:pk>/', resource_detail),
]
