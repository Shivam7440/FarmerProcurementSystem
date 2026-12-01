from django.contrib.auth.hashers import check_password, make_password
from pymongo import ASCENDING, DESCENDING
from pymongo.errors import DuplicateKeyError

from accounts.jwt_tokens import blacklist_refresh_token, create_token_pair, decode_token
from accounts.serializers import (
    ChangePasswordSerializer,
    LoginSerializer,
    RegisterSerializer,
    StaffCentreAssignSerializer,
    StaffCreateSerializer,
    UserStatusSerializer,
)
from accounts.user import load_user_by_id, serialize_mongo_user, serialize_user_docs
from core.audit import log_audit
from core.constants import NotificationType, Roles
from core.exceptions import (
    AuthenticationException,
    ConflictException,
    NotFoundException,
    ValidationException,
)
from core.mongo import Collections, col, escape_regex, now_utc, parse_oid


def issue_tokens_for_user(user):
    return create_token_pair(user)


def serialize_user(user):
    loaded = load_user_by_id(user.id)
    if not loaded:
        raise NotFoundException('User account not found.')
    return serialize_mongo_user(loaded)


def create_user_record(email, phone, full_name, password, role=Roles.FARMER, is_staff=False, is_superuser=False):
    if not email:
        raise ValidationException('Email is required.')
    if not phone:
        raise ValidationException('Phone number is required.')

    email_norm = email.strip().lower()
    phone_norm = phone.strip()
    now = now_utc()

    if col(Collections.USERS).find_one({'email': email_norm}, {'_id': 1}):
        raise ConflictException('An account with this email already exists.')
    if col(Collections.USERS).find_one({'phone': phone_norm}, {'_id': 1}):
        raise ConflictException('An account with this phone number already exists.')

    doc = {
        'full_name': full_name.strip(),
        'email': email_norm,
        'phone': phone_norm,
        'password': make_password(password),
        'role': role,
        'is_active': True,
        'is_staff': is_staff or role in (Roles.STAFF, Roles.ADMIN),
        'is_superuser': is_superuser or role == Roles.ADMIN,
        'last_login': None,
        'created_at': now,
        'updated_at': now,
    }
    try:
        res = col(Collections.USERS).insert_one(doc)
    except DuplicateKeyError:
        raise ConflictException('An account with this email or phone already exists.')
    doc['_id'] = res.inserted_id
    return load_user_by_id(res.inserted_id)


def register_farmer(data):
    serializer = RegisterSerializer(data=data)
    serializer.is_valid(raise_exception=True)
    cleaned = serializer.validated_data

    user = create_user_record(
        email=cleaned['email'],
        phone=cleaned['phone'],
        full_name=cleaned['full_name'],
        password=cleaned['password'],
        role=Roles.FARMER,
    )

    now = now_utc()
    try:
        col(Collections.FARMERS).insert_one({
            'user_id': user._id,
            'address': cleaned.get('address', '').strip(),
            'village': cleaned['village'].strip(),
            'district': cleaned['district'].strip(),
            'state': (cleaned.get('state') or 'Punjab').strip() or 'Punjab',
            'created_at': now,
            'updated_at': now,
        })
    except Exception:
        col(Collections.USERS).delete_one({'_id': user._id})
        raise

    from notifications.services import notify

    notify(
        user_id=user.id,
        notification_type=NotificationType.REGISTRATION,
        title='Welcome to Smart Farmer Procurement',
        message=f'Your farmer account has been created successfully. Welcome, {user.full_name}!',
    )
    log_audit(
        actor=user,
        action='farmer_registered',
        resource_type='user',
        resource_id=user.id,
        details={'email': user.email},
    )

    loaded = load_user_by_id(user.id)
    return {
        'user': serialize_mongo_user(loaded),
        'tokens': issue_tokens_for_user(loaded),
    }


def login_user(data, allowed_roles=None):
    serializer = LoginSerializer(data=data)
    serializer.is_valid(raise_exception=True)
    identifier = serializer.validated_data['identifier'].strip()
    password = serializer.validated_data['password']

    doc = col(Collections.USERS).find_one({
        '$or': [
            {'email': identifier.lower()},
            {'phone': identifier},
        ]
    })

    if not doc or not check_password(password, doc['password']):
        raise AuthenticationException('Invalid credentials. Please try again.')

    if not doc.get('is_active', True):
        raise AuthenticationException('This account has been deactivated. Please contact the administrator.')

    if allowed_roles and doc['role'] not in allowed_roles:
        raise AuthenticationException('This account is not permitted to sign in here.')

    now = now_utc()
    col(Collections.USERS).update_one({'_id': doc['_id']}, {'$set': {'last_login': now, 'updated_at': now}})

    user = load_user_by_id(doc['_id'])
    return {
        'user': serialize_mongo_user(user),
        'tokens': issue_tokens_for_user(user),
    }


def refresh_session(raw_refresh):
    if not raw_refresh:
        raise AuthenticationException('Refresh token is required.')

    payload = decode_token(raw_refresh, expected_type='refresh')
    user = load_user_by_id(payload['user_id'])
    if not user:
        raise AuthenticationException('This session is no longer valid. Please log in again.')
    if not user.is_active:
        raise AuthenticationException('Account has been deactivated.')

    if not blacklist_refresh_token(payload):
        raise AuthenticationException('This session is no longer valid. Please log in again.')

    return {
        'user': serialize_mongo_user(user),
        'tokens': issue_tokens_for_user(user),
    }


def logout_user(raw_refresh):
    if not raw_refresh:
        return
    try:
        payload = decode_token(raw_refresh, expected_type='refresh')
    except AuthenticationException:
        return
    blacklist_refresh_token(payload)


def change_password(user, data):
    serializer = ChangePasswordSerializer(data=data)
    serializer.is_valid(raise_exception=True)
    current_password = serializer.validated_data['current_password']
    new_password = serializer.validated_data['new_password']

    doc = col(Collections.USERS).find_one({'_id': user._id})
    if not doc or not check_password(current_password, doc['password']):
        raise ValidationException('Current password is incorrect.', errors={'current_password': ['Incorrect password.']})

    col(Collections.USERS).update_one(
        {'_id': user._id},
        {'$set': {'password': make_password(new_password), 'updated_at': now_utc()}},
    )
    log_audit(
        actor=user,
        action='password_changed',
        resource_type='user',
        resource_id=user.id,
    )


def _resolve_centre_oids(centre_ids):
    if not centre_ids:
        return []
    oids = [parse_oid(cid, field_name='centre_ids') for cid in centre_ids]
    unique_oids = list(dict.fromkeys(oids))
    found = col(Collections.CENTRES).count_documents({'_id': {'$in': unique_oids}})
    if found != len(unique_oids):
        raise ValidationException('One or more selected procurement centres do not exist.')
    return unique_oids


def create_privileged_user(data, actor=None):
    serializer = StaffCreateSerializer(data=data)
    serializer.is_valid(raise_exception=True)
    cleaned = serializer.validated_data

    role = cleaned['role']
    centre_oids = _resolve_centre_oids(cleaned.get('centre_ids', []))

    user = create_user_record(
        email=cleaned['email'],
        phone=cleaned['phone'],
        full_name=cleaned['full_name'],
        password=cleaned['password'],
        role=role,
        is_staff=True,
        is_superuser=(role == Roles.ADMIN),
    )

    if role == Roles.STAFF:
        now = now_utc()
        col(Collections.STAFF).insert_one({
            'user_id': user._id,
            'assigned_centre_ids': centre_oids,
            'created_at': now,
            'updated_at': now,
        })

    log_audit(
        actor=actor,
        action='staff_created',
        resource_type='user',
        resource_id=user.id,
        details={'email': user.email, 'role': user.role, 'centre_ids': [str(cid) for cid in centre_oids]},
    )
    return serialize_user(user)


def set_user_status(user_id, data, requesting_admin):
    serializer = UserStatusSerializer(data=data)
    serializer.is_valid(raise_exception=True)
    is_active = bool(serializer.validated_data['is_active'])

    target_oid = parse_oid(user_id, not_found_message='User account not found.')
    target = col(Collections.USERS).find_one({'_id': target_oid})
    if not target:
        raise NotFoundException('User account not found.')

    if str(target['_id']) == str(requesting_admin.id) and not is_active:
        raise ConflictException('You cannot deactivate your own account.')

    col(Collections.USERS).update_one(
        {'_id': target_oid},
        {'$set': {'is_active': is_active, 'updated_at': now_utc()}},
    )
    log_audit(
        actor=requesting_admin,
        action='user_status_changed',
        resource_type='user',
        resource_id=str(target_oid),
        details={'is_active': is_active, 'target_email': target['email']},
    )
    return serialize_mongo_user(load_user_by_id(target_oid))


def assign_staff_centres(user_id, data, requesting_admin):
    serializer = StaffCentreAssignSerializer(data=data)
    serializer.is_valid(raise_exception=True)
    validated = serializer.validated_data

    target_oid = parse_oid(user_id, not_found_message='Staff account not found.')
    target = col(Collections.USERS).find_one({'_id': target_oid, 'role': Roles.STAFF})
    if not target:
        raise NotFoundException('Staff account not found.')

    if 'centre_ids' in validated:
        centre_ids = validated['centre_ids']
    elif 'centre_id' in validated:
        centre_ids = [validated['centre_id']] if validated['centre_id'] else []
    else:
        raise ValidationException('Provide centre_ids or centre_id.')

    centre_oids = _resolve_centre_oids(centre_ids)
    now = now_utc()
    col(Collections.STAFF).update_one(
        {'user_id': target_oid},
        {
            '$set': {'assigned_centre_ids': centre_oids, 'updated_at': now},
            '$setOnInsert': {'created_at': now},
        },
        upsert=True,
    )

    log_audit(
        actor=requesting_admin,
        action='staff_centres_assigned',
        resource_type='user',
        resource_id=str(target_oid),
        details={'centre_ids': [str(cid) for cid in centre_oids]},
    )
    return serialize_mongo_user(load_user_by_id(target_oid))


def list_users_query(role=None, is_active=None, keyword=None, ordering='-created_at'):
    query = {}
    if role:
        query['role'] = role.upper()
    if is_active is not None:
        query['is_active'] = is_active
    if keyword:
        rx = {'$regex': escape_regex(keyword), '$options': 'i'}
        query['$or'] = [{'full_name': rx}, {'email': rx}, {'phone': rx}]

    ordering_map = {
        'created_at': [('created_at', ASCENDING), ('_id', DESCENDING)],
        '-created_at': [('created_at', DESCENDING), ('_id', DESCENDING)],
        'full_name': [('full_name', ASCENDING), ('_id', DESCENDING)],
        '-full_name': [('full_name', DESCENDING), ('_id', DESCENDING)],
        'role': [('role', ASCENDING), ('_id', DESCENDING)],
        '-role': [('role', DESCENDING), ('_id', DESCENDING)],
    }
    sort_spec = ordering_map.get(ordering, [('created_at', DESCENDING), ('_id', DESCENDING)])
    return col(Collections.USERS), query, sort_spec, serialize_user_docs


def get_user_detail(user_id):
    oid = parse_oid(user_id, not_found_message='User account not found.')
    user = load_user_by_id(oid)
    if not user:
        raise NotFoundException('User account not found.')
    return serialize_mongo_user(user)
