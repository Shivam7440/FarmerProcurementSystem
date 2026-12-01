from decimal import Decimal

from pymongo import DESCENDING

from core.constants import BookingStatus, PaymentStatus
from core.exceptions import NotFoundException
from core.mongo import Collections, col, parse_oid, str_id, to_decimal
from procurement.services import serialize_procurements
from queue_management.services import get_average_service_minutes, serialize_bookings


def _queue_info_for_booking(booking_doc):
    slot = col(Collections.SLOTS).find_one({'_id': booking_doc['slot_id']}) or {}
    avg_minutes = get_average_service_minutes(str(booking_doc['centre_id']))
    status = booking_doc['status']

    if status in BookingStatus.IN_SERVICE:
        people_ahead = 0
        estimated_wait = 0
    elif status == BookingStatus.WAITING:
        people_ahead = col(Collections.BOOKINGS).count_documents({
            'slot_id': booking_doc['slot_id'],
            'status': BookingStatus.WAITING,
            'token_sequence': {'$lt': booking_doc['token_sequence']},
        })
        estimated_wait = people_ahead * avg_minutes
    else:
        people_ahead = col(Collections.BOOKINGS).count_documents({
            'slot_id': booking_doc['slot_id'],
            'status': {'$in': [BookingStatus.CONFIRMED, BookingStatus.WAITING]},
            'token_sequence': {'$lt': booking_doc['token_sequence']},
        })
        estimated_wait = people_ahead * avg_minutes

    return {
        'your_token': booking_doc['token_number'],
        'current_token': slot.get('current_token'),
        'people_ahead': people_ahead,
        'estimated_wait_minutes': estimated_wait,
        'average_service_minutes': avg_minutes,
    }


def get_dashboard(user):
    user_oid = parse_oid(user.id)
    farmer = col(Collections.FARMERS).find_one({'user_id': user_oid})
    if not farmer:
        raise NotFoundException('Farmer profile not found.')

    active_docs = list(
        col(Collections.BOOKINGS).find({
            'farmer_id': farmer['_id'],
            'status': {'$in': list(BookingStatus.ACTIVE)},
        })
    )
    active_booking = None
    if active_docs:
        slot_ids = [b['slot_id'] for b in active_docs]
        slot_start_map = {
            s['_id']: s.get('start_time', '')
            for s in col(Collections.SLOTS).find({'_id': {'$in': slot_ids}}, {'start_time': 1})
        }
        active_docs.sort(
            key=lambda b: (b['booking_date'], slot_start_map.get(b['slot_id'], ''), str(b['_id']))
        )
        active_booking = active_docs[0]

    latest_booking = active_booking or col(Collections.BOOKINGS).find_one(
        {'farmer_id': farmer['_id'], 'status': {'$ne': BookingStatus.CANCELLED}},
        sort=[('booking_date', DESCENDING), ('created_at', DESCENDING)],
    )

    queue_info = _queue_info_for_booking(active_booking) if active_booking else None
    latest_proc = col(Collections.PROCUREMENTS).find_one(
        {'farmer_id': farmer['_id']},
        sort=[('procurement_date', DESCENDING), ('created_at', DESCENDING)],
    )

    total_bookings = col(Collections.BOOKINGS).count_documents({'farmer_id': farmer['_id']})
    completed_bookings = col(Collections.BOOKINGS).count_documents({
        'farmer_id': farmer['_id'],
        'status': BookingStatus.COMPLETED,
    })

    proc_rows = list(
        col(Collections.PROCUREMENTS).aggregate([
            {'$match': {'farmer_id': farmer['_id']}},
            {
                '$group': {
                    '_id': None,
                    'total_quantity': {'$sum': '$quantity'},
                    'total_earnings': {'$sum': '$paid_amount'},
                }
            },
        ])
    )
    total_qty = to_decimal(proc_rows[0]['total_quantity']).quantize(Decimal('0.01')) if proc_rows else Decimal('0.00')
    total_earn = to_decimal(proc_rows[0]['total_earnings']).quantize(Decimal('0.01')) if proc_rows else Decimal('0.00')

    pending_rows = list(
        col(Collections.PROCUREMENTS).aggregate([
            {'$match': {'farmer_id': farmer['_id'], 'payment_status': {'$ne': PaymentStatus.PAID}}},
            {'$group': {'_id': None, 'pending': {'$sum': {'$subtract': ['$total_amount', '$paid_amount']}}}},
        ])
    )
    pending_amount = to_decimal(pending_rows[0]['pending']).quantize(Decimal('0.01')) if pending_rows else Decimal('0.00')

    unread_notifications = col(Collections.NOTIFICATIONS).count_documents({
        'user_id': user_oid,
        'is_read': False,
    })

    return {
        'farmer': {
            'id': str_id(farmer['_id']),
            'full_name': user.full_name,
            'village': farmer['village'],
            'district': farmer['district'],
            'state': farmer.get('state', 'Punjab'),
        },
        'has_active_booking': active_booking is not None,
        'active_booking': serialize_bookings([active_booking])[0] if active_booking else None,
        'latest_booking': serialize_bookings([latest_booking])[0] if latest_booking else None,
        'queue': queue_info,
        'latest_procurement': serialize_procurements([latest_proc])[0] if latest_proc else None,
        'statistics': {
            'total_bookings': total_bookings,
            'completed_bookings': completed_bookings,
            'total_quantity': str(total_qty),
            'total_earnings': str(total_earn),
            'pending_payments': str(pending_amount),
            'unread_notifications': unread_notifications,
        },
    }
