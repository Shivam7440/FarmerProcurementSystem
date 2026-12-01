from pymongo import ReturnDocument

from core.audit import log_audit
from core.exceptions import NotFoundException
from core.mongo import Collections, col, iso_dt, now_utc, parse_oid, str_id
from farmers.serializers import FarmerProfileUpdateSerializer


def _serialize_profile(profile_doc, user_doc, booking_count=0, completed_count=0):
    return {
        'id': str_id(profile_doc['_id']),
        'user_id': str_id(user_doc['_id']),
        'full_name': user_doc['full_name'],
        'email': user_doc['email'],
        'phone': user_doc['phone'],
        'is_active': bool(user_doc.get('is_active', True)),
        'address': profile_doc.get('address', ''),
        'village': profile_doc['village'],
        'district': profile_doc['district'],
        'state': profile_doc.get('state', 'Punjab'),
        'booking_count': booking_count,
        'completed_count': completed_count,
        'created_at': iso_dt(profile_doc['created_at']),
    }


def get_profile(user):
    user_oid = parse_oid(user.id)
    profile = col(Collections.FARMERS).find_one({'user_id': user_oid})
    user_doc = col(Collections.USERS).find_one({'_id': user_oid})
    if not profile or not user_doc:
        raise NotFoundException('Farmer profile not found.')
    return _serialize_profile(profile, user_doc)


def update_profile(user, data):
    serializer = FarmerProfileUpdateSerializer(data=data)
    serializer.is_valid(raise_exception=True)
    cleaned = serializer.validated_data

    user_oid = parse_oid(user.id)
    profile = col(Collections.FARMERS).find_one({'user_id': user_oid})
    if not profile:
        raise NotFoundException('Farmer profile not found.')

    now = now_utc()
    if 'full_name' in cleaned:
        col(Collections.USERS).update_one(
            {'_id': user_oid},
            {'$set': {'full_name': cleaned['full_name'].strip(), 'updated_at': now}},
        )

    profile_updates = {'updated_at': now}
    for field in ['address', 'village', 'district', 'state']:
        if field in cleaned:
            profile_updates[field] = cleaned[field].strip()

    updated_profile = col(Collections.FARMERS).find_one_and_update(
        {'_id': profile['_id']},
        {'$set': profile_updates},
        return_document=ReturnDocument.AFTER,
    )
    user_doc = col(Collections.USERS).find_one({'_id': user_oid})

    log_audit(
        actor=user,
        action='farmer_profile_updated',
        resource_type='farmer_profile',
        resource_id=str(profile['_id']),
        details={'updated_fields': list(cleaned.keys())},
    )
    return _serialize_profile(updated_profile, user_doc)
