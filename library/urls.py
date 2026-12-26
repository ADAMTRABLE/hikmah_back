# from django.urls import path, include

# from rest_framework.routers import DefaultRouter
# from . views import (ArticleListCreateAPIView, SeriesListCreateAPIView)
# from . views import ArticleApiViewSet, SeriesApiViewSet

# router = DefaultRouter()

# router.register(r"articles", ArticleApiViewSet )
# router.register(r"series", SeriesApiViewSet)

# urlpatterns = [


#     path("api/v1/", include(router.urls)),

#     path("api/v1/articles/", ArticleListCreateAPIView.as_view(), name="article-list-create" ),
#     path("api/v1/series/", SeriesListCreateAPIView.as_view, name="series-list-create")
# ]
from django.urls import path, include
from rest_framework.routers import DefaultRouter

from . import inkwell
from .views import (
    ArticleListCreateAPIView, SeriesListCreateAPIView, ArticleApiViewSet, SeriesApiViewSet,
    resource_list, resource_detail, submission_list_create, submission_detail, submission_publish, library_meta,
    resource_interact, my_submissions,
)

router = DefaultRouter()
router.register(r'articles', ArticleApiViewSet)
router.register(r'series', SeriesApiViewSet)

urlpatterns = [
    path('api/v1/', include(router.urls)),
    path('api/v1/articles/', ArticleListCreateAPIView.as_view(), name='article-list-create'),
    path('api/v1/series/', SeriesListCreateAPIView.as_view(), name='series-list-create'),

    # Canonical choices for category/type — fetch instead of hardcoding
    path('api/v1/library/meta/', library_meta, name='library-meta'),

    # Public library resources (LibraryPage.tsx)
    path('api/v1/library/resources/', resource_list, name='library-resource-list'),
    path('api/v1/library/resources/<int:pk>/', resource_detail, name='library-resource-detail'),

    path('api/v1/library/resources/<int:pk>/interact/', resource_interact),
    path('api/v1/library/submissions/mine/', my_submissions),

    path('api/v1/inkwell/articles/', inkwell.articles),
    path('api/v1/inkwell/articles/<int:pk>/comment/', inkwell.comment),
    path('api/v1/inkwell/articles/<int:pk>/decide/', inkwell.decide),

    # Community submissions ("Contribute to Our Library" form)
    path('api/v1/library/submissions/', submission_list_create, name='library-submission-list-create'),
    path('api/v1/library/submissions/<int:pk>/', submission_detail, name='library-submission-detail'),
    path('api/v1/library/submissions/<int:pk>/publish/', submission_publish, name='library-submission-publish'),
]