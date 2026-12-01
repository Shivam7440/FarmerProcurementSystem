from datetime import datetime, time, timedelta
from datetime import timezone as dt_timezone
from decimal import Decimal

from django.utils import timezone
from pymongo import ASCENDING, DESCENDING

from accounts.permissions import get_assigned_centre_ids
from core.constants import BookingStatus, PaymentStatus, Roles
from core.exceptions import NotFoundException
from core.mongo import Collections, col, escape_regex, iso_dt, parse_oid, str_id, to_decimal
from payments.services import serialize_payments
from procurement.services import serialize_procurements
from queue_management.services import serialize_bookings


def get_staff_dashboard(user):
    today = timezone.localdate()
    today_str = today.isoformat()
    tz = timezone.get_current_timezone()
    today_start_utc = timezone.make_aware(datetime.combine(today, time.min), tz).astimezone(dt_timezone.utc)
    today_end_utc = timezone.make_aware(datetime.combine(today + timedelta(days=1), time.min), tz).astimezone(dt_timezone.utc)

    assigned = get_assigned_centre_ids(user)
    centre_match = {}
    slot_centre_match = {}
    if assigned is not None:
        assigned_oids = [parse_oid(cid) for cid in assigned]
        centre_match = {'centre_id': {'$in': assigned_oids}}
        slot_centre_match = {'_id': {'$in': assigned_oids}}

    booking_counts = {
        'total': 0,
        'confirmed': 0,
        'waiting': 0,
        'called': 0,
        'serving': 0,
        'completed': 0,
        'cancelled': 0,
        'no_show': 0,
    }
    for row in col(Collections.BOOKINGS).aggregate([
        {'$match': {'booking_date': today_str, **centre_match}},
        {'$group': {'_id': '$status', 'cnt': {'$sum': 1}}},
    ]):
        st = row['_id']
        cnt = int(row['cnt'])
        booking_counts['total'] += cnt
        if st in booking_counts:
            booking_counts[st] = cnt

    slots_docs = list(
        col(Collections.SLOTS)
        .find({'date': today_str, 'is_active': True, **centre_match})
        .sort([('start_time', ASCENDING), ('_id', ASCENDING)])
    )
    slot_ids = [s['_id'] for s in slots_docs]
    centre_ids = list({s['centre_id'] for s in slots_docs})
    centre_map = {
        c['_id']: c for c in col(Collections.CENTRES).find({'_id': {'$in': centre_ids}})
    } if centre_ids else {}

    slot_status_counts = {}
    if slot_ids:
        for row in col(Collections.BOOKINGS).aggregate([
            {'$match': {'slot_id': {'$in': slot_ids}, 'status': {'$in': [BookingStatus.WAITING, *BookingStatus.IN_SERVICE]}}},
            {'$group': {'_id': {'slot_id': '$slot_id', 'status': '$status'}, 'cnt': {'$sum': 1}}},
        ]):
            sid = row['_id']['slot_id']
            st = row['_id']['status']
            slot_status_counts.setdefault(sid, {'waiting': 0, 'in_service': 0})
            if st == BookingStatus.WAITING:
                slot_status_counts[sid]['waiting'] += int(row['cnt'])
            else:
                slot_status_counts[sid]['in_service'] += int(row['cnt'])

    active_slots = []
    for s in slots_docs:
        c = centre_map.get(s['centre_id'], {})
        counts = slot_status_counts.get(s['_id'], {'waiting': 0, 'in_service': 0})
        active_slots.append({
            'slot_id': str_id(s['_id']),
            'centre_id': str_id(s['centre_id']),
            'centre_code': c.get('code', ''),
            'centre_name': c.get('name', ''),
            'start_time': s['start_time'],
            'end_time': s['end_time'],
            'current_token': s.get('current_token'),
            'waiting_count': counts['waiting'],
            'in_service_count': counts['in_service'],
            'booked_count': int(s.get('booked_count', 0)),
            'max_farmers': int(s['max_farmers']),
        })

    proc_today = list(
        col(Collections.PROCUREMENTS).aggregate([
            {'$match': {'procurement_date': today_str, **centre_match}},
            {
                '$group': {
                    '_id': None,
                    'total_records': {'$sum': 1},
                    'total_quantity': {'$sum': '$quantity'},
                    'total_value': {'$sum': '$total_amount'},
                }
            },
        ])
    )
    proc_records = int(proc_today[0]['total_records']) if proc_today else 0
    proc_qty = to_decimal(proc_today[0]['total_quantity']).quantize(Decimal('0.01')) if proc_today else Decimal('0.00')
    proc_val = to_decimal(proc_today[0]['total_value']).quantize(Decimal('0.01')) if proc_today else Decimal('0.00')

    pending_rows = list(
        col(Collections.PROCUREMENTS).aggregate([
            {'$match': {'payment_status': {'$ne': PaymentStatus.PAID}, **centre_match}},
            {
                '$group': {
                    '_id': None,
                    'pending_count': {'$sum': 1},
                    'pending_amount': {'$sum': {'$subtract': ['$total_amount', '$paid_amount']}},
                }
            },
        ])
    )
    pending_count = int(pending_rows[0]['pending_count']) if pending_rows else 0
    pending_amount = to_decimal(pending_rows[0]['pending_amount']).quantize(Decimal('0.01')) if pending_rows else Decimal('0.00')

    pay_today = list(
        col(Collections.PAYMENTS).aggregate([
            {
                '$match': {
                    'payment_date': {'$gte': today_start_utc, '$lt': today_end_utc},
                    **centre_match,
                }
            },
            {
                '$group': {
                    '_id': None,
                    'paid_count': {'$sum': 1},
                    'paid_total': {'$sum': '$amount'},
                }
            },
        ])
    )
    paid_count = int(pay_today[0]['paid_count']) if pay_today else 0
    paid_total = to_decimal(pay_today[0]['paid_total']).quantize(Decimal('0.01')) if pay_today else Decimal('0.00')

    active_centre_count = col(Collections.CENTRES).count_documents({'is_active': True, **slot_centre_match})

    return {
        'booking_stats': booking_counts,
        'active_slots': active_slots,
        'procurement_stats': {
            'total_records': proc_records,
            'total_quantity': str(proc_qty),
            'total_value': str(proc_val),
        },
        'payment_stats': {
            'paid_count': paid_count,
            'paid_total': str(paid_total),
            'pending_count': pending_count,
            'pending_amount': str(pending_amount),
        },
        'active_centre_count': active_centre_count,
        'generated_at': timezone.now().isoformat(),
    }


def list_farmers_items(keyword=None, district=None, village=None, ordering='user__full_name'):
    query = {}
    if district:
        query['district'] = {'$regex': f'^{escape_regex(district)}$', '$options': 'i'}
    if village:
        query['village'] = {'$regex': f'^{escape_regex(village)}$', '$options': 'i'}
    if keyword:
        rx = {'$regex': escape_regex(keyword), '$options': 'i'}
        matching_users = [
            u['_id']
            for u in col(Collections.USERS).find(
                {'role': Roles.FARMER, '$or': [{'full_name': rx}, {'phone': rx}, {'email': rx}]},
                {'_id': 1},
            )
        ]
        query['$or'] = [{'village': rx}, *([{'user_id': {'$in': matching_users}}] if matching_users else [])]

    farmers_docs = list(col(Collections.FARMERS).find(query))
    if not farmers_docs:
        return []

    farmer_ids = [f['_id'] for f in farmers_docs]
    user_ids = [f['user_id'] for f in farmers_docs]

    user_map = {
        u['_id']: u
        for u in col(Collections.USERS).find({'_id': {'$in': user_ids}})
    }

    booking_stats = {}
    for row in col(Collections.BOOKINGS).aggregate([
        {'$match': {'farmer_id': {'$in': farmer_ids}}},
        {
            '$group': {
                '_id': '$farmer_id',
                'booking_count': {'$sum': 1},
                'completed_count': {
                    '$sum': {'$cond': [{'$eq': ['$status', BookingStatus.COMPLETED]}, 1, 0]}
                },
            }
        },
    ]):
        booking_stats[row['_id']] = row

    items = []
    for f in farmers_docs:
        u = user_map.get(f['user_id'])
        if not u:
            continue
        stats = booking_stats.get(f['_id'], {})
        items.append({
            'id': str_id(f['_id']),
            'user_id': str_id(u['_id']),
            'full_name': u['full_name'],
            'email': u['email'],
            'phone': u['phone'],
            'is_active': bool(u.get('is_active', True)),
            'address': f.get('address', ''),
            'village': f['village'],
            'district': f['district'],
            'state': f.get('state', 'Punjab'),
            'booking_count': int(stats.get('booking_count', 0)),
            'completed_count': int(stats.get('completed_count', 0)),
            'created_at': iso_dt(f['created_at']),
            '_sort_created': f['created_at'],
        })

    if ordering == '-user__full_name':
        items.sort(key=lambda x: (x['full_name'].lower(), x['id']), reverse=True)
    elif ordering == 'district':
        items.sort(key=lambda x: (x['district'].lower(), x['id']))
    elif ordering == 'village':
        items.sort(key=lambda x: (x['village'].lower(), x['id']))
    elif ordering == '-created_at':
        items.sort(key=lambda x: (x['_sort_created'], x['id']), reverse=True)
    else:
        items.sort(key=lambda x: (x['full_name'].lower(), x['id']))

    for item in items:
        item.pop('_sort_created', None)
    return items


def get_farmer_detail(farmer_id, requesting_user):
    farmer_oid = parse_oid(farmer_id, not_found_message='Farmer profile not found.')
    farmer = col(Collections.FARMERS).find_one({'_id': farmer_oid})
    if not farmer:
        raise NotFoundException('Farmer profile not found.')
    user_doc = col(Collections.USERS).find_one({'_id': farmer['user_id']})
    if not user_doc:
        raise NotFoundException('Farmer user account not found.')

    assigned = get_assigned_centre_ids(requesting_user) if requesting_user.role == Roles.STAFF else None
    base_filter = {'farmer_id': farmer_oid}
    if assigned is not None:
        base_filter['centre_id'] = {'$in': [parse_oid(cid) for cid in assigned]}

    booking_docs = list(col(Collections.BOOKINGS).find(base_filter).sort([('created_at', DESCENDING)]).limit(25))
    proc_docs = list(col(Collections.PROCUREMENTS).find(base_filter).sort([('procurement_date', DESCENDING)]).limit(25))
    pay_docs = list(col(Collections.PAYMENTS).find(base_filter).sort([('payment_date', DESCENDING)]).limit(25))

    return {
        'farmer': {
            'id': str_id(farmer['_id']),
            'user_id': str_id(user_doc['_id']),
            'full_name': user_doc['full_name'],
            'email': user_doc['email'],
            'phone': user_doc['phone'],
            'address': farmer.get('address', ''),
            'village': farmer['village'],
            'district': farmer['district'],
            'state': farmer.get('state', 'Punjab'),
            'is_active': bool(user_doc.get('is_active', True)),
        },
        'bookings': serialize_bookings(booking_docs),
        'procurements': serialize_procurements(proc_docs),
        'payments': serialize_payments(pay_docs),
    }
