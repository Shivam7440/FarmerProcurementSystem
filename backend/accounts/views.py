from drf_spectacular.utils import OpenApiExample, OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.views import APIView

from accounts import services
from accounts.permissions import IsAdmin, IsAuthenticatedUser
from accounts.serializers import (
    ChangePasswordSerializer,
    LoginSerializer,
    RefreshSerializer,
    RegisterSerializer,
    StaffCentreAssignSerializer,
    StaffCreateSerializer,
    UserSerializer,
    UserStatusSerializer,
)
from accounts.throttles import LoginRateThrottle, RegisterRateThrottle
from core.constants import Roles
from core.openapi import api_envelope
from core.pagination import StandardPagination
from core.responses import success_response


class RegisterView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [RegisterRateThrottle]

    @extend_schema(
        tags=['Auth'],
        summary='Register a new farmer account',
        operation_id='v1_auth_register',
        request=RegisterSerializer,
        responses={201: api_envelope('RegisterEnvelope')},
        examples=[
            OpenApiExample(
                'Farmer Registration',
                value={
                    'full_name': 'Harpreet Singh',
                    'email': 'harpreet@example.com',
                    'phone': '9876543210',
                    'password': 'Password123',
                    'village': 'Sahnewal',
                    'district': 'Ludhiana',
                    'state': 'Punjab',
                    'address': 'Ward 4, Near Mandi Gate',
                },
                request_only=True,
            )
        ],
    )
    def post(self, request):
        result = services.register_farmer(request.data)
        return success_response(
            message='Registration successful. Welcome aboard!',
            data=result,
            status_code=status.HTTP_201_CREATED,
        )


class LoginView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [LoginRateThrottle]

    @extend_schema(
        tags=['Auth'],
        summary='Login with email or phone',
        operation_id='v1_auth_login',
        request=LoginSerializer,
        responses={200: api_envelope('LoginEnvelope')},
    )
    def post(self, request):
        result = services.login_user(request.data)
        return success_response(
            message=f"Welcome back, {result['user']['full_name']}!",
            data=result,
        )


class StaffLoginView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [LoginRateThrottle]

    @extend_schema(
        tags=['Auth'],
        summary='Staff and Admin login',
        operation_id='v1_auth_staff_login',
        request=LoginSerializer,
        responses={200: api_envelope('StaffLoginEnvelope')},
    )
    def post(self, request):
        result = services.login_user(request.data, allowed_roles=[Roles.STAFF, Roles.ADMIN])
        return success_response(
            message=f"Welcome back, {result['user']['full_name']}!",
            data=result,
        )


class RefreshTokenView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(
        tags=['Auth'],
        summary='Rotate refresh token',
        operation_id='v1_auth_refresh',
        request=RefreshSerializer,
        responses={200: api_envelope('RefreshEnvelope')},
    )
    def post(self, request):
        result = services.refresh_session(request.data.get('refresh'))
        return success_response(message='Session refreshed.', data=result)


class LogoutView(APIView):
    permission_classes = [IsAuthenticatedUser]

    @extend_schema(
        tags=['Auth'],
        summary='Blacklist refresh token and logout',
        operation_id='v1_auth_logout',
        request=RefreshSerializer,
        responses={200: api_envelope('LogoutEnvelope')},
    )
    def post(self, request):
        services.logout_user(request.data.get('refresh'))
        return success_response(message='You have been logged out successfully.')


class CurrentUserView(APIView):
    permission_classes = [IsAuthenticatedUser]

    @extend_schema(
        tags=['Auth'],
        summary='Get authenticated user profile',
        operation_id='v1_auth_me',
        responses={200: api_envelope('MeEnvelope', UserSerializer())},
    )
    def get(self, request):
        return success_response(
            message='User profile retrieved.',
            data=services.serialize_user(request.user),
        )


class ChangePasswordView(APIView):
    permission_classes = [IsAuthenticatedUser]

    @extend_schema(
        tags=['Auth'],
        summary='Change current user password',
        operation_id='v1_auth_change_password',
        request=ChangePasswordSerializer,
        responses={200: api_envelope('ChangePasswordEnvelope')},
    )
    def put(self, request):
        services.change_password(request.user, request.data)
        return success_response(message='Password updated successfully.')


class AdminUserListView(APIView):
    permission_classes = [IsAdmin]

    @extend_schema(
        tags=['Admin Users'],
        summary='List all system users (Admin)',
        operation_id='v1_admin_users_list',
        parameters=[
            OpenApiParameter('role', str, required=False),
            OpenApiParameter('is_active', bool, required=False),
            OpenApiParameter('q', str, required=False),
            OpenApiParameter('ordering', str, required=False),
            OpenApiParameter('page', int, required=False),
            OpenApiParameter('page_size', int, required=False),
        ],
        responses={200: UserSerializer(many=True)},
    )
    def get(self, request):
        is_active_param = request.query_params.get('is_active')
        is_active = None
        if is_active_param is not None and is_active_param != '':
            is_active = is_active_param.lower() == 'true'

        queryset = services.list_users_queryset(
            role=request.query_params.get('role'),
            is_active=is_active,
            keyword=request.query_params.get('q'),
            ordering=request.query_params.get('ordering', '-created_at'),
        )
        paginator = StandardPagination()
        page = paginator.paginate_queryset(queryset, request)
        return paginator.get_paginated_response(UserSerializer(page, many=True).data)


class AdminUserDetailView(APIView):
    permission_classes = [IsAdmin]

    @extend_schema(
        tags=['Admin Users'],
        summary='Get user detail (Admin)',
        operation_id='v1_admin_users_detail',
        responses={200: api_envelope('UserDetailEnvelope', UserSerializer())},
    )
    def get(self, request, user_id):
        data = services.get_user_detail(user_id)
        return success_response(message='User details retrieved.', data=data)


class AdminUserStatusView(APIView):
    permission_classes = [IsAdmin]

    @extend_schema(
        tags=['Admin Users'],
        summary='Activate or deactivate user account (Admin)',
        operation_id='v1_admin_users_status',
        request=UserStatusSerializer,
        responses={200: api_envelope('UserStatusEnvelope', UserSerializer())},
    )
    def put(self, request, user_id):
        data = services.set_user_status(user_id, request.data, request.user)
        return success_response(message='User status updated.', data=data)


class AdminStaffCreateView(APIView):
    permission_classes = [IsAdmin]

    @extend_schema(
        tags=['Admin Users'],
        summary='Create staff or admin account (Admin)',
        operation_id='v1_admin_staff_create',
        request=StaffCreateSerializer,
        responses={201: api_envelope('StaffCreateEnvelope', UserSerializer())},
    )
    def post(self, request):
        data = services.create_privileged_user(request.data, actor=request.user)
        return success_response(
            message='Staff account created successfully.',
            data=data,
            status_code=status.HTTP_201_CREATED,
        )


class AdminStaffCentreAssignView(APIView):
    permission_classes = [IsAdmin]

    @extend_schema(
        tags=['Admin Users'],
        summary='Assign centres to staff member (Admin)',
        operation_id='v1_admin_staff_centres',
        request=StaffCentreAssignSerializer,
        responses={200: api_envelope('StaffCentreAssignEnvelope', UserSerializer())},
    )
    def put(self, request, user_id):
        data = services.assign_staff_centres(user_id, request.data, request.user)
        return success_response(message='Staff centre assignment updated.', data=data)
