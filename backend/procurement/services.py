import csv
from datetime import date as date_cls
from decimal import ROUND_HALF_UP, Decimal

from django.http import HttpResponse
from django.utils import timezone
from pymongo import ASCENDING, DESCENDING, ReturnDocument
from pymongo.errors import DuplicateKeyError

from accounts.permissions import ensure_centre_access, get_assigned_centre_ids
from core.audit import log_audit
from core.constants import BookingStatus, NotificationType, PaymentStatus, Roles
from core.exceptions import (
    ConflictException,
    NotFoundException,
    PermissionDeniedException,
    ValidationException,
)
from core.mongo import (
    Collections,
    col,
    escape_regex,
    iso_dt,
    now_utc,
    parse_oid,
    str_id,
    to_date_str,
    to_dec128,
    to_decimal,
    to_time_str,
)
from procurement.serializers import (
    CentreCreateSerializer,
    CentreUpdateSerializer,
    CropPriceCreateSerializer,
    ProcurementCreateSerializer,
    SlotCreateSerializer,
    SlotUpdateSerializer,
)

# ===========================================================================
# SERIALIZATION HELPERS (BATCHED, ZERO N+1)
# ===========================================================================


def _fmt_dec(value, places='0.01'):
    return str(to_decimal(value).quantize(Decimal(places)))


def serialize_centre_doc(doc):
    return {
        'id': str_id(doc['_id']),
        'code': doc['code'],
        'name': doc['name'],
        'location': doc['location'],
        'address': doc.get('address', ''),
        'district': doc.get('district', ''),
        'contact_number': doc['contact_number'],
        'opening_time': doc.get('opening_time', '08:00:00'),
        'closing_time': doc.get('closing_time', '18:00:00'),
        'is_active': bool(doc.get('is_active', True)),
        'created_at': iso_dt(doc['created_at']),
        'updated_at': iso_dt(doc['updated_at']),
    }


def serialize_centres(docs):
    return [serialize_centre_doc(d) for d in docs]


def serialize_slots(docs, centre_map=None):
    if not docs:
        return []
    if centre_map is None:
        c_ids = list({d['centre_id'] for d in docs})
        centre_map = {
            c['_id']: c
            for c in col(Collections.CENTRES).find({'_id': {'$in': c_ids}})
        }
    out = []
    for s in docs:
        c = centre_map.get(s['centre_id'], {})
        max_f = int(s['max_farmers'])
        booked = int(s.get('booked_count', 0))
        out.append({
            'id': str_id(s['_id']),
            'centre_id': str_id(s['centre_id']),
            'centre_code': c.get('code', ''),
            'centre_name': c.get('name', ''),
            'centre_location': c.get('location', ''),
            'date': s['date'],
            'start_time': s['start_time'],
            'end_time': s['end_time'],
            'max_farmers': max_f,
            'booked_count': booked,
            'available_count': max(0, max_f - booked),
            'is_full': booked >= max_f,
            'max_concurrent_serving': int(s.get('max_concurrent_serving', 1)),
            'current_token': s.get('current_token'),
            'is_active': bool(s.get('is_active', True)),
            'created_at': iso_dt(s['created_at']),
        })
    return out


def serialize_crop_prices(docs):
    if not docs:
        return []
    creator_ids = list({d['created_by_id'] for d in docs if d.get('created_by_id')})
    user_map = {}
    if creator_ids:
        for u in col(Collections.USERS).find({'_id': {'$in': creator_ids}}, {'full_name': 1}):
            user_map[u['_id']] = u.get('full_name', 'System')

    return [
        {
            'id': str_id(d['_id']),
            'crop_name': d['crop_name'],
            'unit': d['unit'],
            'price_per_unit': _fmt_dec(d['price_per_unit']),
            'effective_from': d['effective_from'],
            'notes': d.get('notes', ''),
            'created_by_id': str_id(d.get('created_by_id')),
            'created_by_name': user_map.get(d.get('created_by_id'), 'System') if d.get('created_by_id') else 'System',
            'created_at': iso_dt(d['created_at']),
        }
        for d in docs
    ]


def serialize_procurements(docs):
    if not docs:
        return []

    farmer_ids = list({d['farmer_id'] for d in docs})
    centre_ids = list({d['centre_id'] for d in docs})
    booking_ids = list({d['booking_id'] for d in docs if d.get('booking_id')})
    recorder_ids = list({d['recorded_by_id'] for d in docs if d.get('recorded_by_id')})

    farmer_docs = list(col(Collections.FARMERS).find({'_id': {'$in': farmer_ids}}))
    farmer_map = {f['_id']: f for f in farmer_docs}

    user_ids = list({f['user_id'] for f in farmer_docs} | set(recorder_ids))
    user_map = {
        u['_id']: u
        for u in col(Collections.USERS).find({'_id': {'$in': user_ids}}, {'full_name': 1, 'phone': 1})
    } if user_ids else {}

    centre_map = {
        c['_id']: c
        for c in col(Collections.CENTRES).find({'_id': {'$in': centre_ids}})
    } if centre_ids else {}

    booking_map = {
        b['_id']: b
        for b in col(Collections.BOOKINGS).find({'_id': {'$in': booking_ids}}, {'token_number': 1})
    } if booking_ids else {}

    out = []
    for p in docs:
        f = farmer_map.get(p['farmer_id'], {})
        f_user = user_map.get(f.get('user_id'), {})
        c = centre_map.get(p['centre_id'], {})
        b = booking_map.get(p.get('booking_id')) if p.get('booking_id') else None
        rec_user = user_map.get(p.get('recorded_by_id')) if p.get('recorded_by_id') else None

        total_dec = to_decimal(p['total_amount']).quantize(Decimal('0.01'))
        paid_dec = to_decimal(p.get('paid_amount', '0.00')).quantize(Decimal('0.01'))
        outstanding_dec = max(Decimal('0.00'), total_dec - paid_dec).quantize(Decimal('0.01'))

        out.append({
            'id': str_id(p['_id']),
            'receipt_number': p['receipt_number'],
            'booking_id': str_id(p.get('booking_id')),
            'token_number': b.get('token_number') if b else None,
            'is_walk_in': bool(p.get('is_walk_in', False)),
            'farmer_id': str_id(p['farmer_id']),
            'farmer_name': f_user.get('full_name', ''),
            'farmer_phone': f_user.get('phone', ''),
            'farmer_village': f.get('village', ''),
            'farmer_district': f.get('district', ''),
            'centre_id': str_id(p['centre_id']),
            'centre_code': c.get('code', ''),
            'centre_name': c.get('name', ''),
            'recorded_by_id': str_id(p.get('recorded_by_id')),
            'recorded_by_name': rec_user.get('full_name', 'System') if rec_user else 'System',
            'crop_name': p['crop_name'],
            'quantity': _fmt_dec(p['quantity']),
            'unit': p['unit'],
            'reference_price': _fmt_dec(p['reference_price']) if p.get('reference_price') is not None else None,
            'price_per_unit': _fmt_dec(p['price_per_unit']),
            'total_amount': str(total_dec),
            'paid_amount': str(paid_dec),
            'outstanding_amount': str(outstanding_dec),
            'payment_status': p['payment_status'],
            'quality_notes': p.get('quality_notes', ''),
            'procurement_date': p['procurement_date'],
            'created_at': iso_dt(p['created_at']),
        })
    return out


# ===========================================================================
# CENTRES
# ===========================================================================


def list_centres_query(keyword=None, is_active=None, district=None, ordering='name'):
    query = {}
    if keyword:
        rx = {'$regex': escape_regex(keyword), '$options': 'i'}
        query['$or'] = [{'name': rx}, {'location': rx}, {'code': rx}]
    if is_active is not None:
        query['is_active'] = is_active
    if district:
        query['district'] = {'$regex': escape_regex(district), '$options': 'i'}

    ordering_map = {
        'name': [('name', ASCENDING), ('_id', ASCENDING)],
        '-name': [('name', DESCENDING), ('_id', ASCENDING)],
        'created_at': [('created_at', ASCENDING), ('_id', ASCENDING)],
        '-created_at': [('created_at', DESCENDING), ('_id', ASCENDING)],
        'code': [('code', ASCENDING), ('_id', ASCENDING)],
    }
    sort_spec = ordering_map.get(ordering, [('name', ASCENDING), ('_id', ASCENDING)])
    return col(Collections.CENTRES), query, sort_spec, serialize_centres


def get_active_centres():
    docs = list(col(Collections.CENTRES).find({'is_active': True}).sort([('name', ASCENDING)]))
    return serialize_centres(docs)


def get_centre(centre_id):
    oid = parse_oid(centre_id, not_found_message='Procurement centre not found.')
    centre = col(Collections.CENTRES).find_one({'_id': oid})
    if not centre:
        raise NotFoundException('Procurement centre not found.')
    return serialize_centre_doc(centre)


def create_centre(data, actor):
    serializer = CentreCreateSerializer(data=data)
    serializer.is_valid(raise_exception=True)
    cleaned = serializer.validated_data

    code = cleaned['code'].upper()
    name = cleaned['name'].strip()
    opening_str = to_time_str(cleaned['opening_time'])
    closing_str = to_time_str(cleaned['closing_time'])

    if closing_str <= opening_str:
        raise ValidationException('Closing time must be after opening time.')
    if col(Collections.CENTRES).find_one({'code': code}, {'_id': 1}):
        raise ConflictException(f"Centre code '{code}' already exists.")
    if col(Collections.CENTRES).find_one({'name_lower': name.lower()}, {'_id': 1}):
        raise ConflictException(f"A centre named '{name}' already exists.")

    now = now_utc()
    doc = {
        'code': code,
        'name': name,
        'name_lower': name.lower(),
        'location': cleaned['location'].strip(),
        'address': cleaned.get('address', '').strip(),
        'district': cleaned.get('district', '').strip(),
        'contact_number': cleaned['contact_number'].strip(),
        'opening_time': opening_str,
        'closing_time': closing_str,
        'is_active': bool(cleaned.get('is_active', True)),
        'created_at': now,
        'updated_at': now,
    }
    try:
        res = col(Collections.CENTRES).insert_one(doc)
    except DuplicateKeyError:
        raise ConflictException('A procurement centre with this code or name already exists.')
    doc['_id'] = res.inserted_id

    log_audit(
        actor=actor,
        action='centre_created',
        resource_type='centre',
        resource_id=str(doc['_id']),
        details={'code': doc['code'], 'name': doc['name']},
    )
    return serialize_centre_doc(doc)


def update_centre(centre_id, data, actor):
    ensure_centre_access(actor, centre_id)
    serializer = CentreUpdateSerializer(data=data)
    serializer.is_valid(raise_exception=True)
    cleaned = serializer.validated_data

    oid = parse_oid(centre_id, not_found_message='Procurement centre not found.')
    centre = col(Collections.CENTRES).find_one({'_id': oid})
    if not centre:
        raise NotFoundException('Procurement centre not found.')

    updates = {'updated_at': now_utc()}
    if 'name' in cleaned:
        name = cleaned['name'].strip()
        if col(Collections.CENTRES).find_one({'name_lower': name.lower(), '_id': {'$ne': oid}}, {'_id': 1}):
            raise ConflictException(f"A centre named '{name}' already exists.")
        updates['name'] = name
        updates['name_lower'] = name.lower()

    for field in ['location', 'address', 'district', 'contact_number', 'is_active']:
        if field in cleaned:
            val = cleaned[field]
            updates[field] = val.strip() if isinstance(val, str) else val

    opening_str = to_time_str(cleaned['opening_time']) if 'opening_time' in cleaned else centre['opening_time']
    closing_str = to_time_str(cleaned['closing_time']) if 'closing_time' in cleaned else centre['closing_time']
    if closing_str <= opening_str:
        raise ValidationException('Closing time must be after opening time.')
    updates['opening_time'] = opening_str
    updates['closing_time'] = closing_str

    updated = col(Collections.CENTRES).find_one_and_update(
        {'_id': oid},
        {'$set': updates},
        return_document=ReturnDocument.AFTER,
    )
    log_audit(
        actor=actor,
        action='centre_updated',
        resource_type='centre',
        resource_id=str(oid),
        details={'updated_fields': list(cleaned.keys())},
    )
    return serialize_centre_doc(updated)


def set_centre_status(centre_id, is_active, actor):
    ensure_centre_access(actor, centre_id)
    oid = parse_oid(centre_id, not_found_message='Procurement centre not found.')
    updated = col(Collections.CENTRES).find_one_and_update(
        {'_id': oid},
        {'$set': {'is_active': bool(is_active), 'updated_at': now_utc()}},
        return_document=ReturnDocument.AFTER,
    )
    if not updated:
        raise NotFoundException('Procurement centre not found.')
    log_audit(
        actor=actor,
        action='centre_status_changed',
        resource_type='centre',
        resource_id=str(oid),
        details={'is_active': updated['is_active']},
    )
    return serialize_centre_doc(updated)


def delete_centre(centre_id, actor):
    oid = parse_oid(centre_id, not_found_message='Procurement centre not found.')
    centre = col(Collections.CENTRES).find_one({'_id': oid})
    if not centre:
        raise NotFoundException('Procurement centre not found.')
    if (
        col(Collections.SLOTS).find_one({'centre_id': oid}, {'_id': 1})
        or col(Collections.BOOKINGS).find_one({'centre_id': oid}, {'_id': 1})
        or col(Collections.PROCUREMENTS).find_one({'centre_id': oid}, {'_id': 1})
    ):
        raise ConflictException('This centre has slots or bookings and cannot be deleted. Deactivate it instead.')
    col(Collections.CENTRES).delete_one({'_id': oid})
    log_audit(actor=actor, action='centre_deleted', resource_type='centre', resource_id=str(oid))


# ===========================================================================
# SLOTS
# ===========================================================================


def list_slots_query(user, centre_id=None, date_from=None, date_to=None, status_filter=None, ordering='date'):
    query = {}
    assigned = get_assigned_centre_ids(user)
    if assigned is not None:
        assigned_oids = [parse_oid(cid) for cid in assigned]
        query['centre_id'] = {'$in': assigned_oids}

    if centre_id:
        c_oid = parse_oid(centre_id, field_name='centre_id')
        if 'centre_id' in query:
            if c_oid not in query['centre_id']['$in']:
                query['centre_id'] = {'$in': []}
            else:
                query['centre_id'] = c_oid
        else:
            query['centre_id'] = c_oid

    date_cond = {}
    if date_from:
        date_cond['$gte'] = to_date_str(date_from)
    if date_to:
        date_cond['$lte'] = to_date_str(date_to)
    if date_cond:
        query['date'] = date_cond

    if status_filter == 'ACTIVE':
        query['is_active'] = True
    elif status_filter == 'INACTIVE':
        query['is_active'] = False
    elif status_filter == 'FULL':
        query['$expr'] = {'$gte': ['$booked_count', '$max_farmers']}

    ordering_map = {
        'date': [('date', ASCENDING), ('start_time', ASCENDING), ('_id', ASCENDING)],
        '-date': [('date', DESCENDING), ('start_time', ASCENDING), ('_id', ASCENDING)],
        'start_time': [('start_time', ASCENDING), ('_id', ASCENDING)],
        '-start_time': [('start_time', DESCENDING), ('_id', ASCENDING)],
        'created_at': [('created_at', ASCENDING), ('_id', ASCENDING)],
        '-created_at': [('created_at', DESCENDING), ('_id', ASCENDING)],
    }
    sort_spec = ordering_map.get(ordering, [('date', ASCENDING), ('start_time', ASCENDING), ('_id', ASCENDING)])
    return col(Collections.SLOTS), query, sort_spec, serialize_slots


def get_available_slots(centre_id, target_date=None):
    centre_oid = parse_oid(centre_id, not_found_message='Active procurement centre not found.')
    centre = col(Collections.CENTRES).find_one({'_id': centre_oid, 'is_active': True})
    if not centre:
        raise NotFoundException('Active procurement centre not found.')

    now = timezone.localtime()
    today_str = now.date().isoformat()
    now_time_str = now.time().strftime('%H:%M:%S')

    query = {
        'centre_id': centre_oid,
        'is_active': True,
        'date': {'$gte': today_str},
    }
    if target_date:
        query['date'] = to_date_str(target_date)

    slots = list(col(Collections.SLOTS).find(query).sort([('date', ASCENDING), ('start_time', ASCENDING)]))
    filtered = [
        s for s in slots
        if not (s['date'] == today_str and s['end_time'] <= now_time_str)
    ]
    serialized = serialize_slots(filtered, centre_map={centre['_id']: centre})

    grouped = {}
    for item in serialized:
        grouped.setdefault(item['date'], []).append(item)

    return {
        'centre': serialize_centre_doc(centre),
        'dates': [{'date': d, 'slots': s} for d, s in grouped.items()],
    }


def create_slot(data, actor):
    serializer = SlotCreateSerializer(data=data)
    serializer.is_valid(raise_exception=True)
    cleaned = serializer.validated_data

    ensure_centre_access(actor, cleaned['centre_id'])
    centre_oid = parse_oid(cleaned['centre_id'], not_found_message='Procurement centre not found.')
    centre = col(Collections.CENTRES).find_one({'_id': centre_oid})
    if not centre:
        raise NotFoundException('Procurement centre not found.')
    if not centre.get('is_active', True):
        raise ConflictException('Cannot create a slot for an inactive centre.')

    date_str = to_date_str(cleaned['date'])
    start_str = to_time_str(cleaned['start_time'])
    end_str = to_time_str(cleaned['end_time'])

    if end_str <= start_str:
        raise ValidationException('End time must be after start time.')

    overlapping = col(Collections.SLOTS).find_one({
        'centre_id': centre_oid,
        'date': date_str,
        'start_time': {'$lt': end_str},
        'end_time': {'$gt': start_str},
    })
    if overlapping:
        raise ConflictException(
            f"This time range overlaps with an existing slot ({overlapping['start_time'][:5]} - {overlapping['end_time'][:5]})."
        )

    now = now_utc()
    doc = {
        'centre_id': centre_oid,
        'date': date_str,
        'start_time': start_str,
        'end_time': end_str,
        'max_farmers': int(cleaned['max_farmers']),
        'booked_count': 0,
        'next_token_seq': 0,
        'max_concurrent_serving': int(cleaned.get('max_concurrent_serving', 1)),
        'current_token': None,
        'is_active': bool(cleaned.get('is_active', True)),
        'created_at': now,
        'updated_at': now,
    }
    try:
        res = col(Collections.SLOTS).insert_one(doc)
    except DuplicateKeyError:
        raise ConflictException('A slot already exists at this centre for the same date and start time.')
    doc['_id'] = res.inserted_id

    log_audit(
        actor=actor,
        action='slot_created',
        resource_type='slot',
        resource_id=str(doc['_id']),
        details={'centre_id': str(centre_oid), 'date': date_str, 'max_farmers': doc['max_farmers']},
    )
    return serialize_slots([doc], centre_map={centre['_id']: centre})[0]


def update_slot(slot_id, data, actor):
    serializer = SlotUpdateSerializer(data=data)
    serializer.is_valid(raise_exception=True)
    cleaned = serializer.validated_data

    slot_oid = parse_oid(slot_id, not_found_message='Slot not found.')
    slot = col(Collections.SLOTS).find_one({'_id': slot_oid})
    if not slot:
        raise NotFoundException('Slot not found.')

    ensure_centre_access(actor, str(slot['centre_id']))

    if 'max_farmers' in cleaned and int(cleaned['max_farmers']) < int(slot.get('booked_count', 0)):
        raise ConflictException(
            f"Cannot reduce capacity below current booked count ({slot.get('booked_count', 0)})."
        )

    new_date = to_date_str(cleaned['date']) if 'date' in cleaned else slot['date']
    new_start = to_time_str(cleaned['start_time']) if 'start_time' in cleaned else slot['start_time']
    new_end = to_time_str(cleaned['end_time']) if 'end_time' in cleaned else slot['end_time']

    if (new_date != slot['date'] or new_start != slot['start_time'] or new_end != slot['end_time']) and int(slot.get('booked_count', 0)) > 0:
        raise ConflictException('Cannot change date or time of a slot that already has bookings.')

    if new_end <= new_start:
        raise ValidationException('End time must be after start time.')

    overlapping = col(Collections.SLOTS).find_one({
        '_id': {'$ne': slot_oid},
        'centre_id': slot['centre_id'],
        'date': new_date,
        'start_time': {'$lt': new_end},
        'end_time': {'$gt': new_start},
    })
    if overlapping:
        raise ConflictException(
            f"This time range overlaps with an existing slot ({overlapping['start_time'][:5]} - {overlapping['end_time'][:5]})."
        )

    updates = {
        'date': new_date,
        'start_time': new_start,
        'end_time': new_end,
        'updated_at': now_utc(),
    }
    for field in ['max_farmers', 'max_concurrent_serving', 'is_active']:
        if field in cleaned:
            updates[field] = int(cleaned[field]) if field != 'is_active' else bool(cleaned[field])

    updated = col(Collections.SLOTS).find_one_and_update(
        {'_id': slot_oid},
        {'$set': updates},
        return_document=ReturnDocument.AFTER,
    )
    log_audit(
        actor=actor,
        action='slot_updated',
        resource_type='slot',
        resource_id=str(slot_oid),
        details={'updated_fields': list(cleaned.keys())},
    )
    return serialize_slots([updated])[0]


def set_slot_status(slot_id, is_active, actor):
    slot_oid = parse_oid(slot_id, not_found_message='Slot not found.')
    slot = col(Collections.SLOTS).find_one({'_id': slot_oid})
    if not slot:
        raise NotFoundException('Slot not found.')
    ensure_centre_access(actor, str(slot['centre_id']))

    updated = col(Collections.SLOTS).find_one_and_update(
        {'_id': slot_oid},
        {'$set': {'is_active': bool(is_active), 'updated_at': now_utc()}},
        return_document=ReturnDocument.AFTER,
    )
    log_audit(
        actor=actor,
        action='slot_status_changed',
        resource_type='slot',
        resource_id=str(slot_oid),
        details={'is_active': updated['is_active']},
    )
    return serialize_slots([updated])[0]


def delete_slot(slot_id, actor):
    slot_oid = parse_oid(slot_id, not_found_message='Slot not found.')
    slot = col(Collections.SLOTS).find_one({'_id': slot_oid})
    if not slot:
        raise NotFoundException('Slot not found.')
    ensure_centre_access(actor, str(slot['centre_id']))

    if int(slot.get('booked_count', 0)) > 0 or col(Collections.BOOKINGS).find_one({'slot_id': slot_oid}, {'_id': 1}):
        raise ConflictException('Cannot delete a slot with existing bookings. Deactivate it instead.')
    col(Collections.SLOTS).delete_one({'_id': slot_oid})
    log_audit(actor=actor, action='slot_deleted', resource_type='slot', resource_id=str(slot_oid))


# ===========================================================================
# CROP PRICES
# ===========================================================================


def list_crop_prices_query(crop_name=None):
    query = {}
    if crop_name:
        query['crop_name'] = {'$regex': escape_regex(crop_name), '$options': 'i'}
    sort_spec = [('crop_name', ASCENDING), ('effective_from', DESCENDING), ('_id', DESCENDING)]
    return col(Collections.CROP_PRICES), query, sort_spec, serialize_crop_prices


def get_reference_price(crop_name, unit='Quintal', on_date=None):
    on_date_str = to_date_str(on_date or timezone.localdate())
    return col(Collections.CROP_PRICES).find_one(
        {
            'crop_name_lower': crop_name.strip().lower(),
            'unit_lower': unit.strip().lower(),
            'effective_from': {'$lte': on_date_str},
        },
        sort=[('effective_from', DESCENDING), ('_id', DESCENDING)],
    )


def get_current_crop_prices():
    today_str = timezone.localdate().isoformat()
    docs = list(
        col(Collections.CROP_PRICES)
        .find({'effective_from': {'$lte': today_str}})
        .sort([('crop_name', ASCENDING), ('effective_from', DESCENDING), ('_id', DESCENDING)])
    )
    seen = set()
    latest = []
    for cp in docs:
        key = (cp['crop_name_lower'], cp['unit_lower'])
        if key not in seen:
            seen.add(key)
            latest.append(cp)
    return serialize_crop_prices(latest)


def create_crop_price(data, actor):
    serializer = CropPriceCreateSerializer(data=data)
    serializer.is_valid(raise_exception=True)
    cleaned = serializer.validated_data

    crop_name = cleaned['crop_name'].strip().title()
    unit = (cleaned.get('unit') or 'Quintal').strip()
    effective_str = to_date_str(cleaned['effective_from'])

    if col(Collections.CROP_PRICES).find_one(
        {'crop_name_lower': crop_name.lower(), 'unit_lower': unit.lower(), 'effective_from': effective_str},
        {'_id': 1},
    ):
        raise ConflictException(
            f'A price for {crop_name} ({unit}) effective from {effective_str} already exists.'
        )

    now = now_utc()
    doc = {
        'crop_name': crop_name,
        'crop_name_lower': crop_name.lower(),
        'unit': unit,
        'unit_lower': unit.lower(),
        'price_per_unit': to_dec128(Decimal(cleaned['price_per_unit']).quantize(Decimal('0.01'))),
        'effective_from': effective_str,
        'notes': cleaned.get('notes', '').strip(),
        'created_by_id': getattr(actor, '_id', None) if actor else None,
        'created_at': now,
        'updated_at': now,
    }
    try:
        res = col(Collections.CROP_PRICES).insert_one(doc)
    except DuplicateKeyError:
        raise ConflictException(
            f'A price for {crop_name} ({unit}) effective from {effective_str} already exists.'
        )
    doc['_id'] = res.inserted_id

    log_audit(
        actor=actor,
        action='crop_price_created',
        resource_type='crop_price',
        resource_id=str(doc['_id']),
        details={'crop_name': crop_name, 'price_per_unit': _fmt_dec(doc['price_per_unit']), 'effective_from': effective_str},
    )
    return serialize_crop_prices([doc])[0]


# ===========================================================================
# PROCUREMENT
# ===========================================================================


def _next_receipt_number(centre, proc_date_str):
    counter_id = f"receipt:{centre['_id']}:{proc_date_str}"
    prefix = f"RCP-{centre['code']}-{proc_date_str.replace('-', '')}-"
    counter = col(Collections.QUEUE_COUNTERS).find_one_and_update(
        {'_id': counter_id},
        {'$inc': {'seq': 1}, '$set': {'updated_at': now_utc()}},
        upsert=True,
        return_document=ReturnDocument.AFTER,
    )
    seq = int(counter['seq'])
    candidate = f'{prefix}{seq:04d}'
    while col(Collections.PROCUREMENTS).find_one({'receipt_number': candidate}, {'_id': 1}):
        counter = col(Collections.QUEUE_COUNTERS).find_one_and_update(
            {'_id': counter_id},
            {'$inc': {'seq': 1}, '$set': {'updated_at': now_utc()}},
            upsert=True,
            return_document=ReturnDocument.AFTER,
        )
        candidate = f"{prefix}{int(counter['seq']):04d}"
    return candidate


def create_procurement(data, actor):
    serializer = ProcurementCreateSerializer(data=data)
    serializer.is_valid(raise_exception=True)
    cleaned = serializer.validated_data

    quantity = Decimal(cleaned['quantity']).quantize(Decimal('0.01'))
    if quantity <= 0:
        raise ValidationException('Quantity must be greater than zero.', errors={'quantity': ['Must be > 0.']})

    is_walk_in = bool(cleaned.get('is_walk_in', False))
    booking = None
    slot_id = None

    if not is_walk_in:
        booking_id = cleaned.get('booking_id')
        if not booking_id:
            raise ValidationException('booking_id is required unless recording a walk-in procurement.')
        booking_oid = parse_oid(booking_id, not_found_message='Booking not found.')
        booking = col(Collections.BOOKINGS).find_one({'_id': booking_oid})
        if not booking:
            raise NotFoundException('Booking not found.')

        ensure_centre_access(actor, str(booking['centre_id']))

        if booking['status'] != BookingStatus.SERVING:
            raise ConflictException(
                f"Cannot record procurement for booking in '{booking['status']}' status. "
                'The farmer must be marked as serving first.'
            )
        if col(Collections.PROCUREMENTS).find_one({'booking_id': booking_oid}, {'_id': 1}):
            raise ConflictException('A procurement record already exists for this booking.')

        farmer = col(Collections.FARMERS).find_one({'_id': booking['farmer_id']})
        centre = col(Collections.CENTRES).find_one({'_id': booking['centre_id']})
        if not farmer or not centre:
            raise NotFoundException('Associated farmer or centre not found.')
        slot_id = booking['slot_id']
        proc_date_str = booking['booking_date']
    else:
        farmer_id = cleaned.get('farmer_id')
        centre_id = cleaned.get('centre_id')
        if not farmer_id or not centre_id:
            raise ValidationException('farmer_id and centre_id are required for walk-in procurement.')
        ensure_centre_access(actor, centre_id)
        farmer_oid = parse_oid(farmer_id, not_found_message='Farmer profile not found.')
        centre_oid = parse_oid(centre_id, not_found_message='Procurement centre not found.')
        farmer = col(Collections.FARMERS).find_one({'_id': farmer_oid})
        if not farmer:
            raise NotFoundException('Farmer profile not found.')
        centre = col(Collections.CENTRES).find_one({'_id': centre_oid})
        if not centre:
            raise NotFoundException('Procurement centre not found.')
        proc_date_str = timezone.localdate().isoformat()

    crop_name = cleaned['crop_name'].strip().title()
    unit = (cleaned.get('unit') or 'Quintal').strip() or 'Quintal'
    ref_doc = get_reference_price(crop_name, unit, on_date=proc_date_str)
    reference_price = to_decimal(ref_doc['price_per_unit']).quantize(Decimal('0.01')) if ref_doc else None

    price_per_unit = cleaned.get('price_per_unit')
    if price_per_unit is None:
        if reference_price is None:
            raise ValidationException(
                f'No reference crop price found for {crop_name} ({unit}). Enter price_per_unit explicitly.',
                errors={'price_per_unit': ['Price per unit is required.']},
            )
        price_per_unit = reference_price
    else:
        price_per_unit = Decimal(price_per_unit).quantize(Decimal('0.01'))
        if price_per_unit <= 0:
            raise ValidationException('Price per unit must be positive.', errors={'price_per_unit': ['Must be > 0.']})
        if reference_price is not None:
            min_allowed = (reference_price * Decimal('0.50')).quantize(Decimal('0.01'))
            max_allowed = (reference_price * Decimal('2.00')).quantize(Decimal('0.01'))
            if price_per_unit < min_allowed or price_per_unit > max_allowed:
                raise ValidationException(
                    f'Price per unit must be within 50% to 200% of reference price ({reference_price}).',
                    errors={'price_per_unit': [f'Allowed range: {min_allowed} - {max_allowed}.']},
                )

    total_amount = (quantity * price_per_unit).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
    receipt_number = _next_receipt_number(centre, proc_date_str)
    now = now_utc()

    doc = {
        'receipt_number': receipt_number,
        'is_walk_in': is_walk_in,
        'farmer_id': farmer['_id'],
        'centre_id': centre['_id'],
        'recorded_by_id': getattr(actor, '_id', None) if actor else None,
        'crop_name': crop_name,
        'quantity': to_dec128(quantity),
        'unit': unit,
        'reference_price': to_dec128(reference_price) if reference_price is not None else None,
        'price_per_unit': to_dec128(price_per_unit),
        'total_amount': to_dec128(total_amount),
        'paid_amount': to_dec128(Decimal('0.00')),
        'payment_status': PaymentStatus.PENDING,
        'quality_notes': cleaned.get('quality_notes', '').strip(),
        'procurement_date': proc_date_str,
        'created_at': now,
        'updated_at': now,
    }
    if booking is not None:
        doc['booking_id'] = booking['_id']

    try:
        res = col(Collections.PROCUREMENTS).insert_one(doc)
    except DuplicateKeyError:
        raise ConflictException('A procurement record already exists for this booking.')
    doc['_id'] = res.inserted_id

    if booking is not None:
        updated_booking = col(Collections.BOOKINGS).find_one_and_update(
            {'_id': booking['_id'], 'status': BookingStatus.SERVING},
            {'$set': {'status': BookingStatus.COMPLETED, 'completed_at': now, 'updated_at': now}},
            return_document=ReturnDocument.AFTER,
        )
        if not updated_booking:
            col(Collections.PROCUREMENTS).delete_one({'_id': doc['_id']})
            raise ConflictException('Booking status changed concurrently; procurement aborted.')

    from notifications.services import notify

    notify(
        user_id=str(farmer['user_id']),
        notification_type=NotificationType.PROCUREMENT_COMPLETED,
        title='Procurement Completed',
        message=(
            f'Your procurement ({receipt_number}) of {quantity} {unit} {crop_name} '
            f'for ₹{total_amount} has been recorded.'
        ),
        metadata={'procurement_id': str(doc['_id']), 'receipt_number': receipt_number},
    )

    log_audit(
        actor=actor,
        action='procurement_recorded',
        resource_type='procurement',
        resource_id=str(doc['_id']),
        details={
            'receipt_number': receipt_number,
            'booking_id': str(booking['_id']) if booking else None,
            'is_walk_in': is_walk_in,
            'crop_name': crop_name,
            'quantity': str(quantity),
            'price_per_unit': str(price_per_unit),
            'total_amount': str(total_amount),
        },
    )

    if slot_id is not None:
        from queue_management.broadcast import broadcast_queue_update
        from queue_management.services import get_queue_status

        sid_str = str(slot_id)
        broadcast_queue_update(sid_str, get_queue_status(sid_str))

    return serialize_procurements([doc])[0]


def list_procurements_query(
    user,
    centre_id=None,
    farmer_id=None,
    payment_status=None,
    crop_name=None,
    date_from=None,
    date_to=None,
    q=None,
    ordering='-procurement_date',
):
    query = {}

    if user.role == Roles.FARMER:
        fp_id = user.farmer_profile.get('id') if getattr(user, 'farmer_profile', None) else None
        query['farmer_id'] = parse_oid(fp_id) if fp_id else None
    elif user.role == Roles.STAFF:
        assigned = get_assigned_centre_ids(user)
        query['centre_id'] = {'$in': [parse_oid(cid) for cid in assigned]}

    if centre_id:
        c_oid = parse_oid(centre_id, field_name='centre_id')
        if 'centre_id' in query and isinstance(query['centre_id'], dict):
            if c_oid not in query['centre_id']['$in']:
                query['centre_id'] = {'$in': []}
            else:
                query['centre_id'] = c_oid
        else:
            query['centre_id'] = c_oid

    if farmer_id:
        f_oid = parse_oid(farmer_id, field_name='farmer_id')
        if 'farmer_id' in query and query['farmer_id'] != f_oid:
            query['_id'] = {'$in': []}
        else:
            query['farmer_id'] = f_oid

    if payment_status:
        query['payment_status'] = payment_status
    if crop_name:
        query['crop_name'] = {'$regex': f'^{escape_regex(crop_name)}$', '$options': 'i'}

    date_cond = {}
    if date_from:
        date_cond['$gte'] = to_date_str(date_from)
    if date_to:
        date_cond['$lte'] = to_date_str(date_to)
    if date_cond:
        query['procurement_date'] = date_cond

    if q:
        rx = {'$regex': escape_regex(q), '$options': 'i'}
        matching_users = [u['_id'] for u in col(Collections.USERS).find({'full_name': rx}, {'_id': 1})]
        matching_farmers = (
            [f['_id'] for f in col(Collections.FARMERS).find({'user_id': {'$in': matching_users}}, {'_id': 1})]
            if matching_users
            else []
        )
        or_clauses = [{'receipt_number': rx}, {'crop_name': rx}]
        if matching_farmers:
            or_clauses.append({'farmer_id': {'$in': matching_farmers}})
        query['$or'] = or_clauses

    ordering_map = {
        'procurement_date': [('procurement_date', ASCENDING), ('_id', DESCENDING)],
        '-procurement_date': [('procurement_date', DESCENDING), ('_id', DESCENDING)],
        'total_amount': [('total_amount', ASCENDING), ('_id', DESCENDING)],
        '-total_amount': [('total_amount', DESCENDING), ('_id', DESCENDING)],
        'created_at': [('created_at', ASCENDING), ('_id', DESCENDING)],
        '-created_at': [('created_at', DESCENDING), ('_id', DESCENDING)],
    }
    sort_spec = ordering_map.get(ordering, [('procurement_date', DESCENDING), ('_id', DESCENDING)])
    return col(Collections.PROCUREMENTS), query, sort_spec, serialize_procurements


def get_procurement(procurement_id, user):
    proc_oid = parse_oid(procurement_id, not_found_message='Procurement record not found.')
    doc = col(Collections.PROCUREMENTS).find_one({'_id': proc_oid})
    if not doc:
        raise NotFoundException('Procurement record not found.')

    if user.role == Roles.FARMER:
        farmer = col(Collections.FARMERS).find_one({'_id': doc['farmer_id']}, {'user_id': 1})
        if not farmer or str(farmer['user_id']) != str(user.id):
            raise PermissionDeniedException('You do not have permission to view this procurement.')
    elif user.role == Roles.STAFF:
        ensure_centre_access(user, str(doc['centre_id']))

    return serialize_procurements([doc])[0]


def get_procurement_by_booking(booking_id, user):
    booking_oid = parse_oid(booking_id, not_found_message='Procurement record not found.')
    doc = col(Collections.PROCUREMENTS).find_one({'booking_id': booking_oid})
    if not doc:
        return None
    if user.role == Roles.FARMER:
        farmer = col(Collections.FARMERS).find_one({'_id': doc['farmer_id']}, {'user_id': 1})
        if not farmer or str(farmer['user_id']) != str(user.id):
            raise PermissionDeniedException('You do not have permission to view this procurement.')
    elif user.role == Roles.STAFF:
        ensure_centre_access(user, str(doc['centre_id']))
    return serialize_procurements([doc])[0]


def get_receipt_data(procurement_id, user):
    from payments.services import serialize_payments

    proc_oid = parse_oid(procurement_id, not_found_message='Receipt not found.')
    doc = col(Collections.PROCUREMENTS).find_one({'_id': proc_oid})
    if not doc:
        raise NotFoundException('Receipt not found.')

    farmer = col(Collections.FARMERS).find_one({'_id': doc['farmer_id']})
    if user.role == Roles.FARMER and (not farmer or str(farmer['user_id']) != str(user.id)):
        raise PermissionDeniedException('You do not have permission to view this receipt.')
    if user.role == Roles.STAFF:
        ensure_centre_access(user, str(doc['centre_id']))

    centre = col(Collections.CENTRES).find_one({'_id': doc['centre_id']}) or {}
    payment_docs = list(
        col(Collections.PAYMENTS)
        .find({'procurement_id': proc_oid})
        .sort([('payment_date', DESCENDING), ('_id', DESCENDING)])
    )

    data = serialize_procurements([doc])[0]
    data['app_name'] = 'Smart Farmer Procurement & Queue Management System'
    data['centre_address'] = centre.get('address') or centre.get('location', '')
    data['centre_contact'] = centre.get('contact_number', '')
    data['farmer_address'] = farmer.get('address', '') if farmer else ''
    data['payments'] = serialize_payments(payment_docs)
    return data


def export_procurements_csv_response(user, **filters):
    collection, query, sort_spec, serialize_fn = list_procurements_query(user, **filters)
    docs = list(collection.find(query).sort(sort_spec))
    items = serialize_fn(docs)

    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="procurements-{date_cls.today().isoformat()}.csv"'
    writer = csv.writer(response)
    writer.writerow([
        'Receipt Number',
        'Date',
        'Centre',
        'Farmer',
        'Phone',
        'Token',
        'Walk-In',
        'Crop',
        'Quantity',
        'Unit',
        'Rate (INR)',
        'Total Amount (INR)',
        'Paid Amount (INR)',
        'Payment Status',
    ])
    for item in items:
        writer.writerow([
            item['receipt_number'],
            item['procurement_date'],
            item['centre_name'],
            item['farmer_name'],
            item['farmer_phone'],
            item['token_number'] or 'Walk-In',
            'Yes' if item['is_walk_in'] else 'No',
            item['crop_name'],
            item['quantity'],
            item['unit'],
            item['price_per_unit'],
            item['total_amount'],
            item['paid_amount'],
            item['payment_status'],
        ])
    return response
