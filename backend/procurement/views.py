from drf_spectacular.utils import OpenApiParameter, extend_schema, inline_serializer
from rest_framework import serializers, status
from rest_framework.views import APIView

from accounts.permissions import IsAdmin, IsAuthenticatedUser, IsStaffOrAdmin
from core.exceptions import ValidationException
from core.openapi import api_envelope
from core.pagination import StandardPagination
from core.responses import success_response
from procurement import services
from procurement.serializers import (
    CentreCreateSerializer,
    CentreUpdateSerializer,
    CropPriceCreateSerializer,
    CropPriceSerializer,
    ProcurementCentreSerializer,
    ProcurementCreateSerializer,
    ProcurementSerializer,
    SlotCreateSerializer,
    SlotSerializer,
    SlotUpdateSerializer,
)

StatusToggleSerializer = inline_serializer('StatusToggleRequest', fields={'is_active': serializers.BooleanField()})


class CentreListCreateView(APIView):
    def get_permissions(self):
        if self.request.method == 'POST':
            return [IsAdmin()]
        return [IsAuthenticatedUser()]

    @extend_schema(
        tags=['Centres'],
        summary='List procurement centres',
        operation_id='v1_centres_list',
        parameters=[
            OpenApiParameter('q', str, required=False),
            OpenApiParameter('is_active', bool, required=False),
            OpenApiParameter('district', str, required=False),
            OpenApiParameter('ordering', str, required=False),
        ],
        responses={200: ProcurementCentreSerializer(many=True)},
    )
    def get(self, request):
        is_active_param = request.query_params.get('is_active')
        is_active = None
        if is_active_param is not None and is_active_param != '':
            is_active = is_active_param.lower() == 'true'

        queryset = services.list_centres_queryset(
            keyword=request.query_params.get('q'),
            is_active=is_active,
            district=request.query_params.get('district'),
            ordering=request.query_params.get('ordering', 'name'),
        )
        paginator = StandardPagination()
        page = paginator.paginate_queryset(queryset, request)
        return paginator.get_paginated_response(ProcurementCentreSerializer(page, many=True).data)

    @extend_schema(
        tags=['Centres'],
        summary='Create procurement centre (Admin)',
        operation_id='v1_centres_create',
        request=CentreCreateSerializer,
        responses={201: api_envelope('CentreCreateEnvelope', ProcurementCentreSerializer())},
    )
    def post(self, request):
        centre = services.create_centre(request.data, request.user)
        return success_response(
            message='Procurement centre created successfully.',
            data=centre,
            status_code=status.HTTP_201_CREATED,
        )


class CentreActiveListView(APIView):
    permission_classes = [IsAuthenticatedUser]

    @extend_schema(
        tags=['Centres'],
        summary='List active centres',
        operation_id='v1_centres_active',
        responses={200: api_envelope('ActiveCentresEnvelope')},
    )
    def get(self, request):
        return success_response(
            message='Active centres retrieved successfully.',
            data={'centres': services.get_active_centres()},
        )


class CentreDetailView(APIView):
    def get_permissions(self):
        if self.request.method == 'GET':
            return [IsAuthenticatedUser()]
        if self.request.method == 'DELETE':
            return [IsAdmin()]
        return [IsStaffOrAdmin()]

    @extend_schema(
        tags=['Centres'],
        summary='Get procurement centre detail',
        operation_id='v1_centres_detail',
        responses={200: api_envelope('CentreDetailEnvelope', ProcurementCentreSerializer())},
    )
    def get(self, request, centre_id):
        return success_response(message='Centre retrieved successfully.', data=services.get_centre(centre_id))

    @extend_schema(
        tags=['Centres'],
        summary='Update procurement centre (Admin or assigned Staff)',
        operation_id='v1_centres_update',
        request=CentreUpdateSerializer,
        responses={200: api_envelope('CentreUpdateEnvelope', ProcurementCentreSerializer())},
    )
    def put(self, request, centre_id):
        return success_response(
            message='Centre updated successfully.',
            data=services.update_centre(centre_id, request.data, request.user),
        )

    @extend_schema(
        tags=['Centres'],
        summary='Delete procurement centre (Admin)',
        operation_id='v1_centres_delete',
        responses={200: api_envelope('CentreDeleteEnvelope')},
    )
    def delete(self, request, centre_id):
        services.delete_centre(centre_id, request.user)
        return success_response(message='Centre deleted successfully.')


class CentreStatusView(APIView):
    permission_classes = [IsStaffOrAdmin]

    @extend_schema(
        tags=['Centres'],
        summary='Toggle procurement centre status',
        operation_id='v1_centres_status',
        request=StatusToggleSerializer,
        responses={200: api_envelope('CentreStatusEnvelope', ProcurementCentreSerializer())},
    )
    def put(self, request, centre_id):
        if 'is_active' not in request.data:
            raise ValidationException('is_active is required.')
        data = services.set_centre_status(centre_id, request.data['is_active'], request.user)
        return success_response(message='Centre status updated.', data=data)


class SlotListCreateView(APIView):
    permission_classes = [IsStaffOrAdmin]

    @extend_schema(
        tags=['Slots'],
        summary='List procurement slots (Staff/Admin)',
        operation_id='v1_slots_list',
        parameters=[
            OpenApiParameter('centre_id', int, required=False),
            OpenApiParameter('date_from', str, required=False),
            OpenApiParameter('date_to', str, required=False),
            OpenApiParameter('status', str, required=False),
            OpenApiParameter('ordering', str, required=False),
        ],
        responses={200: SlotSerializer(many=True)},
    )
    def get(self, request):
        queryset = services.list_slots_queryset(
            user=request.user,
            centre_id=request.query_params.get('centre_id'),
            date_from=request.query_params.get('date_from'),
            date_to=request.query_params.get('date_to'),
            status_filter=request.query_params.get('status'),
            ordering=request.query_params.get('ordering', 'date'),
        )
        paginator = StandardPagination()
        page = paginator.paginate_queryset(queryset, request)
        return paginator.get_paginated_response(SlotSerializer(page, many=True).data)

    @extend_schema(
        tags=['Slots'],
        summary='Create procurement slot (overlap-checked)',
        operation_id='v1_slots_create',
        request=SlotCreateSerializer,
        responses={201: api_envelope('SlotCreateEnvelope', SlotSerializer())},
    )
    def post(self, request):
        slot = services.create_slot(request.data, request.user)
        return success_response(
            message='Slot created successfully.',
            data=slot,
            status_code=status.HTTP_201_CREATED,
        )


class SlotAvailableView(APIView):
    permission_classes = [IsAuthenticatedUser]

    @extend_schema(
        tags=['Slots'],
        summary='Browse available slots by centre',
        operation_id='v1_slots_available',
        parameters=[
            OpenApiParameter('centre_id', int, required=True),
            OpenApiParameter('date', str, required=False),
        ],
        responses={200: api_envelope('SlotAvailableEnvelope')},
    )
    def get(self, request):
        centre_id = request.query_params.get('centre_id')
        if not centre_id:
            raise ValidationException('centre_id is required.')
        data = services.get_available_slots(centre_id, target_date=request.query_params.get('date'))
        return success_response(message='Available slots retrieved successfully.', data=data)


class SlotDetailView(APIView):
    permission_classes = [IsStaffOrAdmin]

    @extend_schema(
        tags=['Slots'],
        summary='Update slot',
        operation_id='v1_slots_update',
        request=SlotUpdateSerializer,
        responses={200: api_envelope('SlotUpdateEnvelope', SlotSerializer())},
    )
    def put(self, request, slot_id):
        data = services.update_slot(slot_id, request.data, request.user)
        return success_response(message='Slot updated successfully.', data=data)

    @extend_schema(
        tags=['Slots'],
        summary='Delete slot (unbooked only)',
        operation_id='v1_slots_delete',
        responses={200: api_envelope('SlotDeleteEnvelope')},
    )
    def delete(self, request, slot_id):
        services.delete_slot(slot_id, request.user)
        return success_response(message='Slot deleted successfully.')


class SlotStatusView(APIView):
    permission_classes = [IsStaffOrAdmin]

    @extend_schema(
        tags=['Slots'],
        summary='Toggle slot active status',
        operation_id='v1_slots_status',
        request=StatusToggleSerializer,
        responses={200: api_envelope('SlotStatusEnvelope', SlotSerializer())},
    )
    def put(self, request, slot_id):
        if 'is_active' not in request.data:
            raise ValidationException('is_active is required.')
        data = services.set_slot_status(slot_id, request.data['is_active'], request.user)
        return success_response(message='Slot status updated.', data=data)


class CropPriceListCreateView(APIView):
    def get_permissions(self):
        if self.request.method == 'POST':
            return [IsAdmin()]
        return [IsAuthenticatedUser()]

    @extend_schema(
        tags=['Crop Prices'],
        summary='List crop price history',
        operation_id='v1_crop_prices_list',
        parameters=[OpenApiParameter('crop_name', str, required=False)],
        responses={200: CropPriceSerializer(many=True)},
    )
    def get(self, request):
        queryset = services.list_crop_prices_queryset(crop_name=request.query_params.get('crop_name'))
        paginator = StandardPagination()
        page = paginator.paginate_queryset(queryset, request)
        return paginator.get_paginated_response(CropPriceSerializer(page, many=True).data)

    @extend_schema(
        tags=['Crop Prices'],
        summary='Create crop price entry (Admin)',
        operation_id='v1_crop_prices_create',
        request=CropPriceCreateSerializer,
        responses={201: api_envelope('CropPriceCreateEnvelope', CropPriceSerializer())},
    )
    def post(self, request):
        data = services.create_crop_price(request.data, request.user)
        return success_response(
            message='Crop price saved successfully.',
            data=data,
            status_code=status.HTTP_201_CREATED,
        )


class CropPriceCurrentView(APIView):
    permission_classes = [IsAuthenticatedUser]

    @extend_schema(
        tags=['Crop Prices'],
        summary='Get current effective reference crop prices',
        operation_id='v1_crop_prices_current',
        responses={200: api_envelope('CropPriceCurrentEnvelope')},
    )
    def get(self, request):
        return success_response(
            message='Current crop prices retrieved.',
            data={'prices': services.get_current_crop_prices()},
        )


class ProcurementListCreateView(APIView):
    def get_permissions(self):
        if self.request.method == 'POST':
            return [IsStaffOrAdmin()]
        return [IsAuthenticatedUser()]

    @extend_schema(
        tags=['Procurement'],
        summary='List procurement records',
        operation_id='v1_procurement_list',
        parameters=[
            OpenApiParameter('centre_id', int, required=False),
            OpenApiParameter('farmer_id', int, required=False),
            OpenApiParameter('payment_status', str, required=False),
            OpenApiParameter('crop_name', str, required=False),
            OpenApiParameter('date_from', str, required=False),
            OpenApiParameter('date_to', str, required=False),
            OpenApiParameter('q', str, required=False),
            OpenApiParameter('ordering', str, required=False),
        ],
        responses={200: ProcurementSerializer(many=True)},
    )
    def get(self, request):
        queryset = services.list_procurements_queryset(
            user=request.user,
            centre_id=request.query_params.get('centre_id'),
            farmer_id=request.query_params.get('farmer_id'),
            payment_status=request.query_params.get('payment_status'),
            crop_name=request.query_params.get('crop_name'),
            date_from=request.query_params.get('date_from'),
            date_to=request.query_params.get('date_to'),
            q=request.query_params.get('q'),
            ordering=request.query_params.get('ordering', '-procurement_date'),
        )
        paginator = StandardPagination()
        page = paginator.paginate_queryset(queryset, request)
        return paginator.get_paginated_response(ProcurementSerializer(page, many=True).data)

    @extend_schema(
        tags=['Procurement'],
        summary='Record procurement and complete booking',
        operation_id='v1_procurement_create',
        request=ProcurementCreateSerializer,
        responses={201: api_envelope('ProcurementCreateEnvelope', ProcurementSerializer())},
    )
    def post(self, request):
        procurement = services.create_procurement(request.data, request.user)
        return success_response(
            message='Procurement recorded and booking completed.',
            data=procurement,
            status_code=status.HTTP_201_CREATED,
        )


class ProcurementDetailView(APIView):
    permission_classes = [IsAuthenticatedUser]

    @extend_schema(
        tags=['Procurement'],
        summary='Get procurement record detail',
        operation_id='v1_procurement_detail',
        responses={200: api_envelope('ProcurementDetailEnvelope', ProcurementSerializer())},
    )
    def get(self, request, procurement_id):
        return success_response(
            message='Procurement record retrieved.',
            data=services.get_procurement(procurement_id, request.user),
        )


class ProcurementByBookingView(APIView):
    permission_classes = [IsAuthenticatedUser]

    @extend_schema(
        tags=['Procurement'],
        summary='Lookup procurement by booking ID',
        operation_id='v1_procurement_by_booking',
        responses={200: api_envelope('ProcurementByBookingEnvelope')},
    )
    def get(self, request, booking_id):
        data = services.get_procurement_by_booking(booking_id, request.user)
        return success_response(message='Procurement lookup complete.', data={'procurement': data})


class ProcurementReceiptView(APIView):
    permission_classes = [IsAuthenticatedUser]

    @extend_schema(
        tags=['Procurement'],
        summary='Get printable procurement receipt data',
        operation_id='v1_procurement_receipt',
        responses={200: api_envelope('ProcurementReceiptEnvelope')},
    )
    def get(self, request, procurement_id):
        data = services.get_receipt_data(procurement_id, request.user)
        return success_response(message='Receipt retrieved.', data=data)


class ProcurementExportCSVView(APIView):
    permission_classes = [IsStaffOrAdmin]

    @extend_schema(
        tags=['Procurement'],
        summary='Export procurement records as CSV',
        operation_id='v1_procurement_export_csv',
        responses={200: {'type': 'string', 'format': 'binary'}},
    )
    def get(self, request):
        return services.export_procurements_csv_response(
            user=request.user,
            centre_id=request.query_params.get('centre_id'),
            farmer_id=request.query_params.get('farmer_id'),
            payment_status=request.query_params.get('payment_status'),
            crop_name=request.query_params.get('crop_name'),
            date_from=request.query_params.get('date_from'),
            date_to=request.query_params.get('date_to'),
            q=request.query_params.get('q'),
        )
