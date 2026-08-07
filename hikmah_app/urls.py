
# from django.contrib import admin
# from django.urls import path,include
# from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView, SpectacularRedocView

# urlpatterns = [
	
#     path('admin/', admin.site.urls),
# 	path("", include("core.urls")),
#     path("", include("courses.urls")),
#     path('', include("tafseer.urls")),
#     path('', include("library.urls")),
#     path('api/schema/', SpectacularAPIView.as_view(), name='schema'),
#     path('api/docs/', SpectacularSwaggerView.as_view(url_name='schema'), name='swagger-ui'),
#     path('api/redoc/', SpectacularRedocView.as_view(url_name='schema'), name='redoc'),
	
# ]

from django.contrib import admin
from django.conf import settings
from django.conf.urls.static import static
from django.urls import path, include
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView, SpectacularRedocView

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('core.urls')),
    path('', include('courses.urls')),
    path('', include('tafseer.urls')),
    path('', include('library.urls')),
    path('', include('events.urls')),
    path('', include('subscription.urls')),

    # API docs
    path('api/schema/', SpectacularAPIView.as_view(), name='schema'),
    path('api/docs/', SpectacularSwaggerView.as_view(url_name='schema'), name='swagger-ui'),
    path('api/redoc/', SpectacularRedocView.as_view(url_name='schema'), name='redoc'),
]

# Serve uploaded media (course covers, library submissions, etc.) regardless of
# DEBUG. WhiteNoise (added in MIDDLEWARE) only serves STATIC_ROOT, not
# MEDIA_ROOT, so without this, uploaded files 404 in production even though
# they exist on disk. This isn't the most performant way to serve media at
# scale, but for this app's traffic it's fine — and it beats a 404.
urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)