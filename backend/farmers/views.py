from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.views import APIView

from accounts.permissions import IsAdmin, IsFarmer, IsStaffOrAdmin
from core.openapi import api_envelope
from core.pagination import StandardPagination
from core.responses import success_response
from farmers import dashboard_service, reports_service, services, staff_dashboard_service
from farmers.serializers import FarmerProfileSerializer, FarmerProfileUpdateSerializer


class ProfileView(APIView):
    permission_classes = [IsFarmer]

    @extend_schema(
        tags=['Farmers'],
        summary='Get authenticated farmer profile',
        operation_id='v1_farmers_profile_get',
        responses={200: api_envelope('FarmerProfileEnvelope', FarmerProfileSerializer())},
    )
    def get(self, request):
        return success_response(
            message='Profile retrieved successfully.',
            data=services.get_profile(request.user),
        )

    @extend_schema(
        tags=['Farmers'],
        summary='Update authenticated farmer profile',
        operation_id='v1_farmers_profile_update',
        request=FarmerProfileUpdateSerializer,
        responses={200: api_envelope('FarmerProfileUpdateEnvelope', FarmerProfileSerializer())},
    )
    def put(self, request):
        return success_response(
            message='Profile updated successfully.',
            data=services.update_profile(request.user, request.data),
        )


class DashboardView(APIView):
    permission_classes = [IsFarmer]

    @extend_schema(
        tags=['Farmers'],
        summary='Farmer dashboard aggregate payload',
        operation_id='v1_farmers_dashboard',
        responses={200: api_envelope('FarmerDashboardEnvelope')},
    )
    def get(self, request):
        return success_response(
            message='Dashboard data retrieved successfully.',
            data=dashboard_service.get_dashboard(request.user),
        )


class StaffDashboardView(APIView):
    permission_classes = [IsStaffOrAdmin]

    @extend_schema(
        tags=['Staff & Admin'],
        summary='Staff operational dashboard (centre-scoped)',
        operation_id='v1_staff_dashboard',
        responses={200: api_envelope('StaffDashboardEnvelope')},
    )
    def get(self, request):
        return success_response(
            message='Staff dashboard data retrieved.',
            data=staff_dashboard_service.get_staff_dashboard(request.user),
        )


class FarmerDirectoryView(APIView):
    permission_classes = [IsStaffOrAdmin]

    @extend_schema(
        tags=['Staff & Admin'],
        summary='Searchable and filterable farmer directory',
        operation_id='v1_farmers_directory_list',
        parameters=[
            OpenApiParameter('q', str, required=False),
            OpenApiParameter('district', str, required=False),
            OpenApiParameter('village', str, required=False),
            OpenApiParameter('ordering', str, required=False),
            OpenApiParameter('page', int, required=False),
            OpenApiParameter('page_size', int, required=False),
        ],
        responses={200: FarmerProfileSerializer(many=True)},
    )
    def get(self, request):
        queryset = staff_dashboard_service.list_farmers_queryset(
            keyword=request.query_params.get('q'),
            district=request.query_params.get('district'),
            village=request.query_params.get('village'),
            ordering=request.query_params.get('ordering', 'user__full_name'),
        )
        paginator = StandardPagination()
        page = paginator.paginate_queryset(queryset, request)
        return paginator.get_paginated_response(FarmerProfileSerializer(page, many=True).data)


class FarmerDetailView(APIView):
    permission_classes = [IsStaffOrAdmin]

    @extend_schema(
        tags=['Staff & Admin'],
        summary='Get farmer detail with booking/procurement/payment history',
        operation_id='v1_farmers_directory_detail',
        responses={200: api_envelope('FarmerDetailEnvelope')},
    )
    def get(self, request, farmer_id):
        return success_response(
            message='Farmer details retrieved.',
            data=staff_dashboard_service.get_farmer_detail(farmer_id, request.user),
        )


class SystemReportView(APIView):
    permission_classes = [IsAdmin]

    @extend_schema(
        tags=['Admin Analytics'],
        summary='Cross-centre analytics and aggregations (Admin)',
        operation_id='v1_admin_reports',
        parameters=[
            OpenApiParameter('date_from', str, required=False),
            OpenApiParameter('date_to', str, required=False),
            OpenApiParameter('centre_id', int, required=False),
        ],
        responses={200: api_envelope('SystemReportEnvelope')},
    )
    def get(self, request):
        data = reports_service.get_system_report(
            date_from=request.query_params.get('date_from'),
            date_to=request.query_params.get('date_to'),
            centre_id=request.query_params.get('centre_id'),
        )
        return success_response(message='System report generated.', data=data)


class SystemReportExportCSVView(APIView):
    permission_classes = [IsAdmin]

    @extend_schema(
        tags=['Admin Analytics'],
        summary='Export analytics report as CSV (Admin)',
        operation_id='v1_admin_reports_export_csv',
        parameters=[
            OpenApiParameter('report_type', str, required=False),
            OpenApiParameter('date_from', str, required=False),
            OpenApiParameter('date_to', str, required=False),
            OpenApiParameter('centre_id', int, required=False),
        ],
        responses={200: {'type': 'string', 'format': 'binary'}},
    )
    def get(self, request):
        return reports_service.export_report_csv_response(
            report_type=request.query_params.get('report_type', 'centre_performance'),
            date_from=request.query_params.get('date_from'),
            date_to=request.query_params.get('date_to'),
            centre_id=request.query_params.get('centre_id'),
        )
