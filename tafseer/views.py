from core.permissions import IsAdminOrReadOnly, AuthReadAdminWrite, PostAnyoneReadAdmin, PostUserReadAdmin
from django.shortcuts import render

# Create your views here.
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from rest_framework import status
from .models import QuranTafseer
from .serializers import QuranTafseerSerializer


@api_view(['GET', 'POST'])
@permission_classes([AuthReadAdminWrite])
def quran_tafseer_list_create(request):
    if request.method == 'GET':
        tafseers = QuranTafseer.objects.all()
        serializer = QuranTafseerSerializer(tafseers, many=True)
        return Response(serializer.data)
    
    elif request.method == 'POST':
        serializer = QuranTafseerSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['GET', 'PUT', 'DELETE'])
@permission_classes([AuthReadAdminWrite])
def quran_tafseer_detail(request, pk):
    try:
        tafseer = QuranTafseer.objects.get(pk=pk)
    except QuranTafseer.DoesNotExist:
        return Response({"error": "Tafseer not found"}, status=status.HTTP_404_NOT_FOUND)

    if request.method == 'GET':
        serializer = QuranTafseerSerializer(tafseer)
        return Response(serializer.data)
    
    elif request.method == 'PUT':
        serializer = QuranTafseerSerializer(tafseer, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    elif request.method == 'DELETE':
        tafseer.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
