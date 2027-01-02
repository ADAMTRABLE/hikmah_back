from django.core.exceptions import ValidationError
from rest_framework import serializers

from .models import TafsirResource


class TafsirSerializer(serializers.ModelSerializer):
    class Meta:
        model = TafsirResource
        fields = ['id', 'surah', 'ayah', 'kind', 'title', 'body', 'url', 'file', 'is_published']
        extra_kwargs = {'is_published': {'default': True}}

    def validate(self, attrs):
        item = TafsirResource(**{f: attrs.get(f, getattr(self.instance, f, None)) for f in ('surah', 'ayah', 'body', 'url', 'file')})
        try:
            item.clean()
        except ValidationError as exc:
            raise serializers.ValidationError(exc.message_dict)
        if not (item.body or item.url or item.file):
            raise serializers.ValidationError({'url': 'Add a link, a file or written text.'})
        return attrs
