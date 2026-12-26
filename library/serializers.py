from rest_framework import serializers
from . models import Series, Article, LibraryResource, LibrarySubmission
from subscription.access import resource_is_locked


class ArticleSerializer(serializers.ModelSerializer):
    class Meta:
        model = Article
        fields = [
            'id', 'topic', 'user', 'description', 'approval_status',
            'approval_date', 'approval_status_reason'
        ]


class SeriesSerializer(serializers.ModelSerializer):
    class Meta:
        model = Series
        fields = "__all__"


class LibraryResourceSerializer(serializers.ModelSerializer):
    def validate(self, attrs):
        if not self.instance and attrs.get('resource_type') == 'article':
            raise serializers.ValidationError({'resource_type': 'New articles go through the Inkwell review page.'})
        return attrs

    meta = serializers.SerializerMethodField()
    is_locked = serializers.SerializerMethodField()
    view_count = serializers.IntegerField(read_only=True)
    like_count = serializers.IntegerField(source='likes.count', read_only=True)

    class Meta:
        model = LibraryResource
        fields = [
            'id', 'category', 'subcategory', 'title', 'description',
            'author_name', 'author_initials', 'resource_type', 'icon', 'url',
            'duration', 'views', 'listens', 'pages', 'downloads',
            'meta', 'is_locked', 'is_published', 'created_at', 'body', 'view_count', 'like_count',
        ]
        read_only_fields = ['id', 'created_at']

    def get_meta(self, obj):
        """Bundles the type-specific metadata the frontend expects under `meta`."""
        return {
            'duration': obj.duration,
            'views': obj.views,
            'listens': obj.listens,
            'pages': obj.pages,
            'downloads': obj.downloads,
        }

    def get_is_locked(self, obj):
        request = self.context.get('request')
        return resource_is_locked(request) if request else False

    def to_representation(self, instance):
        # `url` stays a normal writable field (admin create/update still works) —
        # only blanked out in the outgoing response when the request is locked.
        data = super().to_representation(instance)
        if data.get('is_locked'):
            data['url'] = None
        return data


class LibrarySubmissionSerializer(serializers.ModelSerializer):
    def validate_file(self, file):
        allowed = ('.pdf', '.epub', '.doc', '.docx', '.ppt', '.pptx', '.txt', '.mp3', '.m4a', '.wav', '.mp4', '.mov', '.webm', '.jpg', '.jpeg', '.png')
        if file and not file.name.lower().endswith(allowed):
            raise serializers.ValidationError('This file type is not allowed.')
        if file and file.size > 50 * 1024 * 1024:
            raise serializers.ValidationError('The file must be 50 MB or smaller.')
        return file

    class Meta:
        model = LibrarySubmission
        fields = [
            'id', 'resource_title', 'resource_author', 'resource_type',
            'resource_category', 'resource_description', 'file',
            'contact_email', 'contact_phone', 'additional_notes',
            'status', 'status_reason', 'published_resource', 'created_at',
        ]
        read_only_fields = ['id', 'published_resource', 'created_at']


