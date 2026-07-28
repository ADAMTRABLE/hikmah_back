# from django.shortcuts import render
# from rest_framework import generics
# from . models import CustomUser,Resource
# from rest_framework.generics import ListCreateAPIView
# from .  serializers import UserSerializer, ResourceSerializer
# from django.contrib.contenttypes.models import ContentType
# from rest_framework.permissions import AllowAny
# from rest_framework.response import Response
# from rest_framework import viewsets, status


# # Create your views here.

# class UserApiView(ListCreateAPIView):
#     queryset = CustomUser.objects.all()
#     serializer_class = UserSerializer



# class UserApiViewSet(viewsets.ModelViewSet):
#     queryset = CustomUser.objects.all()
#     serializer_class = UserSerializer

#     def create(self, request, *args, **kwargs):
#         is_many = isinstance(request.data, list)

#         if is_many:
#             serialzer = self.get_serializer(data=request.data, many=True)
#         else:
#             serialzer = self.get_serializer(data=request.data)

#         serialzer.is_valid(raise_exception=True)
#         self.perform_create(serialzer)

#         return Response(serialzer.data, status=status.HTTP_201_CREATED)


# class ResourceListCreateAPIView(generics.ListCreateAPIView):
#     serializer_class = ResourceSerializer
#     permission_classes = [AllowAny]

#     def get_queryset(self):
#         """
#         Get resources filtered by model name (content_type) and object_id from query params.
#         e.g. /api/resources/?model=course&object_id=3
#         """
#         model = self.request.query_params.get('model')
#         object_id = self.request.query_params.get('object_id')

#         queryset = Resource.objects.all()

#         if model and object_id:
#             try:
#                 content_type = ContentType.objects.get(model=model)
#                 query_set = queryset.filter(content_type=content_type, object_id=object_id)
#             except ContentType.DoesNotExist:
#                 return Resource.objects.none()
        
#         return queryset
    
    

from django.contrib.contenttypes.models import ContentType
from rest_framework import generics, viewsets, status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.generics import ListCreateAPIView
from rest_framework.permissions import AllowAny, IsAuthenticated, IsAdminUser
from rest_framework.response import Response
from rest_framework_simplejwt.tokens import RefreshToken

from .models import CustomUser, Resource
from .serializers import UserSerializer, RegisterSerializer, ResourceSerializer


# ── Auth ─────────────────────────────────────────────────────

@api_view(['POST'])
@permission_classes([AllowAny])
def register(request):
    serializer = RegisterSerializer(data=request.data)
    if serializer.is_valid():
        user = serializer.save()
        refresh = RefreshToken.for_user(user)
        return Response({
            'user': UserSerializer(user).data,
            'access': str(refresh.access_token),
            'refresh': str(refresh),
        }, status=status.HTTP_201_CREATED)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def me(request):
    serializer = UserSerializer(request.user)
    return Response(serializer.data)


# ── Users ─────────────────────────────────────────────────────

class UserApiView(ListCreateAPIView):
    queryset = CustomUser.objects.all()
    serializer_class = UserSerializer
    permission_classes = [IsAdminUser]


class UserApiViewSet(viewsets.ModelViewSet):
    queryset = CustomUser.objects.all()
    serializer_class = UserSerializer
    permission_classes = [IsAdminUser]

    def create(self, request, *args, **kwargs):
        is_many = isinstance(request.data, list)
        serializer = self.get_serializer(data=request.data, many=is_many)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        return Response(serializer.data, status=status.HTTP_201_CREATED)


# ── Resources ─────────────────────────────────────────────────

class ResourceListCreateAPIView(generics.ListCreateAPIView):
    serializer_class = ResourceSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        model = self.request.query_params.get('model')
        object_id = self.request.query_params.get('object_id')
        queryset = Resource.objects.all()

        if model and object_id:
            try:
                content_type = ContentType.objects.get(model=model)
                queryset = queryset.filter(content_type=content_type, object_id=object_id)
            except ContentType.DoesNotExist:
                return Resource.objects.none()

        return queryset

