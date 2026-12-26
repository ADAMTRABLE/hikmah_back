from django.conf import settings
# from rest_framework.serializers import ModelSerializer,SerializerMethodField,ValidationError
# from rest_framework import serializers
# from . models import CustomUser, Resource
# from django.contrib.contenttypes.models import ContentType


# class UserSerializer(ModelSerializer):
#     class Meta:
#         model = CustomUser
#         fields = "__all__"



# class ResourceSerializer(serializers.ModelSerializer):
#     model = serializers.CharField(write_only=True)  # new simplified field
#     object_id = serializers.IntegerField()

#     class Meta:
#         model = Resource
#         fields = [
#             'id', 'title', 'url', 'resource_format', 'position',
#             'model', 'object_id', 'created_at'
#         ]
#         read_only_fields = ['id', 'created_at']

#     def create(self, validated_data):
#         model_name = validated_data.pop('model')
#         try:
#             content_type = ContentType.objects.get(model=model_name)
#         except ContentType.DoesNotExist:
#             raise serializers.ValidationError({'model': f'Model \"{model_name}\" does not exist.'})

#         validated_data['content_type'] = content_type
#         return super().create(validated_data)

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from rest_framework import serializers
from rest_framework.serializers import ModelSerializer
from django.contrib.contenttypes.models import ContentType

from .models import CustomUser, Resource, Enquiry


class UserSerializer(ModelSerializer):
    password = serializers.CharField(write_only=True, required=True, min_length=8)

    class Meta:
        model = CustomUser
        fields = [
            'id', 'username', 'email', 'first_name', 'last_name',
            'other_name', 'gender', 'contact', 'country_code',
            'location', 'date_of_birth', 'profession', 'occupation',
            'is_subscribed', 'is_inkwell', 'is_staff', 'is_active', 'date_joined',
            'password',
        ]
        read_only_fields = ['id', 'date_joined']

    def create(self, validated_data):
        password = validated_data.pop('password')
        user = CustomUser(**validated_data)
        user.set_password(password)
        user.save()
        return user

    def update(self, instance, validated_data):
        password = validated_data.pop('password', None)
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        if password:
            instance.set_password(password)
        instance.save()
        return instance


class RegisterSerializer(UserSerializer):
    """
    Used only for public self-registration. Requires the fields we rely on
    for future subscriptions/marketing (email, contact, location, date_of_birth)
    even though they stay optional for admin-created accounts via UserSerializer.
    """
    email = serializers.EmailField(required=True)
    date_of_birth = serializers.DateField(required=True)
    contact = serializers.CharField(required=False, allow_blank=True)
    location = serializers.CharField(required=False, allow_blank=True)
    profession = serializers.CharField(required=False, allow_blank=True, max_length=100)
    occupation = serializers.CharField(required=False, allow_blank=True, max_length=100)

    class Meta(UserSerializer.Meta):
        # A person signing up must never choose their own rights
        read_only_fields = ['id', 'date_joined', 'is_staff', 'is_active', 'is_subscribed', 'is_inkwell']

    def validate_email(self, value):
        if value.lower().endswith('@' + settings.HIKMAH_EMAIL_DOMAIN):
            raise serializers.ValidationError('Hikmah addresses are assigned by an administrator.')
        if CustomUser.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError('An account already uses this email.')
        return value

    def validate(self, attrs):
        data = {k: v for k, v in attrs.items() if k != 'password'}
        try:
            validate_password(attrs['password'], CustomUser(**data))
        except ValidationError as exc:
            raise serializers.ValidationError({'password': list(exc.messages)})
        return attrs


class ResourceSerializer(serializers.ModelSerializer):
    model = serializers.CharField(write_only=True)
    object_id = serializers.IntegerField()

    class Meta:
        model = Resource
        fields = [
            'id', 'title', 'url', 'resource_format', 'position',
            'model', 'object_id', 'created_at',
        ]
        read_only_fields = ['id', 'created_at']

    def create(self, validated_data):
        model_name = validated_data.pop('model')
        try:
            content_type = ContentType.objects.get(model=model_name)
        except ContentType.DoesNotExist:
            raise serializers.ValidationError({'model': f'Model "{model_name}" does not exist.'})
        validated_data['content_type'] = content_type
        return super().create(validated_data)



class EnquirySerializer(ModelSerializer):
    class Meta:
        model = Enquiry
        fields = ['id', 'name', 'email', 'phone', 'location', 'subject', 'message', 'created_at']


class ProfileSerializer(ModelSerializer):
    class Meta:
        model = CustomUser
        fields = ['first_name', 'last_name', 'date_of_birth', 'profession', 'occupation']
