from datetime import datetime, timedelta

from django.conf import settings
from django.utils import timezone
from pymongo import ASCENDING, DESCENDING, ReturnDocument
from pymongo.errors import DuplicateKeyError

from accounts.permissions import ensure_centre_access
from core.audit import log_audit
from core.constants import BookingStatus, NotificationType, Roles
from core.exceptions import (
    ConflictException,
    NotFoundException,
    PermissionDeniedException,
)
from core.mongo import (
    Collections,
    col,
    escape_regex,
    iso_dt,
    now_utc,
    parse_date_obj,
    parse_oid,
    parse_time_obj,
    str_id,
)
from notifications.services import notify
from queue_management.broadcast import broadcast_booking_called, broadcast_queue_update
from queue_management.serializers import BookingCancelSerializer, BookingCreateSerializer


def _slot_start_datetime(slot):
    naive = datetime.combine(parse_date_obj(slot['date']), parse_time_obj(slot['start_time']))
    return timezone.make_aware(naive, timezone.get_current_timezone())


def _slot_end_datetime(slot):
    naive = datetime.combine(parse_date_obj(slot['date']), parse_time_obj(slot['end_time']))
    return timezone.make_aware(naive, timezone.get_current_timezone())


def serialize_bookings(docs):
    if not docs:
        return []

    booking_ids = [b['_id'] for b in docs]
    farmer_ids = list({b['farmer_id'] for b in docs})
    centre_ids = list({b['centre_id'] for b in docs})
    slot_ids = list({b['slot_id'] for b in docs})

    farmer_docs = list(col(Collections.FARMERS).find({'_id': {'$in': farmer_ids}}))
    farmer_map = {f['_id']: f for f in farmer_docs}

    user_ids = list({f['user_id'] for f in farmer_docs})
    user_map = {
        u['_id']: u
        for u in col(Collections.USERS).find({'_id': {'$in': user_ids}}, {'full_name': 1, 'phone': 1})
    } if user_ids else {}

    centre_map = {
        c['_id']: c
        for c in col(Collections.CENTRES).find({'_id': {'$in': centre_ids}})
    } if centre_ids else {}

    slot_map = {
        s['_id']: s
        for s in col(Collections.SLOTS).find({'_id': {'$in': slot_ids}})
    } if slot_ids else {}

    proc_map = {
        p['booking_id']: p
        for p in col(Collections.PROCUREMENTS).find(
            {'booking_id': {'$in': booking_ids}},
            {'booking_id': 1, 'receipt_number': 1},
        )
    }

    out = []
    for b in docs:
        f = farmer_map.get(b['farmer_id'], {})
        u = user_map.get(f.get('user_id'), {})
        c = centre_map.get(b['centre_id'], {})
        s = slot_map.get(b['slot_id'], {})
        proc = proc_map.get(b['_id'])

        out.append({
            'id': str_id(b['_id']),
            'farmer_id': str_id(b['farmer_id']),
            'farmer_name': u.get('full_name', ''),
            'farmer_phone': u.get('phone', ''),
            'centre_id': str_id(b['centre_id']),
            'centre_code': c.get('code', ''),
            'centre_name': c.get('name', ''),
            'centre_location': c.get('location', ''),
            'centre_contact': c.get('contact_number', ''),
            'slot_id': str_id(b['slot_id']),
            'slot_date': s.get('date', b['booking_date']),
            'slot_start_time': s.get('start_time', ''),
            'slot_end_time': s.get('end_time', ''),
            'booking_date': b['booking_date'],
            'token_sequence': int(b['token_sequence']),
            'token_number': b['token_number'],
            'status': b['status'],
            'checked_in_at': iso_dt(b.get('checked_in_at')),
            'called_at': iso_dt(b.get('called_at')),
            'serving_at': iso_dt(b.get('serving_at')),
            'completed_at': iso_dt(b.get('completed_at')),
            'cancelled_at': iso_dt(b.get('cancelled_at')),
            'no_show_at': iso_dt(b.get('no_show_at')),
            'cancellation_reason': b.get('cancellation_reason', ''),
            'procurement_id': str_id(proc['_id']) if proc else None,
            'receipt_number': proc.get('receipt_number') if proc else None,
            'created_at': iso_dt(b['created_at']),
        })
    return out


def get_average_service_minutes(centre_id):
    centre_oid = parse_oid(centre_id, field_name='centre_id')
    cutoff = now_utc() - timedelta(days=30)
    docs = list(
        col(Collections.BOOKINGS).find(
            {
                'centre_id': centre_oid,
                'status': BookingStatus.COMPLETED,
                'serving_at': {'$ne': None},
                'completed_at': {'$gte': cutoff},
            },
            {'serving_at': 1, 'completed_at': 1},
        )
    )
    durations = [
        (d['completed_at'] - d['serving_at']).total_seconds()
        for d in docs
        if d.get('serving_at') and d.get('completed_at') and d['completed_at'] > d['serving_at']
    ]
    if not durations:
        return int(settings.DEFAULT_AVG_SERVICE_MINUTES)
    avg_seconds = sum(durations) / len(durations)
    return max(1, round(avg_seconds / 60))


def _validate_transition(booking, target_status):
    allowed = BookingStatus.ALLOWED_TRANSITIONS.get(booking['status'], set())
    if target_status not in allowed:
        raise ConflictException(
            f"Cannot transition booking from '{booking['status']}' to '{target_status}'."
        )


def _broadcast_slot_update(slot_id):
    sid_str = str(slot_id)
    broadcast_queue_update(sid_str, get_queue_status(sid_str))


def create_booking(farmer_user, data, allow_past=False):
    serializer = BookingCreateSerializer(data=data)
    serializer.is_valid(raise_exception=True)
    slot_oid = parse_oid(serializer.validated_data['slot_id'], not_found_message='The selected procurement slot does not exist.')

    farmer = col(Collections.FARMERS).find_one({'user_id': parse_oid(farmer_user.id)})
    if not farmer:
        raise NotFoundException('Farmer profile not found.')

    slot = col(Collections.SLOTS).find_one({'_id': slot_oid})
    if not slot:
        raise NotFoundException('The selected procurement slot does not exist.')
    if not slot.get('is_active', True):
        raise ConflictException('This procurement slot is no longer active.')

    centre = col(Collections.CENTRES).find_one({'_id': slot['centre_id']})
    if not centre or not centre.get('is_active', True):
        raise ConflictException('This procurement centre is not currently active.')

    now_local = timezone.localtime()
    if not allow_past and _slot_end_datetime(slot) <= now_local:
        raise ConflictException('Past procurement slots cannot be booked.')

    if col(Collections.BOOKINGS).find_one(
        {'farmer_id': farmer['_id'], 'slot_id': slot_oid, 'status': {'$in': list(BookingStatus.ACTIVE)}},
        {'_id': 1},
    ):
        raise ConflictException('You already have an active booking for this slot.')

    same_day_bookings = list(
        col(Collections.BOOKINGS).find(
            {
                'farmer_id': farmer['_id'],
                'booking_date': slot['date'],
                'status': {'$in': list(BookingStatus.ACTIVE)},
            },
            {'slot_id': 1},
        )
    )
    if same_day_bookings:
        other_slot_ids = [b['slot_id'] for b in same_day_bookings]
        overlap = col(Collections.SLOTS).find_one({
            '_id': {'$in': other_slot_ids},
            'start_time': {'$lt': slot['end_time']},
            'end_time': {'$gt': slot['start_time']},
        })
        if overlap:
            raise ConflictException('You already have an overlapping active booking during this time.')

    now = now_utc()
    reserved_slot = col(Collections.SLOTS).find_one_and_update(
        {
            '_id': slot_oid,
            'is_active': True,
            '$expr': {'$lt': ['$booked_count', '$max_farmers']},
        },
        {
            '$inc': {'booked_count': 1},
            '$set': {'updated_at': now},
        },
        return_document=ReturnDocument.AFTER,
    )
    if not reserved_slot:
        raise ConflictException('This slot is already full.')

    counter = col(Collections.QUEUE_COUNTERS).find_one_and_update(
        {'_id': f'slot:{slot_oid}'},
        {
            '$inc': {'seq': 1},
            '$setOnInsert': {'slot_id': slot_oid},
            '$set': {'updated_at': now},
        },
        upsert=True,
        return_document=ReturnDocument.AFTER,
    )
    token_sequence = int(counter['seq'])
    mmdd = parse_date_obj(slot['date']).strftime('%m%d')
    token_number = f"{centre['code']}-{mmdd}-{token_sequence:03d}"

    col(Collections.SLOTS).update_one(
        {'_id': slot_oid},
        {'$max': {'next_token_seq': token_sequence}},
    )

    booking_doc = {
        'farmer_id': farmer['_id'],
        'centre_id': centre['_id'],
        'slot_id': slot_oid,
        'booking_date': slot['date'],
        'token_sequence': token_sequence,
        'token_number': token_number,
        'status': BookingStatus.CONFIRMED,
        'checked_in_at': None,
        'called_at': None,
        'serving_at': None,
        'completed_at': None,
        'cancelled_at': None,
        'no_show_at': None,
        'cancellation_reason': '',
        'created_at': now,
        'updated_at': now,
    }

    try:
        res = col(Collections.BOOKINGS).insert_one(booking_doc)
    except DuplicateKeyError:
        col(Collections.SLOTS).update_one({'_id': slot_oid, 'booked_count': {'$gt': 0}}, {'$inc': {'booked_count': -1}})
        raise ConflictException('You already have an active booking for this slot.')
    except Exception:
        col(Collections.SLOTS).update_one({'_id': slot_oid, 'booked_count': {'$gt': 0}}, {'$inc': {'booked_count': -1}})
        raise

    booking_doc['_id'] = res.inserted_id

    notify(
        user_id=str(farmer['user_id']),
        notification_type=NotificationType.BOOKING_CONFIRMED,
        title='Slot Booked',
        message=f"Your slot at {centre['name']} is confirmed. Token: {token_number}.",
        metadata={'booking_id': str(booking_doc['_id']), 'slot_id': str(slot_oid), 'token_number': token_number},
    )
    log_audit(
        actor=farmer_user,
        action='booking_created',
        resource_type='booking',
        resource_id=str(booking_doc['_id']),
        details={'slot_id': str(slot_oid), 'token_number': token_number},
    )
    _broadcast_slot_update(slot_oid)
    return serialize_bookings([booking_doc])[0]


def list_my_bookings_query(farmer_user, status_list=None, q=None, ordering='-created_at'):
    fp_id = farmer_user.farmer_profile.get('id') if getattr(farmer_user, 'farmer_profile', None) else None
    query = {'farmer_id': parse_oid(fp_id) if fp_id else None}
    if status_list:
        query['status'] = {'$in': status_list}
    if q:
        rx = {'$regex': escape_regex(q), '$options': 'i'}
        centre_ids = [c['_id'] for c in col(Collections.CENTRES).find({'name': rx}, {'_id': 1})]
        or_clauses = [{'token_number': rx}]
        if centre_ids:
            or_clauses.append({'centre_id': {'$in': centre_ids}})
        query['$or'] = or_clauses

    ordering_map = {
        'created_at': [('created_at', ASCENDING), ('_id', DESCENDING)],
        '-created_at': [('created_at', DESCENDING), ('_id', DESCENDING)],
        'booking_date': [('booking_date', ASCENDING), ('_id', DESCENDING)],
        '-booking_date': [('booking_date', DESCENDING), ('_id', DESCENDING)],
        'token_sequence': [('token_sequence', ASCENDING), ('_id', DESCENDING)],
    }
    sort_spec = ordering_map.get(ordering, [('created_at', DESCENDING), ('_id', DESCENDING)])
    return col(Collections.BOOKINGS), query, sort_spec, serialize_bookings


def get_booking(user, booking_id):
    booking_oid = parse_oid(booking_id, not_found_message='Booking not found.')
    booking = col(Collections.BOOKINGS).find_one({'_id': booking_oid})
    if not booking:
        raise NotFoundException('Booking not found.')

    if user.role == Roles.FARMER:
        farmer = col(Collections.FARMERS).find_one({'_id': booking['farmer_id']}, {'user_id': 1})
        if not farmer or str(farmer['user_id']) != str(user.id):
            raise PermissionDeniedException('You do not have permission to view this booking.')
    elif user.role == Roles.STAFF:
        ensure_centre_access(user, str(booking['centre_id']))
    return serialize_bookings([booking])[0]


def check_in_booking(booking_id, actor):
    booking_oid = parse_oid(booking_id, not_found_message='Booking not found.')
    booking = col(Collections.BOOKINGS).find_one({'_id': booking_oid})
    if not booking:
        raise NotFoundException('Booking not found.')

    farmer = col(Collections.FARMERS).find_one({'_id': booking['farmer_id']}, {'user_id': 1})
    if actor.role == Roles.FARMER:
        if not farmer or str(farmer['user_id']) != str(actor.id):
            raise PermissionDeniedException('You can only check in your own booking.')
    elif actor.role == Roles.STAFF:
        ensure_centre_access(actor, str(booking['centre_id']))

    _validate_transition(booking, BookingStatus.WAITING)

    now = now_utc()
    updated = col(Collections.BOOKINGS).find_one_and_update(
        {'_id': booking_oid, 'status': BookingStatus.CONFIRMED},
        {'$set': {'status': BookingStatus.WAITING, 'checked_in_at': now, 'updated_at': now}},
        return_document=ReturnDocument.AFTER,
    )
    if not updated:
        raise ConflictException('Booking status changed concurrently; check-in failed.')

    notify(
        user_id=str(farmer['user_id']),
        notification_type=NotificationType.BOOKING_CHECKED_IN,
        title='Checked In to Queue',
        message=f"You are now in the waiting queue with token {updated['token_number']}.",
        metadata={'booking_id': str(booking_oid), 'slot_id': str(updated['slot_id']), 'token_number': updated['token_number']},
    )
    log_audit(
        actor=actor,
        action='booking_checked_in',
        resource_type='booking',
        resource_id=str(booking_oid),
        details={'token_number': updated['token_number']},
    )
    _broadcast_slot_update(updated['slot_id'])
    return serialize_bookings([updated])[0]


def open_checkin_window_for_slot(slot_id, actor=None):
    slot_oid = parse_oid(slot_id, not_found_message='Slot not found.')
    slot = col(Collections.SLOTS).find_one({'_id': slot_oid})
    if not slot:
        raise NotFoundException('Slot not found.')
    if actor and actor.role == Roles.STAFF:
        ensure_centre_access(actor, str(slot['centre_id']))

    confirmed_docs = list(
        col(Collections.BOOKINGS)
        .find({'slot_id': slot_oid, 'status': BookingStatus.CONFIRMED})
        .sort([('token_sequence', ASCENDING)])
    )
    now = now_utc()
    checked_in = 0
    for b in confirmed_docs:
        updated = col(Collections.BOOKINGS).find_one_and_update(
            {'_id': b['_id'], 'status': BookingStatus.CONFIRMED},
            {'$set': {'status': BookingStatus.WAITING, 'checked_in_at': now, 'updated_at': now}},
            return_document=ReturnDocument.AFTER,
        )
        if updated:
            checked_in += 1
            log_audit(
                actor=actor,
                action='booking_checked_in',
                resource_type='booking',
                resource_id=str(b['_id']),
                details={'token_number': b['token_number'], 'auto_window': True},
            )
    if checked_in:
        _broadcast_slot_update(slot_oid)
    return {'checked_in_count': checked_in}


def cancel_booking(actor, booking_id, data=None, bypass_cutoff=False):
    serializer = BookingCancelSerializer(data=data or {})
    serializer.is_valid(raise_exception=True)
    reason = serializer.validated_data.get('reason', '').strip()

    booking_oid = parse_oid(booking_id, not_found_message='Booking not found.')
    booking = col(Collections.BOOKINGS).find_one({'_id': booking_oid})
    if not booking:
        raise NotFoundException('Booking not found.')

    farmer = col(Collections.FARMERS).find_one({'_id': booking['farmer_id']}, {'user_id': 1})
    slot = col(Collections.SLOTS).find_one({'_id': booking['slot_id']})

    if actor.role == Roles.FARMER:
        if not farmer or str(farmer['user_id']) != str(actor.id):
            raise PermissionDeniedException('You can only cancel your own booking.')
        cutoff = _slot_start_datetime(slot) - timedelta(hours=settings.BOOKING_CANCEL_CUTOFF_HOURS)
        if not bypass_cutoff and timezone.localtime() > cutoff:
            raise ConflictException(
                f'Bookings cannot be cancelled within {settings.BOOKING_CANCEL_CUTOFF_HOURS} hours of slot start.'
            )
    elif actor.role == Roles.STAFF:
        ensure_centre_access(actor, str(booking['centre_id']))

    _validate_transition(booking, BookingStatus.CANCELLED)

    now = now_utc()
    final_reason = reason or f'Cancelled by {actor.role.lower()}'
    updated = col(Collections.BOOKINGS).find_one_and_update(
        {'_id': booking_oid, 'status': {'$in': [BookingStatus.CONFIRMED, BookingStatus.WAITING]}},
        {
            '$set': {
                'status': BookingStatus.CANCELLED,
                'cancelled_at': now,
                'cancellation_reason': final_reason,
                'updated_at': now,
            }
        },
        return_document=ReturnDocument.AFTER,
    )
    if not updated:
        raise ConflictException('Booking status changed concurrently; cancellation failed.')

    col(Collections.SLOTS).update_one(
        {'_id': booking['slot_id'], 'booked_count': {'$gt': 0}},
        {'$inc': {'booked_count': -1}, '$set': {'updated_at': now}},
    )

    notify(
        user_id=str(farmer['user_id']),
        notification_type=NotificationType.BOOKING_CANCELLED,
        title='Booking Cancelled',
        message=f"Your booking ({updated['token_number']}) has been cancelled.",
        metadata={'booking_id': str(booking_oid), 'token_number': updated['token_number']},
    )
    log_audit(
        actor=actor,
        action='booking_cancelled',
        resource_type='booking',
        resource_id=str(booking_oid),
        details={'reason': final_reason, 'token_number': updated['token_number']},
    )
    _broadcast_slot_update(booking['slot_id'])
    return serialize_bookings([updated])[0]


def _brief_booking(booking, farmer_user_map, avg_service_minutes, waiting_index=None):
    u = farmer_user_map.get(booking['farmer_id'], {})
    return {
        'booking_id': str_id(booking['_id']),
        'token_number': booking['token_number'],
        'token_sequence': int(booking['token_sequence']),
        'farmer_id': str_id(booking['farmer_id']),
        'farmer_name': u.get('full_name', ''),
        'farmer_phone': u.get('phone', ''),
        'status': booking['status'],
        'called_at': iso_dt(booking.get('called_at')),
        'serving_at': iso_dt(booking.get('serving_at')),
        'people_ahead': waiting_index if waiting_index is not None else 0,
        'estimated_wait_minutes': (waiting_index * avg_service_minutes) if waiting_index is not None else 0,
    }


def get_queue_status(slot_id, requesting_user=None):
    slot_oid = parse_oid(slot_id, not_found_message='Procurement slot not found.')
    slot = col(Collections.SLOTS).find_one({'_id': slot_oid})
    if not slot:
        raise NotFoundException('Procurement slot not found.')

    if requesting_user is not None:
        if requesting_user.role == Roles.FARMER:
            fp_id = requesting_user.farmer_profile.get('id') if getattr(requesting_user, 'farmer_profile', None) else None
            has_booking = bool(
                fp_id
                and col(Collections.BOOKINGS).find_one(
                    {'slot_id': slot_oid, 'farmer_id': parse_oid(fp_id)},
                    {'_id': 1},
                )
            )
            if not has_booking:
                raise PermissionDeniedException('You can only view the queue for a slot you have booked.')
        elif requesting_user.role == Roles.STAFF:
            ensure_centre_access(requesting_user, str(slot['centre_id']))

    centre = col(Collections.CENTRES).find_one({'_id': slot['centre_id']}) or {}
    avg_minutes = get_average_service_minutes(str(slot['centre_id']))

    bookings = list(
        col(Collections.BOOKINGS)
        .find({'slot_id': slot_oid})
        .sort([('token_sequence', ASCENDING)])
    )
    farmer_ids = list({b['farmer_id'] for b in bookings})
    farmer_docs = list(col(Collections.FARMERS).find({'_id': {'$in': farmer_ids}})) if farmer_ids else []
    user_ids = [f['user_id'] for f in farmer_docs]
    user_map = {
        u['_id']: u
        for u in col(Collections.USERS).find({'_id': {'$in': user_ids}}, {'full_name': 1, 'phone': 1})
    } if user_ids else {}
    farmer_user_map = {f['_id']: user_map.get(f['user_id'], {}) for f in farmer_docs}

    waiting = [b for b in bookings if b['status'] == BookingStatus.WAITING]
    confirmed = [b for b in bookings if b['status'] == BookingStatus.CONFIRMED]
    in_service = [b for b in bookings if b['status'] in BookingStatus.IN_SERVICE]
    history = [b for b in bookings if b['status'] in BookingStatus.TERMINAL]

    return {
        'slot': {
            'id': str_id(slot['_id']),
            'centre_id': str_id(slot['centre_id']),
            'date': slot['date'],
            'start_time': slot['start_time'],
            'end_time': slot['end_time'],
            'max_farmers': int(slot['max_farmers']),
            'booked_count': int(slot.get('booked_count', 0)),
            'max_concurrent_serving': int(slot.get('max_concurrent_serving', 1)),
            'current_token': slot.get('current_token'),
            'is_active': bool(slot.get('is_active', True)),
        },
        'centre': {
            'id': str_id(centre.get('_id')),
            'code': centre.get('code', ''),
            'name': centre.get('name', ''),
            'location': centre.get('location', ''),
        },
        'current_token': slot.get('current_token'),
        'average_service_minutes': avg_minutes,
        'currently_serving': [_brief_booking(b, farmer_user_map, avg_minutes) for b in in_service],
        'waiting': [_brief_booking(b, farmer_user_map, avg_minutes, idx) for idx, b in enumerate(waiting)],
        'confirmed': [_brief_booking(b, farmer_user_map, avg_minutes) for b in confirmed],
        'history': [_brief_booking(b, farmer_user_map, avg_minutes) for b in history],
        'waiting_count': len(waiting),
        'confirmed_count': len(confirmed),
    }


def call_next(slot_id, actor):
    slot_oid = parse_oid(slot_id, not_found_message='Procurement slot not found.')
    slot = col(Collections.SLOTS).find_one({'_id': slot_oid})
    if not slot:
        raise NotFoundException('Procurement slot not found.')

    ensure_centre_access(actor, str(slot['centre_id']))
    max_serving = int(slot.get('max_concurrent_serving', 1))

    active_service_count = col(Collections.BOOKINGS).count_documents({
        'slot_id': slot_oid,
        'status': {'$in': list(BookingStatus.IN_SERVICE)},
    })
    if active_service_count >= max_serving:
        raise ConflictException(
            'A farmer is already called or being served at this counter. '
            'Complete procurement or mark no-show before calling next.'
        )

    now = now_utc()
    claimed = col(Collections.BOOKINGS).find_one_and_update(
        {'slot_id': slot_oid, 'status': BookingStatus.WAITING},
        {'$set': {'status': BookingStatus.CALLED, 'called_at': now, 'updated_at': now}},
        sort=[('token_sequence', ASCENDING)],
        return_document=ReturnDocument.AFTER,
    )
    if not claimed:
        raise ConflictException('There are no farmers waiting in this queue.')

    total_in_service = col(Collections.BOOKINGS).count_documents({
        'slot_id': slot_oid,
        'status': {'$in': list(BookingStatus.IN_SERVICE)},
    })
    if total_in_service > max_serving:
        col(Collections.BOOKINGS).update_one(
            {'_id': claimed['_id'], 'status': BookingStatus.CALLED},
            {'$set': {'status': BookingStatus.WAITING, 'called_at': None, 'updated_at': now}},
        )
        raise ConflictException(
            'A farmer is already called or being served at this counter. '
            'Complete procurement or mark no-show before calling next.'
        )

    col(Collections.SLOTS).update_one(
        {'_id': slot_oid},
        {'$set': {'current_token': claimed['token_number'], 'updated_at': now}},
    )

    centre = col(Collections.CENTRES).find_one({'_id': slot['centre_id']}) or {}
    farmer = col(Collections.FARMERS).find_one({'_id': claimed['farmer_id']}) or {}
    farmer_user = col(Collections.USERS).find_one({'_id': farmer.get('user_id')}, {'full_name': 1}) or {}

    notify(
        user_id=str(farmer['user_id']),
        notification_type=NotificationType.FARMER_CALLED,
        title="You've Been Called!",
        message=(
            f"Token {claimed['token_number']} has been called at {centre.get('name', 'the centre')}. "
            'Please proceed to the counter.'
        ),
        metadata={'booking_id': str(claimed['_id']), 'slot_id': str(slot_oid), 'token_number': claimed['token_number']},
    )
    log_audit(
        actor=actor,
        action='booking_called',
        resource_type='booking',
        resource_id=str(claimed['_id']),
        details={'slot_id': str(slot_oid), 'token_number': claimed['token_number']},
    )

    called_payload = {
        'booking_id': str(claimed['_id']),
        'slot_id': str(slot_oid),
        'token_number': claimed['token_number'],
        'farmer_name': farmer_user.get('full_name', ''),
        'status': BookingStatus.CALLED,
    }
    _broadcast_slot_update(slot_oid)
    broadcast_booking_called(str(slot_oid), str(farmer['user_id']), called_payload)

    return serialize_bookings([claimed])[0]


def mark_serving(booking_id, actor):
    booking_oid = parse_oid(booking_id, not_found_message='Booking not found.')
    booking = col(Collections.BOOKINGS).find_one({'_id': booking_oid})
    if not booking:
        raise NotFoundException('Booking not found.')

    ensure_centre_access(actor, str(booking['centre_id']))
    _validate_transition(booking, BookingStatus.SERVING)

    now = now_utc()
    updated = col(Collections.BOOKINGS).find_one_and_update(
        {'_id': booking_oid, 'status': BookingStatus.CALLED},
        {'$set': {'status': BookingStatus.SERVING, 'serving_at': now, 'updated_at': now}},
        return_document=ReturnDocument.AFTER,
    )
    if not updated:
        raise ConflictException('Booking status changed concurrently.')

    farmer = col(Collections.FARMERS).find_one({'_id': updated['farmer_id']}, {'user_id': 1}) or {}
    centre = col(Collections.CENTRES).find_one({'_id': updated['centre_id']}, {'name': 1}) or {}

    notify(
        user_id=str(farmer['user_id']),
        notification_type=NotificationType.FARMER_SERVING,
        title='Counter Service Started',
        message=f"Your token {updated['token_number']} is now being served at {centre.get('name', 'the centre')}.",
        metadata={'booking_id': str(booking_oid), 'slot_id': str(updated['slot_id']), 'token_number': updated['token_number']},
    )
    log_audit(
        actor=actor,
        action='booking_serving',
        resource_type='booking',
        resource_id=str(booking_oid),
        details={'token_number': updated['token_number']},
    )
    _broadcast_slot_update(updated['slot_id'])
    return serialize_bookings([updated])[0]


def mark_no_show(booking_id, actor):
    booking_oid = parse_oid(booking_id, not_found_message='Booking not found.')
    booking = col(Collections.BOOKINGS).find_one({'_id': booking_oid})
    if not booking:
        raise NotFoundException('Booking not found.')

    ensure_centre_access(actor, str(booking['centre_id']))
    _validate_transition(booking, BookingStatus.NO_SHOW)

    now = now_utc()
    updated = col(Collections.BOOKINGS).find_one_and_update(
        {'_id': booking_oid, 'status': BookingStatus.CALLED},
        {'$set': {'status': BookingStatus.NO_SHOW, 'no_show_at': now, 'updated_at': now}},
        return_document=ReturnDocument.AFTER,
    )
    if not updated:
        raise ConflictException('Booking status changed concurrently.')

    col(Collections.SLOTS).update_one(
        {'_id': updated['slot_id'], 'current_token': updated['token_number']},
        {'$set': {'current_token': None, 'updated_at': now}},
    )

    farmer = col(Collections.FARMERS).find_one({'_id': updated['farmer_id']}, {'user_id': 1}) or {}
    notify(
        user_id=str(farmer['user_id']),
        notification_type=NotificationType.BOOKING_NO_SHOW,
        title='Marked as No-Show',
        message=f"Token {updated['token_number']} was marked as no-show because the counter window elapsed.",
        metadata={'booking_id': str(booking_oid), 'slot_id': str(updated['slot_id']), 'token_number': updated['token_number']},
    )
    log_audit(
        actor=actor,
        action='booking_no_show',
        resource_type='booking',
        resource_id=str(booking_oid),
        details={'token_number': updated['token_number']},
    )
    _broadcast_slot_update(updated['slot_id'])
    return serialize_bookings([updated])[0]
