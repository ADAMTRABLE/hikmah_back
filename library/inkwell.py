from django.shortcuts import get_object_or_404
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import BasePermission, IsAdminUser
from rest_framework.response import Response

from core.models import CustomUser

from .models import LIBRARY_CATEGORY_CHOICES, InkwellReview, LibraryResource, LibrarySubmission


class IsInkwellOrAdmin(BasePermission):
    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and (user.is_inkwell or user.is_staff))


def waiting_for(submission):
    """Members who still have to comment. An author does not review their own article."""
    members = CustomUser.objects.filter(is_inkwell=True, is_active=True)
    if submission.contact_email:
        members = members.exclude(email__iexact=submission.contact_email)
    return members.exclude(pk__in=submission.reviews.values('member'))


def refresh(submission):
    if submission.status == 'Pending' and submission.reviews.exists() and not waiting_for(submission).exists():
        submission.status = 'Reviewed'
        submission.save(update_fields=['status'])


def serialize(request, item):
    refresh(item)
    return {
        'id': item.id, 'title': item.resource_title, 'author': item.resource_author, 'genre': item.resource_category,
        'text': item.resource_description, 'file': request.build_absolute_uri(item.file.url) if item.file else None,
        'status': item.status, 'published': bool(item.published_resource_id),
        'reviews': [{'member': r.member.get_full_name() or r.member.username, 'comment': r.comment} for r in item.reviews.all()],
        'waiting': [m.get_full_name() or m.username for m in waiting_for(item)],
        'mine': item.reviews.filter(member=request.user).exists(),
        'own': bool(request.user.email) and request.user.email.lower() == item.contact_email.lower(),
    }


@api_view(['GET', 'POST'])
@permission_classes([IsInkwellOrAdmin])
def articles(request):
    if request.method == 'POST':  # an article written by the department
        title, text, genre = (str(request.data.get(k, '')).strip() for k in ('title', 'text', 'genre'))
        if not title or not text or genre not in dict(LIBRARY_CATEGORY_CHOICES):
            return Response({'detail': 'Give a title, a genre and the article text.'}, status=400)
        item = LibrarySubmission.objects.create(
            resource_title=title[:255], resource_description=text, resource_category=genre, resource_type='article',
            resource_author=request.user.get_full_name() or request.user.username, contact_email=request.user.email)
        return Response(serialize(request, item), status=201)
    rows = LibrarySubmission.objects.filter(resource_type='article')
    return Response([serialize(request, item) for item in rows])


@api_view(['POST'])
@permission_classes([IsInkwellOrAdmin])
def comment(request, pk):
    item = get_object_or_404(LibrarySubmission, pk=pk, resource_type='article')
    text = str(request.data.get('comment', '')).strip()
    if not request.user.is_inkwell or item.status != 'Pending' or not text:
        return Response({'detail': 'Only Inkwell members can comment on an article under review.'}, status=400)
    if request.user.email and request.user.email.lower() == item.contact_email.lower():
        return Response({'detail': 'You cannot review your own article.'}, status=400)
    InkwellReview.objects.update_or_create(submission=item, member=request.user, defaults={'comment': text})
    return Response(serialize(request, item))


@api_view(['POST'])
@permission_classes([IsAdminUser])
def decide(request, pk):
    item = get_object_or_404(LibrarySubmission, pk=pk, resource_type='article')
    refresh(item)
    if request.data.get('action') == 'reject' and not item.published_resource:
        item.status = 'Rejected'
    elif request.data.get('action') == 'publish' and item.status == 'Reviewed' and not item.published_resource:
        url = request.build_absolute_uri(item.file.url) if item.file else ''
        item.published_resource = LibraryResource.objects.create(
            category=item.resource_category, title=item.resource_title, author_name=item.resource_author,
            description=item.resource_description[:200], body=item.resource_description,
            resource_type='article', url=url)
        item.status = 'Approved'
    else:
        return Response({'detail': 'An article can be published only after every member has commented.'}, status=400)
    item.save(update_fields=['status', 'published_resource'])
    return Response(serialize(request, item))
