from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.views import APIView

from accounts.permissions import IsAuthenticatedUser
from core.openapi import api_envelope
from core.pagination import StandardPagination
from core.responses import success_response
from notifications import services
from notifications.serializers import NotificationSerializer


class NotificationListView(APIView):
    permission_classes = [IsAuthenticatedUser]

    @extend_schema(
        tags=['Notifications'],
        summary='List current user notifications',
        operation_id='v1_notifications_list',
        parameters=[
            OpenApiParameter('unread_only', bool, required=False),
            OpenApiParameter('page', int, required=False),
            OpenApiParameter('page_size', int, required=False),
        ],
        responses={200: NotificationSerializer(many=True)},
    )
    def get(self, request):
        unread_only = request.query_params.get('unread_only', '').lower() == 'true'
        queryset = services.list_notifications_queryset(request.user, unread_only=unread_only)
        paginator = StandardPagination()
        page = paginator.paginate_queryset(queryset, request)
        data = paginator.get_paginated_response(NotificationSerializer(page, many=True).data).data
        data['unread_count'] = services.get_unread_count(request.user.id)
        return success_response(message='Notifications retrieved.', data=data)


class NotificationReadView(APIView):
    permission_classes = [IsAuthenticatedUser]

    @extend_schema(
        tags=['Notifications'],
        summary='Mark one notification as read',
        operation_id='v1_notifications_read',
        request=None,
        responses={200: api_envelope('NotificationReadEnvelope', NotificationSerializer())},
    )
    def put(self, request, notification_id):
        data = services.mark_as_read(request.user, notification_id)
        return success_response(message='Notification marked as read.', data=data)


class NotificationReadAllView(APIView):
    permission_classes = [IsAuthenticatedUser]

    @extend_schema(
        tags=['Notifications'],
        summary='Mark all notifications as read',
        operation_id='v1_notifications_read_all',
        request=None,
        responses={200: api_envelope('NotificationReadAllEnvelope')},
    )
    def put(self, request):
        data = services.mark_all_as_read(request.user)
        return success_response(message='All notifications marked as read.', data=data)
