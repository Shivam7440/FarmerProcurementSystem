from django.db import connection
from django.db.models import Q
from drf_spectacular.utils import OpenApiExample, OpenApiParameter, extend_schema
from rest_framework import serializers, status
from rest_framework.permissions import AllowAny
from rest_framework.views import APIView

from accounts.permissions import IsAdmin
from core.models import AuditLog
from core.openapi import api_envelope
from core.pagination import StandardPagination
from core.responses import error_response, success_response


class AuditLogItemSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    actor_id = serializers.IntegerField(allow_null=True)
    actor_email = serializers.CharField()
    actor_name = serializers.CharField()
    action = serializers.CharField()
    resource_type = serializers.CharField()
    resource_id = serializers.CharField()
    details = serializers.DictField()
    created_at = serializers.DateTimeField()


class HealthView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(
        tags=['Health'],
        summary='API health check',
        operation_id='v1_health_check',
        responses={200: api_envelope('HealthEnvelope')},
        examples=[
            OpenApiExample(
                'Healthy',
                value={'success': True, 'message': 'Service is healthy.', 'data': {'service': 'farmer-procurement-backend', 'status': 'running'}},
                response_only=True,
            )
        ],
    )
    def get(self, request):
        return success_response(
            message='Service is healthy.',
            data={'service': 'farmer-procurement-backend', 'status': 'running'},
        )


class DatabaseHealthView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(
        tags=['Health'],
        summary='PostgreSQL database health check',
        operation_id='v1_db_health_check',
        responses={200: api_envelope('DbHealthEnvelope')},
    )
    def get(self, request):
        try:
            with connection.cursor() as cursor:
                cursor.execute('SELECT 1')
                cursor.fetchone()
        except Exception:
            return error_response(
                message='Database is not reachable.',
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        return success_response(
            message='PostgreSQL connection successful.',
            data={'status': 'connected', 'engine': connection.vendor},
        )


class AuditLogListView(APIView):
    permission_classes = [IsAdmin]

    @extend_schema(
        tags=['Audit Logs'],
        summary='List system audit logs (Admin)',
        operation_id='v1_audit_logs_list',
        parameters=[
            OpenApiParameter('action', str, required=False),
            OpenApiParameter('resource_type', str, required=False),
            OpenApiParameter('q', str, required=False),
            OpenApiParameter('date_from', str, required=False),
            OpenApiParameter('date_to', str, required=False),
            OpenApiParameter('page', int, required=False),
            OpenApiParameter('page_size', int, required=False),
        ],
        responses={200: AuditLogItemSerializer(many=True)},
    )
    def get(self, request):
        queryset = AuditLog.objects.select_related('actor').all()

        action = request.query_params.get('action')
        resource_type = request.query_params.get('resource_type')
        q = request.query_params.get('q')
        date_from = request.query_params.get('date_from')
        date_to = request.query_params.get('date_to')

        if action:
            queryset = queryset.filter(action=action)
        if resource_type:
            queryset = queryset.filter(resource_type=resource_type)
        if q:
            queryset = queryset.filter(Q(actor_email__icontains=q) | Q(resource_id__icontains=q))
        if date_from:
            queryset = queryset.filter(created_at__date__gte=date_from)
        if date_to:
            queryset = queryset.filter(created_at__date__lte=date_to)

        paginator = StandardPagination()
        page = paginator.paginate_queryset(queryset, request)
        results = [
            {
                'id': item.id,
                'actor_id': item.actor_id,
                'actor_email': item.actor_email,
                'actor_name': item.actor.full_name if item.actor else 'System',
                'action': item.action,
                'resource_type': item.resource_type,
                'resource_id': item.resource_id,
                'details': item.details,
                'created_at': item.created_at.isoformat(),
            }
            for item in page
        ]
        return paginator.get_paginated_response(results)
