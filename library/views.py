from django.db.models import F
from rest_framework.permissions import AllowAny, IsAuthenticated
from subscription.access import resource_is_locked
from core.permissions import IsAdminOrReadOnly, AuthReadAdminWrite, PostAnyoneReadAdmin, PostUserReadAdmin
from django.shortcuts import render, get_object_or_404
from . models import (
    Article, Series, LibraryResource, LibrarySubmission,
    LIBRARY_CATEGORY_CHOICES, LIBRARY_RESOURCE_TYPE_CHOICES,
)
from . serializers import (
    ArticleSerializer, SeriesSerializer,
    LibraryResourceSerializer, LibrarySubmissionSerializer,
)
from rest_framework.generics import ListCreateAPIView
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAdminUser
from rest_framework.response import Response
from rest_framework import viewsets, status
# Create your views here.


# ====================== Library Meta ======================
# Single source of truth for category/type choices — the frontend fetches this
# instead of hardcoding its own copy of the choices (which can drift out of sync).

@api_view(['GET'])
@permission_classes([AllowAny])
def library_meta(request):
    return Response({
        'categories': [{'value': value, 'label': label} for value, label in LIBRARY_CATEGORY_CHOICES],
        'resource_types': [{'value': value, 'label': label} for value, label in LIBRARY_RESOURCE_TYPE_CHOICES],
    })



class ArticleApiViewSet(viewsets.ModelViewSet):
    permission_classes = [AuthReadAdminWrite]
    queryset = Article.objects.all()
    serializer_class = ArticleSerializer

    def create(self, request, *args, **kwargs):
        is_many = isinstance(request.data, list)

        if is_many:
            serialzer = self.get_serializer(data=request.data, many=True)
        else:
            serialzer = self.get_serializer(data=request.data)

        serialzer.is_valid(raise_exception=True)
        self.perform_create(serialzer)

        return Response(serialzer.data, status=status.HTTP_201_CREATED)


class ArticleListCreateAPIView(ListCreateAPIView):
    permission_classes = [AuthReadAdminWrite]
    queryset = Article.objects.all()
    serializer_class = ArticleSerializer



class SeriesApiViewSet(viewsets.ModelViewSet):
    permission_classes = [AuthReadAdminWrite]
    queryset = Series.objects.all()
    serializer_class = SeriesSerializer

    def create(self, request, *args, **kwargs):
        is_many = isinstance(request.data, list)

        if is_many:
            serialzer = self.get_serializer(data=request.data, many=True)
        else:
            serialzer = self.get_serializer(data=request.data)

        serialzer.is_valid(raise_exception=True)
        self.perform_create(serialzer)

        return Response(serialzer.data, status=status.HTTP_201_CREATED)



class SeriesListCreateAPIView(ListCreateAPIView):
    permission_classes = [AuthReadAdminWrite]
    query_set = Series.objects.all()
    serializer_class = SeriesSerializer


# ====================== Library Resource Views ======================
# Powers the public Library page (categories, surahs, filters, search).

@api_view(['GET', 'POST'])
@permission_classes([IsAdminOrReadOnly])
def resource_list(request):
    if request.method == 'GET':
        resources = LibraryResource.objects.filter(is_published=True)

        category = request.query_params.get('category')
        subcategory = request.query_params.get('subcategory')
        resource_type = request.query_params.get('type')
        search = request.query_params.get('search')

        if category:
            resources = resources.filter(category=category)
        if subcategory:
            resources = resources.filter(subcategory=subcategory)
        if resource_type:
            resources = resources.filter(resource_type=resource_type)
        if search:
            from django.db.models import Q
            resources = resources.filter(
                Q(title__icontains=search) |
                Q(description__icontains=search) |
                Q(author_name__icontains=search)
            )

        serializer = LibraryResourceSerializer(resources, many=True, context={'request': request})
        return Response(serializer.data)

    elif request.method == 'POST':
        serializer = LibraryResourceSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['GET', 'PUT', 'PATCH', 'DELETE'])
@permission_classes([IsAdminOrReadOnly])
def resource_detail(request, pk):
    visible = LibraryResource.objects.all() if request.user.is_staff else LibraryResource.objects.filter(is_published=True)
    resource = get_object_or_404(visible, pk=pk)

    if request.method == 'GET':
        serializer = LibraryResourceSerializer(resource, context={'request': request})
        return Response(serializer.data)

    elif request.method in ('PUT', 'PATCH'):
        serializer = LibraryResourceSerializer(resource, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    elif request.method == 'DELETE':
        resource.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


# ====================== Library Submission Views ======================
# Powers the "Contribute to Our Library" form.

@api_view(['GET', 'POST'])
@permission_classes([PostUserReadAdmin])
def submission_list_create(request):
    if request.method == 'GET':
        submissions = LibrarySubmission.objects.all()
        serializer = LibrarySubmissionSerializer(submissions, many=True, context={'request': request})
        return Response(serializer.data)

    elif request.method == 'POST':
        if resource_is_locked(request):
            return Response({'detail': 'An active subscription is required to submit.'}, status=status.HTTP_403_FORBIDDEN)
        serializer = LibrarySubmissionSerializer(data=request.data, context={'request': request})
        if serializer.is_valid():
            # Public submissions always start Pending, regardless of what's in the payload
            serializer.save(status='Pending', status_reason='')
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['GET', 'PUT', 'PATCH', 'DELETE'])
@permission_classes([IsAdminUser])
def submission_detail(request, pk):
    submission = get_object_or_404(LibrarySubmission, pk=pk)

    if request.method == 'GET':
        serializer = LibrarySubmissionSerializer(submission, context={'request': request})
        return Response(serializer.data)

    elif request.method in ('PUT', 'PATCH'):
        serializer = LibrarySubmissionSerializer(submission, data=request.data, partial=True, context={'request': request})
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    elif request.method == 'DELETE':
        submission.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


@api_view(['POST'])
@permission_classes([IsAdminUser])
def submission_publish(request, pk):
    """
    Turns an Approved submission into a live, published LibraryResource.
    A resource URL is required — either an uploaded file on the submission,
    or one supplied in the request body (e.g. after the admin adds a hosted link).
    """
    submission = get_object_or_404(LibrarySubmission, pk=pk)

    if submission.resource_type == 'article':
        return Response({'error': 'Articles are published from the Inkwell review page.'}, status=status.HTTP_400_BAD_REQUEST)
    if submission.status != 'Approved':
        return Response(
            {'error': 'Only approved submissions can be published. Approve it first.'},
            status=status.HTTP_400_BAD_REQUEST
        )
    if submission.published_resource:
        return Response(
            {'error': 'This submission has already been published.'},
            status=status.HTTP_400_BAD_REQUEST
        )

    url = request.data.get('url') or ''
    if not url and submission.file:
        url = request.build_absolute_uri(submission.file.url)
    if not url and submission.resource_type != 'article':
        return Response(
            {'error': 'A resource URL is required to publish (no file was attached to this submission).'},
            status=status.HTTP_400_BAD_REQUEST
        )

    resource = LibraryResource.objects.create(
        category=submission.resource_category,
        subcategory=request.data.get('subcategory', ''),
        title=submission.resource_title,
        description=submission.resource_description,
        author_name=submission.resource_author,
        resource_type=submission.resource_type,
        url=url,
        body=submission.resource_description if submission.resource_type == 'article' else '',
        is_published=True,
    )
    submission.published_resource = resource
    submission.save(update_fields=['published_resource'])

    return Response(LibraryResourceSerializer(resource).data, status=status.HTTP_201_CREATED)


@api_view(['POST'])
@permission_classes([AllowAny])
def resource_interact(request, pk):
    """Count a view, or add and remove a like, on an article."""
    article = get_object_or_404(LibraryResource, pk=pk, is_published=True, resource_type='article')
    visitor = str(request.data.get('visitor', ''))[:40]
    if request.data.get('action') == 'view':
        LibraryResource.objects.filter(pk=pk).update(view_count=F('view_count') + 1)
        article.refresh_from_db()
    elif request.data.get('action') == 'like' and visitor:
        like, created = article.likes.get_or_create(visitor=visitor)
        if not created:
            like.delete()
    return Response({'view_count': article.view_count, 'like_count': article.likes.count()})


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def my_submissions(request):
    rows = LibrarySubmission.objects.filter(contact_email__iexact=request.user.email) if request.user.email else []
    return Response([{'id': r.id, 'title': r.resource_title, 'status': r.status} for r in rows])
