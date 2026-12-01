from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.views import APIView

from accounts.permissions import IsAuthenticatedUser, IsFarmer, IsStaffOrAdmin
from core.openapi import api_envelope
from core.pagination import StandardPagination
from core.responses import success_response
from payments import services
from payments.serializers import PaymentCreateSerializer, PaymentEntrySerializer


class PaymentListCreateView(APIView):
    def get_permissions(self):
        if self.request.method == 'POST':
            return [IsStaffOrAdmin()]
        return [IsAuthenticatedUser()]

    @extend_schema(
        tags=['Payments'],
        summary='List payment entries',
        operation_id='v1_payments_list',
        parameters=[
            OpenApiParameter('centre_id', int, required=False),
            OpenApiParameter('procurement_id', int, required=False),
            OpenApiParameter('status', str, required=False),
            OpenApiParameter('payment_method', str, required=False),
            OpenApiParameter('q', str, required=False),
            OpenApiParameter('ordering', str, required=False),
            OpenApiParameter('page', int, required=False),
            OpenApiParameter('page_size', int, required=False),
        ],
        responses={200: PaymentEntrySerializer(many=True)},
    )
    def get(self, request):
        queryset = services.list_payments_queryset(
            user=request.user,
            centre_id=request.query_params.get('centre_id'),
            procurement_id=request.query_params.get('procurement_id'),
            status_filter=request.query_params.get('status'),
            payment_method=request.query_params.get('payment_method'),
            q=request.query_params.get('q'),
            ordering=request.query_params.get('ordering', '-payment_date'),
        )
        paginator = StandardPagination()
        page = paginator.paginate_queryset(queryset, request)
        return paginator.get_paginated_response(PaymentEntrySerializer(page, many=True).data)

    @extend_schema(
        tags=['Payments'],
        summary='Record an installment payment (record-keeping only)',
        operation_id='v1_payments_create',
        request=PaymentCreateSerializer,
        responses={201: api_envelope('PaymentCreateEnvelope', PaymentEntrySerializer())},
    )
    def post(self, request):
        idempotency_header = request.headers.get('Idempotency-Key')
        data = services.record_payment_entry(request.data, request.user, header_idempotency_key=idempotency_header)
        return success_response(
            message='Payment entry recorded (record-keeping only).',
            data=data,
            status_code=status.HTTP_201_CREATED,
        )


class PaymentDetailView(APIView):
    permission_classes = [IsAuthenticatedUser]

    @extend_schema(
        tags=['Payments'],
        summary='Get payment entry detail',
        operation_id='v1_payments_detail',
        responses={200: api_envelope('PaymentDetailEnvelope', PaymentEntrySerializer())},
    )
    def get(self, request, payment_id):
        return success_response(
            message='Payment entry retrieved.',
            data=services.get_payment_entry(payment_id, request.user),
        )


class MyPaymentsView(APIView):
    permission_classes = [IsFarmer]

    @extend_schema(
        tags=['Payments'],
        summary='List farmer own payment entries',
        operation_id='v1_payments_my',
        responses={200: PaymentEntrySerializer(many=True)},
    )
    def get(self, request):
        queryset = services.list_payments_queryset(
            user=request.user,
            status_filter=request.query_params.get('status'),
            ordering=request.query_params.get('ordering', '-payment_date'),
        )
        paginator = StandardPagination()
        page = paginator.paginate_queryset(queryset, request)
        return paginator.get_paginated_response(PaymentEntrySerializer(page, many=True).data)


class PaymentExportCSVView(APIView):
    permission_classes = [IsStaffOrAdmin]

    @extend_schema(
        tags=['Payments'],
        summary='Export payment entries as CSV',
        operation_id='v1_payments_export_csv',
        responses={200: {'type': 'string', 'format': 'binary'}},
    )
    def get(self, request):
        return services.export_payments_csv_response(
            user=request.user,
            centre_id=request.query_params.get('centre_id'),
            status_filter=request.query_params.get('status'),
            payment_method=request.query_params.get('payment_method'),
            q=request.query_params.get('q'),
        )
