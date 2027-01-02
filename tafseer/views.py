from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from core.permissions import IsAdminOrReadOnly
from subscription.access import is_subscription_enforced

from .models import TafsirResource
from .serializers import TafsirSerializer


def has_tafsir_access(user):
    if not is_subscription_enforced():
        return True
    if not user.is_authenticated:
        return False
    if user.is_staff:
        return True
    return user.subscriptions.filter(status='completed', end_datetime__gt=timezone.now(),
                                     package__regex=r'^(premium|advanced)').exists()


def outgoing(request, rows):
    data = TafsirSerializer(rows, many=True, context={'request': request}).data
    allowed = has_tafsir_access(request.user)
    for item in data:
        item['is_locked'] = not allowed
        if not allowed:
            item.update(body='', url='', file=None)
    return data


@api_view(['GET', 'POST'])
@permission_classes([IsAdminOrReadOnly])
def resource_list(request):
    if request.method == 'POST':
        serializer = TafsirSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=201)
    rows = TafsirResource.objects.all()
    if not request.user.is_staff:
        rows = rows.filter(is_published=True)
    surah, ayah = request.query_params.get('surah'), request.query_params.get('ayah')
    if surah and surah.isdigit():
        rows = rows.filter(surah=surah)
    if ayah and ayah.isdigit():
        rows = rows.filter(ayah=ayah)
    return Response(outgoing(request, rows))


@api_view(['PATCH', 'DELETE'])
@permission_classes([IsAdminOrReadOnly])
def resource_detail(request, pk):
    item = get_object_or_404(TafsirResource, pk=pk)
    if request.method == 'DELETE':
        item.delete()
        return Response(status=204)
    serializer = TafsirSerializer(item, data=request.data, partial=True)
    serializer.is_valid(raise_exception=True)
    serializer.save()
    return Response(serializer.data)
