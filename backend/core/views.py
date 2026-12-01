from datetime import datetime, time, timedelta
from datetime import timezone as dt_timezone

from django.utils import timezone
from drf_spectacular.utils import OpenApiExample, OpenApiParameter, extend_schema
from pymongo import DESCENDING
from rest_framework import serializers, status
from rest_framework.permissions import AllowAny
from rest_framework.views import APIView

from accounts.permissions import IsAdmin
from core.mongo import Collections, col, escape_regex, get_db, iso_dt, parse_date_obj, str_id
from core.openapi import api_envelope
from core.pagination import paginate_mongo
from core.responses import error_response, success_response


class AuditLogItemSerializer(serializers.Serializer):
    id = serializers.CharField()
    actor_id = serializers.CharField(allow_null=True)
    actor_email = serializers.CharField()
    actor_name = serializers.CharField()
    action = serializers.CharField()
    resource_type = serializers.CharField()
    resource_id = serializers.CharField()
    details = serializers.DictField()
    created_at = serializers.DateTimeField()


def _serialize_audit_logs(docs):
    actor_ids = list({d['actor_id'] for d in docs if d.get('actor_id')})
    actor_map = {}
    if actor_ids:
        for u in col(Collections.USERS).find({'_id': {'$in': actor_ids}}, {'full_name': 1}):
            actor_map[u['_id']] = u.get('full_name', 'System')

    return [
        {
            'id': str_id(item['_id']),
            'actor_id': str_id(item.get('actor_id')),
            'actor_email': item.get('actor_email', ''),
            'actor_name': actor_map.get(item.get('actor_id'), 'System') if item.get('actor_id') else 'System',
            'action': item['action'],
            'resource_type': item['resource_type'],
            'resource_id': item['resource_id'],
            'details': item.get('details', {}),
            'created_at': iso_dt(item['created_at']),
        }
        for item in docs
    ]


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
        summary='MongoDB database health check',
        operation_id='v1_db_health_check',
        responses={200: api_envelope('DbHealthEnvelope')},
    )
    def get(self, request):
        try:
            db = get_db()
            db.command('ping')
        except Exception:
            return error_response(
                message='Database is not reachable.',
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        return success_response(
            message='MongoDB connection successful.',
            data={'status': 'connected', 'engine': 'mongodb', 'database': db.name},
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
        query = {}
        action = request.query_params.get('action')
        resource_type = request.query_params.get('resource_type')
        q = request.query_params.get('q')
        date_from = request.query_params.get('date_from')
        date_to = request.query_params.get('date_to')

        if action:
            query['action'] = action
        if resource_type:
            query['resource_type'] = resource_type
        if q:
            rx = {'$regex': escape_regex(q), '$options': 'i'}
            query['$or'] = [{'actor_email': rx}, {'resource_id': rx}]

        created_range = {}
        tz = timezone.get_current_timezone()
        if date_from:
            d_from = parse_date_obj(date_from)
            start_dt = timezone.make_aware(datetime.combine(d_from, time.min), tz).astimezone(dt_timezone.utc)
            created_range['$gte'] = start_dt
        if date_to:
            d_to = parse_date_obj(date_to)
            end_dt = timezone.make_aware(datetime.combine(d_to + timedelta(days=1), time.min), tz).astimezone(dt_timezone.utc)
            created_range['$lt'] = end_dt
        if created_range:
            query['created_at'] = created_range

        return paginate_mongo(
            col(Collections.AUDIT_LOGS),
            query,
            [('created_at', DESCENDING), ('_id', DESCENDING)],
            request,
            _serialize_audit_logs,
        )
