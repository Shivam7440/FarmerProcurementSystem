from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from accounts.models import FarmerProfile, StaffProfile, User
from accounts.serializers import (
    ChangePasswordSerializer,
    LoginSerializer,
    RegisterSerializer,
    StaffCentreAssignSerializer,
    StaffCreateSerializer,
    UserSerializer,
    UserStatusSerializer,
)
from core.audit import log_audit
from core.constants import NotificationType, Roles
from core.exceptions import (
    AuthenticationException,
    ConflictException,
    NotFoundException,
    ValidationException,
)
from procurement.models import ProcurementCentre


def issue_tokens_for_user(user):
    refresh = RefreshToken.for_user(user)
    refresh['role'] = user.role
    refresh['email'] = user.email
    return {
        'access': str(refresh.access_token),
        'refresh': str(refresh),
    }


def serialize_user(user):
    user = User.objects.select_related('farmer_profile', 'staff_profile').prefetch_related(
        'staff_profile__assigned_centres'
    ).get(pk=user.pk)
    return UserSerializer(user).data


@transaction.atomic
def register_farmer(data):
    serializer = RegisterSerializer(data=data)
    serializer.is_valid(raise_exception=True)
    cleaned = serializer.validated_data

    email = cleaned['email'].lower()
    phone = cleaned['phone'].strip()

    if User.objects.filter(email=email).exists():
        raise ConflictException('An account with this email already exists.')
    if User.objects.filter(phone=phone).exists():
        raise ConflictException('An account with this phone number already exists.')

    user = User.objects.create_user(
        email=email,
        phone=phone,
        full_name=cleaned['full_name'],
        password=cleaned['password'],
        role=Roles.FARMER,
    )
    FarmerProfile.objects.create(
        user=user,
        address=cleaned.get('address', ''),
        village=cleaned['village'].strip(),
        district=cleaned['district'].strip(),
        state=cleaned.get('state', 'Punjab').strip() or 'Punjab',
    )

    from notifications.services import notify

    notify(
        user_id=user.id,
        notification_type=NotificationType.REGISTRATION,
        title='Welcome to Smart Farmer Procurement',
        message=f"Your farmer account has been created successfully. Welcome, {user.full_name}!",
    )
    log_audit(
        actor=user,
        action='farmer_registered',
        resource_type='user',
        resource_id=user.id,
        details={'email': user.email},
    )

    return {
        'user': serialize_user(user),
        'tokens': issue_tokens_for_user(user),
    }


def login_user(data, allowed_roles=None):
    serializer = LoginSerializer(data=data)
    serializer.is_valid(raise_exception=True)
    identifier = serializer.validated_data['identifier'].strip()
    password = serializer.validated_data['password']

    user = (
        User.objects.select_related('farmer_profile', 'staff_profile')
        .prefetch_related('staff_profile__assigned_centres')
        .filter(Q(email__iexact=identifier) | Q(phone=identifier))
        .first()
    )

    if not user or not user.check_password(password):
        raise AuthenticationException('Invalid credentials. Please try again.')

    if not user.is_active:
        raise AuthenticationException('This account has been deactivated. Please contact the administrator.')

    if allowed_roles and user.role not in allowed_roles:
        raise AuthenticationException('This account is not permitted to sign in here.')

    user.last_login = timezone.now()
    user.save(update_fields=['last_login'])

    return {
        'user': UserSerializer(user).data,
        'tokens': issue_tokens_for_user(user),
    }


@transaction.atomic
def refresh_session(raw_refresh):
    if not raw_refresh:
        raise AuthenticationException('Refresh token is required.')

    try:
        old_token = RefreshToken(raw_refresh)
        user_id = old_token['user_id']
        user = User.objects.get(pk=user_id)
    except (TokenError, KeyError, User.DoesNotExist):
        raise AuthenticationException('This session is no longer valid. Please log in again.')

    if not user.is_active:
        raise AuthenticationException('Account has been deactivated.')

    try:
        old_token.blacklist()
    except AttributeError:
        pass

    return {
        'user': serialize_user(user),
        'tokens': issue_tokens_for_user(user),
    }


def logout_user(raw_refresh):
    if not raw_refresh:
        return
    try:
        token = RefreshToken(raw_refresh)
        token.blacklist()
    except TokenError:
        return


@transaction.atomic
def change_password(user, data):
    serializer = ChangePasswordSerializer(data=data)
    serializer.is_valid(raise_exception=True)
    current_password = serializer.validated_data['current_password']
    new_password = serializer.validated_data['new_password']

    if not user.check_password(current_password):
        raise ValidationException('Current password is incorrect.', errors={'current_password': ['Incorrect password.']})

    user.set_password(new_password)
    user.save(update_fields=['password'])

    log_audit(
        actor=user,
        action='password_changed',
        resource_type='user',
        resource_id=user.id,
    )


@transaction.atomic
def create_privileged_user(data, actor=None):
    serializer = StaffCreateSerializer(data=data)
    serializer.is_valid(raise_exception=True)
    cleaned = serializer.validated_data

    email = cleaned['email'].lower()
    phone = cleaned['phone'].strip()

    if User.objects.filter(email=email).exists():
        raise ConflictException('An account with this email already exists.')
    if User.objects.filter(phone=phone).exists():
        raise ConflictException('An account with this phone number already exists.')

    role = cleaned['role']
    centre_ids = cleaned.get('centre_ids', [])
    centres = []
    if centre_ids:
        centres = list(ProcurementCentre.objects.filter(id__in=centre_ids))
        if len(centres) != len(set(centre_ids)):
            raise ValidationException('One or more selected procurement centres do not exist.')

    user = User.objects.create_user(
        email=email,
        phone=phone,
        full_name=cleaned['full_name'],
        password=cleaned['password'],
        role=role,
    )
    if role == Roles.STAFF:
        staff_profile = StaffProfile.objects.create(user=user)
        if centres:
            staff_profile.assigned_centres.set(centres)

    log_audit(
        actor=actor,
        action='staff_created',
        resource_type='user',
        resource_id=user.id,
        details={'email': user.email, 'role': user.role, 'centre_ids': [c.id for c in centres]},
    )
    return serialize_user(user)


@transaction.atomic
def set_user_status(user_id, data, requesting_admin):
    serializer = UserStatusSerializer(data=data)
    serializer.is_valid(raise_exception=True)
    is_active = serializer.validated_data['is_active']

    target = User.objects.filter(pk=user_id).first()
    if not target:
        raise NotFoundException('User account not found.')

    if target.id == requesting_admin.id and not is_active:
        raise ConflictException('You cannot deactivate your own account.')

    target.is_active = is_active
    target.save(update_fields=['is_active', 'updated_at'])

    log_audit(
        actor=requesting_admin,
        action='user_status_changed',
        resource_type='user',
        resource_id=target.id,
        details={'is_active': is_active, 'target_email': target.email},
    )
    return serialize_user(target)


@transaction.atomic
def assign_staff_centres(user_id, data, requesting_admin):
    serializer = StaffCentreAssignSerializer(data=data)
    serializer.is_valid(raise_exception=True)
    validated = serializer.validated_data

    target = User.objects.select_related('staff_profile').filter(pk=user_id, role=Roles.STAFF).first()
    if not target:
        raise NotFoundException('Staff account not found.')

    staff_profile, _ = StaffProfile.objects.get_or_create(user=target)

    if 'centre_ids' in validated:
        centre_ids = validated['centre_ids']
    elif 'centre_id' in validated:
        centre_ids = [validated['centre_id']] if validated['centre_id'] else []
    else:
        raise ValidationException('Provide centre_ids or centre_id.')

    centres = list(ProcurementCentre.objects.filter(id__in=centre_ids))
    if len(centres) != len(set(centre_ids)):
        raise ValidationException('One or more selected procurement centres do not exist.')

    staff_profile.assigned_centres.set(centres)
    log_audit(
        actor=requesting_admin,
        action='staff_centres_assigned',
        resource_type='user',
        resource_id=target.id,
        details={'centre_ids': [c.id for c in centres]},
    )
    return serialize_user(target)


def list_users_queryset(role=None, is_active=None, keyword=None, ordering='-created_at'):
    queryset = User.objects.select_related('farmer_profile', 'staff_profile').prefetch_related(
        'staff_profile__assigned_centres'
    )
    if role:
        queryset = queryset.filter(role=role.upper())
    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)
    if keyword:
        queryset = queryset.filter(
            Q(full_name__icontains=keyword) | Q(email__icontains=keyword) | Q(phone__icontains=keyword)
        )
    allowed_orderings = {'created_at', '-created_at', 'full_name', '-full_name', 'role', '-role'}
    if ordering in allowed_orderings:
        queryset = queryset.order_by(ordering, '-id')
    return queryset


def get_user_detail(user_id):
    user = (
        User.objects.select_related('farmer_profile', 'staff_profile')
        .prefetch_related('staff_profile__assigned_centres')
        .filter(pk=user_id)
        .first()
    )
    if not user:
        raise NotFoundException('User account not found.')
    return UserSerializer(user).data
