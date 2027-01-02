from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from .models import Announcement, SiteSetup
from .permissions import IsAdminOrReadOnly


class AnnouncementSerializer(serializers.ModelSerializer):
    class Meta:
        model = Announcement
        fields = ['id', 'text', 'link', 'starts_on', 'ends_on', 'is_active']

    def validate_link(self, value):
        if value and not value.startswith(('https://', 'http://', '/')):
            raise serializers.ValidationError('Use a full web address or a page path such as /events.')
        return value


class SiteSetupSerializer(serializers.ModelSerializer):
    class Meta:
        model = SiteSetup
        fields = ['intro_video_url', 'signatory_name', 'signatory_title', 'signature']


@api_view(['GET', 'POST'])
@permission_classes([IsAdminOrReadOnly])
def announcements(request):
    if request.method == 'POST':
        serializer = AnnouncementSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=201)
    rows = Announcement.objects.all()
    if not (request.user.is_staff and request.query_params.get('all')):
        today = timezone.localdate()
        rows = rows.filter(Q(starts_on__isnull=True) | Q(starts_on__lte=today),
                           Q(ends_on__isnull=True) | Q(ends_on__gte=today), is_active=True)
    return Response(AnnouncementSerializer(rows, many=True).data)


@api_view(['PATCH', 'DELETE'])
@permission_classes([IsAdminOrReadOnly])
def announcement_detail(request, pk):
    item = get_object_or_404(Announcement, pk=pk)
    if request.method == 'DELETE':
        item.delete()
        return Response(status=204)
    serializer = AnnouncementSerializer(item, data=request.data, partial=True)
    serializer.is_valid(raise_exception=True)
    serializer.save()
    return Response(serializer.data)


@api_view(['GET', 'PATCH'])
@permission_classes([IsAdminOrReadOnly])
def site_setup(request):
    item = SiteSetup.get_solo()
    if request.method == 'PATCH':
        serializer = SiteSetupSerializer(item, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
    data = SiteSetupSerializer(item, context={'request': request}).data
    if not request.user.is_staff:  # the signature is never handed to the public
        data = {'intro_video_url': data['intro_video_url']}
    return Response(data)
