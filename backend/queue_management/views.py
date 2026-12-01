from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.views import APIView

from accounts.permissions import IsAuthenticatedUser, IsFarmer, IsStaffOrAdmin
from core.exceptions import ValidationException
from core.openapi import api_envelope
from core.pagination import StandardPagination
from core.responses import success_response
from queue_management import services
from queue_management.serializers import (
    BookingCancelSerializer,
    BookingCreateSerializer,
    BookingSerializer,
    QueueSlotActionSerializer,
)


class BookingListCreateView(APIView):
    permission_classes = [IsFarmer]

    @extend_schema(
        tags=['Bookings'],
        summary='List authenticated farmer bookings',
        operation_id='v1_bookings_list',
        parameters=[
            OpenApiParameter('status', str, required=False),
            OpenApiParameter('q', str, required=False),
            OpenApiParameter('ordering', str, required=False),
        ],
        responses={200: BookingSerializer(many=True)},
    )
    def get(self, request):
        status_param = request.query_params.get('status')
        status_list = [s.strip() for s in status_param.split(',') if s.strip()] if status_param else None
        queryset = services.list_my_bookings_queryset(
            request.user,
            status_list=status_list,
            q=request.query_params.get('q'),
            ordering=request.query_params.get('ordering', '-created_at'),
        )
        paginator = StandardPagination()
        page = paginator.paginate_queryset(queryset, request)
        return paginator.get_paginated_response(BookingSerializer(page, many=True).data)

    @extend_schema(
        tags=['Bookings'],
        summary='Book a slot with atomic capacity & token generation',
        operation_id='v1_bookings_create',
        request=BookingCreateSerializer,
        responses={201: api_envelope('BookingCreateEnvelope', BookingSerializer())},
    )
    def post(self, request):
        booking = services.create_booking(request.user, request.data)
        return success_response(
            message='Slot booked successfully.',
            data=booking,
            status_code=status.HTTP_201_CREATED,
        )


class BookingDetailView(APIView):
    permission_classes = [IsAuthenticatedUser]

    @extend_schema(
        tags=['Bookings'],
        summary='Get booking detail',
        operation_id='v1_bookings_detail',
        responses={200: api_envelope('BookingDetailEnvelope', BookingSerializer())},
    )
    def get(self, request, booking_id):
        return success_response(
            message='Booking retrieved successfully.',
            data=services.get_booking(request.user, booking_id),
        )


class BookingCheckInView(APIView):
    permission_classes = [IsAuthenticatedUser]

    @extend_schema(
        tags=['Bookings'],
        summary='Check in confirmed booking to waiting queue',
        operation_id='v1_bookings_check_in',
        request=None,
        responses={200: api_envelope('BookingCheckInEnvelope', BookingSerializer())},
    )
    def post(self, request, booking_id):
        data = services.check_in_booking(booking_id, request.user)
        return success_response(message='Checked in to queue.', data=data)


class BookingCancelView(APIView):
    permission_classes = [IsAuthenticatedUser]

    @extend_schema(
        tags=['Bookings'],
        summary='Cancel booking (subject to cutoff for farmers)',
        operation_id='v1_bookings_cancel',
        request=BookingCancelSerializer,
        responses={200: api_envelope('BookingCancelEnvelope', BookingSerializer())},
    )
    def put(self, request, booking_id):
        data = services.cancel_booking(request.user, booking_id, request.data)
        return success_response(message='Booking cancelled successfully.', data=data)


class QueueStatusView(APIView):
    permission_classes = [IsAuthenticatedUser]

    @extend_schema(
        tags=['Queue'],
        summary='Get live queue snapshot for a slot',
        operation_id='v1_queue_status',
        parameters=[OpenApiParameter('slot_id', int, required=True)],
        responses={200: api_envelope('QueueStatusEnvelope')},
    )
    def get(self, request):
        slot_id = request.query_params.get('slot_id')
        if not slot_id:
            raise ValidationException('slot_id is required.')
        data = services.get_queue_status(slot_id, requesting_user=request.user)
        return success_response(message='Queue status retrieved successfully.', data=data)


class QueueOpenCheckInView(APIView):
    permission_classes = [IsStaffOrAdmin]

    @extend_schema(
        tags=['Queue'],
        summary='Promote confirmed bookings in a slot to waiting',
        operation_id='v1_queue_open_checkin',
        request=QueueSlotActionSerializer,
        responses={200: api_envelope('QueueOpenCheckInEnvelope')},
    )
    def post(self, request):
        serializer = QueueSlotActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = services.open_checkin_window_for_slot(serializer.validated_data['slot_id'], actor=request.user)
        return success_response(message='Check-in window opened.', data=data)


class QueueCallNextView(APIView):
    permission_classes = [IsStaffOrAdmin]

    @extend_schema(
        tags=['Queue'],
        summary='Atomically call next waiting farmer in slot queue',
        operation_id='v1_queue_call_next',
        request=QueueSlotActionSerializer,
        responses={200: api_envelope('QueueCallNextEnvelope', BookingSerializer())},
    )
    def post(self, request):
        serializer = QueueSlotActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = services.call_next(serializer.validated_data['slot_id'], request.user)
        return success_response(message=f"Token {data['token_number']} called.", data=data)


class QueueMarkServingView(APIView):
    permission_classes = [IsStaffOrAdmin]

    @extend_schema(
        tags=['Queue'],
        summary='Mark called booking as serving',
        operation_id='v1_queue_mark_serving',
        request=None,
        responses={200: api_envelope('QueueServingEnvelope', BookingSerializer())},
    )
    def post(self, request, booking_id):
        data = services.mark_serving(booking_id, request.user)
        return success_response(message='Farmer marked as serving.', data=data)


class QueueMarkNoShowView(APIView):
    permission_classes = [IsStaffOrAdmin]

    @extend_schema(
        tags=['Queue'],
        summary='Mark called booking as no-show',
        operation_id='v1_queue_mark_no_show',
        request=None,
        responses={200: api_envelope('QueueNoShowEnvelope', BookingSerializer())},
    )
    def post(self, request, booking_id):
        data = services.mark_no_show(booking_id, request.user)
        return success_response(message='Booking marked as no-show.', data=data)
