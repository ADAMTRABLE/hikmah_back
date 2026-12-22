# from django.urls import path, include


# from core.views import (UserApiView, UserApiViewSet, ResourceListCreateAPIView)


# from rest_framework.routers import DefaultRouter

# router = DefaultRouter()

# router.register(r"users", UserApiViewSet)


# urlpatterns = [
#     path("api/v1/", include(router.urls)),

#     # none view set resource view
#     path("api/v1/resources/", ResourceListCreateAPIView.as_view(), name="resource-list-create"),
    
# ]

from django.urls import path, include
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from core.views import UserApiViewSet, ResourceListCreateAPIView, register, me, enquiry_list_create, LoginView

router = DefaultRouter()
router.register(r'users', UserApiViewSet)

urlpatterns = [
    # Auth
    path('api/v1/auth/register/', register, name='register'),
    path('api/v1/auth/login/', LoginView.as_view(), name='login'),
    path('api/v1/auth/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    path('api/v1/auth/me/', me, name='me'),

    # Users (admin only)
    path('api/v1/', include(router.urls)),

    path('api/v1/enquiries/', enquiry_list_create, name='enquiries'),

    # Resources
    path('api/v1/resources/', ResourceListCreateAPIView.as_view(), name='resource-list-create'),
]