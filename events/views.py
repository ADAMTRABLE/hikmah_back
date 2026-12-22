from core.permissions import IsAdminOrReadOnly, AuthReadAdminWrite, PostAnyoneReadAdmin, PostUserReadAdmin
from django.shortcuts import get_object_or_404
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAdminUser
from rest_framework.response import Response
from rest_framework import status

from .models import Sheikh, Event, EventBooking
from .serializers import SheikhSerializer, EventSerializer, EventBookingSerializer

# Create your views here.


# ====================== Event Views ======================

@api_view(['GET', 'POST'])
@permission_classes([IsAdminOrReadOnly])
def event_list(request):
    if request.method == 'GET':
        events = Event.objects.filter(is_published=True)

        category = request.query_params.get('category')  # 'hikmah' or 'invited'
        if category:
            events = events.filter(category=category)

        serializer = EventSerializer(events, many=True)
        return Response(serializer.data)

    elif request.method == 'POST':
        serializer = EventSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['GET', 'PUT', 'PATCH', 'DELETE'])
@permission_classes([IsAdminOrReadOnly])
def event_detail(request, pk):
    visible = Event.objects.all() if request.user.is_staff else Event.objects.filter(is_published=True)
    event = get_object_or_404(visible, pk=pk)

    if request.method == 'GET':
        serializer = EventSerializer(event)
        return Response(serializer.data)

    elif request.method in ('PUT', 'PATCH'):
        serializer = EventSerializer(event, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    elif request.method == 'DELETE':
        event.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


# ====================== Sheikh Views ======================

@api_view(['GET', 'POST'])
@permission_classes([IsAdminOrReadOnly])
def sheikh_list(request):
    if request.method == 'GET':
        sheikhs = Sheikh.objects.filter(is_active=True)
        serializer = SheikhSerializer(sheikhs, many=True)
        return Response(serializer.data)

    elif request.method == 'POST':
        serializer = SheikhSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['GET', 'PUT', 'PATCH', 'DELETE'])
@permission_classes([IsAdminOrReadOnly])
def sheikh_detail(request, pk):
    sheikh = get_object_or_404(Sheikh, pk=pk)

    if request.method == 'GET':
        serializer = SheikhSerializer(sheikh)
        return Response(serializer.data)

    elif request.method in ('PUT', 'PATCH'):
        serializer = SheikhSerializer(sheikh, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    elif request.method == 'DELETE':
        sheikh.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


# ====================== Event Booking Views ======================
# Powers the "Request a Sheikh for Your Event" form.

@api_view(['GET', 'POST'])
@permission_classes([PostAnyoneReadAdmin])
def booking_list_create(request):
    if request.method == 'GET':
        bookings = EventBooking.objects.all()
        serializer = EventBookingSerializer(bookings, many=True)
        return Response(serializer.data)

    elif request.method == 'POST':
        serializer = EventBookingSerializer(data=request.data)
        if serializer.is_valid():
            # Public booking requests always start Pending, regardless of what's in the payload
            serializer.save(status='Pending', status_reason='')
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['GET', 'PUT', 'PATCH', 'DELETE'])
@permission_classes([IsAdminUser])
def booking_detail(request, pk):
    booking = get_object_or_404(EventBooking, pk=pk)

    if request.method == 'GET':
        serializer = EventBookingSerializer(booking)
        return Response(serializer.data)

    elif request.method in ('PUT', 'PATCH'):
        serializer = EventBookingSerializer(booking, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    elif request.method == 'DELETE':
        booking.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


@api_view(['POST'])
@permission_classes([IsAdminUser])
def booking_publish(request, pk):
    """
    Turns an Approved booking request into a live public Event (category='invited').
    """
    booking = get_object_or_404(EventBooking, pk=pk)

    if booking.status != 'Approved':
        return Response(
            {'error': 'Only approved booking requests can be published. Approve it first.'},
            status=status.HTTP_400_BAD_REQUEST
        )
    if booking.published_event:
        return Response(
            {'error': 'This booking has already been published as an event.'},
            status=status.HTTP_400_BAD_REQUEST
        )

    event = Event.objects.create(
        category='invited',
        event_type=request.data.get('event_type', 'Speaking Engagement'),
        title=booking.event_name,
        subtitle=f"With {booking.sheikh.name}" if booking.sheikh else '',
        description=booking.expectations or booking.additional_info or booking.theme or booking.event_name,
        event_date=booking.event_date,
        start_time=booking.start_time,
        end_time=booking.end_time,
        location=booking.event_location,
        status_label=request.data.get('status_label', 'Open for Registration'),
        sheikh=booking.sheikh,
        is_published=True,
    )
    booking.published_event = event
    booking.save(update_fields=['published_event'])

    return Response(EventSerializer(event).data, status=status.HTTP_201_CREATED)
