from rest_framework import serializers
from .models import QuranTafseer

class QuranTafseerSerializer(serializers.ModelSerializer):
    class Meta:
        model = QuranTafseer
        fields = '__all__'
